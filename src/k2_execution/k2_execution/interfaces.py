"""What the supervisor needs from each machine. Implementations: robot_ur.py, extruder_klipper.py (real interfaces), simulated.py (unit tests).

All times are seconds of one host clock, CLOCK_MONOTONIC_RAW: this is the clock Klipper uses (klippy/chelper/pyhelper.c)."""
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field


def now(): return time.clock_gettime(time.CLOCK_MONOTONIC_RAW)


class Cancelled(Exception): pass


class Attempt:
    """One piece of work in its own thread (a preparation, a heater request). After cancel() it does nothing more that others can see.
    result: None while busy, '' when done, or a reason. valid: the same for the checks at its beginning."""
    def __init__(self): self.lock, self.cancelled, self.result, self.valid, self.done, self.ended_at = threading.RLock(), False, None, None, threading.Event(), None
    def check(self):
        if self.cancelled: raise Cancelled
    def cancel(self):
        with self.lock: self.cancelled = True
    def run(self, f, who):
        def body():
            try: f(); r = ''
            except Cancelled: r = None
            except Exception as x: r = f'{who}: {x}'                 # noqa: BLE001
            with self.lock:
                if not self.cancelled: self.result = r
                self.ended_at = now(); self.done.set()
        threading.Thread(target=body, daemon=True).start()


@dataclass
class RobotStatus:
    t: float = 0.0                    # time of the newest joint state
    age: float = 1e9                  # its age when the status was read
    q: object = None
    speed_scaling: float = 1.0        # RTDE speed_scaling x target_speed_fraction, 0..1
    program_running: bool = True      # External Control program on the robot
    safety_normal: bool = True
    text: str = ''
    heard: float = float('inf')       # newest proof that the joint data are live and not repeated: a changed position, or an answer of the robot controller
    goal: str = 'none'                # state of the newest trajectory: none, sent, accepted, rejected, succeeded, aborted, canceled
    goal_id: int = 0                  # its number; answers to older goals never change `goal`
    still: bool = True
    pending: bool = False             # something asked for earlier can still move the arm: a preparation that has not ended, or a goal without a result
    cancel_requested: object = None   # host time of the newest cancel request
    cancel_acknowledged: object = None  # host time at which the last affected goal was confirmed as cancelled or ended
    cancel_result: str = ''           # '' while unknown, accepted, nothing to cancel, or 'rejected: ...'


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
    pending: bool = False             # a temperature request (on or off) has no answer yet
    heater_off: object = None         # host time at which Klipper confirmed the newest heater-off request
    off_error: str = ''               # why a heater-off request or the end of the program failed


class Robot(ABC):
    @abstractmethod
    def prepare(self, plan): """Check the path, go to the start pose and make the controller ready. Returns at once; see validated() and prepared()."""
    @abstractmethod
    def validated(self): """None while the checks run, '' when motion and heat are allowed, or the reason against it. `validation` holds the record."""
    @abstractmethod
    def prepared(self): """None while busy, '' when ready, or a reason."""
    @abstractmethod
    def status(self): ...
    @abstractmethod
    def start(self, plan, t0): """Hand over the whole trajectory; motion begins at host time t0."""
    @abstractmethod
    def clock_offset(self): """Clock that paces the trajectory minus the host clock. Only its change matters."""
    @abstractmethod
    def cancel(self): """Stop the preparation, its approach or the trajectory, and hold position. status() shows request, acknowledgement and refusal."""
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
    def finish(self, plan): """End-of-program commands, then always temperature off. Does not wait; see `heater_off`, `off_error` and `pending` in the status."""
    @abstractmethod
    def heater_off(self): """Cancel the preparation and switch the heater off without stopping Klipper. Does not wait; see finish()."""
    @abstractmethod
    def reset(self): ...


@dataclass
class Event:
    t: float
    kind: str
    text: str = ''
    data: dict = field(default_factory=dict)
