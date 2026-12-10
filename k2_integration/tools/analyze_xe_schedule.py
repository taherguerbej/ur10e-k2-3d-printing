#!/usr/bin/env python3
"""Compare Klipper's planned/decoded extrusion schedule with the robot reference trajectory.

Usage: analyze_xe_schedule.py trajectory.npz moves.csv decoded.txt dE_ds steps_per_mm OUT.json [OUT.npz]
Time zero of both time lines is the start of the first move, i.e. a PERFECT common start is
assumed. Robot/Klipper start skew is not represented and can only be measured on hardware.
"""
import json, re, sys
import numpy as np

CLK = 120e6                                    # CLOCK_FREQ of the nozzle firmware dictionary
PRINT = ('perimeter', 'raster', 'circle')
traj, moves_csv, decoded, ratio, spm, out = sys.argv[1:7]
ratio, spm = float(ratio), float(spm)
d = np.load(traj, allow_pickle=False)
t, xyz, mode = d['time_s'], d['plan_xyz_mm'], d['mode']
ds = np.linalg.norm(np.diff(xyz, axis=0), axis=1)
s_ref = np.r_[0, np.cumsum(ds)]
e_ref = np.r_[0, np.cumsum(np.where(np.isin(mode[1:], PRINT), ds * ratio, 0))]

m = np.genfromtxt(moves_csv, delimiter=',', names=True)
T0 = m['t0'][0]
t_end = m['t0'] + m['accel_t'] + m['cruise_t'] + m['decel_t'] - T0
t_beg = m['t0'] - T0
# every gap in the plan must be a programmed rest, otherwise the queue was drained by the test rig
gaps = t_beg[1:] - t_end[:-1]
at_rest = np.isin(np.round(m['x0'][1:], 6), np.round(s_ref[1:][ds <= 1e-9], 6))
if np.any((gaps > 1e-6) & ~at_rest):
    sys.exit('unexpected gap in mid-stroke: batch-mode queue drain, result not valid')


def x_planned(tq):
    """Virtual X(t) from the trapezoids actually queued by Klipper."""
    i = np.clip(np.searchsorted(t_beg, tq, side='right') - 1, 0, len(m) - 1)
    r = m[i]; dt = np.clip(tq - t_beg[i], 0, r['accel_t'] + r['cruise_t'] + r['decel_t'])
    a = np.minimum(dt, r['accel_t']); c = np.clip(dt - r['accel_t'], 0, r['cruise_t'])
    b = np.clip(dt - r['accel_t'] - r['cruise_t'], 0, r['decel_t'])
    return (r['x0'] + r['start_v'] * a + .5 * r['accel'] * a ** 2 + r['cruise_v'] * c
            + r['cruise_v'] * b - .5 * r['accel'] * b ** 2)


# extruder steps: absolute clocks, forward/backward
clock, sign, ts, se = 0, 1, [], []
first_dir = None
for line in open(decoded):
    g = re.search(r'reset_step_clock oid=0 clock=(\d+)', line)
    if g: clock = int(g[1]); continue
    g = re.search(r'set_next_step_dir oid=0 dir=(\d)', line)
    if g:
        if first_dir is None: first_dir = int(g[1])
        sign = 1 if int(g[1]) == first_dir else -1; continue
    g = re.search(r'queue_step oid=0 interval=(\d+) count=(\d+) add=(-?\d+)', line)
    if g:
        iv, n, add = int(g[1]), int(g[2]), int(g[3])
        for _ in range(n):
            clock += iv; ts.append(clock); se.append(sign); iv += add
ts = np.array(ts, float) / CLK - T0; e_dec = np.cumsum(se) / spm


def e_klipper(tq):
    return np.r_[0, e_dec][np.searchsorted(ts, tq, side='right')]


# timing error of every E step: decoded time minus the time the reference passes the same
# filament position (Klipper emits step k at k-0.5 steps). Skipped if the plan retracts.
step_err = None
if min(se) > 0:
    keep = np.r_[True, np.diff(e_ref) > 0]
    # time at which e_ref REACHES a value after a rest is the END of the flat part
    last = np.r_[np.diff(e_ref) > 0, True]
    te = np.interp((np.arange(len(ts)) + .5) / spm, np.repeat(e_ref, 2)[np.c_[keep, last].ravel()],
                   np.repeat(t, 2)[np.c_[keep, last].ravel()])
    step_err = (ts - te) * 1e3

# stroke table (maximal runs of one mode); interval i-1..i carries mode[i]
starts = [1] + [i for i in range(2, len(mode)) if mode[i] != mode[i - 1]] + [len(mode)]
strokes = []
for a, b in zip(starts[:-1], starts[1:]):
    if mode[a] == 'stop': continue
    i0, i1 = a - 1, b - 1
    inside = np.where((m['x0'] >= s_ref[i0] - 1e-6) & (m['x1'] <= s_ref[i1] + 1e-6))[0]
    strokes.append(dict(mode=str(mode[a]), t_ref_start=float(t[i0]), t_ref_end=float(t[i1]),
                        start_err_ms=float((t_beg[inside[0]] - t[i0]) * 1e3),
                        end_err_ms=float((t_end[inside[-1]] - t[i1]) * 1e3)))
prt = [s for s in strokes if s['mode'] in PRINT]
tq = np.arange(0, max(t[-1], t_end[-1]), 0.001)
err_e = e_klipper(tq) - np.interp(tq, t, e_ref)
err_x = x_planned(tq) - np.interp(tq, t, s_ref)
moving = np.interp(tq, t[1:], (ds > 1e-9).astype(float)) > .5
# material placed while the robot is not on a printing stroke (offline planned geometry)
kind = mode[np.clip(np.searchsorted(t, tq, side='left'), 0, len(mode) - 1)]   # interval (t[i-1], t[i]] has mode[i]
de = np.diff(np.r_[0, e_klipper(tq)])
off = float(np.abs(de[~np.isin(kind, PRINT)]).sum())
# drift-free view: error left after re-synchronising each stroke start
own = [s['end_err_ms'] - s['start_err_ms'] for s in strokes]
res = dict(
    e_step_time_err_ms=None if step_err is None else dict(
        min=float(step_err.min()), max=float(step_err.max()), median=float(np.median(step_err)),
        p95_abs=float(np.percentile(np.abs(step_err), 95))),
    duration_ref_s=float(t[-1]),
    duration_to_last_motion_ref_s=strokes[-1]['t_ref_end'],
    duration_to_last_motion_klipper_s=float(t_end[-1]),
    e_ref_mm=float(e_ref[-1]), e_decoded_mm=float(e_dec[-1]), steps=len(ts),
    decoded_steps_vs_ideal=float(len(ts) - e_ref[-1] * spm),
    boundary_count=2 * len(prt),
    print_start_err_ms=dict(first=prt[0]['start_err_ms'], last=prt[-1]['start_err_ms'],
                            max_abs=max(abs(s['start_err_ms']) for s in prt)),
    print_end_err_ms=dict(last=prt[-1]['end_err_ms'], max_abs=max(abs(s['end_err_ms']) for s in prt)),
    per_stroke_own_err_ms=dict(mean=float(np.mean(own)), max=float(np.max(own)), min=float(np.min(own))),
    e_err_mm=dict(max_abs=float(np.abs(err_e).max()), rms=float(np.sqrt(np.mean(err_e ** 2)))),
    path_err_mm=dict(max_abs=float(np.abs(err_x).max()), rms_moving=float(np.sqrt(np.mean(err_x[moving] ** 2)))),
    e_outside_print_strokes_mm=off, e_outside_print_strokes_pct=100 * off / float(e_ref[-1]),
    max_e_rate_mm_s=float(np.max((e_dec[16:] - e_dec[:-16]) / (ts[16:] - ts[:-16]))),
    strokes=strokes)
json.dump(res, open(out, 'w'), indent=1)
if len(sys.argv) > 7:
    np.savez_compressed(sys.argv[7], t=tq, e_err=err_e, x_err=err_x, e_ref=np.interp(tq, t, e_ref),
                        e_klipper=e_klipper(tq), step_t=ts, step_err_ms=[] if step_err is None else step_err)
print(json.dumps({k: v for k, v in res.items() if k != 'strokes'}))
