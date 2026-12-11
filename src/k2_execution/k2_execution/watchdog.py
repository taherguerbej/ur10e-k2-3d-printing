"""Independent process that stops both machines when the supervisor dies or hangs.

Needed because the robot controller owns the whole trajectory: if the supervisor process disappears, the arm would continue to the end of the
part while Klipper runs out of commands after about one second. Heartbeat: /k2_execution/heartbeat (std_msgs/Float32): how long the supervisor
may stay silent from now on [s]; 0 = nothing can move or heat. /k2_execution/watchdog says first what was requested, and later what was SEEN.
Like the supervisor, this is not a safety function."""
import argparse
import threading
import time

import rclpy
from action_msgs.srv import CancelGoal
from sensor_msgs.msg import JointState
from std_msgs.msg import Float32, String

from .extruder_klipper import Api
from .interfaces import now
from .robot_ur import CTRL

TIMEOUT = 0.30                                                       # with a trajectory in the robot controller (also during the retreat)
BEFORE_START = 1.0                                                   # preparing and waiting: handing over a long trajectory blocks the supervisor for up to 0.35 s, 2 s before the first motion
GIVE_UP = 5.0                                                        # after this long without evidence the outcome stays unknown


def silence(state):
    """Content of the heartbeat in a state of the supervisor."""
    return {'PREPARING': BEFORE_START, 'WAITING_FOR_READINESS': BEFORE_START, 'ARMED': TIMEOUT, 'PRINTING': TIMEOUT, 'ABORTING': TIMEOUT}.get(state, 0.0)


class Watchdog:
    def __init__(self, node, sock):
        self.n, self.sock, self.last, self.allowed, self.api = node, sock, None, 0.0, None; self.tripped = None; self.js = []; self.kl = {}
        node.create_subscription(Float32, '/k2_execution/heartbeat', self.beat, 10); node.create_subscription(JointState, '/joint_states', self.joints, 10)
        self.c = node.create_client(CancelGoal, f'/{CTRL}/follow_joint_trajectory/_action/cancel_goal'); self.pub = node.create_publisher(String, '/k2_execution/watchdog', 10); node.create_timer(.02, self.check)
    def beat(self, m):
        self.last, self.allowed = time.monotonic(), float(m.data)
        if self.allowed and self.api is None:
            try: self.api = Api(self.sock, 1.0)                      # opened in advance
            except OSError: pass
    def joints(self, m):
        if self.tripped is not None: self.js.append((now(), max(abs(v) for v in m.velocity)))
    def say(self, s): self.pub.publish(String(data=s)); self.n.get_logger().error(s)

    def check(self):
        if self.tripped is not None: return self.observe()
        if not self.allowed or time.monotonic() - self.last < self.allowed: return
        self.allowed = 0.0; self.js, self.kl = [], {}; self.tripped = self.asked = now(); self.cancel(); threading.Thread(target=self.klipper, args=(self.api, self.kl), daemon=True).start(); self.api = None
        self.say('supervisor lost: cancel sent to the robot, emergency stop sent to Klipper')
    def cancel(self):
        self.asked = now()
        if self.c.service_is_ready(): self.c.call_async(CancelGoal.Request())        # an empty request cancels every goal of the controller: approach, print, retreat
    def klipper(self, api, out):
        """In its own thread: a Klipper that does not answer must not delay the robot. The stop counts when Klipper itself reports the shutdown."""
        end = time.monotonic() + GIVE_UP
        while time.monotonic() < end:
            try:
                api = api or Api(self.sock, 1.0)
                if 'asked' not in out: api.call('emergency_stop', timeout=1.0); out['asked'] = now()
                if api.call('objects/query', timeout=1.0, objects=dict(webhooks=['state']))['status']['webhooks']['state'] == 'shutdown': out['seen'] = now(); api.close(); return
                out['why'] = 'Klipper still runs'
            except Exception as x: out['why'] = str(x); api = None   # noqa: BLE001
            time.sleep(.05)
    def observe(self):
        t = now(); v = self.js[-200:]; w = [x for x in v if x[0] > t - .1]; fresh = bool(w) and t - w[-1][0] < .06; still = fresh and len(w) >= 3 and max(x[1] for x in w) < 2e-3 and t - self.tripped > .15
        if not still and t - self.asked > .5: self.cancel()          # also a goal that the controller accepted only after the first request
        if not (still and 'seen' in self.kl) and t - self.tripped < GIVE_UP: return
        r = f'robot: stopped, seen {t - self.tripped:.2f} s after the request' if still else 'robot: still moving' if fresh else 'robot: unknown (no joint states)'
        self.say(f'supervisor lost; {r}; ' + (f'extruder: stopped, Klipper reported its shutdown {self.kl["seen"] - self.tripped:.2f} s after the request' if 'seen' in self.kl else f'extruder: unknown ({self.kl.get("why", "no answer")})')); self.tripped = None


def main():
    a = argparse.ArgumentParser(description=__doc__); a.add_argument('--klipper', required=True, help='API socket of klippy'); k, _ = a.parse_known_args()
    rclpy.init(); n = rclpy.create_node('k2_watchdog'); Watchdog(n, k.klipper)
    try: rclpy.spin(n)
    except KeyboardInterrupt: pass


if __name__ == '__main__': main()
