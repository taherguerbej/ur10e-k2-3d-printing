#!/usr/bin/env python3
"""Bench diagnostics for the Sprite Pro on a BTT SKR Mini E3 V3.0 running our Marlin (USB serial).

For the bench, AFTER the wiring checks of hardware/electronics/wiring/ and, for anything hot, AFTER the
laboratory safety approval. Every exchange is logged (JSON lines) for the test report.

  sprite_diag.py --port /dev/ttyACM0 info                 # M115, M503, M122, M105 (nothing moves or heats)
  sprite_diag.py --port ... temps --seconds 30            # temperature log (M155 auto-report)
  sprite_diag.py --port ... fans                          # part fan on/off; heatsink fan is automatic (>50 C)
  sprite_diag.py --port ... extrude-cold --no-filament    # cold E move, filament REMOVED, checks the E count
  sprite_diag.py --port ... heat --target 100 --safety-approved   # supervised heating test, aborts on anomalies
  sprite_diag.py --port ... estop                         # M112 emergency stop (needs M999 / reset afterwards)
  sprite_diag.py --port ... selftest                      # info + temps + fans + firmware fault checks, no heat

Safety behaviour (on top of Marlin's own thermal protection, never instead of it):
  - nothing heats unless 'heat' is called with --safety-approved; target capped by --max-target (default 260 C)
  - heating aborts (M104 S0, then M112 if needed) on: any 'Error:' line, no rise >= 5 C within 60 s,
    overshoot > 10 C above target, temperature reading out of range, or Ctrl-C
  - M104 S0 is always sent when the program exits after a heating command
Use against the mock (no hardware):  python3 mock_marlin.py  -> pass the printed /dev/pts/N as --port
"""
import argparse
import datetime
import json
import os
import re
import sys
import time

TEMP_RE = re.compile(r'T:\s*(-?[\d.]+)\s*/\s*(-?[\d.]+)')
E_RE = re.compile(r'\bE:\s*(-?[\d.]+)')


class MarlinError(RuntimeError):
    pass


class Link:
    def __init__(self, port, baud, log_path, timeout=10.0):
        import serial                      # pyserial (installed with PlatformIO in the build venv)
        self.s = serial.Serial(port, baud, timeout=0.1)
        self.timeout = timeout
        self.log = open(log_path, 'a')
        self.temps = []                    # (time, actual, target) from any reply / auto-report
        self.errors = []

    def _log(self, direction, text):
        self.log.write(json.dumps({'t': round(time.time(), 3), 'dir': direction, 'line': text}) + '\n')
        self.log.flush()

    def _parse(self, line):
        m = TEMP_RE.search(line)
        if m:
            self.temps.append((time.time(), float(m.group(1)), float(m.group(2))))
        if line.startswith('Error:') or 'kill() called' in line:
            self.errors.append(line)

    def readline(self):
        raw = self.s.readline()
        if not raw:
            return None
        line = raw.decode(errors='replace').strip()
        if line:
            self._log('rx', line)
            self._parse(line)
        return line

    def wait_boot(self, seconds=3.0):
        end = time.time() + seconds
        while time.time() < end:
            self.readline()
        self.s.reset_input_buffer()

    def cmd(self, gcode, timeout=None):
        """Send one command, return the reply lines up to 'ok'. Raises MarlinError on 'Error:'."""
        self._log('tx', gcode)
        self.s.write((gcode + '\n').encode())
        lines, end = [], time.time() + (timeout or self.timeout)
        while time.time() < end:
            line = self.readline()
            if line is None:
                continue
            if line.startswith('echo:busy'):
                end = time.time() + (timeout or self.timeout)
                continue
            if line.startswith('Error:') or 'kill() called' in line:
                raise MarlinError(line)
            if line == 'ok' or line.startswith('ok '):
                if line != 'ok':
                    lines.append(line[3:])
                return lines
            lines.append(line)
        raise TimeoutError(f'no "ok" for {gcode!r} within {timeout or self.timeout} s')

    def pump(self, seconds):
        end = time.time() + seconds
        while time.time() < end:
            line = self.readline()
            if line and (line.startswith('Error:') or 'kill() called' in line):
                raise MarlinError(line)


def temp(link):
    for line in link.cmd('M105'):
        m = TEMP_RE.search(line)
        if m:
            return float(m.group(1)), float(m.group(2))
    raise MarlinError('no temperature in M105 reply')


def e_pos(link):
    for line in link.cmd('M114'):
        m = E_RE.search(line)
        if m:
            return float(m.group(1))
    raise MarlinError('no E position in M114 reply')


# ------------------------------------------------------------------ tests (each returns a result dict)
def t_info(link, a):
    fw = ' '.join(link.cmd('M115'))
    name = re.search(r'FIRMWARE_NAME:(.*?) SOURCE', fw)
    machine = re.search(r'MACHINE_TYPE:(.*?) EXTRUDER', fw)
    caps = dict(re.findall(r'Cap:(\w+):(\d)', fw))
    settings = link.cmd('M503')
    esteps = next((re.search(r'E([\d.]+)', l).group(1) for l in settings if 'M92' in l), None)
    tmc = link.cmd('M122', timeout=15)
    t, tgt = temp(link)
    res = dict(firmware=name.group(1) if name else None, machine=machine.group(1) if machine else None,
               esteps=float(esteps) if esteps else None, caps=caps, temperature_c=t,
               tmc_e_ok=any('E connection' in l and 'OK' in l for l in tmc))
    checks = {
        'machine name is ours': res['machine'] == 'UR10e Sprite Pro',
        'E-steps 424.9': res['esteps'] is not None and abs(res['esteps'] - 424.9) < 0.05,
        'thermal protection compiled in': caps.get('THERMAL_PROTECTION') == '1',
        'emergency parser compiled in': caps.get('EMERGENCY_PARSER') == '1',
        'room temperature plausible (5-45 C)': 5 <= t <= 45,
        'TMC2209 E answers on UART': res['tmc_e_ok'],
    }
    return dict(res, checks=checks)


def t_temps(link, a):
    link.cmd('M155 S1')
    n0 = len(link.temps)
    link.pump(a.seconds)
    link.cmd('M155 S0')
    vals = [v for _, v, _ in link.temps[n0:]]
    spread = (max(vals) - min(vals)) if vals else float('nan')
    return dict(samples=len(vals), min=min(vals, default=None), max=max(vals, default=None),
                checks={'temperature auto-report works': len(vals) >= max(1, int(a.seconds * 0.5)),
                        'reading stable at rest (spread < 2 C)': spread < 2.0})


def t_fans(link, a):
    r1 = link.cmd('M106 P0 S128')
    time.sleep(1)
    r2 = link.cmd('M107 P0')
    return dict(checks={'part fan command accepted (watch it spin at 50 %)': any('Fan0' in l for l in r1) or r1 == []},
                note='The heatsink fan (FAN1) is driven by E0_AUTO_FAN: it must stay OFF below 50 C and come on above.',
                replies=r1 + r2)


def t_extrude_cold(link, a):
    if not a.no_filament:
        sys.exit('extrude-cold: remove the filament from the extruder, then add --no-filament')
    try:
        link.cmd('M302 S0')
        link.cmd('M83')
        e0 = e_pos(link)
        link.cmd(f'G1 E{a.length:.2f} F{a.feed:.0f}')
        link.cmd('M400', timeout=60)
        e1 = e_pos(link)
    finally:
        link.cmd('M302 S170')
        link.cmd('M82')
    return dict(e_before=e0, e_after=e1,
                checks={'E position advanced by the commanded length': abs((e1 - e0) - a.length) < 0.01},
                note='Firmware counts only. Mark the drive gear: it must turn the way that pushes filament DOWN '
                     '(if not, flip INVERT_E0_DIR). 424.9 steps/mm x length = steps sent.')


def t_heat(link, a):
    if not a.safety_approved:
        sys.exit('heat: refused. Needs the laboratory safety approval, the independent thermal cutoff, the E-stop '
                 'wired and an operator present; then add --safety-approved')
    if a.target > a.max_target:
        sys.exit(f'heat: target {a.target} C above --max-target {a.max_target} C')
    if not a.yes:
        ok = input(f'Heat the hot end to {a.target} C now? Type HOT to confirm: ')
        if ok.strip() != 'HOT':
            sys.exit('heat: not confirmed')
    t0, _ = temp(link)
    trace, reason = [], None
    link.cmd('M155 S1')
    link.cmd(f'M104 S{a.target:.0f}')
    start = time.time()
    best = t0
    try:
        while time.time() - start < a.seconds:
            n = len(link.temps)
            link.pump(1.0)
            for ts, t, tgt in link.temps[n:]:
                trace.append((round(ts - start, 1), t, tgt))
                best = max(best, t)
                if t < -5 or t > a.max_target + 20:
                    raise MarlinError(f'implausible temperature {t} C')
                if t > a.target + 10:
                    raise MarlinError(f'overshoot: {t} C for target {a.target} C')
            if time.time() - start > 60 and best - t0 < 5:
                raise MarlinError('no temperature rise >= 5 C within 60 s (heater or thermistor fault?)')
            if trace and trace[-1][1] >= a.target - 1 and time.time() - start > 5:
                reason = 'target reached'
                link.pump(a.hold)
                break
        else:
            reason = 'time limit'
    except MarlinError as e:
        reason = f'ABORTED: {e}'
    finally:
        try:
            link.cmd('M104 S0')
        except Exception:
            link.s.write(b'M112\n')
        try:
            link.cmd('M155 S0')
        except Exception:
            pass
    reached = bool(reason == 'target reached')
    return dict(start_c=t0, max_c=best, trace=trace, end=reason,
                checks={'target reached without anomaly': reached,
                        'no overshoot > 10 C': best <= a.target + 10})


def t_estop(link, a):
    link._log('tx', 'M112')
    link.s.write(b'M112\n')
    time.sleep(1.0)
    while link.readline() is not None:
        pass
    return dict(checks={'kill acknowledged': any('kill' in e or 'halted' in e for e in link.errors)},
                note='Marlin is now halted: power-cycle or reset the board before the next test.')


def t_selftest(link, a):
    out = {}
    for name, fn in (('info', t_info), ('temps', t_temps), ('fans', t_fans)):
        out[name] = fn(link, a)
    out['checks'] = {f'{k}: {c}': v for k, r in out.items() if isinstance(r, dict) for c, v in r.get('checks', {}).items()}
    return out


TESTS = {'info': t_info, 'temps': t_temps, 'fans': t_fans, 'extrude-cold': t_extrude_cold, 'heat': t_heat,
         'estop': t_estop, 'selftest': t_selftest}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('test', choices=TESTS)
    ap.add_argument('--port', required=True, help='/dev/ttyACM0 (board) or the pty printed by mock_marlin.py')
    ap.add_argument('--baud', type=int, default=115200)
    ap.add_argument('--log-dir', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..',
                                                      '..', 'results', 'bench', datetime.date.today().isoformat()))
    ap.add_argument('--seconds', type=float, default=10.0, help='temps: duration; heat: time limit (default 10/300)')
    ap.add_argument('--no-filament', action='store_true')
    ap.add_argument('--length', type=float, default=5.0)
    ap.add_argument('--feed', type=float, default=120.0, help='mm/min')
    ap.add_argument('--target', type=float, default=100.0)
    ap.add_argument('--max-target', type=float, default=260.0)
    ap.add_argument('--hold', type=float, default=10.0)
    ap.add_argument('--safety-approved', action='store_true')
    ap.add_argument('--yes', action='store_true', help='skip the interactive HOT confirmation (scripted tests only)')
    a = ap.parse_args()
    if a.test == 'heat' and a.seconds == 10.0:
        a.seconds = 300.0
    os.makedirs(a.log_dir, exist_ok=True)
    stamp = datetime.datetime.now().strftime('%H%M%S')
    log_path = os.path.join(a.log_dir, f'{stamp}_{a.test}.jsonl')
    link = Link(a.port, a.baud, log_path)
    link.wait_boot(2.0)
    try:
        res = TESTS[a.test](link, a)
    except (MarlinError, TimeoutError) as e:
        res = {'error': str(e), 'checks': {'completed without firmware error': False}}
    res.update(test=a.test, port=a.port, log=log_path, firmware_errors=link.errors)
    with open(log_path.replace('.jsonl', '_result.json'), 'w') as f:
        json.dump(res, f, indent=1)
    checks = res.get('checks', {})
    for k, v in checks.items():
        print(f"  [{'PASS' if v else 'FAIL'}] {k}")
    for k in ('end', 'note', 'error'):
        if k in res:
            print(f'  {k}: {res[k]}')
    print(f'  log: {log_path}')
    return 0 if checks and all(checks.values()) else 1


if __name__ == '__main__':
    sys.exit(main())
