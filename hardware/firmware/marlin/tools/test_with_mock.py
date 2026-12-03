#!/usr/bin/env python3
"""Run sprite_diag.py against mock_marlin.py (no hardware) for the normal case and each injected fault.

  <build venv>/bin/python test_with_mock.py [--out results/bench_mock/<date>]
Each scenario states the outcome the diagnostic tool MUST report; the run fails if it does not.
"""
import argparse
import datetime
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
SCEN = [  # (name, fault, diag args, expected exit code: 0 = all checks pass, 1 = a check fails / abort)
    ('selftest', 'none', ['selftest', '--seconds', '4'], 0),
    ('extrude_cold_refused_without_flag', 'none', ['extrude-cold'], 1),
    ('extrude_cold', 'none', ['extrude-cold', '--no-filament', '--length', '5'], 0),
    ('heat_refused_without_approval', 'none', ['heat', '--target', '60'], 1),
    ('heat_refused_above_cap', 'none', ['heat', '--target', '280', '--safety-approved', '--yes'], 1),
    ('heat_ok', 'none', ['heat', '--target', '60', '--safety-approved', '--yes', '--seconds', '120', '--hold', '2'], 0),
    ('heat_runaway_detected', 'runaway', ['heat', '--target', '60', '--safety-approved', '--yes', '--seconds', '120'], 1),
    ('heat_open_thermistor_detected', 'thermistor_open', ['heat', '--target', '60', '--safety-approved', '--yes'], 1),
    ('heat_no_rise_detected', 'no_heat', ['heat', '--target', '60', '--safety-approved', '--yes', '--seconds', '90'], 1),
    ('estop', 'none', ['estop'], 0),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(WS, 'results', 'bench_mock', datetime.date.today().isoformat()))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    rows, ok_all = [], True
    for name, fault, args, want in SCEN:
        mock = subprocess.Popen([sys.executable, os.path.join(HERE, 'mock_marlin.py'), '--fault', fault],
                                stdout=subprocess.PIPE, text=True)
        port = mock.stdout.readline().strip()
        t0 = time.time()
        r = subprocess.run([sys.executable, os.path.join(HERE, 'sprite_diag.py'), *args, '--port', port,
                            '--log-dir', os.path.join(a.out, name)], capture_output=True, text=True, timeout=400)
        mock.kill()
        good = (r.returncode == want)
        ok_all &= good
        last = (r.stdout.strip().splitlines() or r.stderr.strip().splitlines() or [''])
        summary = ' / '.join(l.strip() for l in last if 'log:' not in l)[:200]
        rows.append((name, fault, want, r.returncode, 'OK' if good else 'UNEXPECTED', round(time.time() - t0, 1), summary))
        print(f"{'OK ' if good else 'BAD'} {name:36s} fault={fault:16s} exit={r.returncode} (expected {want})  {summary}")
    with open(os.path.join(a.out, 'summary.md'), 'w') as f:
        f.write('# sprite_diag.py against mock_marlin.py (no hardware)\n\n| scenario | injected fault | expected exit | exit | verdict | s | output |\n|---|---|---|---|---|---|---|\n')
        for r in rows:
            f.write('| ' + ' | '.join(str(x).replace('|', '/') for x in r) + ' |\n')
    return 0 if ok_all else 1


if __name__ == '__main__':
    sys.exit(main())
