#!/usr/bin/env python3
"""Does Klipper execute a complete program in the planned time? Batch mode, no hardware, whole benchmark files.

  check_program_timing.py KLIPPER_DIR KLIPPY_PYTHON file.gcode ...
Relative programs add up every small timing error, so short test files cannot show this."""
import sys
from pathlib import Path
import numpy as np
K2 = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(K2 / 'tests'), str(K2.parent / 'src/k2_execution')]
import klipper_batch as K                                            # noqa: E402
from k2_execution import gcode_plan as G                             # noqa: E402


def slip(text, klipper, kpy):
    L = G.Limits(); pre, ops, fin = G.parse(text, L); G.plan(ops, L); S = G.sample(ops, L); body = G.compile_xe(ops, S, L); a, b = G.program(pre, body, fin, 0.0, False)
    R = K.run('\n'.join([*a, *b]) + '\n', Path(klipper), Path(kpy), want_mm=float(S['de'].sum())); m = R['moves']; m = m[m['x1'] > m['x0'] + 1e-9]
    s = np.cumsum(np.r_[0, np.linalg.norm(np.diff(S['xyz'], axis=0), axis=1)]); k = np.clip(np.searchsorted(s, m['x1'] - 1e-6), 0, len(s) - 1)      # sample at which each Klipper move ends
    end = m['t0'] + m['accel_t'] + m['cruise_t'] + m['decel_t']; e = end - S['t'][k]; return S['t'][k], e - e[0], S['mode'][k], S['op'][k]


if __name__ == '__main__':
    bad = 0
    for f in sys.argv[3:]:
        t, e, mode, op = slip(Path(f).read_text(), sys.argv[1], sys.argv[2]); w = np.abs(e).max(); bad += w > 1e-3
        print(f"{'FAIL' if w > 1e-3 else 'PASS'} {Path(f).name}: {t[-1]:.1f} s, largest schedule error {1e3 * w:.3f} ms, at the end {1e3 * e[-1]:+.3f} ms")
        if w > 1e-3:
            j = np.flatnonzero(np.abs(np.diff(e)) > 1e-4); print('   steps:', [(round(float(t[i]), 2), str(mode[i + 1]), round(1e3 * float(e[i + 1] - e[i]), 3)) for i in j[:12]], len(j))
    raise SystemExit(int(bad))                                       # a NumPy integer would be printed and give exit status 1
