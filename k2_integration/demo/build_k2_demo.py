#!/usr/bin/env python3
"""Build the data of the K2 virtual print: Klipper step timeline + three-layer trajectory for each K2 head.

  1. the committed program rests_compensated_xe.gcode (three-layer path, commit 75b3d81; timing study, commit 1a95371) goes
     through upstream Klipper in batch mode with the stock nozzle dictionary; every E step is decoded with its time;
  2. the same three layers are planned for the UR10e with each K2 head (IK, limits, singularity, FCL collision);
  3. both are compared: step count, filament, duration, timing of every step against the TCP.
No hardware, no MCU. Needs ROS sourced, python-fcl and the Klipper build (k2_integration/tools/setup_klipper_host.sh).

Usage: build_k2_demo.py KLIPPER_DIR KLIPPY_PYTHON OUT_DIR [--head NAME ...]"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
K2 = ROOT / 'k2_integration'
sys.path.insert(0, str(ROOT / 'src/printing_pipeline'))
from printing_pipeline.experiment import PRINT, RATIO                                          # noqa: E402
from printing_pipeline.k2_replay import compare                                                # noqa: E402

CLK, SPM = 120e6, 200 * 16 / 6.9
GCODE = K2 / 'results/xe_sync_study/2026-12-10/rests_compensated_xe.gcode'
REFERENCE = ROOT / 'results/phase2/demo/trajectory.npz'
DICT = K2 / 'analysis/firmware_dicts/noz0_130_G30-noz0_021_000.dict.json'


def decode(text):
    """Clock and sign of every extruder step in the decoded MCU stream."""
    clock, sign, first, ts, sg = 0, 1, None, [], []
    for line in text.splitlines():
        if g := re.search(r'reset_step_clock oid=0 clock=(\d+)', line):
            clock = int(g[1])
        elif g := re.search(r'set_next_step_dir oid=0 dir=(\d)', line):
            first = int(g[1]) if first is None else first
            sign = 1 if int(g[1]) == first else -1
        elif g := re.search(r'queue_step oid=0 interval=(\d+) count=(\d+) add=(-?\d+)', line):
            iv, n, add = map(int, g.groups())
            for _ in range(n):
                clock += iv; ts.append(clock); sg.append(sign); iv += add
    return np.array(ts, float) / CLK, np.array(sg, np.int8)


def klipper_steps(klipper, kpy):
    work = Path(tempfile.mkdtemp(prefix='k2_demo_'))
    shutil.copy(K2 / 'klipper_config/k2_toolhead_standalone.cfg', work)
    shutil.copy(K2 / 'klipper_config/variants/hotend_k2_k2pro_100k.cfg', work / 'hotend_variant.cfg')
    shutil.copy(K2 / 'tests/batch_test_overrides.cfg', work)
    (work / 'printer.cfg').write_text('[include k2_toolhead_standalone.cfg]\n[include batch_test_overrides.cfg]\n')
    env = {k: v for k, v in os.environ.items() if k != 'PYTHONPATH'}
    want = sum(float(v) for v in re.findall(r'^G1.*? E(\S+)', GCODE.read_text(), re.M)) * SPM
    for _ in range(8):                                                # batch mode can drop the tail of the output
        subprocess.run([kpy, K2 / 'tools/klippy_batch_logged.py', klipper, work / 'moves.csv', work / 'printer.cfg', '-i', GCODE, '-o', work / 'o.serial', '-d', DICT,
                        '-l', work / 'klippy.log'], env=env, check=True, capture_output=True)
        txt = subprocess.run([kpy, klipper / 'klippy/parsedump.py', DICT, work / 'o.serial'], env=env, capture_output=True, text=True).stdout
        ts, sg = decode(txt)
        if abs(sg.sum() - want) <= 1.5:
            m = np.genfromtxt(work / 'moves.csv', delimiter=',', names=True)
            shutil.rmtree(work)
            return ts - m['t0'][0], sg
    raise SystemExit('Klipper batch output is incomplete')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('klipper', type=lambda p: Path(p).absolute()); ap.add_argument('python', type=lambda p: Path(p).absolute()); ap.add_argument('out', type=Path)
    ap.add_argument('--head', action='append')
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    from printing_pipeline.motion import generate
    ts, sg = klipper_steps(a.klipper, a.python)
    np.savez_compressed(a.out / 'klipper_step_timeline.npz', step_time_s=ts, step_sign=sg, steps_per_mm=SPM, gcode_sha256=hashlib.sha256(GCODE.read_bytes()).hexdigest(),
                        meaning='extruder steps SCHEDULED by Klipper in batch mode; time zero = start of the first move; not a measurement')
    ref = np.load(REFERENCE, allow_pickle=False)
    res = {'scope': 'offline: Klipper schedule and planned robot motion, perfect common start, ideal motor, no hardware',
           'gcode': str(GCODE.relative_to(ROOT)), 'steps_per_mm': SPM, 'heads': {}}
    for h in a.head or ['k2_plus_axial', 'k2_plus_lbracket', 'k2_plus_offset']:
        d = generate(ROOT, h)
        np.savez_compressed(a.out / f'trajectory_{h}.npz', **d)
        r = compare(d, ts, sg, SPM, RATIO, PRINT)
        r['tcp_path_difference_from_archived_trajectory_mm'] = float(np.abs(d['plan_xyz_mm'] - ref['plan_xyz_mm']).max())
        r['max_joint_speed_rad_s'] = float(np.abs(d['plan_qd_rad_s']).max())
        r['max_joint_acceleration_rad_s2'] = float(np.abs(d['plan_qdd_rad_s2']).max())
        r['collision_free'] = bool(d['plan_collision_free'].all())
        res['heads'][h] = r
        print(h, {k: round(v, 5) if isinstance(v, float) else v for k, v in r.items()})
    (a.out / 'metrics.json').write_text(json.dumps(res, indent=1) + '\n')


if __name__ == '__main__':
    main()
