from pathlib import Path
import numpy as np
import pytest
from printing_pipeline.extruder import MockExtruder, Settings
from printing_pipeline.experiment import synchronize
from printing_pipeline.display import classify_segment


def hot():
    motor = MockExtruder()
    motor.command("connect")
    motor.command("temperature", 190)
    for _ in range(250):
        motor.command("heartbeat")
        motor.tick(0.1)
    assert motor.ready
    return motor


def test_interlocks():
    motor = MockExtruder()
    for op, value in [("rate", 1), ("unknown", 0), ("temperature", float("nan"))]:
        assert not motor.command(op, value)[0]
    assert motor.command("connect")[0] and not motor.ready
    assert not motor.command("temperature", 251)[0]
    assert not motor.command("retract", 1)[0]


def test_latency_slew_and_saturation():
    motor = hot()
    motor.command("rate", 50)
    motor.tick(0.09)
    assert motor.rate == 0
    motor.tick(0.06)
    assert motor.rate == pytest.approx(0.2)
    motor.tick(0.22)
    assert motor.rate == pytest.approx(0.9)
    assert 0 < motor.length < 0.9 * 0.37


def test_displacement_and_retraction():
    motor = hot()
    for op, value, expected in [("displace", 1.0, 1.0), ("retract", 0.25, 0.75)]:
        assert motor.command(op, value)[0]
        for _ in range(50):
            motor.command("heartbeat")
            motor.tick(0.05)
        assert motor.length == pytest.approx(expected)
        assert motor.rate == 0


@pytest.mark.parametrize(
    "fault", ["communication", "emergency_stop", "software_stop", "watchdog"]
)
def test_stop_latches(fault):
    motor = hot()
    motor.command("rate", 1.0)
    motor.tick(0.2)
    if fault == "software_stop":
        motor.command("stop")
    elif fault == "watchdog":
        motor.tick(0.5)
    else:
        motor.tick(0.05, fault)
    assert motor.fault == fault
    assert motor.target == motor.rate == 0 and not motor.ready and not motor.pending
    length = motor.length
    assert not motor.command("rate", 1)[0]
    motor.tick(0.4)
    assert motor.length == length


def test_bad_inputs():
    with pytest.raises(ValueError):
        Settings(acceleration=-1)
    with pytest.raises(ValueError):
        MockExtruder().tick(float("nan"))


@pytest.mark.parametrize(
    "amount,distance,travel,kind",
    [
        (0.0, 4.0, False, None),
        (0.0, 4.0, True, "travel"),
        (0.02, 4.0, True, "deposit"),
        (0.02, 0.0, False, "stop_deposit"),
    ],
)
def test_deposition_uses_feedback(amount, distance, travel, kind):
    assert classify_segment(amount, distance, travel) == kind


def test_demo_and_failure_cutoff():
    from ament_index_python.packages import get_package_share_directory

    path = (
        Path(get_package_share_directory("printing_pipeline")) / "config/trajectory.npz"
    )
    with np.load(path) as archive:
        trace = dict(archive)
    assert set(trace["layer"]) == {0, 1, 2}
    assert np.all(trace["sim_collision_free"]) and np.all(trace["plan_collision_free"])
    assert np.max(np.abs(np.diff(trace["sim_q_rad"], axis=0))) < np.radians(15)
    for mode in ("planned", "feedback"):
        rows, metrics = synchronize(trace, mode)
        assert np.all(rows[rows[:, 8] == 0, 1] == 0)
        assert metrics["filament_simulated_mm"] > 0 and metrics["fault"] is None
        rows, metrics = synchronize(trace, mode, fault_at=1.0)
        assert (
            metrics["fault"] == "communication"
            and rows[-1, 0] == 1.0
            and rows[-1, 2] == 0.0
        )


def test_feedback_provenance_and_gain():
    disabled = MockExtruder(Settings(feedback_enabled=False))
    assert np.isnan(disabled.feedback()).all()
    motor = MockExtruder(Settings(feedback_scale=0.95))
    motor.length, motor.rate = 2.0, 1.0
    assert motor.feedback() == (1.9, 0.95)


def test_overlapping_relative_moves_are_rejected():
    motor = hot()
    assert motor.command("displace", 1.0)[0]
    assert motor.command("displace", 2.0) == (False, "drive_busy")
