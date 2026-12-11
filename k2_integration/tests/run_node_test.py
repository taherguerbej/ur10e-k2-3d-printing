#!/usr/bin/env python3
"""The supervisor as a ROS 2 node, operated only through its services: normal use, stop and abort before the start, restart after an aborted start,
plans that must be refused, and what happens when its process is killed (with and without the watchdog).

  run_node_test.py KLIPPER_DIR KLIPPY_PYTHON OUT_DIR [--hardware ursim|mock] [--only CASE ...]
Every case has an expected outcome. Exit code 1: at least one case ended differently."""
import argparse, json, os, signal, subprocess, sys, tempfile, threading, time                         # noqa: E401
from pathlib import Path
import numpy as np
K2 = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(K2 / 'tests'), str(K2.parent / 'src/k2_execution')]
import rclpy                                                         # noqa: E402
from rclpy.executors import SingleThreadedExecutor                   # noqa: E402
from sensor_msgs.msg import JointState                               # noqa: E402
from std_msgs.msg import String                                      # noqa: E402
from std_srvs.srv import Trigger                                     # noqa: E402
from klipper_bench import KlipperBench                               # noqa: E402
from k2_execution.extruder_klipper import Api                        # noqa: E402
from k2_execution.interfaces import now                              # noqa: E402
from k2_execution.kinematics import JOINTS, Chain, urdf              # noqa: E402
from k2_execution.plan import make                                   # noqa: E402


class Probe:
    def __init__(self):
        rclpy.init(); self.n = rclpy.create_node('node_test'); self.states, self.js, self.dog, self.q = [], [], [], None; from rclpy.qos import DurabilityPolicy, QoSProfile
        self.n.create_subscription(String, '/k2_supervisor/state', lambda m: self.states.append((now(), m.data)), QoSProfile(depth=10, durability=DurabilityPolicy.TRANSIENT_LOCAL)); self.n.create_subscription(JointState, '/joint_states', self._joints, 50); self.n.create_subscription(String, '/k2_execution/watchdog', lambda m: self.dog.append((now(), m.data)), 10)
        self.cl = {s: self.n.create_client(Trigger, '/k2_supervisor/' + s) for s in ('prepare', 'start', 'stop', 'abort', 'reset')}; self.ex = SingleThreadedExecutor(); self.ex.add_node(self.n); self.th = threading.Thread(target=self.ex.spin, daemon=True); self.th.start()
    def _joints(self, m): self.js.append((now(), np.abs(m.velocity).max())); self.q = np.array([m.position[m.name.index(j)] for j in JOINTS])
    def call(self, s):
        assert self.cl[s].wait_for_service(15.0), s; f = self.cl[s].call_async(Trigger.Request()); end = time.monotonic() + 30
        while not f.done() and time.monotonic() < end: time.sleep(.005)
        return f.result().success, f.result().message
    def until(self, name, t=90):
        end = time.monotonic() + t
        while time.monotonic() < end:
            if self.states and self.states[-1][1] == name: return True
            time.sleep(.02)
        raise TimeoutError(f'{name}: last states {[s for _, s in self.states[-4:]]}')
    def move(self, q, T=5.0):
        """Put the arm somewhere else, so that the next preparation needs an approach move. Test set-up only."""
        from control_msgs.action import FollowJointTrajectory
        from rclpy.action import ActionClient
        from trajectory_msgs.msg import JointTrajectoryPoint
        from builtin_interfaces.msg import Duration
        self.ac = getattr(self, 'ac', None) or ActionClient(self.n, FollowJointTrajectory, '/scaled_joint_trajectory_controller/follow_joint_trajectory'); assert self.ac.wait_for_server(10.0); g = FollowJointTrajectory.Goal(); g.trajectory.joint_names = JOINTS
        g.trajectory.points = [JointTrajectoryPoint(positions=[float(x) for x in q], velocities=[0.0] * 6, time_from_start=Duration(sec=int(T)))]; self.ac.send_goal_async(g); end = time.monotonic() + T + 5
        while np.abs(self.q - q).max() > 1e-3:
            if time.monotonic() > end: raise TimeoutError(f'set-up move: {np.abs(self.q - q).max():.3f} rad away')
            time.sleep(.05)
        time.sleep(.5)
    def moving(self, t=30):
        end = time.monotonic() + t
        while time.monotonic() < end:
            if self.js and self.js[-1][1] > .05: return now()
            time.sleep(.002)
        raise TimeoutError('the arm does not move')
    def motion_after(self, t): mv = [x[0] for x in self.js if x[0] > t and x[1] > 2e-3]; return mv[-1] - t if mv else 0.0
    def close(self): self.ex.shutdown(timeout_sec=1.0); self.th.join(2); rclpy.try_shutdown()



def klipper(b):
    """What Klipper itself says, over a connection of the test."""
    c = Api(b.sock, 2.0); s = c.call('objects/query', objects=dict(webhooks=['state'], extruder=['target', 'temperature']))['status']; c.close(); return dict(state=s['webhooks']['state'], target_c=s['extruder']['target'], temperature_c=round(s['extruder']['temperature'], 1))


class Log:
    """The supervisor's own records (events) from the log of its process."""
    def __init__(self, f): self.f, self.at = f, f.stat().st_size if f.exists() else 0
    def lines(self, word): return [x.split(']: ', 1)[-1] for x in self.f.read_text()[self.at:].splitlines() if word in x]


def case_services(P, b, node, log):
    c = [('start while IDLE', *P.call('start')), ('prepare', *P.call('prepare'))]; P.until('WAITING_FOR_READINESS'); P.call('start'); P.until('PRINTING'); time.sleep(8.0); c.append(('stop', *P.call('stop'))); P.until('IDLE', 30); hot = klipper(b)
    c.append(('prepare again', *P.call('prepare'))); P.until('WAITING_FOR_READINESS'); c.append(('start', *P.call('start'))); P.until('PRINTING'); time.sleep(3); c.append(('abort', *P.call('abort'))); P.until('FAULT', 30); c.append(('prepare while in FAULT', *P.call('prepare'))); c.append(('reset', *P.call('reset'))); P.until('IDLE', 30)
    ok = [x[1] for x in c] == [False, True, True, True, True, True, False, True] and hot['target_c'] > 180 and len(log.lines('stopped  {')) == 2; return dict(calls=c, klipper_after_controlled_stop=hot, expected=ok)


def cancel_before_start(P, b, log, start, when, command):
    """when: checking (before any motion), approach (arm moving), waiting. The arm must stop, the heater target must become and stay zero."""
    P.move(start + [1.2, 0, 0, 0, 0, 0]); P.states.clear(); t0 = now(); ok, why = P.call('prepare'); assert ok, why
    if when == 'approach': P.moving(); time.sleep(.5)
    if when == 'waiting': P.until('WAITING_FOR_READINESS')
    before = klipper(b); t = now(); P.call(command); P.until('IDLE' if command == 'stop' else 'FAULT', 20); t1 = now(); k = klipper(b); stopped = P.motion_after(t); time.sleep(5.0); late = P.motion_after(t1); k2 = klipper(b)
    R = dict(stopped_when=when, command=command, klipper_before=before, reported_after_s=t1 - t, arm_moved_before_the_command=bool(P.motion_after(t0)) if when != 'checking' else any(x[1] > 2e-3 for x in P.js if t0 < x[0] < t), arm_moves_for_s_after_the_command=stopped, klipper_when_reported=k, klipper_5_s_later=k2, motion_in_the_5_s_after_the_report_s=late, states=[s for _, s in P.states], evidence=log.lines('stopped  {')[-1:])
    R['expected'] = k == dict(k, state='ready', target_c=0.0) and k2 == dict(k2, state='ready', target_c=0.0) and late == 0 and stopped < 0.6 and (when != 'checking' or (not R['arm_moved_before_the_command'] and stopped == 0)) and bool(R['evidence'])
    if command == 'abort': R['reset'] = P.call('reset'); R['expected'] &= R['reset'][0]; P.until('IDLE', 40)
    return R


def case_before_start(P, b, node, log, start): return {f'{c}_while_{w}': cancel_before_start(P, b, log, start, w, c) for c, w in (('stop', 'checking'), ('stop', 'approach'), ('abort', 'approach'), ('stop', 'waiting'), ('abort', 'waiting'))}


def case_restart(P, b, node, log):
    """The first start is aborted after its confirmation, while ARMED. The second run on the same node needs its own confirmation, and prints."""
    P.call('prepare'); P.until('WAITING_FOR_READINESS'); P.call('start'); P.until('ARMED'); end = time.monotonic() + 5
    while not log.lines('start confirmed') and time.monotonic() < end: time.sleep(.002)
    s1 = P.states[-1][1]; P.call('abort'); P.until('FAULT', 20); r = P.call('reset'); P.until('IDLE', 40); first = [s for _, s in P.states]; P.states.clear(); P.call('prepare'); P.until('WAITING_FOR_READINESS'); P.call('start'); P.until('PRINTING'); n = len(log.lines('start confirmed')); time.sleep(4); P.call('stop'); P.until('IDLE', 30)
    return dict(aborted_in=s1, first=first, reset=r, second=[s for _, s in P.states], confirmations=n, expected=s1 == 'ARMED' and 'PRINTING' not in first and n == 2)


def case_refused(P, b, node, log, start, what):
    """The same prepare service, a plan or a MoveIt that must be refused: no motion, no heat, and a reason for the operator."""
    P.move(start + [.6, 0, 0, 0, 0, 0]); t = now(); P.states.clear(); P.call('prepare'); P.until('FAULT', 90); k = klipper(b); why = log.lines('fault PREPARATION'); m = P.motion_after(t)
    return dict(what=what, states=[s for _, s in P.states], reason=why, arm_moved_for_s=m, klipper=k, expected=m == 0 and k['target_c'] == 0 and bool(why) and 'collides' in why[0] if what == 'path 5 mm below the bed surface' else m == 0 and k['target_c'] == 0 and bool(why) and 'print bed' in why[0])


def case_killed(P, b, node, log, start, dog, approach):
    if approach: P.move(start + [1.5, 0, 0, 0, 0, 0]); P.call('prepare'); P.moving(); time.sleep(.4)
    else: P.call('prepare'); P.until('WAITING_FOR_READINESS'); P.call('start'); P.until('PRINTING'); time.sleep(8.0)
    P.dog.clear(); t = now(); os.killpg(node.pid, signal.SIGKILL); time.sleep(6); v = [x for x in P.js if x[0] > t]; mv = [x for x in v if x[1] > 2e-3]; st = b.steps(); st = st[st[:, 0] > t]; z = b.do('stopped')
    st = st if z is None else st[st[:, 0] <= z[0]]; still = v[-1][0] - mv[-1][0] > .5 if mv else True
    R = dict(arm_stops_after_ms=1e3 * (mv[-1][0] - t) if still and mv else None, arm_still_moving_after_6_s=not still, last_step_after_ms=1e3 * (st[-1, 0] - t) if len(st) else 0.0, klipper='shut down: ' + z[1] if z else 'runs dry, no shutdown, heater stays on', watchdog=[(x - t, s) for x, s in P.dog])
    R['expected'] = (still and z is not None and len(P.dog) == 2 and 'robot: stopped' in P.dog[1][1] and 'extruder: stopped' in P.dog[1][1] and (mv[-1][0] - t if mv else 0) < (2.0 if approach else 1.0)) if dog else not still; return R


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('klipper', type=Path); ap.add_argument('python', type=Path); ap.add_argument('out', type=Path); ap.add_argument('--hardware', default='ursim'); ap.add_argument('--only', nargs='*')
    a = ap.parse_args(); a.out.mkdir(parents=True, exist_ok=True); w = Path(tempfile.mkdtemp(prefix='k2_node_')); plan = make((K2 / 'benchmark/gcode/towers.gcode').read_text(), 'towers'); plan.save(w / 'plan'); start = plan.q[0].copy()
    ch = Chain(urdf()); low = make((K2 / 'benchmark/gcode/towers.gcode').read_text(), 'towers, 5 mm too low', chain=ch); low.xyz = low.xyz - [0, 0, 5.0]; low.q = ch.ik_path(low.xyz); low.save(w / 'low')
    P = Probe(); from moveit_msgs.srv import ApplyPlanningScene; P.n.create_service(ApplyPlanningScene, '/test/refused_scene', lambda rq, rs: (setattr(rs, 'success', False), rs)[1])
    f = a.out / f'node_{a.hardware}.json'; R = json.loads(f.read_text()) if a.only and f.exists() else {}; sh = dict(start_new_session=True, stdout=open(w / 'nodes.log', 'a'), stderr=subprocess.STDOUT)
    run = lambda exe, *x: subprocess.Popen([sys.executable, '-W', 'ignore', '-m', 'k2_execution.' + exe, *x], **sh)                                                   # noqa: E731
    CASES = dict(services=case_services, before_start=lambda *x: case_before_start(*x, start), restart=case_restart, refused_path=lambda *x: case_refused(*x, start, 'path 5 mm below the bed surface'), refused_scene=lambda *x: case_refused(*x, start, 'MoveIt refuses the scene with the print bed'),
                 killed_without_watchdog=lambda *x: case_killed(*x, start, False, False), killed_with_watchdog=lambda *x: case_killed(*x, start, True, False), killed_during_approach=lambda *x: case_killed(*x, start, True, True))
    names = a.only or list(CASES); bad = []
    for n in names:
        P.states.clear(); node = dog = None
        with KlipperBench(a.klipper.absolute(), a.python.absolute(), temp=209.0, ppm=30.0) as b:
            log = Log(w / 'nodes.log')
            try:
                node = run('node', '--klipper', b.sock, *(['--mock'] if a.hardware == 'mock' else []), '--ros-args', '-p', f'plan:={w / ("low" if n == "refused_path" else "plan")}', *(['-r', '/apply_planning_scene:=/test/refused_scene'] if n == 'refused_scene' else [])); dog = run('watchdog', '--klipper', b.sock) if n != 'killed_without_watchdog' else None
                P.until('IDLE', 20); end = time.monotonic() + 10
                while P.q is None and time.monotonic() < end: time.sleep(.05)
                r = CASES[n](P, b, node, log)
            except Exception as x: r = dict(error=f'{type(x).__name__}: {x}', states=[s for _, s in P.states], log=log.lines('')[-12:], expected=False)                    # noqa: BLE001
            finally:
                for p in (node, dog):
                    if p and p.poll() is None: os.killpg(p.pid, signal.SIGINT)
                if n == 'killed_without_watchdog':                   # the test must stop the arm itself
                    from action_msgs.srv import CancelGoal
                    c = P.n.create_client(CancelGoal, '/scaled_joint_trajectory_controller/follow_joint_trajectory/_action/cancel_goal'); c.wait_for_service(5.0); c.call_async(CancelGoal.Request()); time.sleep(1)
        R[n] = r; f.write_text(json.dumps(R, indent=1, default=str) + '\n'); P.js = P.js[-1000:]
        for k, x in (r.items() if n == 'before_start' and 'error' not in r else [(n, r)]):
            if not x['expected']: bad.append(k)
            print(f"{'as expected' if x['expected'] else 'NOT AS EXPECTED':16} {k}: {json.dumps({i: j for i, j in x.items() if i != 'expected'}, default=str)}", flush=True)
    P.close(); (a.out / 'nodes.log').write_text((w / 'nodes.log').read_text()); print('not as expected:', bad or 'none'); sys.exit(bool(bad))
