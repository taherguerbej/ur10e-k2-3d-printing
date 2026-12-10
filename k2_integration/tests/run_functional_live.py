#!/usr/bin/env python3
"""Functional validation, part 2 (real time): unmodified klippy against the VIRTUAL K2 board (tests/virtual_mcu.py).
Batch mode has no clock, no heater checks and no buffer limit; these tests do. No hardware. Takes about 6 minutes.
Usage: PYTHONPATH= run_functional_live.py KLIPPER_DIR KLIPPY_PYTHON OUT_DIR      (after run_functional_offline.py, same OUT_DIR)"""
import json, sys, threading, time
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'tests')]
import gcode_to_xe as G                                              # noqa: E402
from klipper_batch import SPM                                        # noqa: E402
from live_klippy import Session                                      # noqa: E402
from robot_guard import Guard                                        # noqa: E402

KL, PY, OUT = (Path(p).absolute() for p in sys.argv[1:4])
CH, RES = [], {}
S_ = lambda **k: Session(KL, PY, **k)                                                                              # noqa: E731
now = time.monotonic


def check(q, name, ok, info=''): CH.append(dict(question=q, check=name, ok=bool(ok), value=str(info))); print('PASS' if ok else 'FAIL', f'Q{q}', name, '|', info, flush=True)


class Feed(threading.Thread):
    """Streams lines in small blocks on its own connection; optional pacing: at most `horizon` s of plan ahead of execution."""
    def __init__(self, s, lines, times=None, horizon=None, block=5):
        super().__init__(daemon=True); self.c = s.client(); self.lines, self.times, self.h, self.b = lines, times, horizon, block
        self.halt = threading.Event(); self.hold = threading.Event(); self.t0 = None; self.sent = 0; self.error = None
    def run(self):
        try:
            for i in range(0, len(self.lines), self.b):
                while self.hold.is_set() and not self.halt.is_set(): time.sleep(.002)
                while self.h is not None and self.t0 and self.times[min(i + self.b, len(self.times)) - 1] > max(1.3, now() - self.t0 + self.h) and not self.halt.is_set(): time.sleep(.002)
                if self.halt.is_set(): return
                self.c.g('\n'.join(self.lines[i:i + self.b])); self.sent = i + self.b
        except Exception as e: self.error = repr(e)


def straight(T, v=30.0, r=0.0374182, dt=0.010):
    n = int(T / dt); return [f'G1 X{v * dt * (i + 1):.6f} E{v * dt * r:.9f} F{60 * v:g}' for i in range(n)], [dt * (i + 1) for i in range(n)]


def start(s, lines, **k):
    """Arm (pin edge, 1 s lead) and stream. t0 = host time of the first motion."""
    s.c.g('M83\nG92 X0 E0\nSET_PIN PIN=robot_start VALUE=0\nM400'); time.sleep(.3); s.c.g('SET_PIN PIN=robot_start VALUE=1\nG4 P1000')
    f = Feed(s, lines, **k); st = s.c.state()['toolhead']; f.t0 = s.mcu.to_mono(st['print_time'] * 120e6); f.start(); return f


def due(k, v=30.0, r=0.0374182, a=3000.0):
    """Time of step k of straight(): this stroke starts at full speed, so Klipper adds its ramp v/a (real programs are corrected for it)."""
    x = (np.asarray(k) + .5) / SPM / r; return np.where(x < v * v / 2 / a, np.sqrt(2 * x / a), x / v + v / 2 / a)


rate = lambda st, a, b: sum(g for t, _, g in st if a < t <= b) / SPM / (b - a)                                    # noqa: E731

# ---- L1/L2: the representative program, live, five starts
_, S, pre, run = G.build((ROOT / 'tests/data/representative.gcode').read_text())
Z = np.load(OUT / 'klipper_step_timeline.npz'); ref, rs = Z['step_time_s'], Z['step_sign']
body = [l for l in run[2:] if not l.startswith((';', 'SET_PIN', 'M104', 'M84', 'M400'))]
offs, diffs, leads, edges = [], [], [], []
for k in range(5):                                                   # fresh session each time: a second run would start at another fraction of a motor step
    with S_() as s:
        f = start(s, body); a = now(); f.join(); s.c.g('M400'); time.sleep(.6)
        st = s.mcu.steps(); on = [e for e in s.mcu.pin_events('PA8') if e[2]][-1]; t = np.array([x[0] for x in st])
        assert len(t) == len(ref) and (np.array([x[2] for x in st]) == rs).all(), (k, len(t), len(ref), f.error)
        offs.append(t[0] - on[0]); diffs.append(np.abs(t - on[0] - G.LEAD_S - ref).max()); leads.append(min(x[0] - x[1] for x in st)); edges.append(on[0] - a)
        stalls = s.c.state()['toolhead']['stalls']
        cmds = sum(1 for x in s.mcu.log if x[0] > on[0] and x[1] == 'queue_step') / S['t'][-1]
check(6, 'live: edge to first step, 5 starts', np.ptp(offs) < 1e-5, f'{np.mean(offs):.6f} s, spread {1e6 * np.ptp(offs):.2f} us')
check(1, 'live step times = batch step times for all 5 runs', max(diffs) < 1e-4, f'{len(ref)} steps, largest difference {1e6 * max(diffs):.1f} us')
check(8, 'live: every step arrives on the board before it is due', min(leads) > .05, f'at least {1e3 * min(leads):.0f} ms early, {stalls} stalls')
RES['live_program'] = dict(edge_to_first_step_s=offs, max_step_time_difference_s=diffs, min_arrival_lead_s=leads, command_to_edge_s=edges, queue_step_commands_per_s=cmds)
print(RES['live_program'])

# ---- L3: overrides during a run act late
lines, times = straight(9); long_, lt_ = straight(40)
RES['overrides'] = {}
for cmd, exp in (('M221 S50', .5), ('M220 S50', .5)):
    with S_() as s:
        f = start(s, lines, times=times); time.sleep(max(0, f.t0 + 3 - now())); c = s.client(); a = now(); c.g(cmd); acc = now(); time.sleep(4); f.halt.set(); st = s.mcu.steps()
        v0 = rate(st, f.t0 + 1, f.t0 + 2.5); g = np.arange(a, a + 3.5, .02); v = np.array([rate(st, x - .05, x + .05) for x in g]); i = np.argmax(v < v0 * .75)
        RES['overrides'][cmd] = dict(accepted_after_s=acc - a, acts_after_s=float(g[i] - a), rate_before=v0, rate_after=rate(st, a + 2.6, a + 3.4)); time.sleep(.2)
r = RES['overrides']; check(8, 'M220 and M221 reach the filament only after the buffered moves', all(x['acts_after_s'] > .7 and abs(x['rate_after'] / x['rate_before'] - .5) < .05 for x in r.values()), {k: f"{x['acts_after_s']:.2f} s" for k, x in r.items()})

# ---- L4: abort
RES['abort'] = {}


def abort(how, T=3.0, **k):
    with S_() as s:
        f = start(s, lines, times=times, **k); time.sleep(max(0, f.t0 + T - now())); c = s.client(); a = now()
        if how == 'stop feeding': f.halt.set()
        if how == 'emergency_stop': c.call('emergency_stop'); f.halt.set()
        if how == 'M112': c.g('M112')
        time.sleep(2.5); f.halt.set(); st = s.mcu.steps(); stop = s.mcu.stopped; end = min(stop[0] if stop else 9e99, st[-1][0]); late = [x for x in st if a < x[0] <= end]
        half = np.array([x[0] for x in st if x[0] < a]) - f.t0; dev = half - due(np.arange(len(half)))       # against the shared time law
        return dict(stops_after_s=max(0, end - a), filament_mm=sum(x[2] for x in late) / SPM, path_at_30_mm_s=30 * max(0, end - a), late_before_stop_ms=1e3 * float(dev[-200:].mean()), heater_off=bool(stop), mcu_stop=stop[1] if stop else None, stalls=None if stop else s.c.state()['toolhead']['stalls'])


for n in ('stop feeding', 'emergency_stop', 'M112'): RES['abort'][n] = abort(n); print(n, RES['abort'][n], flush=True)
for h in (1.0, 0.8, 0.6, 0.4, 0.25): RES['abort'][f'stop feeding, {h} s fed ahead'] = x = abort('stop feeding', horizon=h); print(h, x, flush=True)
# a late first block: the edge is out, the robot starts, the extruder does not
RES['late_first_block'] = {}
for d in (0.0, 0.3, 0.6, 0.9, 1.5):
    with S_() as s:
        s.c.g('M83\nG92 X0 E0\nSET_PIN PIN=robot_start VALUE=0\nM400'); time.sleep(.3); s.c.g('SET_PIN PIN=robot_start VALUE=1\nG4 P1000'); time.sleep(d)
        f = Feed(s, lines[:300]); f.t0 = 1; f.start(); f.join(); s.c.g('M400'); time.sleep(.4); on = [e for e in s.mcu.pin_events('PA8') if e[2]][-1][0]
        RES['late_first_block'][d] = 1e3 * (s.mcu.steps()[0][0] - on - G.LEAD_S - float(due(0)))
print('late first block', RES['late_first_block'], flush=True)
check(6, 'first G-code within 0.6 s of arming: start exact; 0.9 s or more: extruder late, no error reported', abs(RES['late_first_block'][.6]) < 1 and RES['late_first_block'][1.5] > 100, {k: f'{v:.1f} ms' for k, v in RES['late_first_block'].items()})
r = RES['abort']; check(8, 'stopping the G-code stream lets the buffer run out', r['stop feeding']['stops_after_s'] > .7, f"{r['stop feeding']['stops_after_s']:.2f} s, {r['stop feeding']['filament_mm']:.2f} mm filament")
check(8, 'emergency stop reaches the board at once and discards the queue', r['emergency_stop']['stops_after_s'] < .05, f"{1e3 * r['emergency_stop']['stops_after_s']:.1f} ms, heater off, board needs a restart")
check(8, 'M112 as G-code while streaming', r['M112']['stops_after_s'] < .2, f"{1e3 * r['M112']['stops_after_s']:.0f} ms")

# ---- L5: late G-code
with S_() as s:
    f = start(s, lines[:700], times=times[:700]); time.sleep(max(0, f.t0 + 2 - now())); f.hold.set(); time.sleep(2.0); f.hold.clear(); f.join(); s.c.g('M400'); time.sleep(.5)
    t = np.array([x[0] for x in s.mcu.steps()]); gap = np.diff(t).max(); i = np.argmax(np.diff(t)); shift = (t[-1] - f.t0) - 7.0
    RES['starvation'] = dict(feed_pause_s=2.0, gap_s=float(gap), permanent_delay_s=float(shift), stalls=s.c.state()['toolhead']['stalls'], state=s.c.state()['webhooks']['state'])
check(8, 'empty buffer: Klipper stops, resumes by itself and stays late without an error', shift > .5 and RES['starvation']['state'] == 'ready', f"2 s feed pause -> {gap:.2f} s stop, {shift:.2f} s late for the rest")

# ---- L6: motor fault line
with S_() as s:
    w = s.client(); w.s.sendall(json.dumps(dict(id=1, method='gcode/subscribe_output', params=dict(response_template={}))).encode() + b'\x03')
    f = start(s, lines[:600], times=times[:600]); time.sleep(max(0, f.t0 + 2 - now())); a = now()
    for b in (0b01, 0b10, 0b11): s.mcu.press(b); time.sleep(.15)
    f.join(); s.c.g('M400'); time.sleep(.3); tot = sum(x[2] for x in s.mcu.steps() if x[0] > a) / SPM; w.s.settimeout(1); msg = w.s.recv(1 << 20).decode(errors='replace'); st = s.c.state()['webhooks']['state']
check(8, 'motor fault line PB12: only a message, extrusion continues to the end', 'PB12' in msg and tot > 3.9 * 30 * .0374182 and st == 'ready', f'message received; {tot:.2f} mm extruded after the fault (rest of the program: {4 * 30 * .0374182:.2f} mm), state {st}'); RES['pb12'] = dict(filament_after_fault_mm=tot, message='PB12' in msg)

# ---- L7: link and host loss
with S_() as s:
    f = start(s, lines, times=times); time.sleep(max(0, f.t0 + 2 - now())); a = now(); s.kill(); time.sleep(1.5)
    st = s.mcu.steps(); n = [x for x in st if x[0] > a]; hp = [(e[0], e[2]) for e in s.mcu.pin_events('PB8')]; last = hp[-1]
    RES['host_killed'] = dict(extrudes_for_s=n[-1][0] - a if n else 0, filament_mm=sum(x[2] for x in n) / SPM, heater_last_scheduled_after_s=last[0] - a, heater_off_after_s=last[0] + 3.0 - a if last[1] else 0)
check(9, 'PC dies: queued steps still run, heater off by the 3 s firmware limit', RES['host_killed']['heater_off_after_s'] < 6.5, RES['host_killed'])
with S_() as s:
    s.mcu.vanish(); a = now()
    while s.c.state()['webhooks']['state'] == 'ready' and now() - a < 20: time.sleep(.05)
    RES['link_lost_detected_after_s'] = now() - a; m = s.c.state()['webhooks']['state_message'].splitlines()[0]
check(9, 'board stops answering: Klipper notices', RES['link_lost_detected_after_s'] < 10, f"{RES['link_lost_detected_after_s']:.1f} s, \"{m}\"")

# ---- L8: temperature
with S_(hot=False) as s:
    try: s.c.g('M83\nG92 X0 E0\nG1 X10 E0.4 F1200'); e = ''
    except RuntimeError as x: e = str(x).splitlines()[0]
    check(9, 'cold extrusion is refused', 'minimum temp' in e, e)
    a = now(); s.c.g('M104 S210'); b = now() - a; s.c.g('M109 S210'); h = now() - a; tq = [x[1] for x in s.mcu.temps[-30:]]
    check(9, 'M104 returns at once, M109 blocks until the temperature has settled', b < .5 and h > 20 and abs(np.mean(tq) - 210) < 3, f'M104 {b:.2f} s, M109 {h:.0f} s with the invented hotend, {np.mean(tq):.1f} degC'); RES['warm_up_s'] = h
    c2 = s.client(); t = Feed(s, ['M109 S230']); t.start(); time.sleep(.5); a = now()
    try: c2.g('M104 S0', timeout=3); bl = now() - a
    except Exception: bl = None
    check(9, 'a running M109 blocks every other G-code, also from a second client', bl is None, 'no answer within 3 s: use the emergency_stop request, or wait in the supervisor instead' if bl is None else f'{bl:.2f} s')
    a = now(); s.client().call('emergency_stop'); check(9, 'emergency_stop still works during M109', now() - a < .5, f'{1e3 * (now() - a):.0f} ms')
with S_() as s:                                                      # M104 S0 in the stream acts before the queued motion is finished
    f = start(s, lines[:300] + ['M104 S0'], times=times[:300] + [3]); f.join(); a = now(); left = f.t0 + 3 - a
    check(9, 'M104 acts when it is read, not when the motion before it is done', left > .7, f'{left:.2f} s early'); RES['m104_early_s'] = left
with S_() as s:
    f = start(s, long_, times=lt_); time.sleep(.5); s.mcu.heater_works = False; a = now()
    while s.mcu.stopped is None and s.c.state()['webhooks']['state'] == 'ready' and now() - a < 90: time.sleep(.1)
    m = s.c.state()['webhooks']['state_message'].splitlines()[0]; d = now() - a
    check(9, 'heater fails while printing: Klipper shuts down', 'not heating' in m, f'after {d:.0f} s at {s.mcu.temp:.0f} degC: "{m}"'); RES['heater_failure'] = dict(shutdown_after_s=d, temp=s.mcu.temp, stream_error=f.error, last_step_after_s=s.mcu.steps()[-1][0] - a, first_below_min_extrude_s=next(x[0] for x in s.mcu.temps if x[0] > a and x[1] < 180) - a); print(RES['heater_failure'])
for k in ('open', 'short'):
    with S_() as s:
        s.mcu.sensor = k; a = now()
        while s.mcu.stopped is None and now() - a < 10: time.sleep(.02)
        check(9, f'thermistor {k}: range check sent to the board trips', s.mcu.stopped and 'ADC' in s.mcu.stopped[1], f'{s.mcu.stopped[0] - a:.1f} s (check executed by the virtual board)' if s.mcu.stopped else 'no reaction')

# ---- L9: guard on synthetic RTDE samples, with the measured stop time of Klipper
t, X = S['t'], S['xyz']; E = np.cumsum(S['de']); stop = RES['abort']['emergency_stop']['stops_after_s']; RES['guard'] = {}
for name, te, f in (('nominal', 99, 1), ('speed slider to 50 %', 3.3, .5), ('slow ramp to 90 % without a scaling flag', 4.2, .9), ('protective stop', 6.0, 0), ('robot data lost', 3.3, 1)):
    g = Guard(t, X); hit = None; p = 0.0
    for k in range(int(t[-1] / .002)):
        a = k * .002; on = a >= te; p += .002 * (f if on else 1)
        if name == 'robot data lost' and on: r = g.poll(a)
        else:
            tcp = np.array([np.interp(p, t, X[:, j]) for j in range(3)]) + np.random.default_rng(k).normal(0, .005, 3)
            r = g.update(a, f if on and 'slider' in name else 1.0, 1.0, 1 if on and f == 0 else 2, 3 if on and f == 0 else 1, tcp)
        if r: hit = (a, r); break
    if hit:
        q = te + (hit[0] - te) * f; ex = np.interp(hit[0] + .004 + stop, t, E) - np.interp(min(q + (.004 + stop) * f, t[-1]), t, E)
        RES['guard'][name] = dict(detected_after_ms=1e3 * (hit[0] - te), reason=hit[1], excess_filament_mm=float(ex), excess_if_stream_is_only_stopped_mm=float(np.interp(hit[0] + RES['abort']['stop feeding']['stops_after_s'], t, E) - np.interp(q, t, E)))
    else: RES['guard'][name] = dict(detected_after_ms=None)
print(json.dumps(RES['guard'], indent=1)); r = RES['guard']
check(7, 'guard: no false alarm on the nominal run with 5 um noise', r['nominal']['detected_after_ms'] is None); check(7, 'guard: slider, unflagged slowdown, protective stop and data loss are all detected', all(v['detected_after_ms'] is not None for k, v in r.items() if k != 'nominal'), {k: f"{v['detected_after_ms']:.0f} ms" for k, v in r.items() if k != 'nominal'})
RES['checks'] = CH; RES['scope'] = 'real-time klippy, virtual board with the stock dictionary, invented hotend, synthetic robot samples; no hardware'
(OUT / 'live_checks.json').write_text(json.dumps(RES, indent=1, default=float) + '\n'); print(sum(c['ok'] for c in CH), 'of', len(CH), 'checks passed'); sys.exit(not all(c['ok'] for c in CH))
