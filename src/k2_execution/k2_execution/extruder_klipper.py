"""Extruder interface to an unmodified Klipper host through its API server (Unix socket, klippy docs/API_Server.md).

Only documented endpoints: objects/query, gcode/script, gcode/subscribe_output, emergency_stop, gcode/firmware_restart, motion_report/dump_trapq.
Klipper answers objects/query on a 0.25 s cycle; messages (fault line, shutdown) arrive at once through gcode/subscribe_output.
Nothing here measures the motor: every position is what Klipper SCHEDULED. The only signal that comes back from the motor
controller is the fault line PB12 (gcode_button), whose meaning is not verified on hardware (blocker B3)."""
import json
import socket
import threading
import time

import numpy as np

from .interfaces import Attempt, Extruder, ExtruderStatus, now

OBJECTS = {'webhooks': ['state', 'state_message'], 'toolhead': ['print_time', 'estimated_print_time', 'stalls'], 'extruder': ['temperature', 'target', 'can_extrude', 'power'],
           'gcode_button e_motor_stall': ['state'], 'filament_switch_sensor toolhead_filament': ['filament_detected'], 'mcu': ['last_stats']}


class Api:
    """One connection. Klippy answers each request when it is done, so every thread uses its own connection."""
    def __init__(self, path, timeout=5.0):
        self.s = socket.socket(socket.AF_UNIX); self.s.settimeout(timeout); self.s.connect(path); self.buf = b''; self.n = 0
    def message(self, timeout):
        self.s.settimeout(timeout)
        while b'\x03' not in self.buf:
            r = self.s.recv(1 << 20)
            if not r: raise ConnectionError('klippy closed the socket')
            self.buf += r
        m, self.buf = self.buf.split(b'\x03', 1); return json.loads(m)
    def post(self, method, **params): self.n += 1; self.s.sendall(json.dumps(dict(id=self.n, method=method, params=params)).encode() + b'\x03')
    def call(self, method, timeout=5.0, **params): self.post(method, **params); return self.answer(timeout)
    def answer(self, timeout):
        """The answer to the newest request of this connection."""
        end = time.monotonic() + timeout
        while True:
            d = self.message(max(.001, end - time.monotonic()))
            if d.get('id') == self.n:
                if 'error' in d: raise RuntimeError(d['error'].get('message', str(d['error'])).splitlines()[0])
                return d['result']
    def close(self): self.s.close()


class KlipperExtruder(Extruder):
    def __init__(self, path, poll=0.05, block=0.10, use_start_pin=False, trim=True):
        self.path, self.poll, self.block, self.pin = path, poll, block, use_start_pin
        self.st, self.lock = ExtruderStatus(), threading.Lock(); self.t_status = 0.0; self.moves = []; self.polls = []; self.t0 = self.pt0 = None
        self.limit = np.inf; self.halt = threading.Event(); self.alive = True; self.err = None; self.plan = None; self.feeder = None; self.offset = 0.0; self.rate = None
        self.emergency = None; self.trim, self.follow, self.ref, self.trims = trim, None, None, [(0.0, 0.0)]; self.fault_line = False; self.messages = []; self.slip = 0.0; self.x0 = 0.0; self.link = {}; self.attempt = None; self.off = None
        for f in (self._poll, self._watch, self._listen): threading.Thread(target=f, daemon=True).start()

    # ---- monitoring
    def _poll(self):
        c = None
        while self.alive:
            try:
                c = c or Api(self.path, 1.0); r = c.call('objects/query', timeout=1.0, objects=OBJECTS); s, e = r['status'], r['eventtime']; th, ex = s.get('toolhead', {}), s.get('extruder', {})
                with self.lock:
                    self.t_status = now(); self.st.t = e; self.st.state = s['webhooks']['state']; self.st.text = s['webhooks']['state_message'].splitlines()[0]
                    if th:
                        self.offset = e - th['estimated_print_time']; self.st.stalls = th['stalls']; self.st.ahead = max(0.0, th['print_time'] - th['estimated_print_time'])
                        if self.ref is not None: self._clock(e)
                    self.st.temperature, self.st.target = ex.get('temperature', 0.0), ex.get('target', 0.0)
                    self.st.stall_line = s.get('gcode_button e_motor_stall', {}).get('state') == 'PRESSED'
                    self.st.filament = s.get('filament_switch_sensor toolhead_filament', {}).get('filament_detected', True)
                    m = s.get('mcu', {}).get('last_stats', {})
                    if m and m != self.link:                         # Klipper renews these numbers once per second; a healthy board always sends something in a second
                        self.st.board_silent = bool(self.link) and m.get('bytes_read') == self.link.get('bytes_read'); self.link = m
                    self.polls.append((self.t_status, self.st.temperature, self.st.target, self.st.ahead, self.st.fed, self.st.stalls, self.st.drift, self.st.trimmed, self.slip, self.st.rejected))
                if self.emergency is None: self.emergency = Api(self.path)          # opened in advance: the stop must not wait for a connection
            except Exception as x:                                   # noqa: BLE001  (socket gone, time-out, klippy restarting)
                if c: c.close()
                c = None; self.emergency = None
                with self.lock: self.st.text = f'no answer from klippy: {x}'
            time.sleep(self.poll)

    def _listen(self):
        while self.alive:
            try:
                a = Api(self.path); a.call('gcode/subscribe_output', response_template=dict(q='out'))
                while self.alive:
                    m = a.message(5.0).get('params', {}).get('response', '')
                    if m: self.messages.append((now(), m))
                    if m.startswith('!!') and 'PB12' in m: self.fault_line = True                  # latched until reset()
                    if 'Klipper state: Shutdown' in m:
                        with self.lock: self.st.state = 'shutdown'; self.st.text = 'Klipper reports shutdown'
            except socket.timeout: continue
            except Exception: time.sleep(.1)                         # noqa: BLE001

    def _watch(self):
        """Klipper reports each move with its exact time when it enters the motion queue, about 0.5 to 1 s before it is executed."""
        while self.alive:
            try:
                a = Api(self.path)
                for n in ('toolhead', 'extruder'): a.call('motion_report/dump_trapq', name=n, response_template=dict(q=n))
                while self.alive:
                    d = a.message(5.0)
                    if 'q' in d and d['params'].get('data'):
                        for m in d['params']['data']: self.moves.append((d['q'], m[0], m[1], m[2], m[3], m[4][0] - (self.x0 if d['q'] == 'toolhead' else 0.0), m[5][0]))
                        if d['q'] == 'toolhead': self._compare(d['params']['data'])
            except socket.timeout: continue
            except Exception: time.sleep(.1)                         # noqa: BLE001

    def _compare(self, data):
        p, pt0 = self.plan, self.pt0
        if p is None or pt0 is None: return
        m = np.array([(x[0], x[4][0] - self.x0) for x in data if x[0] >= pt0 - .3 and x[5][0]])
        if not len(m): return
        k = np.clip(np.searchsorted(p.s, m[:, 1] + 1e-6, 'right'), 1, len(p.s) - 1)                       # on a plateau of s this is its end: the move starts after the rest
        s0, s1 = p.s[k - 1], p.s[k]; due = p.t[k - 1] + (p.t[k] - p.t[k - 1]) * np.clip((m[:, 1] + 1e-6 - s0) / np.maximum(s1 - s0, 1e-9), 0, 1)
        with self.lock:
            # without the wanted clock correction: what remains is the error of the program itself
            e = m[:, 0] - pt0 - due + np.interp(due, *np.array(self.trims).T); self.slip = float(np.median(e)); self.st.late = max(self.st.late, float(e.max()), key=abs); self.st.checked = max(self.st.checked, float(due[-1]))

    def _clock(self, t):
        """Difference between the board's crystal and the robot-side clock since the start. The robot part is read directly. The board part comes
        from Klipper's clock estimate, which can jump by milliseconds when replies are delayed (seen with a loaded PC). A crystal drifts slowly, so a
        change faster than 200 ppm plus 0.1 ms of noise is not followed; it is counted in `rejected`."""
        b = self.offset - self.b0
        if self.b_last is not None:
            inc = b - self.b_last
            if abs(inc) > 2e-4 * (t - self.t_last) + 1e-4: self.st.rejected += inc; inc = 0.0
            self.b_clean += inc
        self.b_last, self.t_last = b, t; self.st.drift = self.b_clean + ((self.follow() - self.f0) if self.follow else 0.0)

    def status(self):
        with self.lock:
            s = ExtruderStatus(**self.st.__dict__); s.pending |= bool(self.attempt and not self.attempt.done.is_set()); s.age = now() - self.t_status; s.error = self.err or ''; s.stall_line |= self.fault_line
            if s.age > 1.0 and s.state != 'shutdown': s.state = 'disconnected'
            return s

    # ---- commands
    def prepare(self, plan):
        self.plan = plan; self.err = None; a = self.attempt = Attempt()
        with self.lock: self.st.heater_off = None; self.st.off_error = ''

        def run():
            c = Api(self.path)
            with a.lock: a.check(); c.post('gcode/script', script='\n'.join([*plan.meta['prepare'], f"M104 S{plan.meta['temperature_c']:g}"]))       # under the lock: a cancel comes before this or waits for its end
            c.answer(10.0); c.close()
        a.run(run, 'klipper')
    def prepared(self): return self.attempt.result

    def start(self, plan, lead=2.0):
        self.pt0 = None; self.plan, self.limit, self.err = plan, np.inf, None; self.halt = threading.Event(); self.fc = Api(self.path, 30.0)
        with self.lock: self.st.fed = self.st.checked = self.st.late = self.st.drift = self.st.trimmed = self.st.rejected = 0.0; self.ref = None; self.b_last = None; self.b_clean = 0.0; self.trims = [(0.0, 0.0)]
        # G4 reserves the lead. Klipper answers this script only when less than about 1 s is left, so it is sent without waiting;
        # the print time at which the dwell ends is already visible in the status.
        self.fc.post('gcode/script', script='\n'.join(['M83', 'G92 X0 E0'] + (['SET_PIN PIN=robot_start VALUE=1'] if self.pin else []) + [f'G4 P{1000 * lead:.3f}']))
        c = Api(self.path); end = time.monotonic() + 2.0
        while True:
            r = c.call('objects/query', objects=dict(toolhead=['print_time', 'estimated_print_time', 'position'])); th = r['status']['toolhead']; left = th['print_time'] - th['estimated_print_time']
            if left > lead - .05: break
            if time.monotonic() > end: raise TimeoutError('Klipper did not take the start command')
            time.sleep(.004)
        self.x0 = th['position'][0]                                  # G92 moves only the G-code origin: Klipper's motion queue goes on counting from the last print
        c.close(); self.offset = r['eventtime'] - th['estimated_print_time']; self.b0 = self.offset; self.b_last, self.t_last = 0.0, r['eventtime']; self.f0 = self.follow() if self.follow else 0.0; self.ref = self.b0 + self.f0; self.pt0 = th['print_time']; self.t0 = r['eventtime'] + left                    # print time -> host clock through Klipper's clock synchronisation
        return self.t0
    def stream(self):
        self.feeder = threading.Thread(target=self._feed, args=(self.plan, self.halt, self.fc), daemon=True); self.feeder.start()

    def _feed(self, p, halt, fc):
        """gcode/script returns when Klipper has taken the block; it waits by itself while about 1 s of motion is queued. halt belongs to this run."""
        i, n = 0, len(p.lines)
        try:
            while i < n and not halt.is_set():
                j = int(np.searchsorted(p.line_t, p.line_t[i] + self.block, 'right')); j = min(max(j, i + 1), int(np.searchsorted(p.line_t, self.limit + 1e-6, 'right')))
                if j <= i: break
                b = self.rate(p, i, j) if self.rate else self._trimmed(p, i, j) if self.trim else p.lines[i:j]
                fc.call('gcode/script', script='\n'.join(b), timeout=30.0)
                with self.lock:
                    if self.halt is halt: self.st.fed = float(p.line_t[j - 1])
                i = j
        except Exception as x:                                       # noqa: BLE001
            if self.halt is halt: self.err = str(x)                  # an answer that belongs to an earlier run says nothing about this one
    def _trimmed(self, p, i, j):
        """The two machines run on different crystals. Their measured difference is corrected by a slightly different feedrate, at most 0.1 %."""
        x = [k for k in range(i, j) if p.lines[k].startswith('G1 X')]; T = sum(p.line_t[k] - (p.line_t[k - 1] if k else 0.0) for k in x); self.st.trimmed = done = self.trims[-1][1]
        c = float(np.clip(self.st.drift - done, -1e-3 * T, 1e-3 * T))
        if not x or abs(c) < 1e-7: return p.lines[i:j]
        self.trims.append((float(p.line_t[j - 1]), done + c)); f = 1 / (1 - c / T); out = list(p.lines[i:j])
        for k in x: a, b = out[k - i].rsplit(' F', 1); out[k - i] = f'{a} F{float(b) * f:.6f}'
        return out
    def feed_until(self, t_plan): self.limit = t_plan
    def kill(self):
        self.halt.set()
        if self.attempt: self.attempt.cancel()                       # a preparation that has not reached Klipper yet must not heat after the restart
        try: (self.emergency or Api(self.path, 1.0)).post('emergency_stop')                        # do not wait: a frozen Klipper must not delay the robot's stop. status() shows whether it worked
        except Exception as x: return str(x)                         # noqa: BLE001
        return ''
    def finish(self, plan): self._off(['M400', *plan.meta['finish']])
    def heater_off(self): self._off([])
    def _off(self, before):
        """Ends with `M104 S0`, sent on its own: a refused line of the program cannot keep the heater on. If a preparation is still at work in Klipper, its
        temperature command must come first, so this waits for its answer. The confirmation is the target in the status, read after `heater_off`."""
        p, o = self.attempt, Attempt(); self.off = o
        if p: p.cancel()
        with self.lock: self.st.heater_off = None; self.st.off_error = ''; self.st.pending = True

        def run():
            why = ''
            try:
                if p and not p.done.wait(12.0): raise TimeoutError('the preparation in Klipper does not end')
                c = Api(self.path)
                try:
                    if before: c.call('gcode/script', script='\n'.join(before), timeout=15.0)
                except Exception as x: why = f'end of the program: {x}'; c.close(); c = Api(self.path)       # noqa: BLE001
                c.call('gcode/script', script='M104 S0', timeout=5.0); t = now()
                with self.lock:
                    if self.off is o: self.st.heater_off = t
                c.call('gcode/script', script='M84', timeout=5.0); c.close()
            except Exception as x: why = f'{why}; heater off: {x}' if why else f'heater off: {x}'                                  # noqa: BLE001
            with self.lock:
                if self.off is o: self.st.pending = False; self.st.off_error = why
        o.run(run, 'klipper')
    def reset(self):
        """Recovery after a shutdown: FIRMWARE_RESTART, then Klipper must report ready by itself."""
        self.halt.set(); self.pt0 = None; self.fault_line = False; self.link = {}; self.st.board_silent = False
        if self.status().state == 'disconnected': return 'klippy does not answer: start the Klipper host first'
        if self.status().pending or (self.attempt and not self.attempt.done.is_set()): return 'an earlier temperature command has no answer yet'
        if self.status().state in ('shutdown', 'error'):
            try: c = Api(self.path); c.call('gcode/firmware_restart', timeout=20.0); c.close()
            except Exception: pass                                   # noqa: BLE001  (klippy drops its connections while restarting)
        end = time.monotonic() + 30; since = None
        while time.monotonic() < end:
            time.sleep(.2); s = self.status(); ok = s.state == 'ready' and s.age < .5; since = (since or time.monotonic()) if ok else None
            if since and time.monotonic() - since > 2.0:             # after a restart the first reports of the inputs arrive a moment after "ready"
                if s.stall_line: return 'the motor controller still reports a fault (PB12)'
                self.err = None; return ''
        return f'Klipper is not ready: {self.status().text}'
    def close(self): self.alive = False; self.halt.set()
