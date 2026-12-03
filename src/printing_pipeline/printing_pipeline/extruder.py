"""Single-tool simulated filament drive. All motion and heater time uses one clock."""

from collections import deque
from dataclasses import dataclass
import math


@dataclass
class Settings:
    feedback_enabled: bool = True
    feedback_scale: float = 1.0
    latency: float = 0.06
    response_delay: float = 0.04
    max_rate: float = 0.9
    acceleration: float = 4.0
    thermal_tau: float = 4.0
    watchdog: float = 0.4
    min_hot: float = 160.0
    max_hot: float = 250.0

    def __post_init__(self):
        if not all(math.isfinite(x) for x in vars(self).values()):
            raise ValueError("settings must be finite")
        if (
            self.feedback_scale <= 0
            or min(self.latency, self.response_delay) < 0
            or min(self.max_rate, self.acceleration, self.thermal_tau, self.watchdog)
            <= 0
        ):
            raise ValueError("invalid actuator limits")
        if not 22 < self.min_hot < self.max_hot:
            raise ValueError("invalid heating range")


class MockExtruder:
    capabilities = (
        "status",
        "connect",
        "heartbeat",
        "temperature",
        "rate",
        "displace",
        "retract",
        "stop",
    )

    def __init__(self, settings=None):
        self.cfg = settings or Settings()
        self.connected = False
        self.fault = ""
        self.t = self.length = self.rate = self.demand = self.last = 0.0
        self.temperature = 22.0
        self.target = 0.0
        self.pending = deque()
        self.goal = None

    def feedback(self):
        if not self.cfg.feedback_enabled:
            return math.nan, math.nan
        return (
            self.length * self.cfg.feedback_scale,
            self.rate * self.cfg.feedback_scale,
        )

    @property
    def ready(self):
        return bool(
            self.connected
            and not self.fault
            and self.target >= self.cfg.min_hot
            and self.temperature >= self.cfg.min_hot
            and abs(self.temperature - self.target) <= 2
        )

    def trip(self, reason):
        self.fault = self.fault or reason
        self.goal = None
        self.pending.clear()
        self.demand = self.rate = self.target = 0.0
        if reason == "communication":
            self.connected = False

    def command(self, op, value=0.0):
        if op not in self.capabilities:
            return False, "unsupported"
        if op == "status":
            return True, ""
        if op == "stop":
            self.trip("software_stop")
            return True, ""
        if self.fault:
            return False, self.fault
        if not math.isfinite(value):
            return False, "nonfinite"
        if op == "connect":
            self.connected = True
        elif not self.connected:
            return False, "disconnected"
        elif op == "heartbeat":
            self.last = self.t
        elif op == "temperature":
            if not 0 <= value <= self.cfg.max_hot:
                return False, "temperature_range"
            self.target = value
        elif not self.ready:
            return False, "not_ready"
        elif op == "retract" and value < 0:
            return False, "negative_retract"
        elif op in ("retract", "displace") and (
            self.goal is not None or self.pending or self.rate != 0
        ):
            return False, "drive_busy"
        else:
            self.pending.append(
                (self.t + self.cfg.latency + self.cfg.response_delay, op, value)
            )
        self.last = self.t
        return True, ""

    def tick(self, dt, fault=""):
        if (
            not math.isfinite(dt)
            or not 0 < dt <= 1
            or fault not in ("", "communication", "emergency_stop")
        ):
            raise ValueError("invalid simulation step or fault")
        if fault:
            self.trip(fault)
        # Integrate through command arrivals and watchdog deadlines inside each external tick.
        end = self.t + dt
        while self.t < end - 1e-12:
            while self.pending and self.pending[0][0] <= self.t + 1e-12:
                _, op, value = self.pending.popleft()
                self.goal = (
                    None
                    if op == "rate"
                    else self.length + (-value if op == "retract" else value)
                )
                self.demand = value if op == "rate" else self.cfg.max_rate
            active = (
                self.target
                or self.rate
                or self.demand
                or self.pending
                or self.goal is not None
            )
            if active and self.t >= self.last + self.cfg.watchdog - 1e-12:
                self.trip("watchdog")
                active = False
            boundary = min(end, self.t + 0.01)
            if self.pending:
                boundary = min(boundary, self.pending[0][0])
            if active:
                boundary = min(boundary, self.last + self.cfg.watchdog)
            h = boundary - self.t
            self.temperature += (max(22.0, self.target) - self.temperature) * (
                -math.expm1(-h / self.cfg.thermal_tau)
            )
            desired = self.demand
            if self.goal is not None:
                error = self.goal - self.length
                desired = math.copysign(
                    min(
                        self.cfg.max_rate,
                        math.sqrt(2 * self.cfg.acceleration * abs(error)),
                    ),
                    error,
                )
            desired = max(-self.cfg.max_rate, min(self.cfg.max_rate, desired))
            if not self.ready:
                self.demand = self.rate = desired = 0.0
                self.goal = None
                self.pending.clear()
            last_rate = self.rate
            self.rate += max(
                -h * self.cfg.acceleration,
                min(h * self.cfg.acceleration, desired - self.rate),
            )
            delta = h * (last_rate + self.rate) / 2
            if (
                self.goal is not None
                and abs(delta) >= abs(self.goal - self.length)
                and delta * (self.goal - self.length) >= 0
            ):
                self.length, self.goal, self.demand, self.rate = (
                    self.goal,
                    None,
                    0.0,
                    0.0,
                )
            else:
                self.length += delta
            self.t = boundary
