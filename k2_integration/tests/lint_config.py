#!/usr/bin/env python3
"""Static checks for errors that Klipper batch mode does NOT detect (found in review 2026-12-03).

  L1  RESPOND / M118 used in any G-code template but no [respond] section
      (batch mode silently ignores unknown G-code commands)
  L2  sensor_type: temperature_mcu on an MCU whose type upstream temperature_mcu cannot calibrate
      (gd32f303xb -> "MCU temperature not supported" at real connection; batch mode skips the check)
Usage: python3 -I lint_config.py printer.cfg [more.cfg ...]   (includes are followed one level)
"""
import os, re, sys
UNSUPPORTED_MCU_TEMP = ('gd32',)
MCU_TYPE = 'gd32f303xb'          # from the stock nozzle firmware dictionary
text = ''
for f in sys.argv[1:]:
    base = os.path.dirname(f)
    t = open(f).read()
    for inc in re.findall(r'^\[include ([^\]]+)\]', t, re.M):
        p = os.path.join(base, inc.strip())
        if os.path.exists(p):
            t += '\n' + open(p).read()
    text += t
errors = []
if re.search(r'^\s+(RESPOND|M118)\b', text, re.M) and not re.search(r'^\[respond\]', text, re.M):
    errors.append('L1 RESPOND/M118 used without a [respond] section')
if re.search(r'^sensor_type:\s*temperature_mcu', text, re.M) and MCU_TYPE.startswith(UNSUPPORTED_MCU_TEMP):
    errors.append('L2 temperature_mcu configured but MCU %s is not supported upstream' % MCU_TYPE)
for e in errors:
    print('LINT FAIL', e)
print('lint: %d error(s)' % len(errors))
sys.exit(1 if errors else 0)
