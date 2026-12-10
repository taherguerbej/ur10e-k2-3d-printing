"""The common printing plan: one file that holds the time law, the UR10e joint trajectory and the Klipper program.

  python3 -m k2_execution.plan part.gcode OUT_DIR [--pa 0.0] [--head k2_plus_axial]
writes plan.npz (arrays), plan.json (summary, command audit), klipper_program.gcode and robot_trajectory.csv (for reading)."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from . import gcode_plan as G
from .kinematics import JOINTS, NOZZLE_DOWN, Chain, urdf

ACC_LIMIT = 5.0                                                      # rad/s^2, ur_moveit_config/config/joint_limits.yaml


class Plan:
    """t: sample times. xyz: TCP in base_link [mm]. s: path length [mm]. e: net filament [mm]. q, qd: joints. lines, line_t: Klipper program."""
    def __init__(self, **k): self.__dict__.update(k)

    @property
    def duration(self): return float(self.t[-1])

    def rests(self):
        """Times at which the robot is planned to stand still and Klipper has finished an operation: places for a controlled stop."""
        op = self.op; end = np.flatnonzero(np.r_[op[1:] != op[:-1], True]); return self.t[end[self.v[end] < 1e-9]]

    def save(self, d):
        d = Path(d); d.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(d / 'plan.npz', **{k: getattr(self, k) for k in ('t', 'xyz', 's', 'e', 'v', 'mode', 'op', 'layer', 'feature', 'q', 'qd', 'lines', 'line_t')})
        (d / 'plan.json').write_text(json.dumps(self.meta, indent=1) + '\n'); (d / 'klipper_program.gcode').write_text('\n'.join([*self.meta['prepare'], *self.lines, *self.meta['finish']]) + '\n')

    @classmethod
    def load(cls, d):
        z = np.load(Path(d) / 'plan.npz', allow_pickle=False); return cls(**{k: z[k] for k in z.files}, meta=json.loads((Path(d) / 'plan.json').read_text()))


def make(text, name='', pa=0.0, head='k2_plus_axial', L=None, chain=None):
    """G-code text -> Plan. Raises GcodeError or ValueError when the program cannot be executed as a whole."""
    L = L or G.Limits(); prepare, ops, finish = G.parse(text, L); G.plan(ops, L); S = G.sample(ops, L); body, at = G.compile_xe(ops, S, L, timed=True)
    xyz = G.to_base(S['xyz'], L); ds = np.r_[0, np.linalg.norm(np.diff(xyz, axis=0), axis=1)]; t = S['t']
    u = np.diff(xyz, axis=0) / np.maximum(ds[1:], 1e-12)[:, None] * (ds[1:] > 1e-9)[:, None]
    # tangent at a sample: mean of both sides where the corner is passed without a stop, otherwise of the interval that ends there
    tan = np.r_[u[:1], u]; nx = np.r_[u, u[-1:]]; mid = (S['v'] > 1e-9) & (np.linalg.norm(nx, axis=1) > .5); tan[mid] = (tan[mid] + nx[mid]) / 2
    ch = chain or Chain(urdf(head)); q = ch.ik_path(xyz); qd = ch.joint_velocity(q, tan * S['v'][:, None])
    T, _ = ch.fk(q); acc = np.diff(qd, axis=0) / np.diff(t)[:, None]; sv = ch.manipulability(q[::10])
    chk = dict(tcp_error_mm=float(np.linalg.norm(T[:, :3, 3] * 1e3 - xyz, axis=1).max()), tilt_error_rad=float(np.abs(T[:, :3, :3] - NOZZLE_DOWN).max()),
               largest_joint_step_rad=float(np.abs(np.diff(q, axis=0)).max()), joint_speed_rad_s=float(np.abs(qd).max()), joint_speed_share=float((np.abs(qd) / ch.vmax).max()),
               joint_acceleration_rad_s2=float(np.abs(acc).max()), smallest_singular_value=float(sv.min()), distance_to_joint_limit_rad=float(np.minimum(q - ch.lo, ch.hi - q).min()))
    if chk['tcp_error_mm'] > .01 or chk['tilt_error_rad'] > 1e-4: raise ValueError(f'path not reachable: {chk}')
    if chk['largest_joint_step_rad'] > .1 or chk['smallest_singular_value'] < .02: raise ValueError(f'branch jump or singularity: {chk}')
    if chk['joint_speed_share'] > 1 or chk['joint_acceleration_rad_s2'] > ACC_LIMIT or chk['distance_to_joint_limit_rad'] < 0: raise ValueError(f'joint limit: {chk}')
    target = [float(x.split('S')[1]) for x in prepare if x.startswith(('M104', 'M109')) and 'S' in x]
    if not target: raise ValueError('the program sets no nozzle temperature')
    lab = lambda k: np.array([''] + [getattr(ops[i], k) for i in S['op'][1:]]) if k == 'feature' else np.array([0] + [getattr(ops[i], k) for i in S['op'][1:]])    # noqa: E731
    moves = [dict(op=i, line=o.line, kind=o.kind, layer=o.layer, feature=o.feature, length_mm=float(np.linalg.norm(np.subtract(o.p1, o.p0))), filament_mm=o.de, feed_mm_s=o.v, duration_s=o.T) for i, o in enumerate(ops) if o.kind != 'event']
    meta = dict(name=name, gcode_sha256=hashlib.sha256(text.encode()).hexdigest(), head=head, joint_names=JOINTS, temperature_c=target[-1], pressure_advance_s=pa, duration_s=float(t[-1]), samples=len(t),
                path_mm=float(ds.sum()), net_filament_mm=float(S['de'].sum()), print_filament_mm=float(sum(o.de for o in ops if o.kind == 'print')), layers=int(max(o.layer for o in ops) + 1), robot_check=chk,
                bed_origin_base_mm=(np.array(L.base_at_centre) - np.array([*L.bed_centre, 0])).tolist(), prepare=[x for x in prepare if not x.startswith(('M104', 'M109'))] + ['G21', 'G90', 'M83', f'SET_PRESSURE_ADVANCE ADVANCE={pa:g}'],
                finish=finish, commands=G.audit(text), moves=moves, planner={k: v for k, v in L.__dict__.items()})
    return Plan(t=t, xyz=xyz, s=np.cumsum(ds), e=np.cumsum(S['de']), v=S['v'], mode=S['mode'], op=S['op'], layer=lab('layer'), feature=lab('feature'), q=q, qd=qd, lines=np.array(body), line_t=at, meta=meta)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('gcode', type=Path); ap.add_argument('out', type=Path); ap.add_argument('--pa', type=float, default=0.0); ap.add_argument('--head', default='k2_plus_axial')
    a = ap.parse_args(); p = make(a.gcode.read_text(), a.gcode.stem, a.pa, a.head); p.save(a.out)
    np.savetxt(a.out / 'robot_trajectory.csv', np.c_[p.t, p.q, p.xyz, p.v, p.e], fmt='%.6f', delimiter=',', header='time_s,' + ','.join(j + '_rad' for j in JOINTS) + ',x_mm,y_mm,z_mm,speed_mm_s,net_filament_mm', comments='')
    print(json.dumps({k: p.meta[k] for k in ('name', 'duration_s', 'samples', 'layers', 'path_mm', 'net_filament_mm', 'robot_check')}, indent=1))
