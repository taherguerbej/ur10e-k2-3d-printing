#!/usr/bin/env python3
"""Run upstream klippy in batch mode and also log the planned time of every move.

Test instrumentation only: it wraps ToolHead._process_lookahead and does not alter any move.
It also reads the G-code file in ONE block. Stock batch mode reads 4096 bytes at a time and, in
between, the debug-only flush handler (motion_queuing._flush_handler_debug) drains the whole
motion queue: motion stops in mid-stroke and restarts after a 0.25 s buffer. That is an artefact
of batch mode, not a property of the G-code (seen 2026-12-10 with 10 ms and 20 ms sampling).
Both the log and the decoded step clocks use Klipper print time, so they share one time base.
Usage: klippy_batch_logged.py KLIPPER_DIR MOVES_CSV  <normal klippy.py arguments>
"""
import os, sys

klipper, csv_path = os.path.abspath(sys.argv[1]), sys.argv[2]
sys.argv = [os.path.join(klipper, 'klippy', 'klippy.py')] + sys.argv[3:]
sys.path.insert(0, os.path.join(klipper, 'klippy'))
import klippy, toolhead                                            # noqa: E402

_read = os.read
os.read = lambda fd, n: _read(fd, max(n, 1 << 24))

out = open(csv_path, 'w')
out.write('t0,accel_t,cruise_t,decel_t,x0,x1,e0,e1,start_v,cruise_v,accel\n')
orig_flush = toolhead.LookAheadQueue.flush
batch = []


def flush(self, lazy=False):
    moves = orig_flush(self, lazy=lazy)
    batch[:] = moves or []
    return moves


def process(self, lazy=False, _orig=toolhead.ToolHead._process_lookahead):
    batch[:] = []
    _orig(self, lazy)
    t = self.print_time - sum(m.accel_t + m.cruise_t + m.decel_t for m in batch)
    for m in batch:
        out.write(','.join('%.9f' % v for v in (
            t, m.accel_t, m.cruise_t, m.decel_t, m.start_pos[0], m.end_pos[0],
            m.start_pos[3], m.end_pos[3], m.start_v, m.cruise_v, m.accel)) + '\n')
        t += m.accel_t + m.cruise_t + m.decel_t
    out.flush()


toolhead.LookAheadQueue.flush = flush
toolhead.ToolHead._process_lookahead = process
klippy.main()
