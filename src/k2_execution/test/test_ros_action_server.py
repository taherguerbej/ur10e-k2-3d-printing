"""The robot adapter against a real ROS 2 action server that accepts late (reports/CC_NEXT_STEPS.md, section 1c). Own ROS domain: it cannot reach a running robot stack."""
import threading
import time

import pytest
import rclpy
from control_msgs.action import FollowJointTrajectory
from fakes import feed, wait
from rclpy.action import ActionServer, CancelResponse, GoalResponse
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from test_supervisor import PLAN

from k2_execution.robot_ur import CTRL, UrRobot


class Controller:
    """Records for every goal: accepted at, started to execute at, stopped at and why."""
    def __init__(self, node):
        self.delay, self.log = 0.0, []; g = ReentrantCallbackGroup()
        self.s = ActionServer(node, FollowJointTrajectory, f'/{CTRL}/follow_joint_trajectory', self.run, goal_callback=self.accept, cancel_callback=lambda h: CancelResponse.ACCEPT, callback_group=g)
    def accept(self, rq): time.sleep(self.delay); return GoalResponse.ACCEPT
    def run(self, h):
        e = dict(start=time.monotonic()); self.log.append(e); end = e['start'] + 1.0
        while time.monotonic() < end and not h.is_cancel_requested: time.sleep(.002)
        e['ran'] = time.monotonic() - e['start']; e['cancelled'] = h.is_cancel_requested; (h.canceled if e['cancelled'] else h.succeed)(); return FollowJointTrajectory.Result()


@pytest.fixture
def system():
    c = rclpy.Context(); rclpy.init(context=c, domain_id=95); n, m = rclpy.create_node('controller', context=c), rclpy.create_node('client', context=c); ex = MultiThreadedExecutor(6, context=c); ex.add_node(n); ex.add_node(m); s = Controller(n); r = UrRobot(m, use_moveit=False, status_topics=False)
    th = threading.Thread(target=ex.spin, daemon=True); th.start(); assert r.act.wait_for_server(10.0); feed(r, PLAN.q[0]); yield s, r
    ex.shutdown(timeout_sec=2.0); th.join(3.0); rclpy.shutdown(context=c)


def send(r): r._send(r._message(PLAN.t[:3], PLAN.q[:3], PLAN.qd[:3])); return r.status().goal_id


def test_goal_accepted_after_the_cancel_is_cancelled(system):
    s, r = system; s.delay = .6; i = send(r); time.sleep(.1); t = time.monotonic(); r.cancel(); assert r.status().pending and r.status().cancel_acknowledged is None
    wait(lambda: r.status().goal == 'canceled', 3); assert r.status().goal_id == i and time.monotonic() - t > .4 and len(s.log) == 1 and s.log[0]['cancelled'] and s.log[0]['ran'] < .1
    assert r.status().cancel_acknowledged > r.status().cancel_requested and not r.status().pending


def test_goal_b_after_a_finished_goal_a(system):
    s, r = system; a = send(r); wait(lambda: r.status().goal == 'accepted'); r.cancel(); wait(lambda: not r.status().pending); s.delay = .5; b = send(r); assert b != a and r.status().goal == 'sent'
    time.sleep(.3); assert r.status().goal == 'sent', 'an answer to goal A was taken for goal B'
    wait(lambda: r.status().goal == 'accepted'); wait(lambda: r.status().goal == 'succeeded', 3); assert [x['cancelled'] for x in s.log] == [True, False]
