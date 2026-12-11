"""Robot interface to the UR10e through the official ROS 2 driver (ur_robot_driver) and MoveIt 2. The same code serves URSim, mock hardware and,
later, the real arm. Trajectory: action FollowJointTrajectory of scaled_joint_trajectory_controller, with a start time in its header."""
import threading
import time

import numpy as np
from builtin_interfaces.msg import Duration as Dur
from control_msgs.action import FollowJointTrajectory
from controller_manager_msgs.srv import SwitchController
from rclpy.action import ActionClient
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.qos import DurabilityPolicy, QoSProfile
from rclpy.time import Time
from sensor_msgs.msg import JointState
from std_msgs.msg import Bool, Float64
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint

from .interfaces import Attempt, Robot, RobotStatus, now
from .kinematics import JOINTS, Chain, urdf

CTRL = 'scaled_joint_trajectory_controller'
SAFETY = {1: 'normal', 2: 'reduced', 3: 'protective stop', 4: 'recovery', 5: 'safeguard stop', 6: 'system emergency stop', 7: 'robot emergency stop', 8: 'violation', 9: 'fault'}


def dur(t): n = int(round(t * 1e9)); return Dur(sec=n // 1_000_000_000, nanosec=n % 1_000_000_000)


class Goal:
    """One action goal from its request to its result. Answers belong to this goal only, whenever they arrive."""
    def __init__(self, kind, n): self.kind, self.n, self.state, self.handle, self.cancel, self.ack, self.end, self.refused, self.response, self.text = kind, n, 'sent', None, False, None, None, '', None, ''; self.answered, self.ended = threading.Event(), threading.Event()


class UrRobot(Robot):
    def __init__(self, node, head='k2_plus_axial', use_moveit=True, status_topics=True, reset_controller_clock=True):
        self.node, self.moveit, self.has_status, self.reset_clock = node, use_moveit, status_topics, reset_controller_clock; self.g = ReentrantCallbackGroup(); self.chain = Chain(urdf(head))
        self.js = None; self.hist = []; self.scale_hist = []; self.st = RobotStatus(); self.mode = 7; self.safety = 1; self.attempt = None; self.goal = None; self.goals = []; self.lock = threading.RLock(); self.n = 0; self.stopping = []; self.validation = {}; self.clients = {}; self.record = False; self.accepted_at = None; self.latency = 0.0; self.delay = []; self.changed = 0.0; self.heard = 0.0; self.ask = None
        sub = lambda ty, n, f, q: node.create_subscription(ty, n, f, q, callback_group=self.g)     # noqa: E731
        latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        sub(JointState, '/joint_states', self._on_js, QoSProfile(depth=50)); sub(Float64, '/speed_scaling_state_broadcaster/speed_scaling', self._on_scale, QoSProfile(depth=10))
        if status_topics:
            from ur_dashboard_msgs.msg import RobotMode, SafetyMode
            from ur_dashboard_msgs.srv import GetRobotMode
            from std_srvs.srv import Trigger
            self.ask = node.create_client(GetRobotMode, '/dashboard_client/get_robot_mode', callback_group=self.g)
            self.connect = node.create_client(Trigger, '/dashboard_client/connect', callback_group=self.g)
            sub(Bool, '/io_and_status_controller/robot_program_running', lambda m: setattr(self.st, 'program_running', m.data), latched)
            sub(SafetyMode, '/io_and_status_controller/safety_mode', lambda m: setattr(self, 'safety', m.mode), latched); sub(RobotMode, '/io_and_status_controller/robot_mode', lambda m: setattr(self, 'mode', m.mode), latched)
        self.act = ActionClient(node, FollowJointTrajectory, f'/{CTRL}/follow_joint_trajectory', callback_group=self.g); self.sw = node.create_client(SwitchController, '/controller_manager/switch_controller', callback_group=self.g)
        if use_moveit:
            from moveit_msgs.action import MoveGroup
            from moveit_msgs.srv import ApplyPlanningScene, GetPlanningScene, GetPositionFK, GetStateValidity
            # created now: move_group can only answer a client that it has already discovered
            for ty, n in ((ApplyPlanningScene, '/apply_planning_scene'), (GetPlanningScene, '/get_planning_scene'), (GetPositionFK, '/compute_fk'), (GetStateValidity, '/check_state_validity')): self.clients[n] = node.create_client(ty, n, callback_group=self.g)
            self.plan_act = ActionClient(node, MoveGroup, '/move_action', callback_group=self.g)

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
            s.heard = max(self.changed, self.heard) if self.ask else now()
        with self.lock:
            a = self.attempt; s.pending = any(g.kind != 'planning' for g in self.goals) or (a is not None and not a.done.is_set())          # a path that is only planned moves nothing
            if s.cancel_requested is not None:
                if all(g.ack or g.end for g in self.stopping) and (a is None or a.done.is_set()):
                    t = [x for g in self.stopping if (x := g.ack or g.end)] + ([a.ended_at] if a else []); s.cancel_acknowledged = max([s.cancel_requested, *t]); s.cancel_result = 'accepted' if self.stopping else 'nothing to cancel'
                elif why := [g.refused for g in self.stopping if g.refused and not g.end]: s.cancel_result = f'rejected: {why[0]}'
        s.safety_normal = self.safety in (1, 2) and self.mode == 7; s.text = s.text if s.safety_normal else f'safety mode: {SAFETY.get(self.safety, self.safety)}, robot mode {self.mode}'
        return s

    def _hear(self):
        """Ask the robot controller for its mode: an arm at rest gives no other sign of life, because a driver without network repeats the last values."""
        def heard(f):
            if f.exception() is None and f.result().success: self.heard = now()
        if self.ask and self.ask.service_is_ready(): self.ask.call_async(self.ask.srv_type.Request()).add_done_callback(heard)
    def _silent(self):
        """At standstill frozen data look healthy, so ask the robot controller itself. Only for reset(): it may wait some seconds."""
        if self.ask is None: return ''
        for i in range(2):
            try:
                if self.ask.service_is_ready() and self._wait(self.ask.call_async(self.ask.srv_type.Request()), 2.0, '').success: self.heard = now(); return ''
            except TimeoutError: pass
            # the driver's dashboard client closes its connection after one question without an answer, and does not open it again by itself
            if i == 0 and self.connect.service_is_ready():
                try: self._wait(self.connect.call_async(self.connect.srv_type.Request()), 5.0, '')
                except TimeoutError: pass
        return 'the robot controller does not answer: check the network. After a pause from the dashboard it can be busy for about 30 s: try again'

    # ---- helpers for the preparation thread
    @staticmethod
    def _until(f, timeout, what, a=None):
        """f(seconds) -> true when done. A cancelled attempt leaves at once, whatever it was waiting for."""
        end = time.monotonic() + timeout
        while not f(.05):
            if a: a.check()
            if time.monotonic() > end: raise TimeoutError(what)
    def _wait(self, fut, timeout, what, a=None):
        ev = threading.Event(); fut.add_done_callback(lambda _: ev.set()); self._until(ev.wait, timeout, what, a); return fut.result()
    def _switch(self, on, off):
        from controller_manager_msgs.srv import SwitchController as S
        if not self.sw.wait_for_service(5.0): raise TimeoutError('controller_manager')
        r = self._wait(self.sw.call_async(S.Request(activate_controllers=on, deactivate_controllers=off, strictness=S.Request.STRICT, timeout=dur(2.0))), 5.0, 'switch_controller')
        if not r.ok: raise RuntimeError('controller switch refused')
    def _run(self, client, goal, kind, accept, timeout, what, a=None):
        """Send a goal from the preparation thread and wait for its result. A cancelled attempt cannot send, and an approach that is under way is cancelled by cancel()."""
        g = self._submit(client, goal, kind, a)
        try:
            self._until(g.answered.wait, accept, what, a if kind == 'planning' else None)
            if g.state == 'rejected': raise RuntimeError(f'{what}: refused')
            self._until(g.ended.wait, timeout, what, a if kind == 'planning' else None)                  # a cancelled approach: wait until it has really ended
        except TimeoutError: self._cancel([g]); raise
        if a: a.check()
        if g.state != 'succeeded' and kind != 'planning' or g.response is None: raise RuntimeError(f'{what} {g.state}: {g.text}')
        return g.response.result
    def move_to(self, q, speed=0.3, timeout=30.0, a=None):
        """Approach move: planned and checked by MoveIt (head, arm and cell geometry), sent to the controller from here. MoveIt's own execution is not used:
        move_group 2.5.9 accepts a cancel request but does not pass it on, and the arm finishes the move (seen with URSim on 2026-12-11)."""
        from moveit_msgs.action import MoveGroup
        from moveit_msgs.msg import Constraints, JointConstraint
        self._until(self.plan_act.wait_for_server, 20.0, 'MoveIt does not run', a)
        g = MoveGroup.Goal(); r = g.request; r.group_name = 'ur_manipulator'; r.num_planning_attempts = 4; r.allowed_planning_time = 5.0; r.max_velocity_scaling_factor = speed; r.max_acceleration_scaling_factor = speed; r.start_state.is_diff = True
        r.goal_constraints = [Constraints(joint_constraints=[JointConstraint(joint_name=j, position=float(v), tolerance_above=1e-4, tolerance_below=1e-4, weight=1.0) for j, v in zip(JOINTS, q)])]
        g.planning_options.plan_only = True; res = self._run(self.plan_act, g, 'planning', 5.0, 20.0, 'MoveIt planning', a)
        if res.error_code.val != 1: raise RuntimeError(f'MoveIt found no path to the start pose (error {res.error_code.val})')
        tr = res.planned_trajectory.joint_trajectory; T = tr.points[-1].time_from_start; T = T.sec + T.nanosec * 1e-9
        if (d := np.abs(self.js[2] - [tr.points[0].positions[tr.joint_names.index(j)] for j in JOINTS]).max()) > .01: raise RuntimeError(f'the arm is {np.degrees(d):.2f} deg away from the first point of the planned approach')
        self._run(self.act, FollowJointTrajectory.Goal(trajectory=tr), 'approach', 5.0, timeout + T, 'approach move', a)
        return len(tr.points), T
    def add_bed(self, plan, thickness=0.02, gap=0.0005, a=None):
        """The print bed as an obstacle for MoveIt. Its top lies `gap` below the plan's z = 0 so that the first layer is not reported as a contact."""
        from geometry_msgs.msg import Pose
        from moveit_msgs.msg import CollisionObject, PlanningScene
        from moveit_msgs.srv import ApplyPlanningScene
        from shape_msgs.msg import SolidPrimitive
        o = np.array(plan.meta['bed_origin_base_mm']) / 1e3; b = CollisionObject(id='print_bed', operation=CollisionObject.ADD); b.header.frame_id = 'base_link'; p = Pose(); p.orientation.w = 1.0
        p.position.x, p.position.y, p.position.z = float(o[0] + .11), float(o[1] + .11), float(o[2] - gap - thickness / 2)
        b.primitives = [SolidPrimitive(type=SolidPrimitive.BOX, dimensions=[.22, .22, thickness])]; b.primitive_poses = [p]; m = PlanningScene(is_diff=True); m.world.collision_objects = [b]
        return self._moveit('/apply_planning_scene', ApplyPlanningScene.Request(scene=m), 'planning scene', a=a).success
    def _moveit(self, name, request, what, a=None, tries=3, timeout=2.0):
        """Ask MoveIt. An answer can get lost while the two programs discover each other; asking again is harmless for all four services."""
        c = self.clients[name]
        if not c.service_is_ready(): self._until(c.wait_for_service, 20.0, f'MoveIt does not run ({what})', a)
        for i in range(tries):
            try: return self._wait(c.call_async(request), timeout, f'MoveIt did not answer {tries} times: {what}', a)
            except TimeoutError:
                if i == tries - 1: raise
    def check_with_moveit(self, plan, every=20, a=None):
        """MoveIt state validity (collisions of arm, head and bed, joint limits) at every 20th point of the trajectory (0.2 s) and at its last point.
        A discrete check: a contact that begins and ends between two checked points is not seen. Returns (states, bad states)."""
        from moveit_msgs.msg import RobotState
        from moveit_msgs.srv import GetStateValidity
        bad = []; ix = self.checked_points(plan, every)
        for i in ix:
            r = self._moveit('/check_state_validity', GetStateValidity.Request(group_name='ur_manipulator', robot_state=RobotState(joint_state=JointState(name=JOINTS, position=plan.q[i].tolist()))), 'state validity', a=a)
            if not r.valid: bad.append((float(plan.t[i]), sorted({x.contact_body_1 + ' / ' + x.contact_body_2 for x in r.contacts})))
        return len(ix), bad
    @staticmethod
    def checked_points(plan, every=20): n = len(plan.q); return [*range(0, n - 1, every), n - 1]
    def check_head(self, plan, a=None):
        """Does MoveIt work with the same head as the plan? Compares the nozzle position of both robot models at the first, middle and last point."""
        from moveit_msgs.msg import RobotState
        from moveit_msgs.srv import GetPositionFK
        for i in (0, len(plan.q) // 2, len(plan.q) - 1):
            rq = GetPositionFK.Request(fk_link_names=['nozzle_tcp'], robot_state=RobotState(joint_state=JointState(name=JOINTS, position=plan.q[i].tolist()))); rq.header.frame_id = 'base_link'
            r = self._moveit('/compute_fk', rq, 'nozzle position', a=a)
            if r.error_code.val != 1 or not r.pose_stamped: raise RuntimeError("MoveIt's robot model has no head with a nozzle_tcp")
            p = r.pose_stamped[0].pose.position; d = float(np.linalg.norm(np.array([p.x, p.y, p.z]) * 1e3 - plan.xyz[i]))
            if d > .05: raise RuntimeError(f'MoveIt works with another head than the plan ({plan.meta.get("head")}): its nozzle is {d:.2f} mm away')
    def scene_has_bed(self, a=None):
        from moveit_msgs.msg import PlanningSceneComponents
        from moveit_msgs.srv import GetPlanningScene
        r = self._moveit('/get_planning_scene', GetPlanningScene.Request(components=PlanningSceneComponents(components=PlanningSceneComponents.WORLD_OBJECT_NAMES)), 'planning scene', a=a)
        return 'print_bed' in [o.id for o in r.scene.world.collision_objects]
    def validate(self, plan, a=None):
        """The checks before any motion or heat: the print bed is in MoveIt's scene, MoveIt has the plan's head, and the print path is free. Raises with the reason."""
        if not self.moveit: self.validation = dict(checked=False, reason='MoveIt is not used: no collision check of the print path or of the approach'); return
        t0 = time.monotonic()
        if not self.add_bed(plan, a=a) or not self.scene_has_bed(a): raise RuntimeError('MoveIt did not accept the print bed: no collision check is possible')
        self.check_head(plan, a); n, bad = self.check_with_moveit(plan, a=a); ix = self.checked_points(plan)
        self.validation = dict(checked=True, states=n, invalid=bad, interval_s=float(np.diff(plan.t[ix]).max()), largest_tool_step_mm=float(np.diff(plan.s[ix]).max()), largest_joint_step_rad=float(np.abs(np.diff(plan.q[ix], axis=0)).max()), obstacles='arm, head, print bed',
                               head=plan.meta.get('head'), bed_origin_base_mm=plan.meta['bed_origin_base_mm'], duration_s=time.monotonic() - t0)
        if bad: raise RuntimeError(f'the print path collides at {len(bad)} of {n} checked points, first at {bad[0][0]:.1f} s: {", ".join(bad[0][1]) or "joint limit"}')
    @staticmethod
    def _message(times, Q, V):
        return JointTrajectory(joint_names=JOINTS, points=[JointTrajectoryPoint(positions=q, velocities=v, time_from_start=dur(t)) for t, q, v in zip(times.tolist(), Q.tolist(), V.tolist())])
    # ---- goals: every answer is tied to its goal. `goal` in the status is the newest trajectory only.
    def _submit(self, client, msg, kind, a=None):
        with self.lock:
            if a: a.check()                                          # under the lock: cancel() comes either before this goal exists or sees it
            self.n += 1; g = Goal(kind, self.n); self.goals.append(g)
            if kind in ('print', 'retreat'): self.goal = g; self.accepted_at = None; self.st.goal, self.st.goal_id, self.st.text = 'sent', g.n, ''
        client.send_goal_async(msg).add_done_callback(lambda f: self._accepted(g, f)); return g
    def _state(self, g, s):
        g.state = s
        if self.goal is g: self.st.goal, self.st.text = s, g.text
    def _accepted(self, g, f):
        try: h = f.result()
        except Exception as x: h = None; g.text = str(x)             # noqa: BLE001
        with self.lock:
            if h is None or not h.accepted: self._finish(g, 'rejected'); return
            g.handle = h; late = g.cancel
            if self.goal is g: self.accepted_at = now()
            self._state(g, 'accepted'); g.answered.set()
        h.get_result_async().add_done_callback(lambda r: self._result(g, r))
        if late: self._request_cancel(g)                             # it was cancelled before the server had accepted it
    def _result(self, g, f):
        with self.lock:
            try: g.response = f.result(); s = {4: 'succeeded', 5: 'canceled', 6: 'aborted'}.get(g.response.status, 'aborted'); g.text = getattr(g.response.result, 'error_string', '')
            except Exception as x: s, g.text = 'aborted', str(x)     # noqa: BLE001
            self._finish(g, s)
    def _finish(self, g, s): g.end = now(); self._state(g, s); self.goals = [x for x in self.goals if x is not g]; g.answered.set(); g.ended.set()
    def _request_cancel(self, g):
        def answer(f):
            try: r = f.result(); ok = bool(r.goals_canceling); why = f'the controller refused to cancel the {g.kind} goal (code {r.return_code})'
            except Exception as x: ok, why = False, str(x)           # noqa: BLE001
            with self.lock:
                if ok: g.ack, g.refused = now(), ''
                elif not g.end: g.refused = why
        g.handle.cancel_goal_async().add_done_callback(answer)
    def _cancel(self, goals):
        for g in goals: g.cancel = True
        for g in goals:
            if g.handle is not None and g.end is None: self._request_cancel(g)
    def _send(self, tr, stamp=None, kind='print'):
        tr.header.stamp = Time(nanoseconds=int((stamp or 0) * 1e9)).to_msg(); self._submit(self.act, FollowJointTrajectory.Goal(trajectory=tr), kind)

    # ---- commands
    def prepare(self, plan):
        a = self.attempt = Attempt(); self.validation = {}
        with self.lock: self.st.goal = 'none'; self.goal = None; self.stopping = []; self.st.cancel_requested = self.st.cancel_acknowledged = None; self.st.cancel_result = ''

        def run():
            end = time.monotonic() + 10
            while self.js is None:
                a.check()
                if time.monotonic() > end: raise TimeoutError('no /joint_states')
                time.sleep(.02)
            self._until(self.act.wait_for_server, 10.0, f'{CTRL} does not answer', a)
            if not self.st.program_running: raise RuntimeError('External Control does not run: start the robot program (or call resend_robot_program)')
            msg = self._message(plan.t, plan.q, plan.qd)             # built now: 40,000 points take a few 100 ms
            a.check(); self.validate(plan, a); a.check(); a.valid = ''                                  # nothing moves and nothing is heated before this line
            if np.abs(self.js[2] - plan.q[0]).max() > 1e-3:
                if not self.moveit: raise RuntimeError('the robot is not at the start pose')
                self.approach = self.move_to(plan.q[0], a=a); end = time.monotonic() + 1.0
                while (d := np.abs(self.js[2] - plan.q[0]).max()) > 1e-3:          # "goal reached" is also reported when the robot program is not running
                    a.check()
                    if time.monotonic() > end: raise RuntimeError(f'the approach ended {np.degrees(d):.2f} deg away from the start pose')
                    time.sleep(.02)
            a.check(); self.msg = msg
            # The controller compares the start time with its own clock, and that clock runs slower during speed scaling. Re-activation sets it to the present time.
            if self.reset_clock:
                try: self._switch([], [CTRL])
                finally: self._switch([CTRL], [])                    # also after a cancel in between: never leave the controller switched off
        a.run(run, 'robot')
    def validated(self): return self.attempt.valid if self.attempt.valid is not None else self.attempt.result
    def prepared(self): return self.attempt.result
    def start(self, plan, t0):
        if self.attempt is None or self.attempt.cancelled: raise RuntimeError('no finished preparation: a cancelled run cannot be started')
        self.hist, self.scale_hist, self.record = [], [], True
        # a start time of None means: begin on arrival (only for the start study)
        self._send(self.msg, None if t0 is None else t0 + self.ros_offset())
    def cancel(self):
        """Stop whatever this adapter has started: a preparation, its approach, a trajectory, also one that the controller has not accepted yet. Can be repeated."""
        with self.lock:
            if self.attempt: self.attempt.cancel()
            self.stopping += [g for g in self.goals if g not in self.stopping and g.kind != 'planning']
            self.st.cancel_requested = now(); self.st.cancel_acknowledged = None; self.st.cancel_result = ''; goals = list(self.goals)
        self._cancel(goals); self._hear()
    def retreat(self, mm):
        q0 = self.js[2]; x0 = self.chain.tcp_mm(q0[None])[0]; n = 60; u = np.linspace(0, 1, n); s = u ** 3 * (10 + u * (-15 + 6 * u)); T = max(1.0, mm / 10)
        Q = self.chain.ik_path(x0 + np.outer(s, [0, 0, mm]), q0=q0, knot=5); self._send(self._message(u * T + .05, Q, np.gradient(Q, u * T, axis=0)), kind='retreat'); return T
    def reset(self):
        s = self.status()
        if s.age > .5: return 'no robot data: check the driver'
        if not s.safety_normal: return f'{s.text}: clear it on the teach pendant'
        if why := self._silent(): return why
        if not s.program_running: return 'External Control does not run: start the robot program (or call resend_robot_program)'
        if s.pending: return 'an earlier robot goal has no result yet: check the driver and MoveIt; if this stays, restart the supervisor'
        self.st.goal = 'none'; return ''
