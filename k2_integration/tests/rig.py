"""Integrated rig: supervisor + official UR driver (URSim or mock hardware) + unmodified Klipper + virtual K2 board.
Every run returns one record with a common time base (seconds after the planned start t0)."""
import atexit
import sys
import threading
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT.parent / 'src/k2_execution')]
import rclpy                                                         # noqa: E402
from rclpy.executors import MultiThreadedExecutor                    # noqa: E402
from k2_execution.extruder_klipper import KlipperExtruder            # noqa: E402
from k2_execution.interfaces import now                              # noqa: E402
from k2_execution.robot_ur import UrRobot                            # noqa: E402
from k2_execution.supervisor import Limits, State, Supervisor        # noqa: E402
from klipper_bench import KlipperBench                               # noqa: E402,F401

SPM = 200 * 16 / 6.9


class Ros:
    def __init__(self, hardware='ursim', moveit=True, **k):
        rclpy.init(); self.node = rclpy.create_node('k2_rig'); self.ex = MultiThreadedExecutor(4); self.ex.add_node(self.node); self.spin = threading.Thread(target=self.ex.spin, daemon=True); self.spin.start(); atexit.register(self.close)          # also after an exception: a spinning thread at exit aborts Python
        from std_msgs.msg import Float32
        self.hb = self.node.create_publisher(Float32, '/k2_execution/heartbeat', 10); self.hardware = hardware; self.robot = UrRobot(self.node, use_moveit=moveit, status_topics=hardware == 'ursim', **k)
        if hardware == 'ursim':
            from std_srvs.srv import Trigger
            from ur_msgs.srv import SetSpeedSliderFraction
            self.SS = SetSpeedSliderFraction; self.Trigger = Trigger; self.sl = self.node.create_client(SetSpeedSliderFraction, '/io_and_status_controller/set_speed_slider')
            self.trig = {n: self.node.create_client(Trigger, n) for n in ('/dashboard_client/pause', '/dashboard_client/play', '/dashboard_client/stop', '/dashboard_client/unlock_protective_stop', '/io_and_status_controller/resend_robot_program')}
        else:
            from std_msgs.msg import Float64MultiArray
            self.F = Float64MultiArray; self.pub = self.node.create_publisher(Float64MultiArray, '/mock_speed_scaling/commands', 1)
    def speed(self, v):
        if self.hardware == 'ursim': self.sl.call_async(self.SS.Request(speed_slider_fraction=float(v)))
        else: self.pub.publish(self.F(data=[float(v)]))
        return now()
    def beat(self, state):
        from k2_execution.watchdog import silence
        from std_msgs.msg import Float32
        self.hb.publish(Float32(data=silence(state)))
    def trigger(self, n): return self.trig[n].call_async(self.Trigger.Request())
    def restart_program(self, tries=6):
        """Operator action after a pause, a stop or a lost link: send External Control again until the robot reports it running for 4 s. Returns the number of attempts."""
        for i in range(tries):
            self.trigger('/io_and_status_controller/resend_robot_program'); time.sleep(2.0); ok = []
            for _ in range(80): s = self.robot.status(); ok.append(s.program_running and s.age < .1); time.sleep(.05)      # 4 s: after a lost link an old "running" can still arrive
            if all(ok): return i + 1
        raise RuntimeError(f'External Control does not restart: {self.robot.status()}')
    def close(self):
        if self.ex is None: return
        ex, self.ex = self.ex, None; ex.shutdown(timeout_sec=1.0); self.spin.join(2.0); rclpy.try_shutdown()


def execute(ros, bench, plan, limits=None, hooks=(), on_arm=None, timeout=None, verbose=True, ext=None, temp_wait=120, sup=None):
    """hooks: [(plan time, function)] called once each. Returns (supervisor, record)."""
    ext = ext or KlipperExtruder(bench.sock); lim = limits or Limits(robot_lag=0.0336 if ros.hardware == 'ursim' else 0.002); sup = sup or Supervisor(ros.robot, ext, lim); ext.moves, ext.polls = [], []
    sup.load(plan); sup.prepare(autostart=True); todo = sorted(hooks, key=lambda h: h[0]); fired = []; end = time.monotonic() + (timeout or plan.duration + temp_wait + 60); tick = []
    while sup.state not in (State.COMPLETED, State.FAULT, State.IDLE):
        a = now(); b = sup.state; sup.tick()
        if b != sup.state and sup.state == State.ARMED and on_arm: on_arm(sup)
        while todo and sup.state == State.PRINTING and a - sup.t0 >= todo[0][0]: h = todo.pop(0); fired.append((now() - sup.t0, h[1](sup)))
        if time.monotonic() > end: sup.abort('TEST_TIMEOUT', 'test time-out'); end += 60
        if len(tick) % 5 == 0: ros.beat(sup.state.value)
        tick.append((b.value, now() - a)); time.sleep(max(0.0, .01 - (now() - a)))
    time.sleep(1.2 if sup.state == State.COMPLETED else .3); t0 = getattr(sup, 't0', now())
    R = dict(t0=t0, events=[(e.t - t0, e.kind, e.text, e.data) for e in sup.events], state=sup.state.value, fault=sup.fault, fired=fired, evidence=sup.evidence, tick_max_s={k: max(v for s, v in tick if s == k) for k in {s for s, _ in tick}}, trims=ext.trims[-1], drift=ext.status().drift, late=ext.status().late)
    h = ros.robot.hist; R['rt'] = np.array([x[0] for x in h]) - t0; R['rq'] = np.array([x[2] for x in h]).reshape(-1, 6); R['rage'] = np.array([x[1] - x[0] for x in h]); R['scaling'] = np.array([(a - t0, b) for a, b in ros.robot.scale_hist]).reshape(-1, 2)
    try:
        s = bench.steps(); s = s[s[:, 0] > t0 - .5]; z = bench.do('stopped'); R['board_stop'] = None if z is None or z[0] < t0 - 5 else (z[0] - t0, z[1])
        if R['board_stop']: s = s[s[:, 0] <= z[0]]                   # steps scheduled after the stop are discarded by the firmware
        R['st'], R['sarr'], R['sg'] = s[:, 0] - t0, s[:, 1] - t0, s[:, 2].astype(int)
    except (EOFError, BrokenPipeError): R['st'] = R['sarr'] = R['sg'] = np.zeros(0)
    R['moves'] = [(q, a - ext.pt0, *r) for q, a, *r in ext.moves] if ext.pt0 else []; R['polls'] = np.array([(a - t0, *b) for a, *b in ext.polls]); R['samples'] = np.array([(x.t - t0, x.plan_t, x.robot_t, x.lag_mm, x.off_mm, x.scaling, x.temperature, x.e_plan, x.clock) for x in sup.samples]).reshape(-1, 9)
    if verbose: print(f"{plan.meta['name']}: {sup.state.value}", sup.fault or '', '| steps', int(R['sg'].sum()) if len(R['sg']) else 0, 'of', round(plan.e[-1] * SPM, 1), flush=True)
    ext.close(); return sup, R
