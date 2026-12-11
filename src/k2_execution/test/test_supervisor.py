"""Logic of the supervisor, the planner's command rules and the tracker, in virtual time (no ROS graph, no Klipper, no robot)."""
import numpy as np
import pytest

from k2_execution import gcode_plan as G
from k2_execution.kinematics import Chain, urdf
from k2_execution.plan import Plan, make
from k2_execution.simulated import Clock, SimExtruder, SimRobot
from k2_execution.supervisor import ALLOWED, State, Supervisor

HEAD = 'M104 S210\nM109 S210\nG21\nG90\nM83\nG1 X100 Y100 Z5 F3000\n'
PART = HEAD + 'G1 Z0.3 F600\nG1 E0.8 F1200\nG1 X130 Y100 E1.1 F1200\nG1 X130 Y130 E1.1\nG1 E-0.8 F1200\nG1 Z0.7 F600\nG1 X100 Y130 F4800\nG1 Z0.3 F600\nG1 E0.8 F1200\nG1 X100 Y100 E1.1 F1800\nG1 E-0.8 F1200\nG1 Z10 F600\nM104 S0\n'
CH = Chain(urdf())
PLAN = make(PART, 'unit', chain=CH)


def rig(start=True):
    c = Clock(); r, x = SimRobot(c, CH), SimExtruder(c); s = Supervisor(r, x, clock=c); s.load(PLAN); s.prepare(autostart=start); return c, r, x, s


def run(c, s, until, limit=60.0, hook=lambda t: None):
    end = c() + limit
    while c() < end:
        s.tick()
        if s.state in until: return s.state
        hook(c() - getattr(s, 't0', 1e9)); c.advance(.01)
    raise AssertionError(f'still {s.state} after {limit} s')


def states(s): return [e.text for e in s.events if e.kind == 'state']


def test_nominal():
    c, r, x, s = rig(); assert run(c, s, (State.COMPLETED,)) == State.COMPLETED
    assert states(s) == ['PREPARING', 'WAITING_FOR_READINESS', 'ARMED', 'PRINTING', 'COMPLETED']
    assert x.calls[-1][0] == 'finish' and max(abs(a.lag_mm) for a in s.samples) < .05


def test_waits_for_temperature_and_operator():
    c, r, x, s = rig(start=False); x.warm = 20.0; [(s.tick(), c.advance(.01)) for _ in range(500)]
    assert s.state == State.WAITING_FOR_READINESS and any('degC' in m for m in s.missing)
    [(s.tick(), c.advance(.01)) for _ in range(1000)]; assert s.state == State.WAITING_FOR_READINESS and not s.missing
    s.start(); run(c, s, (State.PRINTING,))


@pytest.mark.parametrize('name,inject,code', [
    ('scaling 80 %', lambda r, x: setattr(r.s, 'speed_scaling', .8), 'ROBOT_SPEED_SCALING'),
    ('pause', lambda r, x: setattr(r.s, 'speed_scaling', 0.), 'ROBOT_SPEED_SCALING'),
    ('protective stop', lambda r, x: setattr(r.s, 'safety_normal', False), 'ROBOT_SAFETY'),
    ('program stopped', lambda r, x: setattr(r.s, 'program_running', False), 'ROBOT_PROGRAM_STOPPED'),
    ('robot silent', lambda r, x: setattr(r, 'frozen', True), 'ROBOT_COMMUNICATION'),
    ('klipper silent', lambda r, x: setattr(x, 'frozen', True), 'EXTRUDER_COMMUNICATION'),
    ('klipper shutdown', lambda r, x: setattr(x.s, 'state', 'shutdown'), 'EXTRUDER_SHUTDOWN'),
    ('PB12', lambda r, x: setattr(x.s, 'stall_line', True), 'EXTRUDER_MOTOR_FAULT'),
    ('board silent', lambda r, x: setattr(x.s, 'board_silent', True), 'EXTRUDER_BOARD_LINK'),
    ('runout', lambda r, x: setattr(x.s, 'filament', False), 'FILAMENT_RUNOUT'),
    ('heater', lambda r, x: setattr(x, 'broken', True), 'TEMPERATURE_LOW'),
    ('feed stops', lambda r, x: setattr(x, 'fed_stop', x.s.fed), 'EXTRUDER_UNDERRUN'),
    ('schedule slips', lambda r, x: setattr(x, 'start_late', .02), 'EXTRUDER_SCHEDULE'),
    ('trajectory aborted', lambda r, x: setattr(r.s, 'goal', 'aborted'), 'ROBOT_TRAJECTORY')])
def test_faults(name, inject, code):
    c, r, x, s = rig(); done = []
    run(c, s, (State.FAULT,), hook=lambda t: (done.append(1), inject(r, x)) if t > 1.0 and not done else None)
    assert s.fault['code'] == code and ('kill' in [k for k, _ in x.calls]) and ('cancel' in [k for k, _ in r.calls])
    assert s.fault['plan_t'] < 1.0 + {'TEMPERATURE_LOW': .3, 'EXTRUDER_COMMUNICATION': .45, 'EXTRUDER_UNDERRUN': .8}.get(code, .15)


@pytest.mark.parametrize('offset,state', [(0.004, State.COMPLETED), (-0.004, State.COMPLETED), (0.015, 'SYNC_OFFSET'), (-0.015, 'SYNC_OFFSET'), (0.2, 'SYNC_ROBOT_LATE')])
def test_late_robot_start(offset, state):
    c, r, x, s = rig(); r.offset = offset; run(c, s, (State.COMPLETED, State.FAULT)); assert (s.state if s.state == State.COMPLETED else s.fault['code']) == state


def test_clock_gain_is_not_a_fault():
    """The robot side may run 0.2 % fast against the host: the extruder is trimmed to follow it, so this is no synchronisation error."""
    c, r, x, s = rig(); r.gain = 0.002; run(c, s, (State.COMPLETED, State.FAULT)); assert s.state == State.COMPLETED and s.samples[-1].clock > .008


def test_start_not_confirmed():
    c, r, x, s = rig(); real = r.start
    r.start = lambda p, t0: (real(p, t0), setattr(r.s, 'goal', 'sent')); run(c, s, (State.FAULT,)); assert s.fault['code'] == 'START_NOT_CONFIRMED' and s.fault['plan_t'] is None


def test_controlled_stop_keeps_heater():
    c, r, x, s = rig(); run(c, s, (State.PRINTING,)); [(s.tick(), c.advance(.01)) for _ in range(60)]; at = s.stop(); run(c, s, (State.IDLE,))
    assert at in PLAN.rests() and x.s.state == 'ready' and x.s.target == 210 and 'kill' not in [k for k, _ in x.calls]


def test_reset_is_explicit():
    c, r, x, s = rig(); run(c, s, (State.PRINTING,)); s.abort(); run(c, s, (State.FAULT,)); [s.tick() for _ in range(50)]; assert s.state == State.FAULT
    with pytest.raises(RuntimeError): s.prepare()
    r.s.program_running = False; assert s.reset() and s.state == State.FAULT
    r.s.program_running = True; assert not s.reset() and s.state == State.IDLE


def test_transitions_are_enforced():
    c, r, x, s = rig()
    with pytest.raises(RuntimeError): s.to(State.COMPLETED)
    assert set(ALLOWED) == set(State) and ALLOWED[State.FAULT] == {State.IDLE}


@pytest.mark.parametrize('line', ['G2 X1 Y1 I1 J0', 'G3 X1 Y1 R2', 'G28', 'G29', 'G20', 'G10', 'T1', 'M600', 'M0', 'M190 S60', 'M900 K0.1', 'M205 X5', 'SET_VELOCITY_LIMIT ACCEL=99', 'G5 X1', 'M109 S200', 'G1 X50 E150'])
def test_rejected_commands(line):
    with pytest.raises(G.GcodeError): make(PART + line + '\n', chain=CH)


def test_unreachable():
    with pytest.raises((ValueError, np.linalg.LinAlgError)): make(PART.replace('X130', 'X1900'), chain=CH)


def test_plan_file(tmp_path):
    PLAN.save(tmp_path); q = Plan.load(tmp_path); assert np.array_equal(q.q, PLAN.q) and q.meta['gcode_sha256'] == PLAN.meta['gcode_sha256']


def test_clock_estimate_jump_is_not_followed():
    """Klipper's clock estimate jumps by 2.5 ms (delayed replies on a loaded PC); a real crystal cannot do that."""
    from k2_execution.extruder_klipper import KlipperExtruder
    x = KlipperExtruder.__new__(KlipperExtruder); from k2_execution.interfaces import ExtruderStatus
    x.st = ExtruderStatus(); x.follow = None; x.b0 = 0.0; x.f0 = 0.0; x.b_last = None; x.b_clean = 0.0
    for i in range(400):                                             # 100 s at 0.25 s, board 30 ppm fast, noise 0.03 ms, jump at 50 s
        t = .25 * i; x.offset = -30e-6 * t + 3e-5 * ((i * 7919) % 13 - 6) / 6 - (2.5e-3 if t >= 50 else 0.0); x._clock(t)
    assert abs(x.st.drift + 30e-6 * 100) < 2e-4 and abs(x.st.rejected + 2.5e-3) < 2e-4


def test_own_pause_is_not_a_robot_fault():
    """The supervisor process pauses for 150 ms (a garbage collection, a busy PC): the joint states queued meanwhile are not yet read."""
    c, r, x, s = rig(); run(c, s, (State.PRINTING,)); [(s.tick(), c.advance(.01)) for _ in range(100)]
    r.frozen = True; c.advance(.15); s.tick(); assert s.state == State.PRINTING                  # first cycle after the pause: the age checks wait
    r.frozen = None; c.advance(.01); s.tick(); assert s.state == State.PRINTING


def test_long_own_pause_stops_the_print():
    c, r, x, s = rig(); run(c, s, (State.PRINTING,)); [(s.tick(), c.advance(.01)) for _ in range(100)]
    c.advance(.3); s.tick(); assert s.state in (State.ABORTING, State.FAULT) and s.fault['code'] == 'SUPERVISOR_LATE'


def test_no_full_garbage_collection_while_printing():
    import gc
    c, r, x, s = rig(); run(c, s, (State.PRINTING,)); assert not gc.isenabled()
    run(c, s, (State.COMPLETED,), limit=400); assert gc.isenabled() and any(e.kind == 'pauses' for e in s.events)


def test_repeated_pauses_do_not_hide_lost_robot_data():
    """The supervisor is late on every cycle (60 ms) while the robot data stop: still found, after at most one extra pause."""
    c, r, x, s = rig(); run(c, s, (State.PRINTING,)); [(s.tick(), c.advance(.01)) for _ in range(100)]; r.frozen = True; n = 0
    while s.state == State.PRINTING and n < 20: c.advance(.06); s.tick(); n += 1
    assert s.fault['code'] == 'ROBOT_COMMUNICATION' and n <= 3


def test_error_while_printing_stops_both_machines():
    import gc
    c, r, x, s = rig(); run(c, s, (State.PRINTING,)); real, calls = x.status, []

    def broken():
        calls.append(1)
        if len(calls) == 1: raise RuntimeError('test')
        return real()
    x.status = broken; s.tick(); run(c, s, (State.FAULT,)); assert s.fault['code'] == 'SUPERVISOR_ERROR' and gc.isenabled()
