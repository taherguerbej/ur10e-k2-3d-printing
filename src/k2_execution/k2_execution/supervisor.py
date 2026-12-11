"""Execution supervisor: one state machine that starts, watches and stops the UR10e and the K2 head together.

NOT a safety controller. It is ordinary software on an ordinary PC. Personnel and machine safety must come from the robot's safety
system, the hardware supply cut-off and the independent heater limiter (docs/staged_validation_protocol.md).

tick() is called at about 100 Hz. It does not block, except for about 0.1 to 0.3 s while arming, before anything moves. Strategy S2: planned synchronisation, monitored, with a coordinated stop."""
import gc
import time
from dataclasses import dataclass
from enum import Enum

import numpy as np

from .interfaces import Event, now

# Python's full garbage collection stops every thread of this process. With the samples recorded during a long print it took 60 to over 100 ms
# (cube benchmark, 2026-12-11: 'no joint states for 100 ms' at 281 s although the driver had sent every message). While the machines move,
# only young objects are collected, once a second; the length of every collection is measured.
GC = dict(t=0.0, longest=0.0, on=False)


def _gc_watch(phase, info):
    if phase == 'start': GC['t'] = time.perf_counter()
    elif GC['on']: GC['longest'] = max(GC['longest'], time.perf_counter() - GC['t'])


gc.callbacks.append(_gc_watch)


class State(str, Enum):
    IDLE = 'IDLE'; PREPARING = 'PREPARING'; WAITING_FOR_READINESS = 'WAITING_FOR_READINESS'; ARMED = 'ARMED'
    PRINTING = 'PRINTING'; COMPLETED = 'COMPLETED'; ABORTING = 'ABORTING'; FAULT = 'FAULT'


S = State
ALLOWED = {S.IDLE: {S.PREPARING}, S.PREPARING: {S.WAITING_FOR_READINESS, S.ABORTING}, S.WAITING_FOR_READINESS: {S.ARMED, S.ABORTING}, S.ARMED: {S.PRINTING, S.ABORTING},
           S.PRINTING: {S.COMPLETED, S.ABORTING}, S.ABORTING: {S.FAULT, S.IDLE}, S.COMPLETED: {S.IDLE, S.PREPARING}, S.FAULT: {S.IDLE}}


@dataclass
class Limits:
    """Every number is explained in docs/supervisor_architecture.md."""
    lead: float = 3.0                 # time between arming and motion: the trajectory must be accepted and Klipper's queue filled [s]
    verify: float = 0.25              # both machines must be confirmed this long before motion [s]
    robot_lag: float = 0.0336         # constant following delay of the arm; measured on URSim, to be measured on the real robot [s]
    temp_band: float = 3.0            # readiness: within this of the target ... [degC]
    temp_settle: float = 2.0          # ... for this long [s]
    temp_low: float = 10.0            # abort when the nozzle is this much below the target [degC]
    temp_high: float = 15.0
    ready_timeout: float = 600.0
    robot_stale: float = 0.10         # no joint state for this long [s]
    extruder_stale: float = 0.40      # no answer from Klipper for this long [s]
    tick_gap: float = 0.04            # the supervisor itself paused this long: for 50 ms the age limits are raised by the pause, while the queued messages are read [s]
    self_late: float = 0.25           # the supervisor itself paused this long: it could not watch, so the print stops [s]
    scaling: float = 0.99             # any speed scaling below this ends the run
    path_lag: float = 0.60            # along-path distance between tool and plan [mm] (about 1.3 bead widths)
    off_path: float = 0.60            # distance from the planned path [mm]
    reserve: float = 0.30             # G-code accepted by Klipper must stay this far ahead of the motion [s]
    schedule: float = 0.005           # difference between Klipper's schedule and the plan [s]
    clock: float = 0.005              # uncorrected difference between the two clocks [s]
    offset: float = 0.008             # averaged time error of the tool while it moves (8 ms x 25 mm/s = 0.2 mm) [s]
    offset_average: float = 0.5       # averaging time constant [s]
    confirm: float = 0.03             # a distance error must last this long [s]
    retreat: float = 10.0             # lift after a stop, if the robot is healthy [mm]
    stop_timeout: float = 5.0         # after this long without evidence a stop is reported as not confirmed [s]
    settle: float = 0.10              # the arm must be still for this long, in fresh joint states, to count as stopped [s]
    cancel_again: float = 0.5         # a refused cancel request is repeated after this time [s]
    heater_off: float = 2.0           # before the start: if Klipper has not confirmed heater-off by then, its emergency stop is used [s]
    finish: float = 20.0              # after the last move: time for the end of the program and for the heater-off confirmation [s]


@dataclass
class Sample:
    t: float; plan_t: float; robot_t: float; lag_mm: float; off_mm: float; scaling: float; temperature: float; e_plan: float; clock: float = 0.0


class Tracker:
    """Where on the plan is the tool? Nearest plan point near the expected time; on a rest the point closest to the expected time."""
    def __init__(self, plan, chain): self.p, self.c, self.last = plan, chain, 0.0
    def __call__(self, q, expected, dt):
        p = self.p; x = self.c.tcp_mm(q[None])[0]; lo = min(self.last, expected) - .05; hi = max(min(self.last + 1.5 * dt + .05, self.last + 1.0), self.last + .05); hi = min(max(hi, lo + .02), expected + .2)
        i, j = np.searchsorted(p.t, [lo, hi]); i = max(0, i - 1); j = min(len(p.t), max(j + 1, i + 2)); A, B = p.xyz[i:j - 1], p.xyz[i + 1:j]; d = B - A; n = (d * d).sum(1)
        u = np.clip(((x - A) * d).sum(1) / np.where(n > 1e-12, n, 1), 0, 1); r = np.linalg.norm(A + u[:, None] * d - x, axis=1); t = p.t[i:j - 1] + u * (p.t[i + 1:j] - p.t[i:j - 1])
        rest = n <= 1e-12; t[rest] = np.clip(expected, p.t[i:j - 1][rest], p.t[i + 1:j][rest]); near = r < r.min() + .02; k = np.flatnonzero(near)[np.argmin(np.abs(t[near] - expected))]
        self.last = float(t[k]); return self.last, float(r[k]), x


class Supervisor:
    def __init__(self, robot, extruder, limits=None, clock=now, log=None):
        self.robot, self.ext, self.lim, self.clock, self.log = robot, extruder, limits or Limits(), clock, log or (lambda e: None)
        self.state, self.events, self.samples, self.plan, self.fault = S.IDLE, [], [], None, None; self.autostart = False; self.go_ = False; self.keep = True; self.quiet = False; self.gap_longest = 0.0; self.gc_young = 0.0; self.t_read = None; self.slack = 0.0; self.slack_end = -1.0
        self.verified = self.heating = self.controlled = self.killed = False; self.finishing = None; self.evidence = {}

    # ---- records
    def event(self, kind, text='', **d): e = Event(self.clock(), kind, text, d); self.events.append(e); self.log(e); return e
    def to(self, s):
        if s not in ALLOWED[self.state]: raise RuntimeError(f'transition {self.state.value} -> {s.value} is not allowed')
        self.event('state', s.value, previous=self.state.value); self.state = s; self.since = self.clock()
        if s == S.ARMED: self._quiet(True)
        elif s in (S.COMPLETED, S.FAULT, S.IDLE): self._quiet(False)

    def _quiet(self, on):
        """No full garbage collection while the machines move (see GC above). The full collection runs here, before the start time is fixed."""
        if on:
            gc.collect(); gc.freeze(); gc.disable(); GC.update(on=True, longest=0.0); self.quiet = True; self.gap_longest = 0.0; self.gc_young = self.clock()
        elif self.quiet:
            self.quiet = GC['on'] = False; gc.unfreeze(); gc.enable(); self.event('pauses', '', longest_collection_ms=1e3 * GC['longest'], longest_cycle_gap_ms=1e3 * self.gap_longest)

    # ---- operator commands
    def load(self, plan):
        if self.state not in (S.IDLE, S.COMPLETED): raise RuntimeError(f'cannot load a plan in {self.state.value}')
        self.plan = plan; self.event('plan', plan.meta['name'], sha256=plan.meta['gcode_sha256'], duration_s=plan.duration)
    def prepare(self, autostart=False):
        if self.plan is None: raise RuntimeError('no plan loaded')
        self.autostart, self.go_, self.fault, self.samples, self.warm = autostart, False, None, [], None
        self.verified = self.heating = False; self.finishing = None; self.evidence = {}
        self.to(S.PREPARING); self.robot.prepare(self.plan)          # the robot side checks the path first; the heater follows in _tick
    def start(self):
        if self.state != S.WAITING_FOR_READINESS: raise RuntimeError(f'start is only possible in WAITING_FOR_READINESS, not in {self.state.value}')
        self.go_ = True
    def stop(self):
        """Operator's normal stop. While printing: both machines end together at the next planned standstill and the heater stays on.
        Before the start: the preparation is cancelled and the heater goes off; IDLE follows when both machines have confirmed it."""
        if self.state in (S.PREPARING, S.WAITING_FOR_READINESS): self.event('stop', 'before start'); self._halt(kill=False, final=S.IDLE); return None
        if self.state != S.PRINTING: raise RuntimeError(f'nothing to stop in {self.state.value}')
        fed = self.ext.status().fed + 2 * getattr(self.ext, 'block', .1); r = self.plan.rests(); r = r[r >= fed]; self.stop_at = float(r[0]) if len(r) else self.plan.duration
        self.ext.feed_until(self.stop_at); self.event('stop', f'controlled stop at plan time {self.stop_at:.3f} s', wait_s=self.stop_at - (self.clock() - self.t0)); return self.stop_at
    def abort(self, code='OPERATOR', text='operator'):
        if self.state in (S.PREPARING, S.WAITING_FOR_READINESS, S.ARMED, S.PRINTING): self._abort(code, text)
    def reset(self):
        """Explicit recovery. Each machine must confirm that it is healthy; nothing is restarted automatically."""
        if self.state != S.FAULT: raise RuntimeError(f'reset is only possible in FAULT, not in {self.state.value}')
        why = [x for x in (self.robot.reset(), self.ext.reset()) if x]
        self.event('reset', '; '.join(why) or 'both machines healthy')
        if not why: self.to(S.IDLE)
        return why

    # ---- the stop: the extruder first, because it has the longer tail
    def _abort(self, code, text):
        t = self.clock(); self.fault = dict(code=code, text=text, t=t, plan_t=t - self.t0 if self.state == S.PRINTING else None); self.event('fault', f'{code}: {text}', code=code)
        self._halt(kill=self.state in (S.ARMED, S.PRINTING), final=S.FAULT)

    def _halt(self, kill, final, controlled=False):
        """Ask both machines to stop. kill: Klipper's emergency stop; otherwise only the heater goes off (nothing is queued before the start).
        evidence: what was asked, what was acknowledged, and what was then SEEN in fresh feedback. A machine that is not seen stays `unknown`."""
        was_moving = self.state == S.PRINTING; self.to(S.ABORTING); self.final, self.killed, self.controlled = final, kill, controlled; self.may_lift = was_moving; self.still_from = None; self.again = self.clock(); m = lambda: dict(requested=None, acknowledged=None, result='', observed_stop=None, feedback_age_s=None, outcome='unknown')     # noqa: E731
        R = self.evidence = dict(robot=m(), extruder=m()); a = R['extruder']['requested'] = self.clock(); e = ''
        if kill: e = self.ext.kill()
        elif not controlled: e = self.ext.heater_off()
        b = R['robot']['requested'] = self.clock(); self.robot.cancel(); self.event('abort sent' if kill else 'controlled stop sent' if controlled else 'cancel sent', e or '', extruder_s=b - a, robot_s=self.clock() - b)

    # ---- checks
    def ready(self, r, x):
        """Reasons why the print cannot start yet."""
        L, w, T = self.lim, [], self.plan.meta['temperature_c']
        if r.age > L.robot_stale: w.append('robot: no joint states')
        if not r.safety_normal: w.append(f'robot: {r.text}')
        if not r.program_running: w.append('robot: External Control is not running')
        if r.speed_scaling < L.scaling: w.append(f'robot: speed scaling {100 * r.speed_scaling:.0f} % (needs 100 %)')
        if r.q is None or np.abs(r.q - self.plan.q[0]).max() > 2e-3: w.append('robot: not at the start pose')
        if x.state != 'ready' or x.age > L.extruder_stale: w.append(f'extruder: {x.state} ({x.text})')
        if x.stall_line: w.append('extruder: motor fault line active')
        if not x.filament: w.append('extruder: no filament')
        if x.error: w.append(f'extruder: {x.error}')
        ok = x.target == T and abs(x.temperature - T) <= L.temp_band
        self.warm = (self.warm or self.clock()) if ok else None
        if not ok: w.append(f'extruder: {x.temperature:.1f} of {T:.0f} degC')
        elif self.clock() - self.warm < L.temp_settle: w.append('extruder: temperature settling')
        return w

    def machine_fault(self, r, x, stale=None, slack=0.0, hot=True):
        """slack: the supervisor itself has just paused for this long; messages that arrived meanwhile are still queued. The age limits grow by
        the pause only, so lost data are still found, at most one pause later."""
        L, T = self.lim, self.plan.meta['temperature_c']
        if not r.safety_normal: return 'ROBOT_SAFETY', r.text
        if not r.program_running: return 'ROBOT_PROGRAM_STOPPED', 'External Control is not running'
        if r.age > (stale or L.robot_stale) + slack: return 'ROBOT_COMMUNICATION', f'no joint states for {1e3 * r.age:.0f} ms'
        if x.state in ('shutdown', 'error', 'startup'): return 'EXTRUDER_SHUTDOWN', x.text
        if x.state == 'disconnected' or x.age > L.extruder_stale + slack: return 'EXTRUDER_COMMUNICATION', f'no answer from Klipper for {1e3 * x.age:.0f} ms'
        if x.board_silent: return 'EXTRUDER_BOARD_LINK', 'Klipper received nothing from the K2 board for a whole second'
        if x.stall_line: return 'EXTRUDER_MOTOR_FAULT', 'fault line PB12 of the motor controller'
        if not x.filament: return 'FILAMENT_RUNOUT', 'filament sensor PA11'
        if x.error: return 'EXTRUDER_GCODE', x.error
        if hot and x.temperature < T - L.temp_low: return 'TEMPERATURE_LOW', f'{x.temperature:.1f} degC, target {T:.0f}'
        if x.temperature > T + L.temp_high: return 'TEMPERATURE_HIGH', f'{x.temperature:.1f} degC, target {T:.0f}'
        if x.stalls > self.stalls0: return 'EXTRUDER_UNDERRUN', 'Klipper ran out of motion and paused'
        if abs(x.late) > L.schedule: return 'EXTRUDER_SCHEDULE', f'Klipper is scheduled {1e3 * x.late:+.1f} ms from the plan'
        if abs(x.drift - x.trimmed) > L.clock: return 'CLOCK', f'clocks of robot and extruder differ by {1e3 * (x.drift - x.trimmed):+.1f} ms'
        return None

    # ---- the cycle
    def tick(self):
        t, L, s = self.clock(), self.lim, self.state
        if self.quiet and t - self.gc_young > 1.0: gc.collect(1); self.gc_young = t
        if s in (S.IDLE, S.COMPLETED, S.FAULT): self.t_read = None; return s
        try:
            return self._tick(t, L, s)
        except Exception as e:                                                                  # an error must not leave the machines running
            if self.state == S.ABORTING: raise
            self._abort('SUPERVISOR_ERROR', f'{type(e).__name__}: {e}'); return self.state

    def _tick(self, t, L, s):
        r, x = self.robot.status(), self.ext.status()
        tr = self.clock(); gap = tr - (self.t_read if self.t_read is not None else tr); self.t_read = tr       # time between two readings: did this process pause?
        if gap > L.tick_gap: self.slack, self.slack_end = gap, tr + .05
        slack = self.slack if tr <= self.slack_end else 0.0
        if s == S.PRINTING and self.quiet: self.gap_longest = max(self.gap_longest, gap)
        if s == S.PREPARING:
            if not self.heating:                                     # no heat before the path has been checked
                if v := self.robot.validated(): self._abort('PREPARATION', v)
                elif v == '':
                    v = self.robot.validation; self.event('path checked' if v.get('checked') else 'path not checked', '', **v); self.heating = True; self.ext.prepare(self.plan)
                return self.state
            a, b = self.robot.prepared(), self.ext.prepared()
            if a or b: self._abort('PREPARATION', a or b)
            elif a == '' and b == '': self.event('prepared', '', robot_s=t - self.since); self.to(S.WAITING_FOR_READINESS)
        elif s == S.WAITING_FOR_READINESS:
            self.missing = self.ready(r, x)
            if x.state in ('shutdown', 'error'): self._abort('EXTRUDER_SHUTDOWN', x.text)
            elif t - self.since > L.ready_timeout: self._abort('NOT_READY', '; '.join(self.missing))
            elif not self.missing and (self.autostart or self.go_): self._arm(x)
        elif s == S.ARMED: self._armed(t, r, x)
        elif s == S.PRINTING: self._printing(t, r, x, gap, slack)
        elif s == S.ABORTING: self._aborting(t, r, x)
        return self.state

    def _arm(self, x):
        self.verified = False; self.stop_at = None; self.bad = None; self.mean = self.seen = 0.0; self.stalls0 = x.stalls; self.tr = Tracker(self.plan, self.robot.chain); self.t_last = None
        self.ext.follow = self.robot.clock_offset; self.rc0 = self.robot.clock_offset(); self.to(S.ARMED); self.t0 = self.ext.start(self.plan, self.lim.lead); self.ext.stream(); self.robot.start(self.plan, self.t0 - self.lim.robot_lag); self.goal_id = self.robot.status().goal_id
        self.event('armed', '', t0=self.t0, lead_s=self.t0 - self.clock())

    def _armed(self, t, r, x):
        # handing over 40,000 points blocks this process for 0.1 to 0.2 s: nothing moves yet, so old feedback is tolerated until the final confirmation
        if f := self.machine_fault(r, x, None if t >= self.t0 - self.lim.verify else 1.0): return self._abort(*f)
        if r.goal in ('rejected', 'aborted', 'canceled'): return self._abort('ROBOT_START', f'trajectory {r.goal}: {r.text}')
        if t < self.t0 - self.lim.verify: return
        if not self.verified:                                        # for this run only: _arm() clears it, the goal must be the one sent there, and Klipper's `checked` starts at 0
            miss = ([] if r.goal == 'accepted' and r.goal_id == self.goal_id else [f'robot has not accepted the trajectory ({r.goal})']) + ([] if x.checked > .1 else ['Klipper has not confirmed the first moves'])
            if miss: return self._abort('START_NOT_CONFIRMED', '; '.join(miss))
            self.verified = True; self.event('start confirmed', '', klipper_checked_s=x.checked, klipper_late_ms=1e3 * x.late, buffered_s=x.ahead)
        if t >= self.t0: self.to(S.PRINTING)

    def _printing(self, t, r, x, gap=0.0, slack=0.0):
        L, pt = self.lim, t - self.t0
        if gap > L.self_late: return self._abort('SUPERVISOR_LATE', f'the supervisor itself did not run for {1e3 * gap:.0f} ms')
        if r.goal == 'succeeded' and pt > self.plan.duration - .05 and self.stop_at is None:
            if x.fed < self.plan.duration - 1e-6 or x.error: return self._abort('EXTRUDER_GCODE', x.error or f'only {x.fed:.2f} s of the program were accepted')
            if pt > self.plan.duration + .1: self._finish(t, r, x, slack)
            return
        if self.stop_at is not None and pt >= self.stop_at + L.robot_lag: return self._controlled(t)
        f = self.machine_fault(r, x, slack=slack)
        if not f and self.stop_at is None and x.fed < min(pt + L.reserve, self.plan.duration - 1e-6): f = ('EXTRUDER_UNDERRUN', f'only {x.fed - pt:.2f} s of G-code left in Klipper')
        if not f and r.goal in ('rejected', 'aborted', 'canceled', 'succeeded') and pt < self.plan.duration - .05: f = ('ROBOT_TRAJECTORY', f'trajectory {r.goal}: {r.text}')
        if not f and r.speed_scaling < L.scaling: f = ('ROBOT_SPEED_SCALING', f'{100 * r.speed_scaling:.0f} %')
        if r.q is not None and (self.t_last is None or r.t > self.t_last):
            adv = self.robot.clock_offset() - self.rc0               # the trajectory is paced by the robot-side clock, which gains or loses against the host clock
            exp = min(max(r.t - self.t0 + adv, 0.0), self.plan.duration); dt = .01 if self.t_last is None else r.t - self.t_last; self.t_last = r.t       # t0 already contains the lag
            tt, off, _ = self.tr(r.q, exp, dt); lag = float(np.interp(exp, self.plan.t, self.plan.s) - np.interp(tt, self.plan.t, self.plan.s))
            if self.keep: self.samples.append(Sample(r.t, exp, tt, lag, off, r.speed_scaling, x.temperature, float(np.interp(exp, self.plan.t, self.plan.e)), adv))
            g = ('SYNC_ROBOT_LATE' if lag > 0 else 'SYNC_ROBOT_EARLY', f'tool {abs(lag):.2f} mm {"behind" if lag > 0 else "ahead of"} the plan') if abs(lag) > L.path_lag else ('ROBOT_OFF_PATH', f'{off:.2f} mm from the path') if off > L.off_path else None
            if np.interp(exp, self.plan.t, self.plan.v) > 5.0:
                self.seen += dt; w = min(1.0, dt / min(self.seen, L.offset_average)); self.mean += w * (exp - tt - self.mean)
                if not f and self.seen > .3 and abs(self.mean) > L.offset: f = ('SYNC_OFFSET', f'tool {1e3 * self.mean:+.1f} ms behind the plan on average')
            if g and self.bad is None: self.bad = t
            if not g: self.bad = None
            if not f and g and t - self.bad >= L.confirm: f = g
        if f: self._abort(*f)

    def _finish(self, t, r, x, slack):
        """The last move is done. COMPLETED only when Klipper reports a heater target of zero, read after it has accepted the command."""
        L = self.lim
        if self.finishing is None: self.finishing = t; self.ext.finish(self.plan); self.event('finishing', ''); return None
        if f := self.machine_fault(r, x, slack=slack, hot=False): return self._abort(*f)
        if self._cold(x) and r.still and r.age < L.robot_stale:
            self.event('finished', x.off_error, heater_target_c=x.target, heater_off_confirmed_s=t - self.finishing, temperature_c=x.temperature); self.robot.record = False; return self.to(S.COMPLETED)
        if (x.off_error and not x.pending and x.heater_off is None) or t - self.finishing > L.finish: return self._abort('FINISH_NOT_CONFIRMED', x.off_error or f'Klipper does not confirm that the heater is off (target {x.target:.0f} degC)')

    @staticmethod
    def _cold(x): return x.heater_off is not None and not x.pending and x.t > x.heater_off and x.target == 0

    def _controlled(self, t):
        """Klipper has executed its last line and the robot stands on the same plan point."""
        self.event('controlled stop', '', plan_t=self.stop_at); self._halt(kill=False, final=S.IDLE, controlled=True)

    def _observe(self, t, r, x):
        """Only feedback that is fresh and younger than the request counts. A lost machine stays `unknown`, also after the time-out."""
        L, R, X = self.lim, self.evidence['robot'], self.evidence['extruder']; fresh = r.age < L.robot_stale and r.t > R['requested'] and r.heard > R['requested']
        R['result'] = r.cancel_result or R['result']; R['live_feedback'] = r.heard > R['requested']
        if R['acknowledged'] is None and r.cancel_acknowledged is not None: R['acknowledged'] = r.cancel_acknowledged
        if R['observed_stop'] is None:
            self.still_from = (self.still_from or t) if fresh and r.still and not r.pending else None
            if self.still_from and t - self.still_from >= L.settle and t - self.since > .3:
                R.update(observed_stop=t, feedback_age_s=r.age, outcome='stopped'); self.event('standstill', '', after_s=t - R['requested'], feedback_age_s=r.age)
            elif fresh: R['outcome'] = 'unknown' if r.still else 'moving'
            else: R['outcome'] = 'unknown'
            R['feedback_age_s'] = r.age
        if X['observed_stop'] is None:
            X['feedback_age_s'] = x.age; seen = x.age < L.extruder_stale and x.t > X['requested']
            if self.killed: ok, how = seen and x.state == 'shutdown' and not x.board_silent, 'Klipper is shut down' if not x.board_silent else 'Klipper is shut down, but the board does not answer'
            elif self.controlled: ok, how = seen and x.state == 'ready' and x.ahead < .01, 'program ended, heater stays on'
            else: ok, how = seen and self._cold(x), x.off_error or 'heater target 0'
            if seen and x.state == 'shutdown' and X['acknowledged'] is None: X['acknowledged'] = x.t
            if not self.killed and x.heater_off is not None and not self.controlled: X['acknowledged'] = x.heater_off
            if ok: X.update(acknowledged=X['acknowledged'] or x.t, observed_stop=t, outcome='stopped', result=how)
            elif seen and x.state == 'shutdown': X['result'] = how
        return R['outcome'] == X['outcome'] == 'stopped'

    def _aborting(self, t, r, x):
        L, dt, V = self.lim, t - self.since, self.evidence; done = self._observe(t, r, x); arm = V['robot']['outcome']; q = V.get('retreat')
        if arm != 'stopped' and r.cancel_result.startswith('rejected') and t - self.again > L.cancel_again and dt < L.stop_timeout: self.again = t; self.robot.cancel(); self.event('cancel repeated', r.cancel_result)
        if not self.killed and not self.controlled and V['extruder']['outcome'] != 'stopped' and dt > L.heater_off:
            self.killed = True; V['extruder'].update(requested=t, acknowledged=None); self.event('abort sent', self.ext.kill() or 'heater-off not confirmed: Klipper emergency stop', extruder_s=self.clock() - t, robot_s=0.0)
            if self.final == S.IDLE: self._unconfirmed(t, f'heater-off not confirmed within {L.heater_off:g} s ({x.off_error or f"target {x.target:.0f} degC"}): Klipper emergency stop')
        # the lift is a new movement with its own record: as soon as the arm was seen at rest, with a healthy arm. It does not wait for the extruder: a hot nozzle would stay in the part
        if q is None and L.retreat and self.may_lift and arm == 'stopped' and r.safety_normal and r.program_running and r.age < L.robot_stale and r.speed_scaling > .5:
            q = V['retreat'] = dict(requested=t, height_mm=L.retreat, ended=None, outcome='unknown', result='')
            try: self.t_done = t + self.robot.retreat(L.retreat) + .3; q['goal_id'] = self.robot.status().goal_id; self.event('retreat', f'{L.retreat:g} mm up'); return
            except Exception as e: q.update(outcome='not possible', result=f'{type(e).__name__}: {e}'); self.event('retreat', q['result'])                              # noqa: BLE001
        if q and q['outcome'] == 'unknown' and q['ended'] is None:
            mine = r.goal_id == q['goal_id']
            if t >= self.t_done and mine and r.goal == 'succeeded' and r.still and r.age < L.robot_stale: q.update(ended=t, outcome='done')
            elif mine and r.goal in ('rejected', 'aborted', 'canceled'): q.update(ended=t, outcome='failed', result=f'{r.goal} {r.text}'.strip())
            elif t < self.t_done + L.stop_timeout: return
            else: q.update(ended=t, result='no end of the movement was seen')
            self.event('retreat ended', q['outcome'])
        if not done and dt < L.stop_timeout: return
        ok = all(V[m]['outcome'] == 'stopped' for m in ('robot', 'extruder')); self.robot.record = False
        self.event('stopped' if ok else 'stop not confirmed', '', confirmed=ok, robot_still=bool(r.still and r.age < L.robot_stale), extruder=x.state, evidence={k: dict(v) for k, v in V.items()})
        if not ok and self.final == S.IDLE: self._unconfirmed(t, '; '.join(f'{m}: {V[m]["outcome"]} {V[m]["result"]}'.strip() for m in ('robot', 'extruder') if V[m]['outcome'] != 'stopped'))
        self.to(self.final)

    def _unconfirmed(self, t, text): self.fault = dict(code='STOP_NOT_CONFIRMED', text=text, t=t, plan_t=None); self.event('fault', f'STOP_NOT_CONFIRMED: {text}', code='STOP_NOT_CONFIRMED'); self.final = S.FAULT
