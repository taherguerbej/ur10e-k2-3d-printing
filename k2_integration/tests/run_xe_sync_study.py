#!/usr/bin/env python3
"""Offline X/E synchronization study: three-layer robot trajectory -> virtual X/E G-code ->
upstream Klipper (batch mode, stock K2 nozzle dictionary) -> decoded E steps -> comparison.

NO hardware, NO MCU, NO clock: this measures only what Klipper would SCHEDULE.
The converter is imported read-only from the printing-pipeline worktree.

Usage: run_xe_sync_study.py PIPELINE_WORKTREE KLIPPER_DIR KLIPPY_PYTHON OUT_DIR
"""
import hashlib, json, os, re, shutil, subprocess, sys
from pathlib import Path
import numpy as np
from scipy.interpolate import CubicSpline

pipe, klipper, kpy, out = (Path(a).absolute() for a in sys.argv[1:5])   # keep venv symlink
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(pipe / 'src/printing_pipeline'))
from printing_pipeline.virtual_axis import convert, PRINT, RATIO          # noqa: E402

SPM = 200 * 16 / 6.9
DICT = root / 'analysis/firmware_dicts/noz0_130_G30-noz0_021_000.dict.json'
src = pipe / 'results/phase2/demo/trajectory.npz'
work = out / 'work'
shutil.rmtree(work, ignore_errors=True); work.mkdir(parents=True)
shutil.copy(root / 'klipper_config/k2_toolhead_standalone.cfg', work)
shutil.copy(root / 'klipper_config/variants/hotend_k2_k2pro_100k.cfg', work / 'hotend_variant.cfg')
shutil.copy(root / 'tests/batch_test_overrides.cfg', work)
(work / 'printer.cfg').write_text('[include k2_toolhead_standalone.cfg]\n[include batch_test_overrides.cfg]\n')
env = {k: v for k, v in os.environ.items() if k != 'PYTHONPATH'}

with np.load(src, allow_pickle=False) as z:
    plan = dict(time_s=z['time_s'], plan_xyz_mm=z['plan_xyz_mm'], mode=z['mode'])


def no_rest(p):
    """Remove the 0.2 s rests: the look-ahead then sees the strokes back to back."""
    keep = np.r_[True, p['mode'][1:] != 'stop']
    dt = np.r_[0, np.diff(p['time_s'])]
    return dict(time_s=np.cumsum(dt[keep]), plan_xyz_mm=p['plan_xyz_mm'][keep], mode=p['mode'][keep])


def finer(p, n):
    """n sub-samples per 40 ms interval: one cubic spline per stroke, zero speed at both ends.
    An assumption about motion between samples, not the real UR interpolation law.
    (plan_velocity_mm_s is a backward difference, so it must not be used as a tangent.)"""
    t, x, m = p['time_s'], p['plan_xyz_mm'], p['mode']
    rest = np.r_[True, m[1:] == 'stop']
    T, X, M = [t[:1]], [x[:1]], [m[:1]]
    i = 1
    while i < len(t):
        j = i
        while j + 1 < len(t) and rest[j + 1] == rest[i]: j += 1
        if rest[i]:
            T.append(t[i:j + 1]); X.append(x[i:j + 1]); M.append(m[i:j + 1])
        else:
            cs = CubicSpline(t[i - 1:j + 1], x[i - 1:j + 1], bc_type=((1, np.zeros(3)), (1, np.zeros(3))))
            tt = np.concatenate([np.linspace(t[k - 1], t[k], n + 1)[1:] for k in range(i, j + 1)])
            T.append(tt); X.append(cs(tt)); M.append(np.repeat(m[i:j + 1], n))
        i = j + 1
    return dict(time_s=np.concatenate(T), plan_xyz_mm=np.concatenate(X), mode=np.concatenate(M))


def predicted_lag_ms(p, accel):
    """Closed form: each speed change dv costs dv^2 / (2 a v), v = the faster of the two speeds."""
    v = np.linalg.norm(np.diff(p['plan_xyz_mm'], axis=0), axis=1) / np.diff(p['time_s'])
    v = np.r_[0, v, 0]; hi = np.maximum(v[1:], v[:-1]); d = np.diff(v)
    return float(1e3 * np.sum(d[hi > 1e-6] ** 2 / (2 * accel * hi[hi > 1e-6])))


def one_move_per_stroke(g):
    """Slicer-like program: one G1 per stroke at its peak feed rate (Klipper shapes the ramps)."""
    res, acc = [], None
    for line in g.splitlines() + ['M400']:
        m = re.match(r'G1 X(\S+) E(\S+) F(\S+) ; .* (\w+)$', line)
        if m:
            x, e, f = float(m[1]), float(m[2]), float(m[3])
            acc = (x, e + (acc[1] if acc else 0), max(f, acc[2] if acc else 0))
        else:
            if acc: res.append('G1 X%.9f E%.9f F%.9f' % acc); acc = None
            res.append(line)
    return '\n'.join(res[:-1]) + '\n'


def compensate(g, moves_csv):
    """Shorten each rest by the lag the Klipper plan has accumulated since the previous one."""
    m = np.genfromtxt(moves_csv, delimiter=',', names=True)
    end = m['t0'] + m['accel_t'] + m['cruise_t'] + m['decel_t'] - m['t0'][0]
    res, n, rest, shift, prev_end = [], 0, False, 0.0, 0.0
    lines = g.splitlines()
    for i, line in enumerate(lines):
        if line.startswith('G1'):
            n += 1; rest = False
        elif line.startswith('G4'):
            if not rest:                            # first dwell of this rest
                lag = (end[n - 1] - shift) - prev_t
                P = float(re.match(r'G4 P(\S+)', line)[1])
                use = min(lag * 1e3, P)
                line = re.sub(r'P\S+', 'P%.9f' % (P - use), line, count=1)
                shift += use / 1e3; rest = True
        res.append(line)
        k = re.search(r't_end_s=(\S+)', line)
        if k: prev_t = float(k[1])
    return '\n'.join(res) + '\n'


def run(name, p, gcode):
    d = work / name; d.mkdir()
    np.savez(d / 'ref.npz', **p); (d / 'in.gcode').write_text(gcode)
    want = sum(float(v) for v in re.findall(r'^G1.*? E(\S+)', gcode, re.M)) * SPM
    for attempt in range(1, 9):                     # batch mode can drop the output tail
        subprocess.run([kpy, root / 'tools/klippy_batch_logged.py', klipper, d / 'moves.csv',
                        work / 'printer.cfg', '-i', d / 'in.gcode', '-o', d / 'o.serial', '-d', DICT,
                        '-l', d / 'klippy.log'], env=env, check=True, capture_output=True)
        dec = subprocess.run([kpy, klipper / 'klippy/parsedump.py', DICT, d / 'o.serial'],
                             env=env, capture_output=True, text=True).stdout
        (d / 'decoded.txt').write_text(dec)
        net, sgn, first = 0, 1, None
        for k, v in re.findall(r'(set_next_step_dir oid=0 dir|queue_step oid=0 interval=\d+ count)=(\d+)', dec):
            if 'dir' in k:
                first = v if first is None else first; sgn = 1 if v == first else -1
            else: net += sgn * int(v)
        if abs(net - want) <= 1.5: break
    else:
        raise SystemExit('FAIL %s: incomplete stream (%d of %.1f steps)' % (name, net, want))
    r = subprocess.run([sys.executable, '-I', root / 'tools/analyze_xe_schedule.py', d / 'ref.npz',
                        d / 'moves.csv', d / 'decoded.txt', repr(RATIO), repr(SPM), d / 'm.json', d / 'm.npz'],
                       check=True, capture_output=True, text=True)
    res = json.loads((d / 'm.json').read_text()); res['attempts'] = attempt
    print(name, r.stdout.strip()); return res


base = convert(plan['time_s'], plan['plan_xyz_mm'], plan['mode'], RATIO)
limit = lambda g, s: g.replace('G92 X0 E0', 'G92 X0 E0\n' + s, 1)
results = {'baseline': run('baseline', plan, base)}
for a in (200, 500, 1000, 10000):
    results['accel_%d' % a] = run('accel_%d' % a, plan, limit(base, 'SET_VELOCITY_LIMIT ACCEL=%d' % a))
results['cruise_ratio_0'] = run('cruise_ratio_0', plan, limit(base, 'SET_VELOCITY_LIMIT MINIMUM_CRUISE_RATIO=0'))
for n, lab in ((2, 'sample_20ms'), (4, 'sample_10ms'), (8, 'sample_5ms')):
    q = finer(plan, n); results[lab] = run(lab, q, convert(q['time_s'], q['plan_xyz_mm'], q['mode'], RATIO))
q = no_rest(plan); results['no_rests'] = run('no_rests', q, convert(q['time_s'], q['plan_xyz_mm'], q['mode'], RATIO))
results['one_move_per_stroke'] = run('one_move_per_stroke', plan, one_move_per_stroke(base))
results['pressure_advance_0.038'] = run('pressure_advance_0.038', plan, limit(base, 'SET_PRESSURE_ADVANCE ADVANCE=0.038'))
results['rests_compensated'] = run('rests_compensated', plan, compensate(base, work / 'baseline/moves.csv'))

for name, a in [('baseline', 3000)] + [('accel_%d' % a, a) for a in (200, 500, 1000, 10000)]:
    results[name]['predicted_lag_ms'] = predicted_lag_ms(plan, a)
for n, lab in ((2, 'sample_20ms'), (4, 'sample_10ms'), (8, 'sample_5ms')):
    results[lab]['predicted_lag_ms'] = predicted_lag_ms(finer(plan, n), 3000)
commit = lambda p: subprocess.run(['git', '-C', p, 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
meta = dict(trajectory='results/phase2/demo/trajectory.npz', trajectory_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),
            pipeline_commit=commit(pipe), klipper_commit=commit(klipper), dE_ds=RATIO, steps_per_mm=SPM,
            scope='offline schedule only; perfect common start assumed; no hardware')
(out / 'metrics.json').write_text(json.dumps(dict(meta=meta, cases=results), indent=1))
