"""Stopping before the print, starting again after an aborted start, and cancelling a goal that the robot has not accepted yet.
Written against the code of 2026-12-11 (e50e9d5), where they fail (reports/CC_NEXT_STEPS.md, section 1)."""
import pytest
from fakes import ActionClient, Handle, feed, moveit_services, ur_robot, wait
from test_supervisor import PLAN, rig, run, states

from k2_execution.kinematics import JOINTS
from k2_execution.robot_ur import CTRL
from k2_execution.supervisor import State

APPROACH = f'/{CTRL}/follow_joint_trajectory'                         # sent by the adapter itself; MoveIt only plans


def steps(c, s, n): [(s.tick(), c.advance(.01)) for _ in range(n)]
def names(m): return [k for k, *_ in m.calls]


# ---- 1. stop or abort while preparing
@pytest.mark.parametrize('command', ['stop', 'abort'])
@pytest.mark.parametrize('where', ['PREPARING', 'WAITING_FOR_READINESS'])
def test_stop_before_the_start_cancels_the_robot_and_the_heater(where, command):
    c, r, x, s = rig(start=False); x.warm = 5.0
    if where == 'PREPARING': r.prep = None                           # the approach is still running
    steps(c, s, 50); assert s.state.value == where and x.s.target == 210
    getattr(s, command)(); run(c, s, (State.IDLE, State.FAULT))
    assert s.state == (State.IDLE if command == 'stop' else State.FAULT)
    assert 'cancel' in names(r), 'the robot never got a cancel request'
    assert x.s.target == 0, f'reported {s.state.value} with the heater target at {x.s.target:.0f} degC'


def test_stop_is_not_reported_before_the_approach_has_ended():
    """The approach goal answers the cancel request only after 0.8 s, and the arm moves until then."""
    c, r, x, s = rig(start=False); r.prep = None; r.slow_cancel = 0.8; r.approach = True; steps(c, s, 20); s.stop(); steps(c, s, 50)
    assert s.state == State.ABORTING, f'reported {s.state.value} while the approach was still moving the arm'
    run(c, s, (State.IDLE,)); assert not r.approach


def test_stop_is_not_reported_before_the_heater_request_has_ended():
    """Klipper takes the temperature command only 1 s after the preparation began; the stop comes before that."""
    c, r, x, s = rig(start=False); s.stop(); run(c, s, (State.IDLE, State.FAULT)); r.prep = None; x.slow_prepare = 1.0; s.prepare(); steps(c, s, 20); s.stop(); steps(c, s, 40)
    assert s.state == State.ABORTING, f'reported {s.state.value} while the temperature request was still on its way'
    run(c, s, (State.IDLE, State.FAULT)); steps(c, s, 200); assert s.state == State.IDLE and x.s.target == 0, 'the late request heated the nozzle again'


def test_heater_that_does_not_go_off_is_not_reported_as_cancelled():
    c, r, x, s = rig(start=False); steps(c, s, 50); x.stuck = True; s.stop(); run(c, s, (State.IDLE, State.FAULT))
    assert s.state == State.FAULT and s.fault['code'] == 'STOP_NOT_CONFIRMED' and 'kill' in names(x)


# ---- 2. an aborted start must not authorise the next one
def armed_and_confirmed():
    c, r, x, s = rig(); run(c, s, (State.ARMED,))
    while not any(e.kind == 'start confirmed' for e in s.events): s.tick(); c.advance(.01)
    assert s.state == State.ARMED; s.abort(); run(c, s, (State.FAULT,)); assert not s.reset(); r.calls.clear(); x.calls.clear(); s.events.clear(); return c, r, x, s


def test_confirmation_of_an_aborted_start_is_not_reused_robot():
    c, r, x, s = armed_and_confirmed(); real = r.start; r.start = lambda p, t0: (real(p, t0), setattr(r.s, 'goal', 'sent'))
    s.prepare(autostart=True); run(c, s, (State.PRINTING, State.FAULT))
    assert 'PRINTING' not in states(s), 'the second run entered PRINTING although the robot had not accepted its trajectory'
    assert s.fault['code'] == 'START_NOT_CONFIRMED' and 'kill' in names(x) and 'cancel' in names(r)
    r.start = real; assert not s.reset(); s.prepare(autostart=True); assert run(c, s, (State.COMPLETED, State.FAULT)) == State.COMPLETED


def test_confirmation_of_an_aborted_start_is_not_reused_klipper():
    c, r, x, s = armed_and_confirmed(); x.confirms = False
    s.prepare(autostart=True); run(c, s, (State.PRINTING, State.FAULT))
    assert 'PRINTING' not in states(s) and s.fault['code'] == 'START_NOT_CONFIRMED' and 'kill' in names(x) and 'cancel' in names(r)
    x.confirms = True; assert not s.reset(); s.prepare(autostart=True); assert run(c, s, (State.COMPLETED, State.FAULT)) == State.COMPLETED


# ---- 3. the real robot adapter, with answers delivered by hand
def send(r): r._send(r._message(PLAN.t[:3], PLAN.q[:3], PLAN.qd[:3])); return ActionClient.sent[-1][2]


def test_cancel_before_acceptance_reaches_the_late_goal(monkeypatch):
    r = ur_robot(monkeypatch); feed(r, PLAN.q[0]); f = send(r); r.cancel(); h = Handle(); f.set_result(h)
    assert len(h.cancels) == 1, 'the goal was accepted after the cancel request and nobody cancelled it: the arm would move'


def test_old_goal_cannot_change_the_new_one(monkeypatch):
    """Goal A ends late, goal B is aborted before it is accepted; the answers arrive in the wrong order."""
    r = ur_robot(monkeypatch); feed(r, PLAN.q[0]); a, A = send(r), Handle(); a.set_result(A); assert r.status().goal == 'accepted'
    b, B = send(r), Handle(); A.end(4); assert r.status().goal == 'sent', f'goal A changed the state of goal B to {r.status().goal}'
    r.cancel(); b.set_result(B); assert len(B.cancels) == 1
    B.answer_cancel(); B.end(5); assert r.status().goal == 'canceled'


def test_late_acceptance_of_an_old_goal_does_not_replace_the_current_one(monkeypatch):
    r = ur_robot(monkeypatch); feed(r, PLAN.q[0]); a = send(r); r.cancel(); b, A, B = send(r), Handle(), Handle(); b.set_result(B); a.set_result(A)
    assert len(A.cancels) == 1 and not B.cancels
    r.cancel(); assert len(B.cancels) == 1, 'the cancel request went to the old goal'


def test_cancelled_preparation_cannot_start_the_approach(monkeypatch):
    """Stop while MoveIt is still planning: the planning result arrives afterwards."""
    from types import SimpleNamespace as NS
    from trajectory_msgs.msg import JointTrajectoryPoint
    from moveit_msgs.msg import RobotTrajectory
    r = ur_robot(monkeypatch, moveit=True, services=moveit_services()); q = PLAN.q[0] + .1; feed(r, q); r.prepare(PLAN); p = wait(lambda: [x for x in ActionClient.sent if x[0] == '/move_action'], 10, 'planning request')[0]
    r.cancel(); T = RobotTrajectory(); T.joint_trajectory.joint_names = list(JOINTS); T.joint_trajectory.points = [JointTrajectoryPoint(positions=q.tolist())]; h = Handle(); p[2].set_result(h); h.end(4, error_code=NS(val=1), planned_trajectory=T)
    import time; time.sleep(.3); assert not [x for x in ActionClient.sent if x[0] == APPROACH], 'a stopped preparation submitted the approach'
    assert r.prepared() is None or 'cancel' in r.prepared()


def test_stop_during_the_approach_cancels_the_approach(monkeypatch):
    from types import SimpleNamespace as NS
    from moveit_msgs.msg import RobotTrajectory
    from trajectory_msgs.msg import JointTrajectoryPoint
    r = ur_robot(monkeypatch, moveit=True, services=moveit_services()); q = PLAN.q[0] + .1; feed(r, q); r.prepare(PLAN); p = wait(lambda: [x for x in ActionClient.sent if x[0] == '/move_action'], 10, 'planning request')[0]
    T = RobotTrajectory(); T.joint_trajectory.joint_names = list(JOINTS); T.joint_trajectory.points = [JointTrajectoryPoint(positions=q.tolist())]; h = Handle(); p[2].set_result(h); h.end(4, error_code=NS(val=1), planned_trajectory=T)
    e = wait(lambda: [x for x in ActionClient.sent if x[0] == APPROACH], 3, 'approach')[0]; h = Handle(); e[2].set_result(h); r.cancel()
    assert len(h.cancels) == 1, 'the approach goes on after the stop'


def test_start_after_a_cancel_is_refused(monkeypatch):
    r = ur_robot(monkeypatch); feed(r, PLAN.q[0]); r.reset_clock = False; r.prepare(PLAN); wait(lambda: r.prepared() == ''); r.cancel()
    with pytest.raises(RuntimeError): r.start(PLAN, None)
    assert not ActionClient.sent


def test_late_answer_cannot_make_a_new_preparation_ready(monkeypatch):
    """The approach of a stopped preparation ends successfully while the next preparation is running."""
    from types import SimpleNamespace as NS
    from moveit_msgs.msg import RobotTrajectory
    from trajectory_msgs.msg import JointTrajectoryPoint
    r = ur_robot(monkeypatch, moveit=True, services=moveit_services()); q = PLAN.q[0] + .1; feed(r, q); r.reset_clock = False; plans = lambda: [x for x in ActionClient.sent if x[0] == '/move_action']; T = RobotTrajectory(); T.joint_trajectory.joint_names = list(JOINTS); T.joint_trajectory.points = [JointTrajectoryPoint(positions=q.tolist())]     # noqa: E731
    r.prepare(PLAN); p = wait(plans, 10)[0]; h = Handle(); p[2].set_result(h); h.end(4, error_code=NS(val=1), planned_trajectory=T); e = wait(lambda: [x for x in ActionClient.sent if x[0] == APPROACH], 3)[0]; old = Handle(); e[2].set_result(old); r.cancel()
    r.prepare(PLAN); wait(lambda: len(plans()) == 2, 10); feed(r, PLAN.q[0]); old.end(4); import time; time.sleep(.3); assert r.prepared() is None, 'the old approach made the new preparation ready'


def test_reset_reopens_the_dashboard_connection(monkeypatch):
    """Seen on 2026-12-11: after a network cut the driver's dashboard client stays disconnected, and every reset was refused although the robot was healthy again."""
    from types import SimpleNamespace as NS

    from fakes import Node

    from k2_execution import robot_ur
    ActionClient.sent = []; monkeypatch.setattr(robot_ur, 'ActionClient', ActionClient); up = []
    n = Node({'/dashboard_client/get_robot_mode': lambda rq: NS(success=bool(up)), '/dashboard_client/connect': lambda rq: (up.append(1), NS(success=True))[1]}); r = robot_ur.UrRobot(n, use_moveit=False); r.st.program_running = True; feed(r, PLAN.q[0])
    assert r.reset() == '' and len(up) == 1 and r.reset() == '' and len(up) == 1
