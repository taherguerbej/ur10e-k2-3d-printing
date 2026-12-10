import rclpy
from rclpy.node import Node
from rclpy.executors import ExternalShutdownException
from printing_interfaces.msg import ExtruderStatus
from printing_interfaces.srv import ExtruderCommand, MockStep
from .extruder import MockExtruder, Settings


class ExtruderNode(Node):
    def __init__(self):
        super().__init__("mock_extruder")
        config = {
            k: self.declare_parameter(k, v).value for k, v in vars(Settings()).items()
        }
        self.motor = MockExtruder(Settings(**config))
        self.publisher = self.create_publisher(ExtruderStatus, "extruder/status", 10)
        self.create_service(ExtruderCommand, "extruder/command", self.command)
        self.create_service(MockStep, "extruder/mock_step", self.step)
        if not self.declare_parameter("external_clock", False).value:
            self.create_timer(0.02, self.timer)
            self.external = False
        else:
            self.external = True

    def status(self):
        m = self.motor
        return ExtruderStatus(
            interface_version=1,
            backend="mock",
            supported=list(m.capabilities),
            feedback_source="simulated" if m.cfg.feedback_enabled else "unavailable",
            source_time_s=m.t,
            connected=m.connected,
            ready=m.ready,
            fault=m.fault,
            temperature_c=m.temperature,
            target_c=m.target,
            filament_mm=m.feedback()[0],
            rate_mm_s=m.feedback()[1],
            max_rate_mm_s=m.cfg.max_rate,
            max_temperature_c=m.cfg.max_hot,
            min_extrusion_temperature_c=m.cfg.min_hot,
            watchdog_s=m.cfg.watchdog,
        )

    def command(self, req, res):
        res.accepted, res.reason = self.motor.command(req.operation, req.value)
        res.status = self.status()
        self.publisher.publish(res.status)
        return res

    def timer(self):
        self.motor.tick(0.02)
        self.publisher.publish(self.status())

    def step(self, req, res):
        try:
            if self.external:
                self.motor.tick(req.dt_s, req.inject_fault)
                res.accepted = True
        except ValueError:
            res.accepted = False
        res.status = self.status()
        self.publisher.publish(res.status)
        return res


def main():
    rclpy.init()
    node = ExtruderNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
