"""Virtual deposition: where would the material lie, given the executed tool motion and the executed extruder steps?

GEOMETRIC MODEL, not a simulation of molten polymer. Rules:
  1. Filament leaves the nozzle only after a retraction has been undone (running maximum of the filament position). No ooze, no pressure delay, no swelling.
  2. The volume fed during each 2 ms interval (steps x filament area) is put under the measured nozzle position, spread over a disc.
  3. The disc is as wide as the local cross-section divided by the layer height, so that a steady bead is a strip with the right volume; nothing flows sideways.
  4. The layer is the one in which the measured nozzle height lies.
Volume is conserved exactly. It shows errors of position, timing and amount. It cannot show adhesion, warping, stringing, cooling or surface quality.
The CAD model is used only for the comparison at the end, never to build the deposit."""
import struct
from pathlib import Path

import numpy as np
from scipy import ndimage

from analysis import FIL, Run

PX = 0.05; H = 0.3


class Deposit:
    """thick[layer, iy, ix]: deposited thickness in mm on a grid of PX mm, bed coordinates (slicer)."""
    def __init__(self, t, xyz, e, origin, lo, hi, layers, until=None):
        self.lo = np.array(lo); n = np.ceil((np.array(hi) - self.lo) / PX).astype(int); self.thick = np.zeros((layers, n[1], n[0]), np.float32); self.lost = 0.0
        x = xyz - origin; m = np.maximum.accumulate(np.maximum(e, 0)); dV = np.diff(m) * FIL; mid = (x[1:] + x[:-1]) / 2; ds = np.linalg.norm(np.diff(x[:, :2], axis=0), axis=1); k = dV > 0
        if until is not None: k &= t[1:] <= until
        # local cross-section from 40 ms of motion: A = volume / path
        w = 21; box = np.ones(w); A = np.convolve(dV, box, 'same') / np.maximum(np.convolve(ds, box, 'same'), 1e-3); width = np.clip(A / H, .15, 1.2); lay = np.floor(x[1:, 2] / H - .5 + 1e-3).astype(int); ok = k & (lay >= 0) & (lay < layers) & (np.abs(x[1:, 2] - (lay + 1) * H) < .25 * H)
        self.lost = float(dV[k & ~ok].sum()); self.volume = float(dV[k].sum()); self.t, self.mid, self.dV, self.w, self.l = t[1:][ok], mid[ok], dV[ok], width[ok], lay[ok]; self._fill()

    def _fill(self):
        """Each stamp: a disc of 24 points whose projection is a uniform strip, bilinear on the grid."""
        j = np.arange(24); g = np.pi * (3 - 5 ** .5); u = (j + .5) / 24; rho = np.sqrt(1 - (1 - u) ** 2); cx, cy = rho * np.cos(j * g), rho * np.sin(j * g)      # density ~ 1/sqrt(1 - r^2)
        L, ny, nx = self.thick.shape; flat = np.zeros(L * ny * nx)
        for a in range(0, len(self.t), 20000):
            s = slice(a, a + 20000); X = (self.mid[s, 0, None] + self.w[s, None] / 2 * cx - self.lo[0]) / PX - .5; Y = (self.mid[s, 1, None] + self.w[s, None] / 2 * cy - self.lo[1]) / PX - .5; V = np.repeat(self.dV[s, None] / 24 / PX ** 2, 24, 1)
            ix, iy = np.floor(X).astype(int), np.floor(Y).astype(int); fx, fy = X - ix, Y - iy; base = self.l[s, None] * ny * nx
            for dx, dy, w in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)): flat += np.bincount((base + np.clip(iy + dy, 0, ny - 1) * nx + np.clip(ix + dx, 0, nx - 1)).ravel(), (w * V).ravel(), len(flat))
        self.thick = flat.reshape(L, ny, nx).astype(np.float32)


def read_stl(f):
    b = Path(f).read_bytes(); n = struct.unpack('<I', b[80:84])[0]
    if len(b) == 84 + 50 * n: return np.frombuffer(b, np.dtype([('n', '<3f4'), ('v', '<9f4'), ('a', '<u2')]), n, 84)['v'].reshape(-1, 3, 3).astype(float)
    return np.array([l.split()[1:] for l in b.decode().splitlines() if l.strip().startswith('vertex')], float).reshape(-1, 3, 3)


def section(tri, z, lo, shape):
    """CAD cross-section at height z as a mask, even-odd rule along each row of pixels."""
    ny, nx = shape; d = tri[:, :, 2] - z; cut = (d.min(1) < 0) & (d.max(1) >= 0); seg = []
    for T, h in zip(tri[cut], d[cut]): seg.append([T[i] + (T[(i + 1) % 3] - T[i]) * h[i] / (h[i] - h[(i + 1) % 3]) for i in range(3) if (h[i] < 0) != (h[(i + 1) % 3] < 0)])
    S = np.array(seg)[:, :, :2]; m = np.zeros(shape, bool); xs = lo[0] + (np.arange(nx) + .5) * PX
    for r in range(ny):
        y = lo[1] + (r + .5) * PX + 1e-7; a, b = S[:, 0], S[:, 1]; k = (a[:, 1] < y) != (b[:, 1] < y)
        if k.any(): X = np.sort(a[k, 0] + (b[k, 0] - a[k, 0]) * (y - a[k, 1]) / (b[k, 1] - a[k, 1])); m[r] = np.searchsorted(X, xs) % 2 == 1
    return m


def compare(D, tri, region):
    """Deposit against CAD. region: pixels that belong to the part (without skirt)."""
    out = []; px = PX ** 2
    for l in range(len(D.thick)):
        T = section(tri, (l + .5) * H, D.lo, D.thick.shape[1:]); t = np.where(region, D.thick[l], 0); solid = t > H / 2
        # distance of the deposit's outline from the CAD outline, + = outside
        e = solid & ~ndimage.binary_erosion(solid); dist = np.where(T, -(ndimage.distance_transform_edt(T) - .5), ndimage.distance_transform_edt(~T) - .5) * PX; inner = ndimage.binary_erosion(T, iterations=6); o = dist[e & ~inner] if (e & ~inner).any() else np.zeros(1)
        out.append((l, T.sum() * px * H, t.sum() * px, (t * ~T).sum() * px, ((H - t) * T).clip(0).sum() * px, (T & (t < H / 2)).sum() / max(T.sum(), 1), (solid & T).sum() / max((solid | T).sum(), 1), o.mean(), np.percentile(np.abs(o), 95), np.abs(o).max()))
    return np.array(out, dtype=[('layer', 'i4')] + [(k, 'f8') for k in ('cad_mm3', 'deposit_mm3', 'outside_mm3', 'missing_mm3', 'void_share', 'overlap', 'outline_mean', 'outline_p95', 'outline_max')])


def build(R, stl, margin=8.0, until=None):
    """Two deposits with the same rules: executed motion and steps, and the plan itself. Their difference is the effect of the execution alone."""
    p = R.p; o = np.array(p.meta['bed_origin_base_mm']); tri = read_stl(stl); c = (tri.min((0, 1)) + tri.max((0, 1))) / 2; tri = tri - [c[0], c[1], tri[:, :, 2].min()] + [110, 110, 0]
    lo, hi = tri.min((0, 1))[:2], tri.max((0, 1))[:2]; k = R.t >= -.1; a = (lo - margin, hi + margin, p.meta['layers'])
    real = Deposit(R.t[k], R.x[k], R.e[k], o, *a, until=until); tt = np.arange(0, p.duration, .002); X = np.stack([np.interp(tt, p.t, p.xyz[:, i]) for i in range(3)], 1); ideal = Deposit(tt, X, np.interp(tt, p.t, p.e), o, *a, until=until)
    Y, X = np.mgrid[:real.thick.shape[1], :real.thick.shape[2]]; x, y = real.lo[0] + (X + .5) * PX, real.lo[1] + (Y + .5) * PX; region = (x > lo[0] - 1.5) & (x < hi[0] + 1.5) & (y > lo[1] - 1.5) & (y < hi[1] + 1.5); return real, ideal, tri, region


def geometry(R, stl):
    real, ideal, tri, region = build(R, stl); A, B = compare(real, tri, region), compare(ideal, tri, region); px = PX ** 2; diff = np.abs(real.thick - ideal.thick) * region; cad = tri_volume(tri)
    f = lambda C: dict(cad_volume_in_sliced_layers_mm3=float(C['cad_mm3'].sum()), part_volume_mm3=float(C['deposit_mm3'].sum()), outside_cad_mm3=float(C['outside_mm3'].sum()), missing_inside_cad_mm3=float(C['missing_mm3'].sum()), void_percent=float(100 * C['void_share'].mean()), overlap=float(C['overlap'].mean()), outline_mean_mm=float(C['outline_mean'].mean()), outline_p95_mm=float(C['outline_p95'].max()), outline_max_mm=float(C['outline_max'].max()))      # noqa: E731
    return dict(cad_volume_mm3=cad, filament_volume_mm3=real.volume, not_assigned_to_a_layer_mm3=real.lost, executed=f(A), planned=f(B), execution_effect=dict(moved_volume_mm3=float(diff.sum() * px / 2), moved_percent=float(50 * diff.sum() / (ideal.thick * region).sum()), outline_shift_mm=float(np.abs(A['outline_mean'] - B['outline_mean']).max()), worst_outline_increase_mm=float((A['outline_max'] - B['outline_max']).max())), height_mm=dict(cad=float(tri[:, :, 2].max()), deposited=len(real.thick) * H)), (real, ideal, tri, region, A, B)


def tri_volume(t): return float(np.abs(np.einsum('ij,ij->i', t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6))


if __name__ == '__main__':
    import json
    import sys
    K2 = Path(__file__).resolve().parent
    for d in sys.argv[1:]: print(Path(d).name, json.dumps(geometry(Run(d), K2 / f'cad/{Path(d).name}.stl')[0], indent=1))
