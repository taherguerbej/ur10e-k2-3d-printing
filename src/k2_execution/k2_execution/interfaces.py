"""What the supervisor needs from each machine. Implementations: robot_ur.py, extruder_klipper.py (real interfaces), simulated.py (unit tests).

All times are seconds of one host clock, CLOCK_MONOTONIC_RAW: this is the clock Klipper uses (klippy/chelper/pyhelper.c)."""
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field


def now(): return time.clock_gettime(time.CLOCK_MONOTONIC_RAW)


@dataclass
class RobotStatus:
    t: float = 0.0                    # time of the newest joint state
    age: float = 1e9                  # its age when the status was read
    q: object = None
    speed_scaling: float = 1.0        # RTDE speed_scaling x target_speed_fraction, 0..1
    program_running: bool = True      # External Control program on the robot
    safety_normal: bool = True
    text: str = ''
    goal: str = 'none'                # none, sent, accepted, rejected, succeeded, aborted, canceled
    still: bool = True


@dataclass
class ExtruderStatus:
    t: float = 0.0
    age: float = 1e9
    state: str = 'disconnected'       # klippy state: startup, ready, error, shutdown, or disconnected
    text: str = ''
    temperature: float = 0.0
    target: float = 0.0
    stall_line: bool = False          # PB12
    board_silent: bool = False        # the host got no byte from the board during a whole second
    filament: bool = True             # PA11
    error: str = ''                   # a G-code line was refused
    fed: float = 0.0                  # plan time up to which G-code was accepted
    checked: float = 0.0              # plan time up to which Klipper's own schedule was compared with the plan
    late: float = 0.0                 # largest difference found there [s]
    ahead: float = 0.0                # scheduled motion that is not executed yet [s]
    stalls: int = 0
    drift: float = 0.0                # clock of the extruder board against the robot's clock since arming [s], + = extruder late
    trimmed: float = 0.0              # part of it already corrected in the commands sent
    rejected: float = 0.0             # jumps of Klipper's clock estimate that were not followed [s]


class Robot(ABC):
    @abstractmethod
    def prepare(self, plan): """Go to the start pose and make the controller ready. Returns at once; see prepared()."""
    @abstractmethod
    def prepared(self): """None while busy, '' when ready, or a reason."""
    @abstractmethod
    def status(self): ...
    @abstractmethod
    def start(self, plan, t0): """Hand over the whole trajectory; motion begins at host time t0."""
    @abstractmethod
    def clock_offset(self): """Clock that paces the trajectory minus the host clock. Only its change matters."""
    @abstractmethod
    def cancel(self): """Stop on the path and hold position."""
    @abstractmethod
    def retreat(self, mm): """Lift the nozzle."""
    @abstractmethod
    def reset(self): """Returns '' or a reason why an operator is needed."""


class Extruder(ABC):
    @abstractmethod
    def prepare(self, plan): """Set the temperature target and the modes; does not wait."""
    @abstractmethod
    def prepared(self): ...
    @abstractmethod
    def status(self): ...
    @abstractmethod
    def start(self, plan, lead): """Reserve `lead` seconds, then stream the program. Returns the host time t0 of the first motion."""
    @abstractmethod
    def feed_until(self, t_plan): """Controlled stop: send nothing beyond this plan time."""
    @abstractmethod
    def kill(self): """Immediate stop: pending steps are discarded, the heater goes off, a restart is needed."""
    @abstractmethod
    def finish(self, plan): """End-of-program commands (temperature off)."""
    @abstractmethod
    def reset(self): ...


@dataclass
class Event:
    t: float
    kind: str
    text: str = ''
    data: dict = field(default_factory=dict)
