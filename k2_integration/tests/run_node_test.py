#!/usr/bin/env python3
"""The supervisor as a ROS 2 node, operated through its services, and what happens when its process is killed (with and without the watchdog).

  run_node_test.py KLIPPER_DIR KLIPPY_PYTHON OUT_DIR [--hardware ursim|mock]"""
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
from k2_execution.interfaces import now                              # noqa: E402
from k2_execution.plan import make                                   # noqa: E402


class Probe:
    def __init__(self):
        rclpy.init(); self.n = rclpy.create_node('node_test'); self.states, self.js = [], []; from rclpy.qos import DurabilityPolicy, QoSProfile
        self.n.create_subscription(String, '/k2_supervisor/state', lambda m: self.states.append((now(), m.data)), QoSProfile(depth=10, durability=DurabilityPolicy.TRANSIENT_LOCAL)); self.n.create_subscription(JointState, '/joint_states', lambda m: self.js.append((now(), np.abs(m.velocity).max())), 50)
        self.cl = {s: self.n.create_client(Trigger, '/k2_supervisor/' + s) for s in ('prepare', 'start', 'stop', 'abort', 'reset')}; self.ex = SingleThreadedExecutor(); self.ex.add_node(self.n); self.th = threading.Thread(target=self.ex.spin, daemon=True); self.th.start()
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
    def close(self): self.ex.shutdown(timeout_sec=1.0); self.th.join(2); rclpy.try_shutdown()


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('klipper', type=Path); ap.add_argument('python', type=Path); ap.add_argument('out', type=Path); ap.add_argument('--hardware', default='ursim')
    a = ap.parse_args(); a.out.mkdir(parents=True, exist_ok=True); w = Path(tempfile.mkdtemp(prefix='k2_node_')); make((K2 / 'benchmark/gcode/towers.gcode').read_text(), 'towers').save(w / 'plan'); P = Probe(); R = {}; sh = dict(start_new_session=True, stdout=open(w / 'nodes.log', 'a'), stderr=subprocess.STDOUT)
    run = lambda exe, *x: subprocess.Popen([sys.executable, '-W', 'ignore', '-m', 'k2_execution.' + exe, *x], **sh)                                                   # noqa: E731
    for n in ('services', 'killed_without_watchdog', 'killed_with_watchdog'):
        P.states.clear()
        with KlipperBench(a.klipper.absolute(), a.python.absolute(), temp=209.0, ppm=30.0) as b:
            node = run('node', '--klipper', b.sock, *(['--mock'] if a.hardware == 'mock' else []), '--ros-args', '-p', f'plan:={w / "plan"}'); dog = run('watchdog', '--klipper', b.sock) if n != 'killed_without_watchdog' else None
            try:
                P.until('IDLE', 20); log = [('start while IDLE', *P.call('start'))] if n == 'services' else []; log.append(('prepare', *P.call('prepare'))); P.until('WAITING_FOR_READINESS'); end = time.monotonic() + 60
                P.call('start'); P.until('PRINTING'); t0 = now(); time.sleep(8.0)
                if n == 'services':
                    log.append(('stop', *P.call('stop'))); P.until('IDLE', 30); log.append(('prepare again', *P.call('prepare'))); P.until('WAITING_FOR_READINESS'); log.append(('start', *P.call('start'))); P.until('PRINTING'); time.sleep(3); log.append(('abort', *P.call('abort'))); P.until('FAULT', 30); log.append(('prepare while in FAULT', *P.call('prepare'))); log.append(('reset', *P.call('reset'))); P.until('IDLE', 30)
                    R[n] = dict(calls=log, states=[s for _, s in P.states]); [print(f'   {x[0]:24} accepted {x[1]}  {x[2]}') for x in log]; print('services:', ' > '.join(R[n]['states']))
                else:
                    t = now(); os.killpg(node.pid, signal.SIGKILL); time.sleep(6); v = [x for x in P.js if x[0] > t]; mv = [x for x in v if x[1] > 2e-3]; st = b.steps(); st = st[st[:, 0] > t]; z = b.do('stopped')
                    st = st if z is None else st[st[:, 0] <= z[0]]; still = v[-1][0] - mv[-1][0] > .5 if mv else True; R[n] = dict(arm_stops_after_ms=1e3 * (mv[-1][0] - t) if still and mv else None, arm_still_moving_after_6_s=not still, last_step_after_ms=1e3 * (st[-1, 0] - t) if len(st) else 0.0, klipper='shut down: ' + z[1] if z else 'runs dry, no shutdown, heater stays on')
                    print(n, R[n], flush=True)
            finally:
                for p in (node, dog):
                    if p and p.poll() is None: os.killpg(p.pid, signal.SIGINT)
                if n == 'killed_without_watchdog':                   # the test must stop the arm itself
                    from action_msgs.srv import CancelGoal
                    c = P.n.create_client(CancelGoal, '/scaled_joint_trajectory_controller/follow_joint_trajectory/_action/cancel_goal'); c.wait_for_service(5.0); c.call_async(CancelGoal.Request()); time.sleep(1)
        (a.out / f'node_{a.hardware}.json').write_text(json.dumps(R, indent=1) + '\n')
    P.close(); print((w / 'nodes.log').read_text()[-600:] if not all(k in R for k in ('services', 'killed_with_watchdog')) else 'done')
