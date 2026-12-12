#!/usr/bin/env python3
"""CAO (STL), trajectoires du G-code (plan commun) et dépôt reconstruit (positions et pas enregistrés) des trois pièces.   make_parts.py CAMPAGNE SORTIE"""
import sys
from pathlib import Path
import numpy as np
C, O = Path(sys.argv[1]), Path(sys.argv[2]); ROOT = Path('/home/guerbej/Projet_3A/k2-integration-worktree'); K = ROOT / 'k2_integration'; sys.path.insert(0, str(K / 'benchmark'))
import figures as F                                                   # noqa: E402
from analysis import Run                                              # noqa: E402
from matplotlib.collections import LineCollection, PolyCollection     # noqa: E402
plt = F.plt; plt.rcParams.update({'font.size': 10, 'font.family': 'DejaVu Sans', 'pdf.fonttype': 42, 'axes.unicode_minus': False}); NOM = dict(square='Carré, 1 couche', cube='Cube creux', towers='Deux tours')
COL = {'External perimeter': '#e0631c', 'Perimeter': '#f0a868', 'Skirt/Brim': '#9a9a9a', 'Solid infill': '#1d5fa8', 'Top solid infill': '#1d5fa8', 'Internal infill': '#1d5fa8'}


def stl(p):
    b = p.read_bytes()
    if b[:5] == b'solid' and b'facet' in b[:400]: v = [list(map(float, l.split()[1:])) for l in b.decode().splitlines() if l.strip().startswith('vertex')]; return np.array(v).reshape(-1, 3, 3)
    n = int.from_bytes(b[80:84], 'little'); return np.frombuffer(b[84:], dtype=np.dtype([('n', '<3f4'), ('v', '<9f4'), ('a', '<u2')]), count=n)['v'].reshape(-1, 3, 3)


AZ, EL = np.radians(-60), np.radians(33); V = np.array([np.cos(EL) * np.cos(AZ), np.cos(EL) * np.sin(AZ), np.sin(EL)]); U = np.array([-np.sin(AZ), np.cos(AZ), 0]); W = np.cross(V, U)      # projection orthographique


def proj(x): return np.stack([x @ U, x @ W], -1)


def fine(T, edge=1.2):
    """Triangles découpés, pour un tri en profondeur correct."""
    while True:
        e = np.linalg.norm(T - np.roll(T, -1, 1), axis=2); big = e.max(1) > edge
        if not big.any(): return T
        B, i = T[big], e[big].argmax(1); r = np.arange(len(B)); a, b, c = B[r, i], B[r, (i + 1) % 3], B[r, (i + 2) % 3]; m = (a + b) / 2; T = np.concatenate([T[~big], np.stack([a, m, c], 1), np.stack([m, b, c], 1)])


f, ax = plt.subplots(3, 3, figsize=(9.6, 7.6), height_ratios=[.82, 1, .8]); titles = ('1. Pièce CAO (STL)', '2. Trajectoires du plan (G-code)', '3. Dépôt reconstruit')
for i, n in enumerate(('square', 'cube', 'towers')):
    R = Run(C / 'final' / n); p = R.p; T = fine(stl(K / f'benchmark/cad/{n}.stl')); dep = p.mode == 'print'; body = dep & (p.feature != 'Skirt/Brim'); c = np.r_[(p.xyz[body].min(0) + p.xyz[body].max(0))[:2] / 2, 50.]; q = T.reshape(-1, 3); T = T - np.r_[(q.min(0) + q.max(0))[:2] / 2, q[:, 2].min()]
    nn = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); nn /= np.linalg.norm(nn, axis=1)[:, None]; k = nn @ V > 0; T, nn = T[k], nn[k]; s = .5 + .5 * np.clip(nn @ np.array([.25, -.5, .83]), 0, 1); o = np.argsort(T.mean(1) @ V); col = np.c_[np.outer(s, [.60, .74, .90])[o], np.ones(len(T))]; ax[i, 0].add_collection(PolyCollection(proj(T[o]), facecolors=col, edgecolors=col, linewidths=.3, rasterized=True))
    k = np.flatnonzero(dep[1:] & (np.diff(p.e) > 0)) + 1; ax[i, 1].add_collection(LineCollection(proj(np.stack([p.xyz[k - 1], p.xyz[k]], 1) - c), colors=[COL.get(str(x), '#1d5fa8') for x in p.feature[k]], linewidths=1.0, rasterized=True))
    k = np.flatnonzero((np.diff(R.e) > 0) & (R.mode[1:] == 'print') & R.inside[1:]) + 1; h = (R.x[k, 2] - 50) / 10; cc = np.array([.93, .45, .16]) * (.55 + .45 * np.clip(h, 0, 1))[:, None]; ax[i, 2].add_collection(LineCollection(proj(np.stack([R.x[k - 1], R.x[k]], 1) - c), colors=cc, linewidths=1.0, rasterized=True))
    xy = proj(p.xyz[dep] - c); lo, hi = xy.min(0) - 1, xy.max(0) + 1; lo[1] -= 2
    for j in range(3): ax[i, j].set_xlim(lo[0], hi[0]); ax[i, j].set_ylim(lo[1], hi[1]); ax[i, j].set_aspect('equal'); ax[i, j].set_axis_off(); ax[0, j].set_title(titles[j], fontsize=11, fontweight='bold')
    ax[i, 0].text(0, 0, NOM[n], transform=ax[i, 0].transAxes, fontsize=11, color='#1d5fa8', fontweight='bold', va='bottom'); print(n, flush=True)
from matplotlib.lines import Line2D                                   # noqa: E402
f.legend(handles=[Line2D([], [], color=c, lw=3, label=l) for c, l in (('#e0631c', 'paroi extérieure'), ('#f0a868', 'paroi intérieure'), ('#1d5fa8', 'remplissage'), ('#9a9a9a', 'jupe (contour d’amorçage)'))], loc='lower center', ncols=4, frameon=False, fontsize=10); f.subplots_adjust(.01, .06, .99, .95, .03, .05); f.savefig(O / 'cao_plan_depot.pdf', dpi=230); f.savefig('/tmp/claude-1000/s/710136104800/scratchpad/rep/parts.png', dpi=110)
