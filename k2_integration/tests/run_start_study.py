#!/usr/bin/env python3
"""Common start of robot and extruder: how far apart, and how repeatable? Software only: no statement about real motors or a real network.

  run_start_study.py KLIPPER_DIR KLIPPY_PYTHON OUT_DIR [--hardware ursim|mock] [-n 20] [--load]
immediate: both commands are sent at the same moment. scheduled: both machines get a start time 3 s ahead (what the supervisor does)."""
import argparse, json, multiprocessing as mp, os, sys, time                                            # noqa: E401
from pathlib import Path
import numpy as np
K2 = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(K2 / 'tests')]
from rig import KlipperBench, KlipperExtruder, Limits, Ros, SPM, execute, now                         # noqa: E402
from k2_execution.plan import make                                                                    # noqa: E402


def first(R, plan, sync):
    """Actual start of both machines, from joint states and step pulses, relative to t0. Both are extrapolated back with the planned start ramp."""
    from k2_execution.kinematics import Chain, urdf
    first.c = getattr(first, 'c', None) or Chain(urdf()); ok = R['rt'] > -3; t = R['rt'][ok]; x = first.c.tcp_mm(R['rq'][ok]); z = np.arange(len(t)) < 20 if sync is False else (t > -.25) & (t < -.08); s = np.linalg.norm(x - x[z].mean(0), axis=1); i = np.flatnonzero((s > .1) & (t > (-.08 if sync else -9)))[0]          # scheduled: up to then the arm closes a remaining gap of < 1 mm to the start pose
    r = t[i] - np.interp(s[i], plan.s, plan.t); e = np.cumsum(R['sg']) / SPM; st = R['st']; k = np.flatnonzero(st > -3)[:40]; n = np.arange(1, len(k) + 1) / SPM
    return r, float(np.median(st[k] - np.interp(n - .5 / SPM, plan.e, plan.t)))


def immediate(ros, b, ext, plan):
    """Both commands are sent at once: no time stamp for the robot, no reserved lead for Klipper."""
    from k2_execution.extruder_klipper import Api
    r = ros.robot; r.prepare(plan); ext.prepare(plan)
    while r.prepared() is None or ext.prepared() is None or ext.status().temperature < 207: time.sleep(.02)
    time.sleep(.3); r.hist, r.record = [], True; c = Api(ext.path, 30.0); c.call('gcode/script', script='M83\nG92 X0 E0\nM400'); t0 = now(); r._send(r.msg, None); c.call('gcode/script', script='\n'.join(plan.lines), timeout=30.0); time.sleep(1.5); r.record = False; ext.close()
    s = b.steps(); s = s[s[:, 0] > t0 - .5]; h = r.hist; return dict(t0=t0, arm=1e-9, state='COMPLETED', rt=np.array([x[0] for x in h]) - t0, rq=np.array([x[2] for x in h]), st=s[:, 0] - t0, sarr=s[:, 1] - t0, sg=s[:, 2].astype(int))


def burn():
    while True: sum(i * i for i in range(10000))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('klipper', type=Path); ap.add_argument('python', type=Path); ap.add_argument('out', type=Path); ap.add_argument('--hardware', default='ursim'); ap.add_argument('-n', type=int, default=20); ap.add_argument('--load', action='store_true', help='every processor core busy')
    a = ap.parse_args(); a.out.mkdir(parents=True, exist_ok=True); ros = Ros(a.hardware); plan = make((K2 / 'tests/data/start_test.gcode').read_text(), 'start_test', chain=ros.robot.chain); lag = 0.0336 if a.hardware == 'ursim' else 0.002
    P = [mp.get_context('spawn').Process(target=burn, daemon=True) for _ in range(os.cpu_count() if a.load else 0)]; [p.start() for p in P]
    f = a.out / f"start_{a.hardware}{'_load' if a.load else ''}.json"; res = {}; off = dict(path_lag=1e9, off_path=1e9, offset=1e9, schedule=1e9, reserve=-1e9, clock=1e9, extruder_stale=2.0)
    with KlipperBench(a.klipper.absolute(), a.python.absolute(), temp=209.0, ppm=30.0) as b:
        for m in ('scheduled', 'immediate'):
            rows = []
            for i in range(a.n):
                ext = KlipperExtruder(b.sock)
                if m == 'immediate': R = immediate(ros, b, ext, plan)
                else: sup, R = execute(ros, b, plan, Limits(robot_lag=lag, retreat=0, **off), ext=ext, verbose=False)
                arm = R.get('arm') or [e[0] for e in R['events'] if e[2] == 'ARMED'][0]; acc = ros.robot.accepted_at - R['t0']
                if R['state'] != 'COMPLETED': print(i, R['state'], R['fault'])
                r, e = first(R, plan, m == 'scheduled'); rows.append(dict(command_s=arm, robot_accepted_s=acc, robot_start_s=r, extruder_start_s=e, first_step_arrival_s=float(R['sarr'][R['st'] > -3][0])))
            o = 1e3 * np.array([x['robot_start_s'] - x['extruder_start_s'] for x in rows]); g = lambda k: 1e3 * np.array([x[k] for x in rows])      # noqa: E731
            res[m] = dict(runs=rows, offset_ms=dict(mean=float(o.mean()), sd=float(o.std(ddof=1)), min=float(o.min()), max=float(o.max())), robot_start_ms=[float(g('robot_start_s').mean()), float(g('robot_start_s').std(ddof=1))], extruder_start_ms=[float(g('extruder_start_s').mean()), float(g('extruder_start_s').std(ddof=1))],
                          robot_acknowledge_after_command_ms=[float((g('robot_accepted_s') - g('command_s')).mean()), float((g('robot_accepted_s') - g('command_s')).max())])
            print(f"{a.hardware}{' + load' if a.load else ''} {m}: robot minus extruder {o.mean():+.2f} ms, sd {o.std(ddof=1):.2f}, range {o.min():+.2f} .. {o.max():+.2f} ms (n = {len(o)}); robot start {res[m]['robot_start_ms']}, extruder start {res[m]['extruder_start_ms']}", flush=True); f.write_text(json.dumps(res, indent=1) + '\n')
    [p.terminate() for p in P]; ros.close()
