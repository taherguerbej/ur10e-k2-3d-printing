#!/usr/bin/env python3
"""Check a decoded Klipper command stream: total extruder steps must match the G-code.

Usage: python3 -I check_step_total.py decoded.txt gcode_file rotation_distance microsteps [full_steps]
Sums |E| over the G1 moves of the (relative, M83) smoke G-code and compares it with the
sum of queue_step counts. Exit 0 if equal within 1 step.
"""
import re, sys
dec, gfile, rd, ms = sys.argv[1], sys.argv[2], float(sys.argv[3]), int(sys.argv[4])
full = int(sys.argv[5]) if len(sys.argv) > 5 else 200
e_mm = sum(abs(float(m.group(1))) for line in open(gfile)
           for m in [re.match(r'\s*G1\b.*\bE(-?[0-9.]+)', line.split(';')[0])] if m)
expected = e_mm * full * ms / rd
got = sum(int(m.group(1)) for m in re.finditer(r'queue_step oid=\d+ interval=\d+ count=(\d+)', open(dec).read()))
ok = abs(got - expected) <= 1.0
print("E distance %.3f mm -> expected %.1f steps, decoded %d steps: %s" % (e_mm, expected, got, "OK" if ok else "MISMATCH"))
sys.exit(0 if ok else 1)
