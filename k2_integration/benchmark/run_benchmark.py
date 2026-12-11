#!/usr/bin/env python3
"""Execute slicer files with the complete software chain and record everything that moved.

  run_benchmark.py KLIPPER_DIR KLIPPY_PYTHON OUT_DIR [square cube towers] [--hardware ursim|mock]
The robot stack must be running: ros2 launch k2_execution robot.launch.py hardware:=ursim (see benchmark/README.md). No physical hardware."""
import argparse, json, sys, time                                      # noqa: E401
from pathlib import Path
import numpy as np
K2 = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(K2 / 'tests'))
from rig import KlipperBench, Ros, execute                           # noqa: E402
from k2_execution.plan import make                                   # noqa: E402


def save(R, plan, d):
    """record.npz: t = 0 is the planned start of motion for robot and extruder."""
    m = [x for x in R['moves'] if x[1] > -.5]; q = {n: np.array([x[1:] for x in m if x[0] == n]).reshape(-1, 6) for n in ('toolhead', 'extruder')}
    np.savez_compressed(d / 'record.npz', robot_t=R['rt'], robot_q=R['rq'], robot_age=R['rage'], speed_scaling=R['scaling'], step_t=R['st'], step_arrival=R['sarr'], step_sign=R['sg'].astype(np.int8),
                        klipper_moves=q['toolhead'], klipper_extruder_moves=q['extruder'], klipper_poll=R['polls'], supervisor=R['samples'],
                        columns=json.dumps(dict(klipper_moves='time, duration, start velocity, acceleration, start position, direction', klipper_poll='t, temperature, target, scheduled ahead, plan time fed, stalls, clock drift, trimmed, schedule error, clock estimate jumps ignored', supervisor='t, plan t, robot plan t, lag mm, off path mm, scaling, temperature, e plan, robot-side clock gain')))
    (d / 'events.json').write_text(json.dumps({k: R[k] for k in ('events', 'state', 'fault', 'fired', 'tick_max_s', 'late', 'trims', 'drift', 'board_stop')}, indent=1, default=str) + '\n')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('klipper', type=Path); ap.add_argument('python', type=Path); ap.add_argument('out', type=Path); ap.add_argument('parts', nargs='*', default=['square', 'cube', 'towers']); ap.add_argument('--hardware', default='ursim'); ap.add_argument('--ppm', type=float, default=30.0, help='error of the virtual board crystal')
    a = ap.parse_args(); ros = Ros(a.hardware)
    try:
        for p in a.parts or ['square', 'cube', 'towers']:
            d = a.out / p; src = K2 / f'benchmark/gcode/{p}.gcode'; src = src if src.exists() else K2 / f'tests/data/{p}.gcode'; plan = make(src.read_text(), p, chain=ros.robot.chain); plan.save(d)
            t = time.time(); ros.robot.add_bed(plan); n, bad = ros.robot.check_with_moveit(plan); print(f'{p}: MoveIt checked {n} states in {time.time() - t:.1f} s, {len(bad)} invalid', bad[:2], flush=True)
            (d / 'moveit_check.json').write_text(json.dumps(dict(states=n, invalid=bad, obstacles='arm, A1 head, print bed'), indent=1) + '\n')
            if bad: raise SystemExit('trajectory rejected by MoveIt')
            with KlipperBench(a.klipper.absolute(), a.python.absolute(), ppm=a.ppm) as b:
                sup, R = execute(ros, b, plan)
                fan = [(round(t - R['t0'], 3), v) for t, v in b.do('pins', 'PB15') if t > R['t0'] - 5]; (d / 'fan_pin.json').write_text(json.dumps(dict(pin='PB15, inverted: 0 = full speed', updates=fan)) + '\n')
            save(R, plan, d)
    finally: ros.close()
