"""Independent process that stops both machines when the supervisor dies or hangs.

Needed because the robot controller owns the whole trajectory: if the supervisor process disappears, the arm would continue to the end of the
part while Klipper runs out of commands after about one second. Heartbeat: /k2_execution/heartbeat (std_msgs/Bool, true = motion active).
Like the supervisor, this is not a safety function."""
import argparse
import time

import rclpy
from action_msgs.srv import CancelGoal
from std_msgs.msg import Bool, String

from .extruder_klipper import Api
from .robot_ur import CTRL

TIMEOUT = 0.30


class Watchdog:
    def __init__(self, node, sock):
        self.n, self.sock, self.last, self.active, self.api = node, sock, None, False, None; self.tripped = None
        node.create_subscription(Bool, '/k2_execution/heartbeat', self.beat, 10); self.c = node.create_client(CancelGoal, f'/{CTRL}/follow_joint_trajectory/_action/cancel_goal'); self.pub = node.create_publisher(String, '/k2_execution/watchdog', 10); node.create_timer(.02, self.check)
    def beat(self, m):
        self.last, self.active = time.monotonic(), m.data
        if m.data and self.api is None:
            try: self.api = Api(self.sock, 1.0)                      # opened in advance
            except OSError: pass
    def check(self):
        if not self.active or time.monotonic() - self.last < TIMEOUT: return
        self.active = False; self.tripped = time.monotonic(); why = []
        self.c.call_async(CancelGoal.Request())                      # an empty request cancels every goal of the controller
        try: (self.api or Api(self.sock, 1.0)).call('emergency_stop', timeout=1.0)
        except Exception as x: why.append(str(x))                    # noqa: BLE001
        self.api = None; self.pub.publish(String(data='supervisor lost: both machines stopped ' + '; '.join(why))); self.n.get_logger().error(f'supervisor lost, robot goal cancelled, Klipper emergency stop {why or "accepted"}')


def main():
    a = argparse.ArgumentParser(description=__doc__); a.add_argument('--klipper', required=True, help='API socket of klippy'); k, _ = a.parse_known_args()
    rclpy.init(); n = rclpy.create_node('k2_watchdog'); Watchdog(n, k.klipper)
    try: rclpy.spin(n)
    except KeyboardInterrupt: pass


if __name__ == '__main__': main()
