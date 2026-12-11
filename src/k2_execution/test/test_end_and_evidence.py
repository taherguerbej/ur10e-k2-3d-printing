"""Heater off at the end of a program, and what may be called a confirmed stop (reports/CC_NEXT_STEPS.md, section 2)."""
import time
from types import SimpleNamespace as NS

import numpy as np
import pytest
from fakes import Klippy, Node, wait
from test_stop_and_restart import names, steps
from test_supervisor import CH, PART, rig, run

from k2_execution.extruder_klipper import KlipperExtruder
from k2_execution.plan import make
from k2_execution.supervisor import State

NO_FOOTER = make(PART.removesuffix('M104 S0\n'), 'no footer', chain=CH)
FOOTER = make(PART, 'footer', chain=CH)


# ---- the heater at the end of the file
@pytest.fixture
def klipper(tmp_path):
    k = Klippy(tmp_path / 's'); x = KlipperExtruder(k.path, poll=.01); wait(lambda: x.status().state == 'ready'); yield k, x
    x.close()


@pytest.mark.parametrize('plan', [FOOTER, NO_FOOTER], ids=['with M104 S0', 'without'])
def test_heater_is_off_after_the_last_line(klipper, plan):
    k, x = klipper; x.prepare(plan); wait(lambda: x.prepared() == ''); assert k.target == 210; x.finish(plan)
    wait(lambda: 'M84' in k.scripts, what='end of the program'); assert k.target == 0, f'the program has ended and the heater target is still {k.target:.0f} degC'
    wait(lambda: x.status().heater_off and x.status().target == 0)


def test_heater_goes_off_although_the_footer_is_refused(klipper):
    k, x = klipper; x.prepare(FOOTER); wait(lambda: x.prepared() == ''); k.refuse = 'M400'
    try: x.finish(FOOTER)
    except RuntimeError: pass
    time.sleep(.3); assert k.target == 0, 'one refused line kept the heater on'


def test_klipper_gone_at_the_end_is_visible(klipper):
    k, x = klipper; x.prepare(FOOTER); wait(lambda: x.prepared() == ''); k.down(); x.finish(FOOTER); wait(lambda: not x.status().pending)
    assert x.status().heater_off is None and x.status().off_error


def test_late_preparation_cannot_heat_after_a_cancel(klipper):
    """Klipper works on the preparation of a stopped run only after the stop."""
    k, x = klipper; k.hold = 'M83'; x.prepare(FOOTER); wait(lambda: k.arrived); x.heater_off(); time.sleep(.1); assert x.status().pending and x.status().heater_off is None
    k.gate.set(); wait(lambda: x.status().heater_off); assert k.target == 0 and k.scripts.index('M104 S0') > k.scripts.index('M104 S210')


def test_part_is_not_completed_with_a_hot_heater():
    c, r, x, s = rig(); run(c, s, (State.PRINTING,)); x.stuck = True; run(c, s, (State.COMPLETED, State.FAULT), limit=120)
    assert s.state == State.FAULT and s.fault['code'] == 'FINISH_NOT_CONFIRMED', f'{s.state.value} with the heater target at {x.s.target:.0f} degC'


def test_klipper_lost_while_finishing():
    c, r, x, s = rig(); run(c, s, (State.PRINTING,))
    while r.s.goal != 'succeeded': s.tick(); c.advance(.01)
    x.frozen = True; run(c, s, (State.COMPLETED, State.FAULT), limit=120); assert s.state == State.FAULT and not stopped(s)['confirmed']


def test_completed_records_the_heater():
    c, r, x, s = rig(); run(c, s, (State.COMPLETED,)); e = [e for e in s.events if e.kind == 'finished'][0]; assert e.data['heater_target_c'] == 0 and e.data['heater_off_confirmed_s'] >= 0


# ---- evidence of a stop
def stopped(s): return [e for e in s.events if e.kind in ('stopped', 'stop not confirmed')][-1].data
def printing(): c, r, x, s = rig(); run(c, s, (State.PRINTING,)); steps(c, s, 100); return c, r, x, s


def test_normal_abort_is_confirmed_by_fresh_feedback():
    c, r, x, s = printing(); t = c(); s.abort(); run(c, s, (State.FAULT,)); e = stopped(s); assert e['confirmed']
    for m in ('robot', 'extruder'): v = s.evidence[m]; assert t <= v['requested'] <= v['acknowledged'] <= v['observed_stop'] and v['feedback_age_s'] < .1 and v['outcome'] == 'stopped'


def test_cut_robot_link_is_not_a_confirmed_stop():
    c, r, x, s = printing(); r.frozen = True; run(c, s, (State.FAULT,)); e = stopped(s)
    assert not e['confirmed'], 'a stop was confirmed although the robot sent nothing any more'
    assert s.evidence['robot']['outcome'] == 'unknown' and s.evidence['robot']['observed_stop'] is None and s.evidence['extruder']['outcome'] == 'stopped'
    r.frozen = None; steps(c, s, 100); assert s.evidence['robot']['outcome'] == 'unknown'          # what was not seen then is not added later
    assert 'retreat' not in names(r)


def test_robot_feedback_that_comes_back_in_time_counts():
    c, r, x, s = printing(); r.frozen = True; run(c, s, (State.ABORTING,)); steps(c, s, 100); r.frozen = None; run(c, s, (State.FAULT,)); assert stopped(s)['confirmed']


def test_unreachable_klipper_is_not_a_confirmed_stop():
    c, r, x, s = printing(); x.frozen = True; x.s.state = 'disconnected'; run(c, s, (State.FAULT,))
    assert not stopped(s)['confirmed'], 'a stop of the extruder was confirmed without any answer from Klipper'
    assert s.evidence['extruder']['outcome'] == 'unknown' and s.evidence['robot']['outcome'] == 'stopped'


def test_board_that_klipper_cannot_reach_is_not_a_confirmed_stop():
    c, r, x, s = printing(); x.s.board_silent = True; run(c, s, (State.FAULT,)); assert not stopped(s)['confirmed'] and s.evidence['extruder']['outcome'] == 'unknown'


def test_rejected_cancel_is_repeated_and_reported():
    c, r, x, s = printing(); r.refuse_cancel = True; s.abort(); run(c, s, (State.FAULT,)); e = stopped(s)
    assert not e['confirmed'] and s.evidence['robot']['outcome'] == 'moving' and 'rejected' in s.evidence['robot']['result'] and names(r).count('cancel') > 1 and 'retreat' not in names(r)


def test_retreat_is_a_separate_movement():
    c, r, x, s = printing(); s.abort(); run(c, s, (State.FAULT,)); k = [e.kind for e in s.events]; assert k.index('standstill') < k.index('retreat') < k.index('retreat ended') < k.index('stopped')
    assert s.evidence['robot']['observed_stop'] <= s.evidence['retreat']['requested'] < s.evidence['retreat']['ended'] and s.evidence['retreat']['outcome'] == 'done'


# ---- the watchdog
def test_watchdog_does_not_claim_a_stop_that_it_has_not_seen(tmp_path, monkeypatch):
    from k2_execution import watchdog as W
    from k2_execution.interfaces import now
    from k2_execution.kinematics import JOINTS
    from std_msgs.msg import Float32
    k = Klippy(tmp_path / 's'); n = Node(); w = W.Watchdog(n, k.path); w.beat(Float32(data=W.TIMEOUT)); time.sleep(W.TIMEOUT + .05); w.check(); told = lambda: ' | '.join(m.data for t, m in n.published if t == '/k2_execution/watchdog')      # noqa: E731
    assert 'stopped' not in told(), f'published before any answer: {told()}'
    js = lambda v: n.topics['/joint_states'](NS(name=JOINTS, velocity=[v] * 6, position=[float(now())] * 6 if v else [0.] * 6))                    # noqa: E731
    for _ in range(5): js(.1); w.check(); time.sleep(.02)
    assert 'robot: stopped' not in told()
    for _ in range(40): js(0.); w.check(); time.sleep(.02)
    assert 'robot: stopped' in told() and 'extruder: stopped' in told() and k.state == 'shutdown'
    assert {a for a, _ in n.calls} == {'/scaled_joint_trajectory_controller/follow_joint_trajectory/_action/cancel_goal'}


def test_watchdog_reports_unknown_without_feedback(tmp_path, monkeypatch):
    from k2_execution import watchdog as W
    from std_msgs.msg import Float32
    n = Node(); w = W.Watchdog(n, str(tmp_path / 'nothing')); monkeypatch.setattr(W, 'GIVE_UP', .5, raising=False); w.beat(Float32(data=W.TIMEOUT)); time.sleep(W.TIMEOUT + .05); end = time.monotonic() + 1.5
    while time.monotonic() < end: w.check(); time.sleep(.02)
    t = ' | '.join(m.data for _, m in n.published); assert 'robot: unknown' in t and 'extruder: unknown' in t and 'stopped' not in t


def test_arming_a_long_part_does_not_trip_the_watchdog():
    """Measured in all 12 recorded prints of 2026-12-11: arming blocks the supervisor for 0.27 to 0.33 s."""
    from k2_execution.watchdog import silence
    assert silence('WAITING_FOR_READINESS') > 2 * .33 and silence('PRINTING') == .3 and silence('IDLE') == silence('COMPLETED') == silence('FAULT') == 0


@pytest.mark.parametrize('state', ['PREPARING', 'WAITING_FOR_READINESS', 'ARMED', 'PRINTING', 'ABORTING'])
def test_heartbeat_covers_every_state_with_motion_or_heat(state, tmp_path, monkeypatch):
    n, s = operator(tmp_path, monkeypatch)[:2]; s.sup.state = State(state); n.published.clear(); s._heartbeat(); assert n.published[-1][1].data


def operator(tmp_path, monkeypatch, plan=FOOTER, q=None, **moveit):
    """The ROS node of the operator with its ordinary services, the real adapters, and stand-ins for MoveIt, the controller and Klipper."""
    from fakes import ActionClient, feed, moveit_services

    from k2_execution import robot_ur
    from k2_execution.node import SupervisorNode
    ActionClient.sent = []; monkeypatch.setattr(robot_ur, 'ActionClient', ActionClient); plan.save(tmp_path / 'plan'); k = Klippy(tmp_path / 'sock'); n = Node(moveit_services(**moveit), plan=str(tmp_path / 'plan'))
    s = SupervisorNode(n, k.path, moveit=True, mock=True); feed(s.sup.robot, np.array(plan.q[0]) + .1 if q is None else q); wait(lambda: s.sup.ext.status().state == 'ready'); return n, s, k


def test_frozen_values_at_standstill_are_not_evidence(monkeypatch):
    """Cut network while the arm stands still: the driver repeats the last values with new time stamps. Only a change, or an answer of the robot controller itself, proves that they are live."""
    from fakes import ActionClient, Future, feed

    from k2_execution import robot_ur
    from k2_execution.interfaces import now
    ActionClient.sent = []; monkeypatch.setattr(robot_ur, 'ActionClient', ActionClient); answer = Future(); n = Node({'/dashboard_client/get_robot_mode': lambda rq: answer}); r = robot_ur.UrRobot(n, use_moveit=False); q = FOOTER.q[0]
    feed(r, q); t = now(); r.cancel(); time.sleep(.05); feed(r, q); s = r.status(); assert s.still and s.age < .05 and s.heard < t, 'repeated values were taken for live ones'
    answer.set_result(NS(success=True)); assert r.status().heard > t
    t = now(); feed(r, q + 1e-5); assert r.status().heard > t


def test_supervisor_waits_for_live_robot_data():
    c, r, x, s = rig(start=False); steps(c, s, 50); r.silent = True; s.stop(); run(c, s, (State.IDLE, State.FAULT)); assert s.state == State.FAULT and s.evidence['robot']['outcome'] == 'unknown'


def test_lift_does_not_wait_for_a_lost_extruder():
    """Klipper is dead: its stop is never seen. The hot nozzle must still leave the part as soon as the arm was seen at rest; only the report waits."""
    c, r, x, s = printing(); x.frozen = True; x.s.state = 'disconnected'; run(c, s, (State.FAULT,)); V = s.evidence
    assert V['retreat']['requested'] - V['robot']['observed_stop'] < .1, f"lifted {V['retreat']['requested'] - V['robot']['observed_stop']:.1f} s after the standstill"
    assert V['extruder']['outcome'] == 'unknown' and s.events[-1].t - V['extruder']['requested'] >= s.lim.stop_timeout and not stopped(s)['confirmed']
