#!/usr/bin/env python3
"""Functional validation, part 1 (batch): G-code semantics, trajectory, steps, flow, retraction, pressure advance, start edge.
Offline only. Needs ROS + workspace sourced and python-fcl for the robot part (--no-robot skips it).
Usage: run_functional_offline.py KLIPPER_DIR KLIPPY_PYTHON OUT_DIR [--no-robot]"""
import json, re, subprocess, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'tests')]
import gcode_to_xe as G                                              # noqa: E402
import klipper_batch as K                                            # noqa: E402

KL, PY, OUT = (Path(p).absolute() for p in sys.argv[1:4]); OUT.mkdir(parents=True, exist_ok=True)
L, SPM = G.Limits(), K.SPM
SRC = (ROOT / 'tests/data/representative.gcode').read_text()
CHECKS, RES = [], {}


def check(q, name, ok, info=''):
    CHECKS.append(dict(question=q, check=name, ok=bool(ok), value=str(info))); print('PASS' if ok else 'FAIL', f'Q{q}', name, info)


# ---- Q1/Q2: our reading of the file against Klipper's own reading of the same raw file (independent implementation)
def oracle(text):
    raw = re.sub(r'^(M104|M109|M84|M106|M107|M204|M73).*$', '', text, flags=re.M)
    m = K.run(raw, KL, PY)['moves']
    return np.c_[m['x1'] - m['x0'], m['e1'] - m['e0']]


def ours(text):
    ops = G.parse(text, L)[1]
    return np.array([[o.p1[0] - o.p0[0], o.de] for o in ops if o.kind not in ('event', 'dwell')])


def against_klipper(text):
    a, b = ours(text), oracle(text)
    b = b[len(b) - len(a):]                                          # Klipper also sees the approach that only defines the start
    return float(np.abs(a - b).max()) if a.shape == b.shape else 9e9


d = against_klipper(SRC); check(2, 'every move of the file: same dX and dE as Klipper gcode_move.py', d < 1e-6, f'max difference {d:.1e} mm')
rel = []; e = [0.0]; mode = 'abs'
for l in SRC.splitlines():                                           # rewrite the M82 part as M83 with plain text processing
    s = l.split(';')[0]
    if s.startswith('M82'): rel.append('M83'); continue
    if s.startswith('M83'): mode = 'rel'
    if s.startswith('G92') and mode == 'abs': e = [0.0]; continue
    g = re.search(r'E(-?[\d.]+)', s)
    if g and mode == 'abs' and s.startswith('G'): rel.append(s.replace(g[0], f'E{float(g[1]) - e[0]:.5f}')); e = [float(g[1])]
    else: rel.append(l)
d = np.abs(ours('\n'.join(rel)) - ours(SRC)).max(); check(2, 'absolute file with two G92 resets = relative file', d < 2e-5, f'max difference {d:.1e} mm')
EXTRA = 'G90\nM83\nG0 X10 Y10 Z1 F600\nG1 X20 E1 F1200\nG91\nG1 X5 E0.5\nM82\nG1 X5 E0.5\nG90\nG92 X0 E5\nG1 X10 E6 F3000\nM220 S50\nG1 X20 E7\nG1 X30 E8 F1200\nM221 S90\nG1 X40 E9\nG92\nG1 X10 E1\nM220 S100\nG1 X0 E2\n'
d = against_klipper(EXTRA); check(2, 'G91, M82 under G91, G92 with and without arguments, M220, M221: same as Klipper', d < 1e-6, f'max difference {d:.1e} mm')
f = [o.v for o in G.parse(EXTRA, L)[1]]; check(2, 'feed rate is kept between lines and scaled by M220', np.allclose(f, [20, 20, 20, 50, 25, 10, 10, 10, 20]), np.round(f, 3).tolist())
bad = {'G2 X1 Y1 I1 J0': 'arc', 'G20': 'inches', 'M109 S200': 'wait after motion', 'G10': 'firmware retraction', 'T1': 'tool change', 'M600': 'filament change', 'G28': 'homing', 'M0': 'pause', 'G1 X50 E150': 'bead too large'}
left = []
for c, n in bad.items():
    try: G.parse('M83\nG0 X0 Y0 Z1 F600\nG1 X5 E.2\n' + c, L); left.append(n)
    except G.GcodeError: pass
check(1, f'{len(bad)} unsupported commands are refused, none skipped silently', not left, left or '')

# ---- representative program
ops, S, pre, body = G.build(SRC, L)
mv = [(k, o) for k, o in enumerate(ops) if o.kind != 'event']
(OUT / 'prepare.gcode').write_text('\n'.join(pre) + '\n'); (OUT / 'run.gcode').write_text('\n'.join(body) + '\n')
net = S['de'].sum(); tr = S['t']
F_ = G.sample(ops, G.Limits(dt=.0005)); Erf, trf = np.cumsum(F_['de']), F_['t']                    # fine reference of the same plan: no interpolation error
first = np.array([np.flatnonzero(S['op'] == k)[0] for k, _ in mv]); tb = tr[first - 1]; te = np.r_[tb[1:], tr[-1]]


def go(pa=0.0, comp=True, limits=L):
    _, _, p, b = G.build(SRC, limits, pa, comp)
    r = K.run('\n'.join(p + b) + '\n', KL, PY, net)
    m = r['moves']; r['t0'] = m['t0'][0]; r['t'] = r['ts'] - r['t0']; r['end'] = (m['t0'] + m['accel_t'] + m['cruise_t'] + m['decel_t'])[-1] - r['t0']
    return r


def e_at(r, t): return np.r_[0, np.cumsum(r['sg'])][np.searchsorted(r['t'], t, side='right')] / SPM


A = go(); check(1, 'decoded steps = net filament of the file', abs(A['sg'].sum() - net * SPM) <= 1, f"{A['sg'].sum()} steps, {net * SPM:.2f} expected, {len(A['sg'])} moved in total")
mc = A['moves']; t_end = mc['t0'] + mc['accel_t'] + mc['cruise_t'] + mc['decel_t'] - A['t0']
kt = []                                                              # end of every operation in Klipper's plan
x_end = np.array([np.linalg.norm(np.diff(S['xyz'][:i + 1], axis=0), axis=1).sum() for i in np.r_[first[1:] - 1, len(tr) - 1]])
for (k, o), x, t1 in zip(mv, x_end, te):
    if o.kind == 'dwell': continue
    c = np.flatnonzero(np.abs(mc['x1'] - x) < 1e-6); kt.append(min(t_end[c] - t1, key=abs))
kt = 1e3 * np.array(kt); check(1, 'Klipper ends every move together with the robot plan', np.abs(kt).max() < .5, f'largest difference {np.abs(kt).max():.4f} ms over {len(kt)} moves')
g = np.arange(0, tr[-1], .0005); err = e_at(A, g) - np.interp(g, trf, Erf)
check(1, 'filament position follows the plan', np.abs(err).max() < 2.5 / SPM, f'max {np.abs(err).max():.4f} mm = {np.abs(err).max() * SPM:.1f} steps')
B = go(comp=False); check(1, 'without feed correction the delay would accumulate (why it is needed)', B['end'] - tr[-1] > 5e-3, f"{1e3 * (B['end'] - tr[-1]):.1f} ms late after {tr[-1]:.2f} s; corrected {1e3 * (A['end'] - tr[-1]):.3f} ms")

rows = []
for (k, o), a, b in zip(mv, tb, te):
    inside = (A['t'] > a) & (A['t'] <= b); n = int(A['sg'][inside].sum()); L_ = np.linalg.norm(np.subtract(o.p1, o.p0))
    rows.append(dict(line=o.line, kind=o.kind, t0=round(a, 4), t1=round(b, 4), path_mm=round(L_, 4), feed_mm_s=round(o.v, 3), filament_mm=round(o.de, 5), steps_expected=round(o.de * SPM, 2), steps_decoded=n, flow_pct=round(100 * o.de / L_ / 0.0374182, 1) if o.kind == 'print' and L_ else None))
bad = [r for r in rows if abs(r['steps_decoded'] - r['steps_expected']) > 2]; check(3, 'steps of every single operation within 2 steps', not bad, f'{len(rows)} operations' if not bad else bad)
by = {r['line']: r for r in rows}; lines = SRC.splitlines(); ln = lambda s: next(i for i, l in enumerate(lines, 1) if l.startswith(s))       # noqa: E731


def cruise_rate(line):
    """Decoded filament speed in the middle half of a move / path speed."""
    r = by[line]; a, b = r['t0'] + .3 * (r['t1'] - r['t0']), r['t1'] - .3 * (r['t1'] - r['t0']); k = np.flatnonzero((A['t'] > a) & (A['t'] < b))
    return (len(k) - 1) / (A['t'][k[-1]] - A['t'][k[0]]) / SPM


q = [(ln('G1 X106 Y98'), 20), (ln('G1 X114 Y98'), 40), (ln('G1 X122 Y98'), 10)]
v = [cruise_rate(l) / 0.0374182 for l, _ in q]; check(3, 'filament speed follows the feed rate 20, 40, 10 mm/s', np.allclose(v, [a for _, a in q], rtol=.02), np.round(v, 2).tolist())
q = [(ln('G1 X114 Y110'), 100), (ln('G1 X106 Y110'), 130), (ln('G1 X98 Y110'), 80), (ln('G1 X120 Y122'), 110)]
v = [100 * cruise_rate(l) / by[l]['feed_mm_s'] / 0.0374182 for l, _ in q]; check(3, 'flow 100, 130, 80 % from the file and 110 % from M221', np.allclose(v, [a for _, a in q], rtol=.02), np.round(v, 1).tolist())
speed = np.r_[0, np.linalg.norm(np.diff(S['xyz'], axis=0), axis=1) / np.diff(tr)]
i = np.flatnonzero(np.isin(S['mode'], ['print']) & (np.abs(tr - by[ln('G1 X106 Y110')]['t0']) < .05)); check(3, 'the robot does not slow down at a flow change', speed[i].min() > 24.9, f'{speed[i].min():.2f} mm/s')

# ---- Q4
tv = [r for r in rows if r['kind'] in ('travel', 'lift', 'lower', 'dwell')]
n = sum(int(((A['t'] > r['t0'] + .002) & (A['t'] < r['t1'] - .002)).sum()) for r in tv); check(4, 'no extruder step during travel, lift, lowering and dwell', n == 0, f'{len(tv)} operations, {n} steps')
st = [r for r in rows if r['kind'] in ('prime', 'retract')]
ok = all(np.ptp(S['xyz'][(tr >= r['t0'] - 1e-9) & (tr <= r['t1'] + 1e-9)], axis=0).max() < 1e-9 for r in st)
edge = []
for r in st:
    k = (A['t'] > r['t0'] - .001) & (A['t'] <= r['t1'] + .001); edge.append((A['t'][k].min() - r['t0'], r['t1'] - A['t'][k].max(), abs(A['sg'][k].sum() / SPM - r['filament_mm'])))
edge = np.array(edge); check(4, 'the robot stands still during the whole retraction or re-prime', ok and edge[:, :2].min() > -.0005, f'{len(st)} operations; first and last step inside the standstill')
w = by[ln('G1 X112 Y118')]; k = (A['t'] > w['t0']) & (A['t'] <= w['t1']); check(4, 'retraction while moving (wipe): steps run backwards along the path', (A['sg'][k] < 0).sum() > 80, f"{A['sg'][k].sum()} steps over {w['path_mm']} mm")
a, b = by[ln('G1 E-0.03091')], by[ln('G1 E0.76909')]; bal = e_at(A, b['t1'] + .001) - e_at(A, w['t0']); check(4, 're-prime returns exactly the retracted length', abs(bal) < 1.5 / SPM, f'{bal:.4f} mm left after 0.8 mm out and in')
mid = e_at(A, (a['t1'] + b['t0']) / 2) - e_at(A, w['t0']); check(4, 'retracted length during travel', abs(mid + .8) < 1.5 / SPM, f'{mid:.4f} mm')

# ---- Q5: pressure advance on the same program
PA, TS = 0.038, 0.040
P = go(pa=PA); h = .0005; tt = np.arange(-.1, tr[-1] + .1, h); e0 = np.interp(tt, trf, Erf)
kin = np.isin(S['mode'], ['print']); ve = np.where(kin[np.clip(np.searchsorted(tr, tt), 1, len(tr) - 1)] & (tt > 0) & (tt < tr[-1]), np.gradient(e0, h), 0)
n = int(TS / 2 / h); ker = np.bartlett(2 * n + 1); ker /= ker.sum()
model = np.convolve(e0 + PA * ve, ker, 'same'); ok_ = (tt > -.05) & (tt < tr[-1] + .05); dpa = (e_at(P, tt) - model)[ok_]
check(5, 'decoded steps = smoothed( E + PA x dE/dt ) on X+E moves', np.abs(dpa).max() < 4 / SPM, f'max difference {np.abs(dpa).max() * SPM:.1f} steps')
lead = e_at(P, g) - e_at(A, g); m = cruise_rate(ln('G1 X114 Y98')); mid = (by[ln('G1 X114 Y98')]['t0'] + by[ln('G1 X114 Y98')]['t1']) / 2
check(5, 'advance at 40 mm/s', abs(lead[int(mid / .0005)] - PA * m) < 2 / SPM, f'{lead[int(mid / .0005)]:.4f} mm, formula {PA * m:.4f} mm')
check(5, 'same net filament and same motion time as without it', P['sg'].sum() == A['sg'].sum() and abs(P['end'] - A['end']) < 1e-4, f"{P['sg'].sum()} steps")
r = by[ln('G1 E2.00000')]; c = np.array([(r['t0'] + r['t1']) / 2]); d1 = np.abs(e_at(P, c) - e_at(A, c)); check(5, 'extrude-only moves get no advance (middle of the 5 mm/s prime)', d1[0] < 1.5 / SPM, f'{d1[0]:.4f} mm; it would be {PA * 5:.3f} mm if active')
nt = sum(int(((P['t'] > x['t0'] + .025) & (P['t'] < x['t1'] - .025)).sum()) for x in tv); near = sum(int(((P['t'] > x['t0'] + .002) & (P['t'] < x['t1'] - .002)).sum()) for x in tv)
check(5, 'smoothing moves steps at most 20 ms into a travel or dwell', nt == 0, f'{near} steps inside the 20 ms margins')


def peak(r, w=8):                                                    # over 8 steps
    v = np.abs((np.cumsum(r['sg'])[w:] - np.cumsum(r['sg'])[:-w])) / SPM / (r['t'][w:] - r['t'][:-w])
    mo = np.array(['prime', 'retract', 'wipe']); k = np.ones(len(v), bool)
    for x in rows:
        if x['kind'] in mo: k &= ~((r['t'][w:] > x['t0'] - .025) & (r['t'][:-w] < x['t1'] + .025))
    j = np.argmax(np.where(k, v, 0)); return [float(v[j]), float(r['t'][j])]


RES['peak_filament_speed_while_printing_mm_s'] = dict(without_pa=peak(A), with_pa=peak(P)); print('peak filament speed while printing', RES['peak_filament_speed_while_printing_mm_s'])
X = K.run('M83\nG92 X0 E0\nSET_PRESSURE_ADVANCE ADVANCE=0.038\nG1 X20 E0.748 F2400\nG1 X40 E0.748 F600\nM400\n', KL, PY, 1.496); Y = K.run('M83\nG92 X0 E0\nSET_PRESSURE_ADVANCE ADVANCE=0.038\nG1 E0.748 F89.8\nG1 E0.748 F22.4\nM400\n', KL, PY, 1.496)
check(5, 'negative control: plain G1 E streaming gets no pressure advance, X+E does', (X['sg'] < 0).sum() > 5 and (Y['sg'] < 0).sum() == 0, f"backward steps at the slowdown: X+E {(X['sg'] < 0).sum()}, E only {(Y['sg'] < 0).sum()}")

# ---- Q6: start edge in the same time base as the motion
ed = [t for t, p, on in A['ev'] if p == 'PA8' and on]; off = [t for t, p, on in A['ev'] if p == 'PA8' and not on]
check(6, 'start edge on an output pin, exactly 1 s before the first motion', len(ed) == 1 and abs(A['t0'] - ed[0] - G.LEAD_S) < 1e-6, f"lead {A['t0'] - ed[0]:.9f} s")
check(6, 'pin falls after the last motion', len(off) and off[-1] >= A['t0'] + A['end'] - 1e-6, f"{1e3 * (off[-1] - A['t0'] - A['end']):.1f} ms after the end" if off else 'missing')

fan = [t - A['t0'] for t, p, on in A['ev'] if p == 'PB15']; w = by[ln('G1 X98.0985')]['t0']
check(1, 'part fan command acts at its place on the path', min(abs(np.array(fan) - w)) < .002, f'{1e3 * min(abs(np.array(fan) - w)):.2f} ms from the start of the arc')
np.savez_compressed(OUT / 'klipper_step_timeline.npz', step_time_s=A['t'], step_sign=A['sg'].astype(np.int8), steps_per_mm=SPM, step_time_pa_s=P['t'], step_sign_pa=P['sg'].astype(np.int8), meaning='steps SCHEDULED by Klipper in batch mode; not a measurement')
RES['program'] = dict(duration_s=float(tr[-1]), samples=len(tr), klipper_lines=len(body), operations=rows)

# ---- Q1: UR10e joint trajectory
if '--no-robot' not in sys.argv:
    sys.path[:0] = [str(ROOT.parent / 'scripts')]
    import analyze_heads as ah, trajectory_feasibility as tf, yaml                                                # noqa: E401
    from ament_index_python.packages import get_package_share_directory as share
    xml = subprocess.check_output(['xacro', share('printhead_description') + '/urdf/ur_with_printhead.urdf.xacro', 'ur_type:=ur10e', 'name:=ur10e', 'head:=k2_plus_axial'], text=True)
    robot = ah.rr.Robot(xml); kin_, world = ah.Kin(robot), ah.World(robot)
    xyz = G.to_base(S['xyz'], L); prev = np.array([0.0, -1.2, 1.6, -1.97, -1.57, 0.0]); Q = []; hit = []
    for p in xyz:
        T = np.diag([1.0, -1, -1, 1]); T[:3, 3] = p / 1000
        q_ = min((tf.unwrap_to(s, prev) for s in kin_.ik_tcp(T)), key=lambda s: np.linalg.norm(s - prev)); world.set_q(q_)
        if c := world.in_collision(): hit.append(str(c))
        if ah.singular(kin_, q_): hit.append('singular')
        Q.append(q_); prev = q_
    Q = np.array(Q); fk = np.array([kin_.fk_tcp(x)[:3, 3] * 1000 for x in Q]); dt = np.diff(tr)
    qd = np.diff(Q, axis=0) / dt[:, None]; qdd = np.diff(qd, axis=0) / ((dt[1:] + dt[:-1]) / 2)[:, None]
    vl = np.array([float(robot.root.find(f"joint[@name='{j}']/limit").get('velocity')) for j in ah.ARM_ORDER])
    al = np.array([yaml.safe_load(open(share('ur_moveit_config') + '/config/joint_limits.yaml'))['joint_limits'][j]['max_acceleration'] for j in ah.ARM_ORDER])
    check(1, 'UR10e joint path: TCP reproduced', np.linalg.norm(fk - xyz, axis=1).max() < 1e-3, f'{np.linalg.norm(fk - xyz, axis=1).max():.1e} mm, {len(Q)} points')
    check(1, 'no collision, no singularity, no branch jump', not hit and np.abs(np.diff(Q, axis=0)).max() < .02, hit[:2] or f'largest joint increment {np.abs(np.diff(Q, axis=0)).max():.4f} rad')
    check(1, 'joint speed and acceleration inside the limits', (np.abs(qd) < vl).all() and (np.abs(qdd) < al).all(), f'{np.abs(qd).max():.3f} rad/s, {np.abs(qdd).max():.2f} rad/s2 (limit {al.min():.1f})')
    np.savez_compressed(OUT / 'trajectory_k2_plus_axial.npz', time_s=tr, plan_xyz_mm=xyz, mode=S['mode'], layer=np.zeros(len(tr), int), head='k2_plus_axial', joint_names=np.array(ah.ARM_ORDER), plan_q_rad=Q, plan_qd_rad_s=np.vstack([np.zeros(6), qd]), de_mm=S['de'])

import matplotlib; matplotlib.use('Agg')                                                                          # noqa: E402,E702
import matplotlib.pyplot as plt                                                                                   # noqa: E402
fig, ax = plt.subplots(3, 1, figsize=(11, 8), sharex=True, constrained_layout=True)
col = dict(print='#2a78d6', travel='#b9c0c6', lift='#b9c0c6', lower='#b9c0c6', wipe='#eda100', retract='#eda100', prime='#1baf7a', dwell='#eceff1')
for r in rows:
    for x in ax: x.axvspan(r['t0'], r['t1'], color=col[r['kind']], alpha=.16, lw=0)
ax[0].step(tr, speed, color='#333', lw=1, where='pre'); ax[0].set_ylabel('robot TCP speed\n(mm/s)')
bins = np.arange(0, tr[-1], .02)
for r, c, n in ((A, '#2a78d6', 'no pressure advance'), (P, '#e34948', 'pressure advance 0.038 s')):
    ax[1].step(bins[1:], np.diff(e_at(r, bins)) / .02, color=c, lw=.9, label=n)
    ax[2].plot(r['t'], np.cumsum(r['sg']) / SPM, color=c, lw=1, label=n)
ax[1].set_ylim(-4, 4); ax[1].set_ylabel('filament speed from\ndecoded steps (mm/s)'); ax[1].legend(loc='lower left', fontsize=8); ax[2].plot(trf, Erf, 'k:', lw=1, label='plan'); ax[2].set_ylabel('net filament (mm)'); ax[2].legend(fontsize=8); ax[2].set_xlabel('time from the start of motion (s)')
h = [plt.Rectangle((0, 0), 1, 1, color=col[k], alpha=.4) for k in ('print', 'travel', 'retract', 'prime')]; ax[0].legend(h, ['printing', 'travel', 'retraction', 'prime'], ncol=4, fontsize=8, loc='upper right')
fig.savefig(OUT / 'functional_timeline.png', dpi=130)
RES['checks'] = CHECKS; RES['scope'] = 'offline, batch Klipper, stock K2 dictionary; no hardware'; RES['klipper_commit'] = subprocess.run(['git', '-C', KL, 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
(OUT / 'offline_checks.json').write_text(json.dumps(RES, indent=1) + '\n')
print(sum(c['ok'] for c in CHECKS), 'of', len(CHECKS), 'checks passed'); sys.exit(not all(c['ok'] for c in CHECKS))
