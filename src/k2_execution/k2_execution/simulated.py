"""Ideal machines in virtual time, for fast unit tests of the supervisor logic only. They prove nothing about the UR10e or Klipper.
Attributes can be changed at any time to inject a fault; `slow_...` delays an answer [s]."""
import numpy as np

from .interfaces import Extruder, ExtruderStatus, Robot, RobotStatus


class Clock:
    def __init__(self): self.t = 100.0
    def __call__(self): return self.t
    def advance(self, dt): self.t += dt


class SimRobot(Robot):
    """Follows the plan with speed factor `scaling`. prep = None: the preparation goes on; approach = True: it moves the arm."""
    gain = 0.0                                                       # clock of the robot side, relative error
    def __init__(self, clock, chain, lag=0.0336):
        self.c, self.chain, self.lag = clock, chain, lag; self.s = RobotStatus(goal='none'); self.t0 = None; self.frozen = None; self.offset = 0.0; self.x = 0.0; self.prep = ''; self.held = None; self.calls = []; self.upd = clock()
        self.valid = ''; self.approach = False; self.slow_cancel = 0.0; self.refuse_cancel = False; self.end_at = None; self.stopped = False; self.silent = False; self.validation = dict(checked=False, reason='ideal robot')
    def prepare(self, plan): self.p = plan; self.held = plan.q[0]; self.stopped = False; self.s.goal = 'none'; self.calls.append(('prepare', self.c()))
    def validated(self): return self.valid
    def prepared(self): return None if self.stopped else self.prep
    def _progress(self):
        dt = self.c() - self.upd; self.upd = self.c()
        if self.t0 is not None and self.c() > self.t0 + self.lag + self.offset: self.x += min(dt, self.c() - self.t0 - self.lag - self.offset) * self.s.speed_scaling * (1 + self.gain)
        if self.end_at is not None and self.c() >= self.end_at: self._ended()
    def _ended(self):
        if self.t0 is not None: self.held = np.array([np.interp(self.x, self.p.t, self.p.q[:, j]) for j in range(6)])
        self.t0 = self.end_at = None; self.approach = False; self.stopped = True; self.s.cancel_acknowledged = self.c(); self.s.cancel_result = 'accepted'
        if self.s.goal in ('sent', 'accepted'): self.s.goal = 'canceled'
    def status(self):
        self._progress(); s = RobotStatus(**self.s.__dict__); moving = self.t0 is not None and s.goal == 'accepted'
        if moving and self.x >= self.p.duration: self.s.goal = s.goal = 'succeeded'; self.held = self.p.q[-1]; self.t0 = None; moving = False
        s.q = np.array([np.interp(self.x, self.p.t, self.p.q[:, j]) for j in range(6)]) if moving else self.held; s.still = not (moving or self.approach)
        s.pending = moving or self.approach or self.end_at is not None or (self.prep is None and not self.stopped and self.held is not None)
        if self.frozen is None: self.s.t = s.t = self.c()
        s.age = self.c() - s.t; s.heard = 0.0 if self.silent else s.t; return s
    def start(self, plan, t0): self.t0, self.x, self.s.goal = t0, 0.0, 'accepted'; self.s.goal_id += 1; self.upd = self.c(); self.calls.append(('start', self.c()))
    def clock_offset(self): return self.gain * self.c()
    def cancel(self):
        self.calls.append(('cancel', self.c())); self.s.cancel_requested, self.s.cancel_acknowledged, self.s.cancel_result = self.c(), None, ''
        if self.refuse_cancel: self.s.cancel_result = 'rejected: test'
        elif self.slow_cancel: self.end_at = self.c() + self.slow_cancel
        else: self._ended()
    def retreat(self, mm): self.calls.append(('retreat', self.c())); self.s.goal_id += 1; self.s.goal = 'succeeded'; return 1.0
    def reset(self): return '' if self.s.safety_normal and self.s.program_running else 'operator needed'


class SimExtruder(Extruder):
    """stuck = True: temperature commands are no longer processed. confirms = False: Klipper never reports its first moves."""
    block = 0.1
    def __init__(self, clock):
        self.c = clock; self.s = ExtruderStatus(state='ready', temperature=25.0, filament=True); self.t0 = None; self.warm = 100.0; self.frozen = False; self.fed_stop = np.inf; self.calls = []; self.limit = np.inf; self.upd = clock(); self.broken = False; self.start_late = 0.0
        self.slow_prepare = self.slow_off = 0.0; self.stuck = False; self.confirms = True; self.todo = []                           # todo: [(time, what, target)]
    def prepare(self, plan): self.p = plan; self.calls.append(('prepare', self.c())); self.todo.append((self.c() + self.slow_prepare, 'on', plan.meta['temperature_c'])); self._work()
    def prepared(self): return None if self.s.pending else ''
    def _work(self):
        while self.todo and self.c() >= self.todo[0][0] and not (self.stuck or self.frozen):
            _, what, T = self.todo.pop(0); self.s.target = T
            if what == 'off': self.s.heater_off = self.c()
        self.s.pending = bool(self.todo)
    def status(self):
        dt = self.c() - self.upd; self.upd = self.c(); self._work()
        self.s.temperature += np.clip((0 if self.broken or self.s.state == 'shutdown' else self.s.target) - self.s.temperature, -self.warm * dt, self.warm * dt)
        if not self.frozen: self.s.t = self.c()
        if self.t0 is not None:
            self.s.fed = float(min(self.p.duration, self.c() - self.t0 + 1.0, self.fed_stop, self.limit)); self.s.late = self.start_late
            if self.confirms: self.s.checked = self.s.fed
        s = ExtruderStatus(**self.s.__dict__); s.age = self.c() - self.s.t; return s
    def start(self, plan, lead): self.t0 = self.c() + lead; self.s.fed = self.s.checked = 0.0; self.limit = np.inf; self.calls.append(('start', self.c())); return self.t0
    def stream(self): pass
    def feed_until(self, t): self.limit = t
    def heater_off(self): self.calls.append(('heater_off', self.c())); self.s.heater_off = None; self.todo.append((max([self.c() + self.slow_off] + [t for t, *_ in self.todo]), 'off', 0.0)); self._work()
    def kill(self):
        """As in Klipper: the shutdown cuts the heater and every step, but the reported target keeps its old value."""
        self.calls.append(('kill', self.c())); self.t0 = None; self.todo = []
        if not self.frozen: self.s.state = 'shutdown'
        return ''
    def finish(self, plan): self.calls.append(('finish', self.c())); self.s.heater_off = None; self.todo.append((self.c(), 'off', 0.0)); self._work()
    def reset(self): self.s.state = 'ready'; self.s.stall_line = False; self.s.target = 0.0; self.todo = []; return ''
