#!/usr/bin/env python3
"""Robot speed falls from 100 % to 80 % (or 50 %) for 5 s and returns. What do the three strategies do? URSim + unmodified Klipper.

  run_strategy_comparison.py KLIPPER_DIR KLIPPY_PYTHON OUT_DIR [--speeds 0.8 0.5]
S1 planned, open loop. S2 planned + monitored + coordinated stop (the supervisor). S3 EXPERIMENT: feedrates of the commands not yet sent follow the
measured robot progress. S3 lives only in this test; it is not part of the supervisor, for the reason that this test measures.

S2 uses the robot's real speed slider. S1 and S3 must run on while the arm is slow, and the installed trajectory controller (ur_controllers 2.11.0) ends
such a trajectory by mistake (upstream issue 1749, corrected in 2.14.0). There the arm gets a trajectory that is already slower during these 5 s: same path,
same progress, speed scaling stays at 100 %."""
import argparse, json, sys                                            # noqa: E401
from pathlib import Path
import numpy as np
K2 = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(K2 / 'tests'), str(K2 / 'benchmark')]
from rig import KlipperBench, KlipperExtruder, Limits, Ros, execute, now                              # noqa: E402
from run_benchmark import save                                        # noqa: E402
from k2_execution.plan import make                                    # noqa: E402

T, LONG = 13.1, 12.0; OPEN = dict(scaling=-1, path_lag=1e9, off_path=1e9, offset=1e9, schedule=1e9, clock=1e9, reserve=-1e9)


def slowed(plan, k, ramp=.1):
    """The plan as an arm would execute it whose speed falls to k between T and T + 5 s. Returns new times, joint speeds, and the speed factor as a function of time."""
    f = lambda t: 1 - (1 - k) * np.clip(np.minimum((t - T) / ramp, (T + 5 - t) / ramp + 1), 0, 1)                                                  # noqa: E731
    w = np.arange(0, plan.duration * 1.2 + 10, .001); u = np.r_[0, np.cumsum(f(w[:-1] + .0005) * .001)]; t = np.interp(plan.t, u, w); return t, plan.qd * f(t)[:, None], f


def adaptive(ext, ros, sup_of, scale):
    """Predict when the arm reaches the end of the next block and stretch the block to end at that moment. Only commands that are still unsent can change."""
    s = dict(end=None, log=[])

    def rate(p, i, j):
        a = p.line_t[i - 1] if i else 0.0; b = p.line_t[j - 1]; d = b - a; S = sup_of().samples if sup_of() else []
        if s['end'] is None: s['end'] = ext.t0
        if d <= 0 or not S: s['end'] += d; return p.lines[i:j]
        x = S[-1]; k = max(float(scale(x.t - ext.t0)), .05); arrive = x.t + (b - x.robot_t) / k; f = float(np.clip((arrive - s['end']) / d, .5, 4.0)) if abs(arrive - s['end'] - d) > .004 else 1.0
        out = []
        for l in p.lines[i:j]:
            if l.startswith('G1') and ' F' in l: h, v = l.rsplit(' F', 1); l = f'{h} F{float(v) / f:.6f}'
            elif l.startswith('G4 P'): l = f'G4 P{float(l[4:]) * f:.6f}'
            out.append(l)
        s['end'] += d * f; s['log'].append((now() - ext.t0, b, f, s['end'] - now())); return out
    return rate, s


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('klipper', type=Path); ap.add_argument('python', type=Path); ap.add_argument('out', type=Path); ap.add_argument('--speeds', nargs='*', type=float, default=[.8, .5])
    a = ap.parse_args(); ros = Ros('ursim'); plan = make((K2 / 'benchmark/gcode/towers.gcode').read_text(), 'towers', chain=ros.robot.chain)
    for k in a.speeds:
        for n in ('S1', 'S2', 'S3'):
            d = a.out / f'{n}_{100 * k:.0f}'; d.mkdir(parents=True, exist_ok=True)
            with KlipperBench(a.klipper.absolute(), a.python.absolute(), temp=209.0, ppm=30.0) as b:
                ext = KlipperExtruder(b.sock); box = {}; log = None
                t, qd, scale = slowed(plan, k)
                if n == 'S3': ext.rate, log = adaptive(ext, ros, lambda: box.get('s'), scale)
                msg = ros.robot._message; ros.robot._message = (lambda *_: msg(t, plan.q, qd)) if n != 'S2' else msg
                lim = Limits(retreat=10.0) if n == 'S2' else Limits(retreat=0.0, **OPEN); hooks = ([(T, lambda s: ros.speed(k)), (T + 5, lambda s: ros.speed(1.0))] if n == 'S2' else []) + [(T + LONG, lambda s: s.abort('END_OF_TEST', 'end of the recorded interval'))]
                sup, R = execute(ros, b, plan, lim, hooks, ext=ext, on_arm=lambda s: box.update(s=s)); ros.robot._message = msg; ros.speed(1.0); save(R, plan, d)
                if log: (d / 'feedrate_factors.json').write_text(json.dumps(log['log']))
    plan.save(a.out / 'plan'); ros.close()
