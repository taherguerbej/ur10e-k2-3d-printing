"""ROS 2 node around the supervisor.

  ros2 run k2_execution supervisor --klipper /path/to/klippy.sock [--no-moveit] [--mock]
Services (std_srvs/Trigger): ~/prepare ~/start ~/stop ~/abort ~/reset. Parameter: plan (directory written by k2_execution.plan).
Topics: ~/state (std_msgs/String), /diagnostics, /extruder/status (printing_interfaces/ExtruderStatus), /k2_execution/heartbeat (for the watchdog)."""
import argparse
import sys
import threading

import rclpy
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from printing_interfaces.msg import ExtruderStatus as ExtruderMsg
from rclpy.executors import MultiThreadedExecutor
from rclpy.qos import DurabilityPolicy, QoSProfile
from std_msgs.msg import Float32, String
from std_srvs.srv import Trigger

from .extruder_klipper import KlipperExtruder
from .plan import Plan
from .robot_ur import UrRobot
from .supervisor import Limits, State, Supervisor
from .watchdog import silence

LEVEL = {State.FAULT: DiagnosticStatus.ERROR, State.ABORTING: DiagnosticStatus.ERROR, State.WAITING_FOR_READINESS: DiagnosticStatus.WARN}


class SupervisorNode:
    def __init__(self, node, sock, moveit=True, mock=False):
        self.n = node; node.declare_parameter('plan', ''); node.declare_parameter('robot_lag', 0.002 if mock else 0.0336); self.lock = threading.RLock()
        self.sup = Supervisor(UrRobot(node, use_moveit=moveit, status_topics=not mock), KlipperExtruder(sock), Limits(robot_lag=node.get_parameter('robot_lag').value), log=self._log)
        q = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL); self.state = node.create_publisher(String, '~/state', q); self.diag = node.create_publisher(DiagnosticArray, '/diagnostics', 10)
        self.ext = node.create_publisher(ExtruderMsg, '/extruder/status', 10); self.beat = node.create_publisher(Float32, '/k2_execution/heartbeat', 10)
        for s in ('prepare', 'start', 'stop', 'abort', 'reset'): node.create_service(Trigger, '~/' + s, lambda rq, rs, s=s: self._call(s, rs))
        node.create_timer(.01, self._tick); node.create_timer(.05, self._heartbeat); node.create_timer(.5, self._report); self.state.publish(String(data=self.sup.state.value))

    def _log(self, e):
        s = f'{e.kind} {e.text} {e.data or ""}'; log = self.n.get_logger()                          # two separate lines: rclpy allows one severity per line of code
        if e.kind in ('fault', 'stop not confirmed'): log.error(s)
        else: log.info(s)
        if e.kind == 'state': self.state.publish(String(data=e.text))

    def _call(self, name, rs):
        with self.lock:
            try:
                if name == 'prepare': self.sup.load(Plan.load(self.n.get_parameter('plan').value))
                r = getattr(self.sup, name)(); why = '; '.join(r) if isinstance(r, list) else ''; rs.success, rs.message = not why, why or self.sup.state.value
            except Exception as x: rs.success, rs.message = False, str(x)                             # noqa: BLE001
        return rs

    def _tick(self):
        with self.lock: self.sup.tick()
    def _heartbeat(self): self.beat.publish(Float32(data=silence(self.sup.state.value)))

    def _report(self):
        s, x, r = self.sup, self.sup.ext.status(), self.sup.robot.status(); f = s.fault or {}; last = s.samples[-1] if s.samples else None
        v = dict(state=s.state.value, fault=f.get('code', ''), fault_text=f.get('text', ''), waiting_for='; '.join(getattr(s, 'missing', []) if s.state == State.WAITING_FOR_READINESS else []), plan_time_s=f'{last.plan_t:.2f}' if last else '', tool_behind_plan_mm=f'{last.lag_mm:.3f}' if last else '',
                 klipper=x.state, gcode_ahead_s=f'{x.ahead:.2f}', temperature_c=f'{x.temperature:.1f}', clock_difference_ms=f'{1e3 * x.drift:.2f}', robot_speed_scaling=f'{r.speed_scaling:.2f}', path_check=str(s.robot.validation), **{f'stop_{k}': e['outcome'] for k, e in s.evidence.items()})
        d = DiagnosticStatus(name='k2_execution: supervisor (not a safety function)', level=LEVEL.get(s.state, DiagnosticStatus.OK), message=s.state.value, values=[KeyValue(key=k, value=str(a)) for k, a in v.items()]); m = DiagnosticArray(status=[d]); m.header.stamp = self.n.get_clock().now().to_msg(); self.diag.publish(m)
        lim = s.plan.meta['planner'] if s.plan else {}
        self.ext.publish(ExtruderMsg(interface_version=1, backend='klipper (K2 head)', supported=['temperature', 'printing_plan', 'controlled_stop', 'emergency_stop'], feedback_source='temperature measured; filament commanded by Klipper, not measured',
                                     source_time_s=float(x.t), connected=x.state != 'disconnected', ready=x.state == 'ready', fault=f.get('code', '') or ('motor fault line PB12' if x.stall_line else ''), temperature_c=float(x.temperature), target_c=float(x.target),
                                     filament_mm=float(last.e_plan) if last else 0.0, max_rate_mm_s=float(lim.get('e_vmax', 0.0)), max_temperature_c=290.0, min_extrusion_temperature_c=180.0, watchdog_s=0.3))


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument('--klipper', required=True); a.add_argument('--no-moveit', action='store_true'); a.add_argument('--mock', action='store_true'); k, rest = a.parse_known_args()
    rclpy.init(args=[sys.argv[0], *rest]); n = rclpy.create_node('k2_supervisor'); SupervisorNode(n, k.klipper, not k.no_moveit, k.mock); ex = MultiThreadedExecutor(4); ex.add_node(n)
    try: ex.spin()
    except KeyboardInterrupt: pass


if __name__ == '__main__': main()
