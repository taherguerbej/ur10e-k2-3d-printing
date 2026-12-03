#!/usr/bin/env python3
"""Continuous-trajectory feasibility of print paths (simulation only, v2 methodology, 2026-12-03).

analyze_heads.py answers "can the nozzle be placed at this point?" (pose feasibility: ANY IK branch, ANY rotation
about the nozzle, chosen independently at every point). A print path needs more: ONE joint trajectory that
follows the whole path continuously. This script tracks each path with the analytic UR10e IK and checks:

  - continuity: at every sample (ds = 5 mm) the IK solution nearest to the previous one (each joint unwrapped
    to the 2*pi-equivalent nearest the previous value) must be within JUMP rad on every joint; a larger step
    means a branch change / wrist flip, which a continuous print move cannot do
  - joint limits (URDF, +-2 pi) on the UNWRAPPED values, and the cable/filament window on q6: |q6| <= W
    (W = 180 deg by default: the head cable and PTFE tube tolerate half a turn either way of the routing zero
    q6 = 0; 360 = joint limits only)
  - singularity margins (same as analyze_heads: |sin q5|, |sin q3| > sin 10 deg, wrist centre > 0.10 m from axis)
  - joint speed at the nominal print speed v (default 50 mm/s): |dq|/dt <= UR10e max joint speed
    (base, shoulder 120 deg/s; elbow, wrists 180 deg/s [UR10e datasheet]); the max constant speed is reported
  - collisions (FCL, same world as analyze_heads) at every sample of the retained trajectory
  - path deviation: TCP position at the joint-space midpoint between samples vs the straight path (what a
    joint-interpolated controller would do between waypoints)
The rotation about the nozzle axis is redundant for an axisymmetric nozzle: it is held CONSTANT along the path
('fixed', 12 values tried) or follows the path tangent ('tangent': e.g. a part-cooling duct that must face the
travel direction), which accumulates one turn per loop and exercises the q6 window.
For comparison, the pose feasibility of every 4th sample is also computed (any yaw of 12, any branch).

  scripts/trajectory_feasibility.py [--head NAME ...] [--head-yaml PATH ...] [--speed 0.05] [--q6-window 180 360]
Results: results/trajectory_feasibility/<date>/ (JSON per head, summary.md, figures).
"""
import argparse
import datetime
import json
import math
import multiprocessing as mp
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import analyze_heads as ah  # noqa: E402
import check_heads as ch  # noqa: E402
import render_robot as rr  # noqa: E402

DS = 0.005                                    # path sampling [m]
JUMP = math.radians(15)                       # max joint change between two 5 mm samples (continuity)
QD_MAX = np.radians([120, 120, 180, 180, 180, 180])   # UR10e max joint speeds [UR10e datasheet]
N_YAW_FIXED = 12                              # same yaw set as the pose check (and analyze_heads)
INSET = 0.02


# ------------------------------------------------------------------ paths (base_link, metres)
def _polyline(pts, closed=False):
    pts = [np.asarray(p, float) for p in pts] + ([np.asarray(pts[0], float)] if closed else [])
    out = []
    for a, b in zip(pts, pts[1:]):
        n = max(1, int(math.ceil(np.linalg.norm(b - a) / DS)))
        for k in range(n):
            out.append(a + (b - a) * k / n)
    out.append(pts[-1])
    return np.array(out)


def paths():
    z = ah.BED['top'] + ah.LAYER_GAP
    (x0, x1), (y0, y1) = ah.BED['x'], ah.BED['y']
    xa, xb, ya, yb = x0 + INSET, x1 - INSET, y0 + INSET, y1 - INSET
    raster = []                      # one print segment per line; travel moves between lines are re-planned
    for i, y in enumerate(np.arange(ya, yb + 1e-9, 0.10)):
        raster.append(_polyline([(xa, y, z), (xb, y, z)] if i % 2 == 0 else [(xb, y, z), (xa, y, z)]))
    cx, cy, r = (x0 + x1) / 2, (y0 + y1) / 2, 0.30
    circ = [(cx + r * math.cos(t), cy + r * math.sin(t), z) for t in np.linspace(0, 2 * math.pi, 241)]
    return {
        'bed_raster': dict(segs=raster, tilt=0, yaw='fixed', head_bed=True,
                           what='raster over the bed: 8 print lines 0.96 m long, 0.1 m apart, alternate directions (each line one continuous segment)'),
        'bed_perimeter': dict(segs=[_polyline([(xa, ya, z), (xb, ya, z), (xb, yb, z), (xa, yb, z)], closed=True)],
                              tilt=0, yaw='fixed', head_bed=True, what='closed rectangle 20 mm inside the bed edge'),
        'bed_circle_fixed': dict(segs=[_polyline(circ)], tilt=0, yaw='fixed', head_bed=True,
                                 what='closed circle r 0.30 m at the bed centre, head orientation constant'),
        'bed_circle_tangent': dict(segs=[_polyline(circ)], tilt=0, yaw='tangent', head_bed=True,
                                   what='same circle, head rotates with the travel direction (one full turn)'),
        'bed_raster_tilt30_kin': dict(segs=raster, tilt=30, tilt_az=90, yaw='fixed', head_bed=False,
                                      what='raster, nozzle tilted 30 deg towards base_link +y, head/bed contact '
                                           'ignored (non-planar layers)'),
        'ws_line_x': dict(segs=[_polyline([(-1.00, -0.60, z), (1.00, -0.60, z)])], tilt=0, yaw='fixed', head_bed=True,
                          what='2.0 m line across the workspace at y = -0.6 m (beyond the bed sides)'),
        'ws_line_radial': dict(segs=[_polyline([(0.0, -0.25, z), (0.0, -1.25, z)])], tilt=0, yaw='fixed',
                               head_bed=True, what='1.0 m radial line from 0.25 to 1.25 m in front of the base'),
    }


def poses(P, path, yaw0):
    t, a = math.radians(path['tilt']), math.radians(path.get('tilt_az', 0))
    z_dir = np.array([math.sin(t) * math.cos(a), math.sin(t) * math.sin(a), -math.cos(t)])
    out = []
    tang_prev = None
    for i, p in enumerate(P):
        yaw = yaw0
        if path['yaw'] == 'tangent':
            d = P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]
            ang = math.atan2(d[1], d[0])
            if tang_prev is not None:                       # unwrap: keep the yaw continuous along the loop
                ang = tang_prev + (ang - tang_prev + math.pi) % (2 * math.pi) - math.pi
            tang_prev = ang
            yaw = yaw0 + ang
        T = np.eye(4)
        T[:3, :3] = ah.rot_to(z_dir, yaw)
        T[:3, 3] = p
        out.append(T)
    return out


# ------------------------------------------------------------------ tracking
def unwrap_to(q, ref):
    return ref + (q - ref + math.pi) % (2 * math.pi) - math.pi


def track(kin, Ts, q_start, q6w, speed):
    """Follow Ts from q_start; return (qs, None) or (qs_prefix, (index, reason))."""
    qs = [q_start]
    for i in range(1, len(Ts)):
        prev = qs[-1]
        best, bd = None, 1e9
        for s in kin.ik_tcp(Ts[i]):
            q = unwrap_to(s, prev)
            d = np.abs(q - prev).max()
            if d < bd:
                best, bd = q, d
        if best is None:
            return qs, (i, 'no IK solution (out of reach)')
        if bd > JUMP:
            return qs, (i, f'discontinuity: joint jump {math.degrees(bd):.0f} deg in {DS * 1000:.0f} mm (branch change)')
        if np.any(best < kin.lo) or np.any(best > kin.hi):
            return qs, (i, 'joint limit')
        if abs(best[5]) > math.radians(q6w) + 1e-9:
            return qs, (i, f'q6 outside the cable window +-{q6w:.0f} deg')
        if ah.singular(kin, best):
            return qs, (i, 'singularity margin')
        qs.append(best)
    return qs, None


def metrics(kin, Ts, qs, speed):
    Q = np.array(qs)
    dq = np.abs(np.diff(Q, axis=0)) / (DS / speed)
    ratio = (dq / QD_MAX).max(0) if len(Q) > 1 else np.zeros(6)
    dev = 0.0
    for i in range(len(Q) - 1):
        pm = kin.fk_tcp((Q[i] + Q[i + 1]) / 2)[:3, 3]
        dev = max(dev, float(np.linalg.norm(pm - (Ts[i][:3, 3] + Ts[i + 1][:3, 3]) / 2)))
    return dict(max_speed_ratio=float(ratio.max()), limiting_joint=int(ratio.argmax()) + 1,
                max_const_speed_mm_s=float(1000 * speed / max(ratio.max(), 1e-9)),
                min_abs_sin_q5=float(np.abs(np.sin(Q[:, 4])).min()),
                q6_range_deg=[float(np.degrees(Q[:, 5].min())), float(np.degrees(Q[:, 5].max()))],
                q1_range_deg=[float(np.degrees(Q[:, 0].min())), float(np.degrees(Q[:, 0].max()))],
                max_midpoint_deviation_mm=dev * 1000)


def first_collision(world, qs, head_bed):
    for i, q in enumerate(qs):
        world.set_q(q)
        c = world.in_collision(head_bed=head_bed)
        if c:
            return i, c
    return None


def pose_feasible(kin, world, T, head_bed, n_yaw=12):
    z = T[:3, 2]
    for k in range(n_yaw):
        Tk = T.copy()
        Tk[:3, :3] = ah.rot_to(z, 2 * math.pi * k / n_yaw)
        for q in kin.ik_tcp(Tk):
            if ah.singular(kin, q):
                continue
            world.set_q(q)
            if not world.in_collision(head_bed=head_bed):
                return True
    return False


def analyze_segment(kin, world, P, path, q6w, speed):
    L = float(np.linalg.norm(np.diff(P, axis=0), axis=1).sum())
    yaws = [2 * math.pi * k / N_YAW_FIXED for k in range(N_YAW_FIXED)]
    cands, partial = [], []
    for yaw0 in yaws:
        Ts = poses(P, path, yaw0)
        for s in kin.ik_tcp(Ts[0]):
            starts = []
            for k in (-1, 0, 1):                              # q6 equivalents inside the window
                q = s.copy()
                q[5] += 2 * math.pi * k
                if abs(q[5]) <= math.radians(q6w) + 1e-9 and kin.lo[5] <= q[5] <= kin.hi[5]:
                    starts.append(q)
            for q0 in starts:
                if ah.singular(kin, q0):
                    partial.append((0, 'singularity margin', yaw0))
                    continue
                qs, fail = track(kin, Ts, q0, q6w, speed)
                if fail:
                    partial.append((fail[0], fail[1], yaw0))
                else:
                    cands.append((metrics(kin, Ts, qs, speed), yaw0, qs, Ts))
    res = dict(length_m=L, samples=len(P), n_candidates_kinematic_ok=len(cands), n_candidates_tried=len(cands) + len(partial))
    cands.sort(key=lambda c: (c[0]['max_speed_ratio'], -c[0]['min_abs_sin_q5']))
    coll_reasons = {}
    for m, yaw0, qs, Ts in cands:
        c = first_collision(world, qs, path['head_bed'])
        if c is None:
            res.update(feasible=True, yaw0_deg=math.degrees(yaw0), **m, q_start_deg=np.degrees(qs[0]).round(1).tolist(),
                       joint_trace_deg=np.degrees(np.array(qs)[::10]).round(2).tolist())
            break
        coll_reasons[c[1]] = coll_reasons.get(c[1], 0) + 1
    else:
        res['feasible'] = False
        if not cands and not partial:
            res.update(best_prefix_fraction=0.0, fail_reason='start pose has no IK solution for any head orientation',
                       fail_point_m=P[0].round(3).tolist())
        elif partial:
            best = max(partial, key=lambda p: p[0])
            res.update(best_prefix_fraction=best[0] / len(P), fail_reason=best[1],
                       fail_point_m=P[best[0]].round(3).tolist())
            if cands:
                res['fail_reason'] = (f'collision on all {len(cands)} kinematically feasible candidates; the others '
                                      f'stop at: {best[1]}')
        else:
            res['fail_reason'] = f'collision on all {len(cands)} kinematically feasible candidates'
        reasons = {}
        for _, r, _ in partial:
            key = r.split(':')[0]
            reasons[key] = reasons.get(key, 0) + 1
        res['kinematic_fail_reasons'] = reasons
    res['collision_rejected_candidates'] = coll_reasons
    # pose feasibility of the same points (every 4th sample), with the analyze_heads criteria
    Ts0 = poses(P, path, 0.0)
    res['pose_ok'] = [pose_feasible(kin, world, Ts0[i], path['head_bed']) for i in range(0, len(Ts0), 4)]
    return res


def analyze_path(kin, world, path, q6w, speed):
    segs = [analyze_segment(kin, world, P, path, q6w, speed) for P in path['segs']]
    L = sum(r['length_m'] for r in segs)
    ok = [r for r in segs if r['feasible']]
    res = dict(what=path['what'], tilt_deg=path['tilt'], yaw_mode=path['yaw'], n_segments=len(segs),
               n_segments_feasible=len(ok), length_m=L, feasible=len(ok) == len(segs),
               feasible_length_fraction=sum(r['length_m'] for r in ok) / L,
               pose_feasible_fraction=float(np.mean([v for r in segs for v in r.pop('pose_ok')])), segments=segs)
    if ok:
        res.update(max_const_speed_mm_s=min(r['max_const_speed_mm_s'] for r in ok),
                   q6_range_deg=[min(r['q6_range_deg'][0] for r in ok), max(r['q6_range_deg'][1] for r in ok)],
                   max_midpoint_deviation_mm=max(r['max_midpoint_deviation_mm'] for r in ok),
                   min_abs_sin_q5=min(r['min_abs_sin_q5'] for r in ok))
        res['joint_trace_deg'] = ok[0]['joint_trace_deg']
    bad = [r for r in segs if not r['feasible']]
    if bad:
        res['fail_reason'] = bad[0]['fail_reason']
        res['best_prefix_fraction'] = bad[0].get('best_prefix_fraction')
    for r in segs:
        r.pop('joint_trace_deg', None)
    return res


def run_head(args):
    head, ypath, out_dir, windows, speed, bed = args
    ah.BED.update(bed)
    t0 = time.time()
    from ament_index_python.packages import get_package_share_directory
    xacro_file = os.path.join(get_package_share_directory('printhead_description'), 'urdf',
                              'ur_with_printhead.urdf.xacro')
    ypath = ypath or os.path.join(ch.HEADS_DIR, f'{head}.yaml')
    urdf = subprocess.run(['xacro', xacro_file, 'ur_type:=ur10e', 'name:=ur10e', f'head_yaml:={ypath}'],
                          capture_output=True, text=True, check=True).stdout
    robot = rr.Robot(urdf)
    kin, world = ah.Kin(robot), ah.World(robot)
    out = dict(head=head, speed_mm_s=speed * 1000, ds_mm=DS * 1000, jump_deg=math.degrees(JUMP), paths={})
    for w in windows:
        for name, p in paths().items():
            out['paths'][f'{name}@q6w{w:.0f}'] = analyze_path(kin, world, p, w, speed)
    out['runtime_s'] = round(time.time() - t0, 1)
    with open(os.path.join(out_dir, f'{head}.json'), 'w') as f:
        json.dump(out, f, indent=1)
    print(f'[{head}] {out["runtime_s"]} s', flush=True)
    return out


# ------------------------------------------------------------------ report
def report(out_dir, results):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    keys = list(results[0]['paths'])
    L = ['# Continuous-trajectory feasibility of print paths (v2)', '',
         f"Generated by `scripts/trajectory_feasibility.py` ({datetime.datetime.now().isoformat(timespec='seconds')}). "
         f"Simulation only. Print speed {results[0]['speed_mm_s']:.0f} mm/s, samples every {DS * 1000:.0f} mm, "
         f"continuity threshold {math.degrees(JUMP):.0f}° per sample, singularity margins and collision world as in "
         "`analyze_heads.py`, q6 window = cable/filament routing limit about q6 = 0.", '',
         'Cell: **OK** + max constant print speed [mm/s] (limited by joint speed) + q6 span [°], or **FAIL** + reason '
         '(share of the path length in feasible segments). "pose" = share of the path points that are feasible as '
         'independent poses (any yaw, any branch): the v1 criterion.', '',
         '| path | ' + ' | '.join(r['head'] for r in results) + ' |', '|---|' + '---|' * len(results)]
    for k in keys:
        cells = []
        for r in results:
            p = r['paths'][k]
            seg = f"{p['n_segments_feasible']}/{p['n_segments']} segments, " if p['n_segments'] > 1 else ''
            if p['feasible']:
                c = (f"**OK** {seg}≤ {min(p['max_const_speed_mm_s'], 9999):.0f} mm/s, q6 {p['q6_range_deg'][0]:.0f}…"
                     f"{p['q6_range_deg'][1]:.0f}°")
            else:
                c = (f"**FAIL** {seg}{p['feasible_length_fraction'] * 100:.0f} % of length; first failure: "
                     f"{p.get('fail_reason')}"
                     + (f" (after {p['best_prefix_fraction'] * 100:.0f} % of that segment)"
                        if p.get('best_prefix_fraction') else ''))
            cells.append(c + f"; pose {p['pose_feasible_fraction'] * 100:.1f} %")
        L.append(f'| `{k}` | ' + ' | '.join(cells) + ' |')
    L += ['', 'Paths:', ''] + [f"- `{n}`: {p['what']}" for n, p in paths().items()]
    L += ['', 'Max TCP deviation at the joint-space midpoint between 5 mm samples (feasible paths), mm:', '']
    for r in results:
        devs = [p['max_midpoint_deviation_mm'] for p in r['paths'].values() if p['feasible']]
        L.append(f"- {r['head']}: {max(devs):.4f}" if devs else f"- {r['head']}: -")
    with open(os.path.join(out_dir, 'summary.md'), 'w') as f:
        f.write('\n'.join(L) + '\n')
    # joint traces of the axial Sprite on two paths
    sel = next((r for r in results if r['head'] == 'sprite_pro_axial'), results[0])
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.8), sharey=True, gridspec_kw=dict(wspace=0.08))
    titles = {'bed_raster@q6w180': 'bed raster line (window ±180°): OK',
              'bed_circle_tangent@q6w360': 'circle, head follows travel:\nq6 turns ~360° (fails ±180°)'}
    for ax, k in zip(axs, titles):
        p = sel['paths'].get(k)
        ax.axhspan(-180, 180, color='0.93', zorder=0)
        ax.axhline(180, color='0.5', lw=0.8, ls='--')
        ax.axhline(-180, color='0.5', lw=0.8, ls='--')
        if not p or not p.get('feasible'):
            ax.set_title(f'{k}: not feasible', fontsize=10)
            continue
        Q = np.array(p['joint_trace_deg'])
        s_ = np.arange(len(Q)) * DS * 10
        for j in range(6):
            ax.plot(s_, Q[:, j], lw=2.0 if j == 5 else 1.3, label=f'q{j + 1}')
        ax.set_title(f"{sel['head']}\n{titles[k]}" if '\n' not in titles[k] else titles[k], fontsize=10)
        ax.set_xlabel('path length [m]')
        ax.grid(alpha=0.3)
    axs[0].set_ylabel('joint angle [°]')
    h, l = axs[1].get_legend_handles_labels()
    fig.legend(h, l, loc='lower center', ncol=6, frameon=False, bbox_to_anchor=(0.5, -0.12))
    fig.text(0.5, -0.17, f"{sel['head']}; grey band / dashed lines: q6 cable window ±180°", ha='center',
             fontsize=9, color='0.35')
    fig.savefig(os.path.join(out_dir, 'fig_joint_traces.png'), dpi=130, bbox_inches='tight')
    print(f'report -> {out_dir}/summary.md')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--head', action='append')
    ap.add_argument('--head-yaml', action='append', default=[])
    ap.add_argument('--speed', type=float, default=0.05, help='print speed [m/s]')
    ap.add_argument('--q6-window', type=float, nargs='+', default=[180.0, 360.0])
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--out', default=os.path.join(ch.WS, 'results', 'trajectory_feasibility',
                                                  datetime.date.today().isoformat()))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    import yaml
    extra = {yaml.safe_load(open(p))['name']: os.path.abspath(p) for p in a.head_yaml}
    heads = (a.head or ([] if extra else ah.DEFAULT_HEADS)) + list(extra)
    with mp.Pool(min(a.jobs, len(heads))) as pool:
        res = pool.map(run_head, [(h, extra.get(h), a.out, a.q6_window, a.speed, dict(ah.BED)) for h in heads])
    with open(os.path.join(a.out, 'meta.json'), 'w') as f:
        json.dump(dict(heads=heads, speed=a.speed, q6_windows=a.q6_window, ds=DS, jump_deg=math.degrees(JUMP),
                       qd_max_deg_s=np.degrees(QD_MAX).tolist(), bed=ah.BED), f, indent=1)
    report(a.out, res)


if __name__ == '__main__':
    main()
