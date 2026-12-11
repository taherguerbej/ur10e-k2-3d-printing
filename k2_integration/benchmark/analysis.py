"""Compare what moved (robot joint states of the UR driver, steps decoded from the Klipper protocol) with the common plan.

Nothing in here uses the plan as a substitute for a measurement: the tool position is forward kinematics of /joint_states, the filament is
the sum of the step pulses that the virtual board received. 'Simulated' means: URSim controller + real Klipper host + virtual board."""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT / 'src/k2_execution'))
from k2_execution.kinematics import Chain, urdf                      # noqa: E402
from k2_execution.plan import Plan                                   # noqa: E402

SPM = 200 * 16 / 6.9; FIL = np.pi / 4 * 1.75 ** 2; DEPOSIT = ('print',)
# acceptance, explained in final_verification/docs/05_synchronization_results.md
CRITERIA = dict(placement_mm=0.225, path_error_mm=0.10, local_flow_percent=5.0, cumulative_percent=1.0, final_filament_mm=0.05, start_ms=10.0)
_chain = None


def chain():
    global _chain
    _chain = _chain or Chain(urdf()); return _chain


class Run:
    """Aligned data of one execution. t: time since the planned start. tau: plan time that belongs to the tool position."""
    def __init__(self, d, plan=None):
        d = Path(d); self.dir = d; self.p = p = plan or Plan.load(d); r = np.load(d / 'record.npz'); self.rec = r; self.ev = json.loads((d / 'events.json').read_text())
        c = r['supervisor']; self.clock = np.interp(r['robot_t'], c[:, 0], c[:, 8], left=0.0) if c.shape[1] > 8 and len(c) else 0.0      # gain of the robot-side clock against the host clock
        self.t = r['robot_t']; self.q = r['robot_q']; self.x = chain().tcp_mm(self.q); S = r['supervisor']
        # steps -> filament. Klipper places a step where the position passes n - 1/2, so the line through these points is the commanded filament.
        g = r['step_sign'].astype(int); n = np.cumsum(g); self.st = r['step_t']; self.ste = (n - g / 2) / SPM; self.total = n[-1] / SPM if len(n) else 0.0
        self.e = self.filament(self.t); self._track(S)
    def filament(self, t): return np.interp(t, self.st, self.ste, left=0.0, right=self.total) if len(self.st) else np.zeros_like(np.asarray(t, float))

    def _track(self, S, w=10, dt=.01):
        """Nearest point of the plan within +-w samples of the supervisor's own estimate; where the plan rests, time is not defined by position (nan)."""
        p = self.p; c = np.interp(self.t, S[:, 0], S[:, 2], left=0.0) if len(S) else np.clip(self.t, 0, p.duration); self.inside = (self.t >= 0) & (self.t <= (S[-1, 0] if len(S) else p.duration))
        n = len(p.t); i0 = np.searchsorted(p.t, c); best = np.full(len(c), 1e9); tau = np.full(len(c), np.nan); off = best.copy(); d = np.diff(p.xyz, axis=0); L2 = (d * d).sum(1)
        for k in range(-w, w + 1):
            i = np.clip(i0 + k, 0, n - 2); a = self.x - p.xyz[i]; u = np.where(L2[i] > 1e-12, np.clip((a * d[i]).sum(1) / np.maximum(L2[i], 1e-12), 0, 1), 0); r = np.linalg.norm(a - u[:, None] * d[i], axis=1)
            tt = p.t[i] + u * (p.t[i + 1] - p.t[i]); score = r + 1e-3 * np.abs(tt - c); m = score < best; best[m] = score[m]; tau[m] = tt[m]; off[m] = r[m]
        self.tau, self.off = tau, off; j = np.clip(np.searchsorted(p.t, tau, 'left'), 1, n - 1); self.mode = p.mode[j]; self.op = p.op[j]; self.layer = p.layer[j]; self.feature = p.feature[j]; self.vref = np.interp(tau, p.t, p.v)
        self.moving = L2[j - 1] > 1e-12
        # closer than 0.1 mm to a planned standstill, 'position error = filament error / flow' has no meaning (priming happens there)
        rest = np.unique(p.s[p.v < 1e-9]); sr = np.interp(tau, p.t, p.s); k = np.clip(np.searchsorted(rest, sr), 1, len(rest) - 1); self.clear = np.minimum(np.abs(sr - rest[k - 1]), np.abs(rest[k] - sr)) > .1


def rms(x): return float(np.sqrt(np.mean(np.square(x)))) if len(x) else 0.0


def phases(p, corner_mm=0.5, angle=15.0):
    """Label each plan sample: accel, decel, cruise; and corner = within corner_mm of a change of direction between two deposited moves."""
    a = np.r_[0, np.diff(p.v) / np.diff(p.t)]; ph = np.where(a > 20, 'acceleration', np.where(a < -20, 'deceleration', 'constant speed')).astype('<U16')
    d = np.diff(p.xyz, axis=0); n = np.linalg.norm(d, axis=1); ok = n > 1e-9; ends = np.flatnonzero(np.r_[p.op[1:] != p.op[:-1], True]); S = p.s; corner = np.zeros(len(p.t), bool)
    for k in ends[:-1]:
        if p.mode[k] != 'print' or p.mode[k + 1] != 'print' or not ok[k - 1] or not ok[k]: continue
        c = np.clip(d[k - 1] @ d[k] / n[k - 1] / n[k], -1, 1)
        if np.degrees(np.arccos(c)) > angle: i, j = np.searchsorted(S, [S[k] - corner_mm, S[k] + corner_mm]); corner[i:j + 1] = True
    return ph, corner & (p.mode == 'print')


def windows(R, width=1.0, robot=True, extruder=True):
    """Deposited path cut into pieces of `width` mm: filament that was fed while the tool crossed the piece, against the planned amount.
    robot=False: an ideal arm, exactly on the plan (paced by the robot-side clock); extruder=False: an ideal extruder. Used to split the error."""
    p = R.p; ph, corner = phases(p); lens = {m['op']: m['length_mm'] for m in p.meta['moves']}; out = []; ok = R.inside & R.moving
    tm, tau = R.t[ok], np.maximum.accumulate(R.tau[ok]); k = np.r_[True, np.diff(tau) > 1e-9]; tm, tau = tm[k], tau[k]
    gain = (lambda x: np.interp(x, R.t, R.clock)) if np.ndim(R.clock) else (lambda x: 0.0 * x)      # noqa: E731  robot-side clock against the host clock
    ideal = lambda x: x - np.interp(x, R.t + R.clock, R.clock) if np.ndim(R.clock) else x            # noqa: E731  plan time -> when an ideal arm is there
    when = (lambda x: np.interp(x, tau, tm)) if robot else ideal                                    # noqa: E731  plan time -> time at which the tool was there
    ops = np.unique(p.op[p.mode == 'print'])
    for o in ops:
        i = np.flatnonzero(p.op == o); i = np.r_[i[0] - 1, i]; s = p.s[i]; n = max(1, int(round((s[-1] - s[0]) / width))); sb = np.linspace(s[0], s[-1], n + 1); tb = np.interp(sb, s, p.t[i])
        if tb[-1] > tau[-1]: break
        ta = when(tb); first, last = i[0], i[-1]                     # next to a rest the tool stands still: there the plan time itself is the boundary
        if p.v[first] < 1e-9: ta[0] = ideal(tb[0])
        if p.v[last] < 1e-9: ta[-1] = ideal(tb[-1])
        ref = np.diff(np.interp(tb, p.t, p.e)); act = np.diff(R.filament(ta) if extruder else np.interp(ta + gain(ta), p.t, p.e)); m = np.clip(np.searchsorted(p.t, (tb[1:] + tb[:-1]) / 2), 0, len(p.t) - 1)
        for a in range(n): out.append((tb[a], ta[a], ref[a], act[a], sb[a + 1] - sb[a], ph[m[a]], bool(corner[i[0]:i[-1] + 1][(p.s[i[0]:i[-1] + 1] >= sb[a]) & (p.s[i[0]:i[-1] + 1] <= sb[a + 1])].any()), lens[o] < 2.0, str(p.feature[m[a]]), int(p.layer[m[a]]), o))
    return np.array(out, dtype=[('tau', 'f8'), ('t', 'f8'), ('ref', 'f8'), ('act', 'f8'), ('mm', 'f8'), ('phase', 'U16'), ('corner', '?'), ('short', '?'), ('feature', 'U24'), ('layer', 'i4'), ('op', 'i4')])


def rests(R):
    """Every stop-and-feed operation: is the arm really still while the filament is pushed or pulled?"""
    p = R.p; out = []
    for m in p.meta['moves']:
        if m['kind'] not in ('prime', 'retract') or m['length_mm'] > 1e-9: continue
        i = np.flatnonzero(p.op == m['op']); a, b = p.t[i[0] - 1], p.t[i[-1]]
        if b > R.t[R.inside][-1]: break
        e0, e1 = R.filament(np.array([a - .002, b + .002])); k = (R.t >= a) & (R.t <= b); x = R.x[k]; near = p.xyz[i[-1]]; d = np.linalg.norm(x - near, axis=1)
        out.append((m['kind'], a, b, m['filament_mm'], e1 - e0, d.max(), (np.abs(np.gradient(R.filament(R.t[k]), R.t[k])) * d).max() if k.sum() > 2 else 0))
    return np.array(out, dtype=[('kind', 'U8'), ('a', 'f8'), ('b', 'f8'), ('want', 'f8'), ('got', 'f8'), ('away', 'f8'), ('x', 'f8')])


def metrics(R):
    p = R.p; ok = R.inside; dep = ok & (R.mode == 'print') & R.moving; mv = ok & R.moving; v = np.gradient(p.s, p.t); M = {}
    M['duration_s'] = p.duration; M['state'] = R.ev['state']; M['robot_samples'] = int(ok.sum()); M['robot_rate_hz'] = float(1 / np.mean(np.diff(R.t[ok]))); M['largest_gap_ms'] = float(1e3 * np.diff(R.t[ok]).max())
    M['path_error_mm'] = dict(rms=rms(R.off[mv]), max=float(R.off[mv].max()), max_deposit=float(R.off[dep].max()))
    # time error = position error / speed: meaningless near standstill, so only where the plan moves faster than 5 mm/s
    tp = R.t + R.clock; te = R.tau - tp; fast = dep & (np.interp(R.tau, p.t, v) > 5.0); M['robot_time_error_ms'] = dict(mean=float(1e3 * te[fast].mean()), rms=float(1e3 * rms(te[fast])), p95=float(1e3 * np.percentile(np.abs(te[fast]), 95)), max=float(1e3 * np.abs(te[fast]).max()), sd=float(1e3 * te[fast].std()))
    along = np.interp(R.tau, p.t, p.s) - np.interp(tp, p.t, p.s); M['robot_along_path_mm'] = dict(rms=rms(along[dep]), max=float(np.abs(along[dep]).max()))
    # filament: against the plan at the same time (extruder alone) and at the same place (what matters for the part)
    ee = R.e - np.interp(tp, p.t, p.e); M['filament_vs_schedule_mm'] = dict(rms=rms(ee[ok]), max=float(np.abs(ee[ok]).max())); ep = R.e - np.interp(R.tau, p.t, p.e); r = np.zeros(len(R.t)); de = np.gradient(p.e, p.s + np.arange(len(p.s)) * 1e-12); rate = np.interp(R.tau, p.t, de)
    M['filament_at_position_mm'] = dict(rms=rms(ep[dep]), max=float(np.abs(ep[dep]).max())); good = dep & (rate > .02) & R.clear; pl = ep[good] / rate[good]; M['placement_mm'] = dict(rms=rms(pl), p95=float(np.percentile(np.abs(pl), 95)), max=float(np.abs(pl).max()))
    pr = (np.interp(tp, p.t, p.e) - np.interp(R.tau, p.t, p.e))[good] / rate[good]; px = ee[good] / rate[good]; M['placement_parts_mm'] = dict(robot_rms=rms(pr), robot_mean=float(pr.mean()), extruder_rms=rms(px), extruder_mean=float(px.mean()))
    W = windows(R); lf = 100 * (W['act'] / W['ref'] - 1); full = W['mm'] > .8
    g = lambda m: dict(n=int(m.sum()), rms=rms(lf[m]), p95=float(np.percentile(np.abs(lf[m]), 95)), max=float(np.abs(lf[m]).max())) if m.any() else dict(n=0)                                                 # noqa: E731
    M['local_flow_percent'] = dict(all=g(full), **{k: g(full & (W['phase'] == k) & ~W['corner']) for k in ('acceleration', 'constant speed', 'deceleration')}, corner=g(full & W['corner']), short_segments=g(W['short'] & (W['ref'] > 1 / SPM)), short_below_one_step=int((W['short'] & (W['ref'] <= 1 / SPM)).sum()))      # less filament than one motor step: no percentage possible
    M['local_flow_by_feature'] = {k: g(full & (W['feature'] == k)) for k in np.unique(W['feature'])}
    M['local_flow_parts_percent'] = {}
    for name, a, b in (('robot alone', True, False), ('extruder alone', False, True)):
        V = windows(R, 1.0, robot=a, extruder=b); x = 100 * (V['act'] / V['ref'] - 1)[V['mm'] > .8]; M['local_flow_parts_percent'][name] = dict(rms=rms(x), p95=float(np.percentile(np.abs(x), 95)), max=float(np.abs(x).max()))
    for w in (2.0, 5.0): V = windows(R, w); M[f'local_flow_percent_{w:g}mm_pieces'] = (lambda x: dict(rms=rms(x), p95=float(np.percentile(np.abs(x), 95)), max=float(np.abs(x).max())))(100 * (V['act'] / V['ref'] - 1)[V['mm'] > .8 * w])
    cum = np.cumsum(W['act'] - W['ref']); M['cumulative_filament_error'] = dict(max_mm=float(np.abs(cum).max()), final_mm=float(cum[-1]), final_percent=float(100 * cum[-1] / W['ref'].sum()))
    ch = np.flatnonzero(np.diff(W['ref'] / W['mm']) / (W['ref'] / W['mm'])[:-1] > .05); M['flow_changes'] = int(len(ch))
    M['filament_requested_mm'] = float(p.e[-1]); M['filament_generated_mm'] = float(R.total); M['final_filament_error_mm'] = float(R.total - p.e[-1]); M['steps'] = int(round(R.total * SPM)); M['deposited_volume_mm3'] = float(W['act'].sum() * FIL)
    Q = rests(R)
    for kind in ('prime', 'retract'):
        k = Q['kind'] == kind
        if k.any(): M[kind] = dict(n=int(k.sum()), largest_amount_error_mm=float(np.abs(Q['got'] - Q['want'])[k].max()), largest_tool_distance_mm=float(Q['away'][k].max()), median_tool_distance_mm=float(np.median(Q['away'][k])))
    # travel away from its end points: next to a standstill the plan time of a sample is only estimated, and retraction and priming happen there
    tr = ok & R.clear & np.isin(R.mode, ['travel', 'lift', 'lower']); k = np.flatnonzero(tr); k = k[k < len(R.e) - 1]; pe = np.interp(R.tau, p.t, p.e)
    M['travel'] = dict(time_s=float(p.t[-1] * np.mean(np.isin(p.mode, ['travel', 'lift', 'lower']))), filament_planned_mm=float(np.abs(np.diff(pe))[k].sum()), filament_moved_mm=float(np.abs(np.diff(R.e))[k].sum()), path_error_mm=float(R.off[tr].max()) if tr.any() else 0)
    L = []
    for a in np.unique(W['layer']): w = W[W['layer'] == a]; i = ok & (R.layer == a) & dep; L.append(dict(layer=int(a), start_s=float(w['tau'][0]), time_error_ms=float(1e3 * te[i].mean()), filament_error_mm=float((w['act'] - w['ref']).sum())))
    M['layers'] = L; t1, t2 = L[0]['time_error_ms'], L[-1]['time_error_ms']; M['drift_ms'] = float(np.polyfit(R.t[dep], te[dep], 1)[0] * p.duration * 1e3) if len(L) else t2 - t1
    pd = np.linalg.norm(p.xyz - p.xyz[0], axis=1); tj = p.t[np.flatnonzero(pd > 1e-6)[0] - 1]; x0 = R.x[(R.t > tj - .2) & (R.t < tj - .06)].mean(axis=0); rd = np.linalg.norm(R.x - x0, axis=1)
    def at(s): i = np.flatnonzero((rd > s) & (R.t > tj - .05))[0]; j = np.flatnonzero(pd > s)[0]; return float(1e3 * (R.t[i] - p.t[j - 1] - (s - pd[j - 1]) / (pd[j] - pd[j - 1]) * (p.t[j] - p.t[j - 1])))
    M['start_offset_robot_ms'] = at(.5); M['start_onset_robot_ms'] = at(.05); k = np.flatnonzero(np.abs(p.e) > 1 / SPM); M['start_offset_extruder_ms'] = float(1e3 * (np.interp(1 / SPM, R.ste[:200] * np.sign(p.e[k[0]]), R.st[:200]) - np.interp(1 / SPM, np.abs(p.e[:k[0] + 1]), p.t[:k[0] + 1])))
    s = R.rec['step_t'] - R.rec['step_arrival']; M['steps_arrive_before_execution_ms'] = dict(min=float(1e3 * s.min()), median=float(1e3 * np.median(s)), max=float(1e3 * s.max())); M['klipper_schedule_error_ms'] = float(1e3 * R.ev['late'])
    C = CRITERIA; M['checks'] = {'placement error, 95 % of the path': [M['placement_mm']['p95'], C['placement_mm']], 'largest placement error': [M['placement_mm']['max'], C['placement_mm']], 'distance from the path while depositing': [M['path_error_mm']['max_deposit'], C['path_error_mm']], 'local flow, 95 % of 1 mm pieces': [M['local_flow_percent']['all']['p95'], C['local_flow_percent']],
                                 'cumulative filament error': [abs(M['cumulative_filament_error']['final_percent']), C['cumulative_percent']], 'final filament error': [abs(M['final_filament_error_mm']), C['final_filament_mm']], 'start, robot': [abs(M['start_offset_robot_ms']), C['start_ms']], 'start, extruder': [abs(M['start_offset_extruder_ms']), C['start_ms']]}
    return M


if __name__ == '__main__':
    for d in sys.argv[1:]: print(json.dumps({k: v for k, v in metrics(Run(d)).items() if k != 'layers'}, indent=1))
