#!/usr/bin/env python3
"""A small Marlin look-alike on a pseudo-terminal, to test sprite_diag.py without hardware.

It answers the G/M-codes sprite_diag.py uses, with a first-order thermal model of a hot end. It is NOT Marlin:
replies follow Marlin 2.1 formats closely enough for the parser, nothing more. Faults can be injected.

  python3 mock_marlin.py [--fault none|runaway|thermistor_open|no_heat]   # prints the pty path, e.g. /dev/pts/7
"""
import argparse
import os
import re
import select
import sys
import time
import tty


class Mock:
    def __init__(self, fault='none', heater_w=40.0):
        self.t = 25.0
        self.target = 0.0
        self.e = 0.0
        self.relative_e = False
        self.cold_min = 170.0
        self.fan = [0, 0, 0]
        self.auto_report = 0.0
        self.last_report = 0.0
        self.fault = fault
        self.heater_w = heater_w
        self.killed = False
        self.last = time.time()

    def step(self):
        now = time.time()
        dt, self.last = now - self.last, now
        if self.killed:
            self.target = 0
        on = self.target > 0 and self.t < self.target
        power = self.heater_w if on else 0.0
        if self.fault == 'no_heat':
            power = 0.0
        if self.fault == 'runaway' and self.target > 0:
            power = self.heater_w            # heater stuck on
        c, k = 16.7, 0.068 + 0.03 * self.fan[0] / 255     # J/K, W/K (Marlin MPC example values)
        self.t += dt * (power - k * (self.t - 25.0)) / c
        # time-compressed: run the model 10x faster so tests are short
        for _ in range(9):
            self.t += dt * (power - k * (self.t - 25.0)) / c

    def temp_str(self):
        shown = -14.0 if self.fault == 'thermistor_open' else self.t
        return f'T:{shown:.2f} /{self.target:.2f} @:{127 if self.target else 0}'

    def handle(self, line):
        line = re.sub(r';.*', '', line).strip()
        m = re.match(r'^N\d+\s+(.*?)\*\d+$', line)
        if m:
            line = m.group(1)
        if not line:
            return []
        if self.killed and not line.startswith('M999'):
            return ['Error:Printer halted. kill() called!']
        code, args = line.split()[0].upper(), dict((w[0].upper(), w[1:]) for w in line.split()[1:] if w)
        out = []
        if code == 'M115':
            out += ['FIRMWARE_NAME:Marlin 2.1.3 (MOCK) SOURCE_CODE_URL:github.com/MarlinFirmware/Marlin '
                    'PROTOCOL_VERSION:1.0 MACHINE_TYPE:UR10e Sprite Pro EXTRUDER_COUNT:1',
                    'Cap:AUTOREPORT_TEMP:1', 'Cap:EMERGENCY_PARSER:1', 'Cap:THERMAL_PROTECTION:1']
        elif code == 'M105':
            out.append('ok ' + self.temp_str())
            return out
        elif code == 'M155':
            self.auto_report = float(args.get('S', 0))
        elif code in ('M104', 'M109'):
            self.target = float(args.get('S', 0))
            if code == 'M109':
                t0 = time.time()
                while self.t < self.target - 2 and time.time() - t0 < 30:
                    time.sleep(0.2)
                    self.step()
                    out.append(' ' + self.temp_str() + ' W:?')
        elif code == 'M106':
            self.fan[int(args.get('P', 0))] = int(float(args.get('S', 255)))
            out.append(f'echo:Fan{int(args.get("P", 0))} speed set to {self.fan[int(args.get("P", 0))]}')
        elif code == 'M107':
            self.fan[int(args.get('P', 0))] = 0
        elif code == 'M302':
            if 'S' in args:
                self.cold_min = float(args['S'])
            out.append(f'echo:Cold extrudes are {"enabled" if self.cold_min == 0 else "disabled"} '
                       f'(min temp {self.cold_min:.0f}C)')
        elif code == 'M83':
            self.relative_e = True
        elif code == 'M82':
            self.relative_e = False
        elif code in ('G0', 'G1') and 'E' in args:
            if self.cold_min > 0 and self.t < self.cold_min:
                out.append(' echo:cold extrusion prevented')
            else:
                v = float(args['E'])
                self.e = self.e + v if self.relative_e else v
        elif code == 'G92' and 'E' in args:
            self.e = float(args['E'])
        elif code == 'M114':
            out.append(f'X:0.00 Y:0.00 Z:0.00 E:{self.e:.2f} Count X:0 Y:0 Z:0')
        elif code == 'M503':
            out += ['echo:; Steps per unit:', 'echo:  M92 X80.00 Y80.00 Z400.00 E424.90',
                    'echo:; Hotend PID:', 'echo:  M301 P21.73 I1.54 D76.55']
        elif code == 'M122':
            out += ['\t\tX\tY\tZ\tE', 'Enabled\t\tfalse\tfalse\tfalse\tfalse', 'Set current\t580\t580\t580\t650',
                    'Driver registers:', 'Testing X connection... OK', 'Testing E connection... OK']
        elif code == 'M112':
            self.killed = True
            return ['Error:Printer halted. kill() called!']
        elif code in ('M400', 'M18', 'M84', 'G90', 'G91', 'M110', 'M999'):
            pass
        else:
            out.append(f'echo:Unknown command: "{line}"')
        out.append('ok')
        return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fault', default='none', choices=['none', 'runaway', 'thermistor_open', 'no_heat'])
    a = ap.parse_args()
    master, slave = os.openpty()
    tty.setraw(slave)
    print(os.ttyname(slave), flush=True)
    m = Mock(a.fault)
    buf = b''
    os.write(master, b'start\necho:Marlin 2.1.3 (MOCK)\n')
    while True:
        r, _, _ = select.select([master], [], [], 0.1)
        m.step()
        if m.fault == 'runaway' and m.t > m.target + 15 and m.target > 0 and not m.killed:
            os.write(master, b'Error:Thermal Runaway, system stopped! Heater_ID: 0\nError:Printer halted. kill() called!\n')
            m.killed = True
        if m.fault == 'thermistor_open' and m.target > 0 and not m.killed:
            os.write(master, b'Error:MINTEMP triggered, system stopped! Heater_ID: 0\nError:Printer halted. kill() called!\n')
            m.killed = True
        if m.auto_report and time.time() - m.last_report >= m.auto_report:
            m.last_report = time.time()
            os.write(master, (' ' + m.temp_str() + '\n').encode())
        if r:
            try:
                buf += os.read(master, 1024)
            except OSError:
                return
            while b'\n' in buf:
                line, buf = buf.split(b'\n', 1)
                for o in m.handle(line.decode(errors='replace')):
                    os.write(master, (o + '\n').encode())


if __name__ == '__main__':
    sys.exit(main())
