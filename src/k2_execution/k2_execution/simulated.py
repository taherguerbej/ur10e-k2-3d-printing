"""Ideal machines in virtual time, for fast unit tests of the supervisor logic only. They prove nothing about the UR10e or Klipper."""
import numpy as np

from .interfaces import Extruder, ExtruderStatus, Robot, RobotStatus


class Clock:
    def __init__(self): self.t = 100.0
    def __call__(self): return self.t
    def advance(self, dt): self.t += dt


class SimRobot(Robot):
    """Follows the plan with speed factor `scaling`; attributes can be changed at any time to inject a fault."""
    def __init__(self, clock, chain, lag=0.0336): self.c, self.chain, self.lag = clock, chain, lag; self.s = RobotStatus(goal='none'); self.t0 = None; self.frozen = None; self.offset = 0.0; self.x = 0.0; self.prep = ''; self.held = None; self.calls = []; self.upd = clock()
    def prepare(self, plan): self.p = plan; self.held = plan.q[0]
    def prepared(self): return self.prep
    def _progress(self):
        dt = self.c() - self.upd; self.upd = self.c()
        if self.t0 is not None and self.c() > self.t0 + self.lag + self.offset: self.x += min(dt, self.c() - self.t0 - self.lag - self.offset) * self.s.speed_scaling * (1 + self.gain)
    def status(self):
        self._progress(); s = RobotStatus(**self.s.__dict__); moving = self.t0 is not None and s.goal == 'accepted'
        if moving and self.x >= self.p.duration: self.s.goal = s.goal = 'succeeded'; self.held = self.p.q[-1]; self.t0 = None; moving = False
        s.q = np.array([np.interp(self.x, self.p.t, self.p.q[:, j]) for j in range(6)]) if moving else self.held; s.still = not moving
        if self.frozen is None: self.s.t = s.t = self.c()
        s.age = self.c() - s.t; return s
    def start(self, plan, t0): self.t0, self.x, self.s.goal = t0, 0.0, 'accepted'; self.upd = self.c(); self.calls.append(('start', self.c()))
    gain = 0.0                                                       # clock of the robot side, relative error
    def clock_offset(self): return self.gain * self.c()
    def cancel(self):
        if self.t0 is not None: self.held = np.array([np.interp(self.x, self.p.t, self.p.q[:, j]) for j in range(6)])
        self.t0 = None; self.s.goal = 'canceled' if self.s.goal == 'accepted' else self.s.goal; self.calls.append(('cancel', self.c()))
    def retreat(self, mm): self.calls.append(('retreat', self.c())); return 1.0
    def reset(self): return '' if self.s.safety_normal and self.s.program_running else 'operator needed'


class SimExtruder(Extruder):
    block = 0.1
    def __init__(self, clock): self.c = clock; self.s = ExtruderStatus(state='ready', temperature=25.0, filament=True); self.t0 = None; self.warm = 100.0; self.frozen = False; self.fed_stop = np.inf; self.calls = []; self.limit = np.inf; self.upd = clock(); self.broken = False; self.start_late = 0.0
    def prepare(self, plan): self.p = plan; self.s.target = plan.meta['temperature_c']
    def prepared(self): return ''
    def status(self):
        dt = self.c() - self.upd; self.upd = self.c()
        self.s.temperature += np.clip((0 if self.broken else self.s.target) - self.s.temperature, -self.warm * dt, self.warm * dt)
        if not self.frozen: self.s.t = self.c()
        if self.t0 is not None: self.s.fed = self.s.checked = float(min(self.p.duration, self.c() - self.t0 + 1.0, self.fed_stop, self.limit)); self.s.late = self.start_late
        s = ExtruderStatus(**self.s.__dict__); s.age = self.c() - self.s.t; return s
    def start(self, plan, lead): self.t0 = self.c() + lead; self.calls.append(('start', self.c())); return self.t0
    def stream(self): pass
    def feed_until(self, t): self.limit = t
    def kill(self): self.s.state = 'shutdown'; self.s.target = 0.0; self.t0 = None; self.calls.append(('kill', self.c())); return ''
    def finish(self, plan): self.s.target = 0.0; self.calls.append(('finish', self.c()))
    def reset(self): self.s.state = 'ready'; self.s.stall_line = False; return ''
