"""Robot interface to the UR10e through the official ROS 2 driver (ur_robot_driver) and MoveIt 2. The same code serves URSim, mock hardware and,
later, the real arm. Trajectory: action FollowJointTrajectory of scaled_joint_trajectory_controller, with a start time in its header."""
import threading
import time

import numpy as np
import rclpy
from builtin_interfaces.msg import Duration as Dur
from control_msgs.action import FollowJointTrajectory
from controller_manager_msgs.srv import SwitchController
from rclpy.action import ActionClient
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import JointState
from std_msgs.msg import Bool, Float64
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint

from .interfaces import Robot, RobotStatus, now
from .kinematics import JOINTS, Chain, urdf

CTRL = 'scaled_joint_trajectory_controller'
SAFETY = {1: 'normal', 2: 'reduced', 3: 'protective stop', 4: 'recovery', 5: 'safeguard stop', 6: 'system emergency stop', 7: 'robot emergency stop', 8: 'violation', 9: 'fault'}


def dur(t): n = int(round(t * 1e9)); return Dur(sec=n // 1_000_000_000, nanosec=n % 1_000_000_000)


class UrRobot(Robot):
    def __init__(self, node, head='k2_plus_axial', use_moveit=True, status_topics=True, reset_controller_clock=True):
        self.node, self.moveit, self.has_status, self.reset_clock = node, use_moveit, status_topics, reset_controller_clock; self.g = ReentrantCallbackGroup(); self.chain = Chain(urdf(head))
        self.js = None; self.hist = []; self.scale_hist = []; self.st = RobotStatus(); self.mode = 7; self.safety = 1; self.handle = None; self._prep = None; self.record = False; self.accepted_at = None; self.latency = 0.0; self.delay = []; self.changed = 0.0; self.ask = None
        sub = lambda ty, n, f, q: node.create_subscription(ty, n, f, q, callback_group=self.g)     # noqa: E731
        latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        sub(JointState, '/joint_states', self._on_js, QoSProfile(depth=50)); sub(Float64, '/speed_scaling_state_broadcaster/speed_scaling', self._on_scale, QoSProfile(depth=10))
        if status_topics:
            from ur_dashboard_msgs.msg import RobotMode, SafetyMode
            from ur_dashboard_msgs.srv import GetRobotMode
            self.ask = node.create_client(GetRobotMode, '/dashboard_client/get_robot_mode', callback_group=self.g)
            sub(Bool, '/io_and_status_controller/robot_program_running', lambda m: setattr(self.st, 'program_running', m.data), latched)
            sub(SafetyMode, '/io_and_status_controller/safety_mode', lambda m: setattr(self, 'safety', m.mode), latched); sub(RobotMode, '/io_and_status_controller/robot_mode', lambda m: setattr(self, 'mode', m.mode), latched)
        self.act = ActionClient(node, FollowJointTrajectory, f'/{CTRL}/follow_joint_trajectory', callback_group=self.g); self.sw = node.create_client(SwitchController, '/controller_manager/switch_controller', callback_group=self.g)
        if use_moveit:
            from moveit_msgs.action import ExecuteTrajectory, MoveGroup
            self.plan_act = ActionClient(node, MoveGroup, '/move_action', callback_group=self.g); self.exec_act = ActionClient(node, ExecuteTrajectory, '/execute_trajectory', callback_group=self.g)

    # ---- clocks: ROS messages carry system time; convert with an offset measured now
    @staticmethod
    def ros_offset():
        a = now(); r = time.clock_gettime(time.CLOCK_REALTIME); b = now(); return r - (a + b) / 2

    def clock_offset(self): return self.ros_offset()                 # the trajectory controller runs on ROS (system) time

    # ---- feedback
    def _on_js(self, m):
        ix = [m.name.index(j) for j in JOINTS]; t = m.header.stamp.sec + m.header.stamp.nanosec * 1e-9; r = now()
        x = (t - self.ros_offset(), r, np.array([m.position[i] for i in ix]), np.array([m.velocity[i] for i in ix]))
        if self.latency:                                             # test input: feedback arrives later
            self.delay.append(x)
            while self.delay and r - self.delay[0][1] >= self.latency: self._take(self.delay.pop(0))
        else: self._take(x)
    def _take(self, x):
        if self.js is None or not np.array_equal(x[2], self.js[2]): self.changed = x[0]
        self.js = (x[0], now(), x[2], x[3])                          # time stamp, time of receipt, position, speed
        if self.record: self.hist.append(self.js)
    def _on_scale(self, m):
        v = m.data / 100.0; self.st.speed_scaling = v
        if self.record: self.scale_hist.append((now(), v))
    def status(self):
        s = RobotStatus(**self.st.__dict__); js = self.js
        if js:
            s.t, s.q, s.still = js[0], js[2], bool(np.abs(js[3]).max() < 2e-3)
            s.age = now() - (js[0] if s.still else self.changed)     # when the network is cut the driver goes on publishing the last values with new time stamps
        s.safety_normal = self.safety in (1, 2) and self.mode == 7; s.text = '' if s.safety_normal else f'safety mode: {SAFETY.get(self.safety, self.safety)}, robot mode {self.mode}'
        return s

    def _silent(self):
        """At standstill frozen data look healthy, so ask the robot controller itself."""
        if self.ask is None: return ''
        try:
            r = self._wait(self.ask.call_async(self.ask.srv_type.Request()), 2.0, '') if self.ask.service_is_ready() else None
            return '' if r and r.success else 'the robot controller does not answer: check network and dashboard connection'
        except TimeoutError: return 'the robot controller does not answer within 2 s: check the network'

    # ---- helpers for the preparation thread
    def _wait(self, fut, timeout, what):
        ev = threading.Event(); fut.add_done_callback(lambda _: ev.set())
        if not ev.wait(timeout): raise TimeoutError(what)
        return fut.result()
    def _switch(self, on, off):
        from controller_manager_msgs.srv import SwitchController as S
        if not self.sw.wait_for_service(5.0): raise TimeoutError('controller_manager')
        r = self._wait(self.sw.call_async(S.Request(activate_controllers=on, deactivate_controllers=off, strictness=S.Request.STRICT, timeout=dur(2.0))), 5.0, 'switch_controller')
        if not r.ok: raise RuntimeError('controller switch refused')
    def move_to(self, q, speed=0.3, timeout=30.0):
        """Approach move, planned and checked by MoveIt (head, arm and cell geometry), executed by MoveIt through the same controller."""
        from moveit_msgs.action import ExecuteTrajectory, MoveGroup
        from moveit_msgs.msg import Constraints, JointConstraint
        if not self.plan_act.wait_for_server(20.0): raise TimeoutError('move_group')
        g = MoveGroup.Goal(); r = g.request; r.group_name = 'ur_manipulator'; r.num_planning_attempts = 4; r.allowed_planning_time = 5.0; r.max_velocity_scaling_factor = speed; r.max_acceleration_scaling_factor = speed; r.start_state.is_diff = True
        r.goal_constraints = [Constraints(joint_constraints=[JointConstraint(joint_name=j, position=float(v), tolerance_above=1e-4, tolerance_below=1e-4, weight=1.0) for j, v in zip(JOINTS, q)])]
        g.planning_options.plan_only = True; h = self._wait(self.plan_act.send_goal_async(g), 5.0, 'MoveIt goal'); res = self._wait(h.get_result_async(), 20.0, 'MoveIt planning').result
        if res.error_code.val != 1: raise RuntimeError(f'MoveIt found no path to the start pose (error {res.error_code.val})')
        tr = res.planned_trajectory.joint_trajectory; T = tr.points[-1].time_from_start; T = T.sec + T.nanosec * 1e-9
        h = self._wait(self.exec_act.send_goal_async(ExecuteTrajectory.Goal(trajectory=res.planned_trajectory)), 5.0, 'MoveIt execution'); res = self._wait(h.get_result_async(), timeout + T, 'approach move').result
        if res.error_code.val != 1: raise RuntimeError(f'the approach move failed (error {res.error_code.val})')
        return len(tr.points), T
    def add_bed(self, plan, thickness=0.02, gap=0.0005):
        """The print bed as an obstacle for MoveIt. Its top lies `gap` below the plan's z = 0 so that the first layer is not reported as a contact."""
        from geometry_msgs.msg import Pose
        from moveit_msgs.msg import CollisionObject, PlanningScene
        from moveit_msgs.srv import ApplyPlanningScene
        from shape_msgs.msg import SolidPrimitive
        c = self.node.create_client(ApplyPlanningScene, '/apply_planning_scene', callback_group=self.g)
        if not c.wait_for_service(20.0): raise TimeoutError('move_group')
        o = np.array(plan.meta['bed_origin_base_mm']) / 1e3; b = CollisionObject(id='print_bed', operation=CollisionObject.ADD); b.header.frame_id = 'base_link'; p = Pose(); p.orientation.w = 1.0
        p.position.x, p.position.y, p.position.z = float(o[0] + .11), float(o[1] + .11), float(o[2] - gap - thickness / 2)
        b.primitives = [SolidPrimitive(type=SolidPrimitive.BOX, dimensions=[.22, .22, thickness])]; b.primitive_poses = [p]; m = PlanningScene(is_diff=True); m.world.collision_objects = [b]
        return self._wait(c.call_async(ApplyPlanningScene.Request(scene=m)), 5.0, 'planning scene').success
    def check_with_moveit(self, plan, every=20):
        """MoveIt state validity (collisions of arm, head and bed, joint limits) along the trajectory. Returns (states, bad states)."""
        from moveit_msgs.msg import RobotState
        from moveit_msgs.srv import GetStateValidity
        c = self.node.create_client(GetStateValidity, '/check_state_validity', callback_group=self.g); bad = []; ix = range(0, len(plan.q), every)
        if not c.wait_for_service(20.0): raise TimeoutError('move_group')
        for i in ix:
            r = self._wait(c.call_async(GetStateValidity.Request(group_name='ur_manipulator', robot_state=RobotState(joint_state=JointState(name=JOINTS, position=plan.q[i].tolist())))), 5.0, 'state validity')
            if not r.valid: bad.append((float(plan.t[i]), sorted({x.contact_body_1 + ' / ' + x.contact_body_2 for x in r.contacts})))
        return len(ix), bad
    @staticmethod
    def _message(times, Q, V):
        return JointTrajectory(joint_names=JOINTS, points=[JointTrajectoryPoint(positions=q, velocities=v, time_from_start=dur(t)) for t, q, v in zip(times.tolist(), Q.tolist(), V.tolist())])
    def _send(self, tr, stamp=None):
        tr.header.stamp = Time(nanoseconds=int((stamp or 0) * 1e9)).to_msg()
        self.st.goal = 'sent'; self.accepted_at = None

        def response(f):
            h = f.result()
            if not h.accepted: self.st.goal = 'rejected'; return
            self.handle = h; self.accepted_at = now(); self.st.goal = 'accepted'

            def done(r, h=h):
                if self.handle is h: self.st.goal = {4: 'succeeded', 5: 'canceled', 6: 'aborted'}.get(r.result().status, 'aborted'); self.st.text = r.result().result.error_string
            h.get_result_async().add_done_callback(done)
        self.act.send_goal_async(FollowJointTrajectory.Goal(trajectory=tr)).add_done_callback(response)

    # ---- commands
    def prepare(self, plan):
        self._prep = None; self.st.goal = 'none'

        def run():
            try:
                end = time.monotonic() + 10
                while self.js is None:
                    if time.monotonic() > end: raise TimeoutError('no /joint_states')
                    time.sleep(.02)
                if not self.act.wait_for_server(10.0): raise TimeoutError(CTRL)
                if not self.st.program_running: raise RuntimeError('External Control does not run: start the robot program (or call resend_robot_program)')
                self.msg = self._message(plan.t, plan.q, plan.qd)                  # built now: 40,000 points take a few 100 ms
                if np.abs(self.js[2] - plan.q[0]).max() > 1e-3:
                    if not self.moveit: raise RuntimeError('the robot is not at the start pose')
                    self.approach = self.move_to(plan.q[0]); end = time.monotonic() + 1.0
                    while (d := np.abs(self.js[2] - plan.q[0]).max()) > 1e-3:      # "goal reached" is also reported when the robot program is not running
                        if time.monotonic() > end: raise RuntimeError(f'the approach ended {np.degrees(d):.2f} deg away from the start pose')
                        time.sleep(.02)
                # The controller compares the start time with its own clock, and that clock runs slower during speed scaling. Re-activation sets it to the present time.
                if self.reset_clock: self._switch([], [CTRL]); self._switch([CTRL], [])
                self._prep = ''
            except Exception as x: self._prep = f'robot: {x}'        # noqa: BLE001
        threading.Thread(target=run, daemon=True).start()
    def prepared(self): return self._prep
    def start(self, plan, t0):
        self.hist, self.scale_hist, self.record = [], [], True
        # a start time of None means: begin on arrival (only for the start study)
        self._send(self.msg, None if t0 is None else t0 + self.ros_offset())
    def cancel(self):
        h = self.handle
        if h is not None and self.st.goal in ('sent', 'accepted'): h.cancel_goal_async()
    def retreat(self, mm):
        q0 = self.js[2]; x0 = self.chain.tcp_mm(q0[None])[0]; n = 60; u = np.linspace(0, 1, n); s = u ** 3 * (10 + u * (-15 + 6 * u)); T = max(1.0, mm / 10)
        Q = self.chain.ik_path(x0 + np.outer(s, [0, 0, mm]), q0=q0, knot=5); self._send(self._message(u * T + .05, Q, np.gradient(Q, u * T, axis=0))); return T
    def reset(self):
        s = self.status()
        if s.age > .5: return 'no robot data: check the driver'
        if not s.safety_normal: return f'{s.text}: clear it on the teach pendant'
        if why := self._silent(): return why
        if not s.program_running: return 'External Control does not run: start the robot program (or call resend_robot_program)'
        self.st.goal = 'none'; return ''
