#!/usr/bin/env python3
"""How well does the recording resolve the arm's timing? Repeated robot samples, and the local flow error with and without them.

  robot_sampling.py RUNS_DIR OUT [NAME ...]      RUNS_DIR holds one recording per part; writes OUT.json and OUT.md
The UR driver publishes joint states with the PC's clock (every 2.000 ms) and repeats the last values when the robot has sent nothing new. If the robot's cycle is a little
longer, the age of the values grows and falls back by one cycle: the arm seems to run slightly fast and to jump back 2 ms. Here the repeats are removed and each remaining
sample gets the time of a moving straight line through (sample number, time stamp). The window must cover at least one beat (about 62 ms) and is varied, because the robot's
own cycle is not perfectly regular: the result is a range, not one number."""
import copy, json, sys                                               # noqa: E401
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from analysis import CRITERIA, Run, windows                           # noqa: E402
HALF = (30, 60, 125, 250, 500)                                        # half window in robot samples: about 62 ms to 1 s
LIMIT = CRITERIA['local_flow_percent']


def repeats(R): return np.r_[False, (R.q[1:] == R.q[:-1]).all(1)]


def line(t, half):
    n = len(t); i = np.arange(n, dtype=float); lo, hi = np.maximum(0, np.arange(n) - half), np.minimum(n, np.arange(n) + half + 1); m = hi - lo; S = lambda a: np.r_[0, np.cumsum(a)][hi] - np.r_[0, np.cumsum(a)][lo]                                      # noqa: E731
    X, y = i - i.mean(), t - t[0] - 2e-3 * i; sx, sy, sxx, sxy = S(X), S(y), S(X * X), S(X * y); b = (m * sxy - sx * sy) / (m * sxx - sx * sx); return t[0] + 2e-3 * i + (sy + b * (X * m - sx)) / m


def rebuilt(R, half):
    """The run with repeats removed and sample times rebuilt. At standstill equal values are no repeats: those stretches keep their stamps."""
    same = repeats(R); still = np.convolve(same, np.ones(5), 'same') >= 3; u = np.flatnonzero(~same | still); t = R.t[u].copy(); cut = np.r_[0, np.flatnonzero(np.diff(still[u].astype(int)) != 0) + 1, len(u)]
    for a, b in zip(cut[:-1], cut[1:]):
        if b - a > 60 and not still[u[a + 5]]: t[a:b] = line(t[a:b], half)
    S = copy.copy(R); n = len(R.t)
    for k, v in R.__dict__.items():
        if isinstance(v, np.ndarray) and v.ndim and len(v) == n: setattr(S, k, v[u])
    S.t = np.maximum.accumulate(t); S.e = R.filament(S.t); return S


def flow(R):
    """1 mm pieces: error in percent, planned speed, constant speed away from corners?"""
    W = windows(R); k = W['mm'] > .8; W = W[k]; return 100 * (W['act'] / W['ref'] - 1), np.interp(W['tau'], R.p.t, np.gradient(R.p.s, R.p.t)), (W['phase'] == 'constant speed') & ~W['corner']


def check(d, name):
    R = Run(Path(d) / name); p = R.p; v = np.gradient(p.s, p.t); V = np.interp(R.tau, p.t, v); A = np.interp(R.tau, p.t, np.abs(np.gradient(v, p.t))); te = 1e3 * (R.tau - (R.t + R.clock)); k = R.inside & (R.mode == 'print') & (V > 12) & (A < 1)
    same = repeats(R); jump = np.r_[False, np.diff(te) < -1.0] & k & np.r_[False, k[:-1]]; p95 = lambda x: float(np.percentile(np.abs(x), 95)); a, sp, cr = flow(R); B = [flow(rebuilt(R, h)) for h in HALF]                                              # noqa: E731
    u = R.t[~same]; m = dict(part=name, repeated_percent=float(100 * same[k].mean()), jumps=int(jump.sum()), jump_ms=float(np.median(np.diff(te)[jump[1:]])), jumps_on_a_repeat_percent=float(100 * same[jump].mean()), robot_cycle_ms=float(1e3 * np.diff(u[(u > 0)]).mean()),
                             flow_recorded=p95(a), flow_rebuilt=[p95(b[0]) for b in B], speeds=[])
    for s, n in zip(*np.unique(np.round(sp[cr]), return_counts=True)):
        if n >= 200: q = lambda a, sp, cr: p95(a[cr & (np.abs(sp - s) < .5)]); m['speeds'].append(dict(speed_mm_s=float(s), pieces=int(n), one_repeat_percent=float(s * 2e-3 * 100), flow_recorded=q(a, sp, cr), flow_rebuilt=[q(*b) for b in B]))             # noqa: E731,E702
    return m


if __name__ == '__main__':
    d, out, names = sys.argv[1], Path(sys.argv[2]), sys.argv[3:] or ['square', 'cube', 'towers', 'representative']; M = [check(d, n) for n in names]; r = lambda x: f'{min(x):.1f} to {max(x):.1f} %'                                                                              # noqa: E731
    out.with_suffix('.json').write_text(json.dumps(dict(limit_percent=LIMIT, half_windows_samples=HALF, parts=M), indent=1) + '\n'); no = lambda x: ' **not met**' if x > LIMIT else ''                                                                                                # noqa: E731
    T = ['| Part | Robot samples that are repeats | Backward jumps of the arm > 1 ms | of them on a repeated sample | Local flow as recorded | Local flow, repeats removed |', '|---|---|---|---|---|---|']
    T += [f"| {m['part']} | {m['repeated_percent']:.1f} % | {m['jumps']:,}, median {m['jump_ms']:.2f} ms | {m['jumps_on_a_repeat_percent']:.1f} % | {m['flow_recorded']:.1f} %{no(m['flow_recorded'])} | {r(m['flow_rebuilt'])}{no(max(m['flow_rebuilt']))} |" for m in M]
    T += ['', '| Lines at constant speed | 1 mm pieces | One repeated sample is worth | As recorded | Repeats removed |', '|---|---|---|---|---|']
    T += [f"| {m['part']}, {s['speed_mm_s']:.0f} mm/s | {s['pieces']:,} | {s['one_repeat_percent']:.1f} % | {s['flow_recorded']:.1f} % | {r(s['flow_rebuilt'])} |" for m in M for s in m['speeds']]
    out.with_suffix('.md').write_text('\n'.join(T) + '\n'); print('\n'.join(T)); print({m['part']: round(m['robot_cycle_ms'], 4) for m in M}, 'ms between new robot samples')
