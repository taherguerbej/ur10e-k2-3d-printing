"""Synchronize one virtual run and retain interval-aligned command/feedback traces."""

import argparse
import json
from pathlib import Path
import numpy as np
from .extruder import MockExtruder

PRINT = ("perimeter", "raster", "circle")
# Rectangular bead width * height, circular filament. Both areas in mm².
RATIO = 0.45 * 0.30 / (np.pi * 1.75**2 / 4)


class LocalDrive:
    def __init__(self):
        self.motor = MockExtruder()
        self.max_rate = self.motor.cfg.max_rate

    def cmd(self, op, value=0.0):
        ok, reason = self.motor.command(op, value)
        if not ok:
            raise RuntimeError(reason)

    def step(self, dt, fault=""):
        self.motor.tick(dt, fault)
        m = self.motor
        return m.ready, *m.feedback(), m.fault


class RosDrive:
    """Typed service transport. The mock clock is isolated from the backend command contract."""

    def __init__(self):
        import rclpy
        from rclpy.node import Node
        from printing_interfaces.srv import MockStep, ExtruderCommand

        self.ros = rclpy
        rclpy.init()
        self.node = Node("virtual_print_driver")
        self.command = self.node.create_client(ExtruderCommand, "extruder/command")
        self.clock = self.node.create_client(MockStep, "extruder/mock_step")
        for c in [self.command, self.clock]:
            if not c.wait_for_service(timeout_sec=15):
                raise TimeoutError(c.srv_name)
        status = self.cmd("status")
        required = {"status", "connect", "heartbeat", "temperature", "rate", "stop"}
        if (
            status.interface_version != 1
            or not required.issubset(status.supported)
            or status.feedback_source != "simulated"
        ):
            raise RuntimeError(
                "virtual run requires interface v1, simulated feedback and requested commands"
            )
        self.max_rate = status.max_rate_mm_s

    def request(self, c, **kwargs):
        fut = c.call_async(c.srv_type.Request(**kwargs))
        self.ros.spin_until_future_complete(self.node, fut, timeout_sec=2.0)
        if not fut.done():
            raise TimeoutError(c.srv_name)
        ans = fut.result()
        if not ans.accepted:
            raise RuntimeError(getattr(ans, "reason", "mock clock rejected"))
        return ans.status

    def cmd(self, op, value=0.0):
        return self.request(self.command, operation=op, value=float(value))

    def step(self, dt, fault=""):
        status = self.request(self.clock, dt_s=float(dt), inject_fault=fault)
        return status.ready, status.filament_mm, status.rate_mm_s, status.fault

    def close(self):
        self.node.destroy_node()
        self.ros.shutdown()


def synchronize(
    traj, strategy, disturb=True, fault_at=None, drive=None, seed=431, observer=None
):
    if strategy not in ("planned", "feedback"):
        raise ValueError(strategy)
    drive = drive or LocalDrive()
    try:
        return run_connected(traj, strategy, disturb, fault_at, drive, seed, observer)
    finally:
        drive.cmd("stop")


def run_connected(traj, strategy, disturb, fault_at, drive, seed, observer):
    drive.cmd("connect")
    drive.cmd("temperature", 190.0)
    for _ in range(600):
        drive.cmd("heartbeat")
        ready, initial, _, fault = drive.step(0.1)
        if fault:
            raise RuntimeError(fault)
        if ready:
            break
    else:
        raise TimeoutError("warmup")
    t = traj["time_s"]
    dt = float(t[1] - t[0])
    prefix = "sim" if disturb else "plan"
    xyz = traj[prefix + "_xyz_mm"]
    actual_speed = np.linalg.norm(traj[prefix + "_velocity_mm_s"], axis=1)
    planned_speed = np.linalg.norm(traj["plan_velocity_mm_s"], axis=1)
    rng = np.random.default_rng(seed)
    noisy = xyz + rng.normal(0, 0.006, xyz.shape)
    filtered = np.zeros(3)
    records = []
    last = initial
    for i in range(len(t)):
        # Use only feedback available at the beginning of the interval.
        if i >= 2:
            filtered = 0.5 * filtered + 0.5 * (noisy[i - 1] - noisy[i - 2]) / dt
        print_on = traj["mode"][i] in PRINT
        basis = planned_speed[i] if strategy == "planned" else np.linalg.norm(filtered)
        command = float(RATIO * basis) if print_on else 0.0
        if i:
            drive.cmd("rate", command)
            _, length, rate, fault = drive.step(
                dt, "communication" if fault_at is not None and t[i] >= fault_at else ""
            )
        else:
            length, rate, fault = initial, 0.0, ""
        records.append(
            (
                t[i],
                command,
                rate,
                length - initial,
                length - last,
                actual_speed[i],
                planned_speed[i],
                RATIO * actual_speed[i] * print_on,
                float(print_on),
                np.linalg.norm(filtered),
            )
        )
        if observer:
            observer(i, length - last, fault)
        last = length
        if fault:
            break
    a = np.asarray(records)
    delta = a[:, 4]
    moving = (a[:, 5] > 1.0) & (a[:, 8] > 0)
    ratio = delta[moving] / (a[moving, 5] * dt * RATIO)
    lag_scores = [
        np.mean((a[k:, 2] - a[: len(a) - k, 1]) ** 2) for k in range(min(25, len(a)))
    ]
    err = xyz[: len(a)] - traj["plan_xyz_mm"][: len(a)]
    metrics = dict(
        strategy=strategy,
        disturbance=disturb,
        elapsed_s=float(a[-1, 0]),
        fault=fault or None,
        filament_command_mm=float(sum(a[1:, 1]) * dt),
        filament_simulated_mm=float(a[-1, 3]),
        filament_ideal_mm=float(sum(a[1:, 7]) * dt),
        rate_rmse_to_ideal_mm_s=float(np.mean((a[:, 2] - a[:, 7]) ** 2) ** 0.5),
        rate_rmse_to_command_mm_s=float(np.mean((a[:, 2] - a[:, 1]) ** 2) ** 0.5),
        speed_rmse_mm_s=float(np.mean((a[:, 5] - a[:, 6]) ** 2) ** 0.5),
        tracking_rms_mm=float(np.mean(np.sum(err**2, axis=1)) ** 0.5),
        best_fit_command_delay_s=float(np.argmin(lag_scores) * dt),
        uniformity_cv=(
            float(np.std(ratio) / np.mean(ratio)) if np.mean(ratio) > 0 else None
        ),
        moving_mean_ratio=float(np.mean(ratio)),
        stop_filament_mm=float(delta[a[:, 5] < 0.01].sum()),
        travel_filament_mm=float(delta[(a[:, 8] == 0) & (a[:, 5] >= 0.01)].sum()),
        intervals_above_mock_rate_limit=int((a[:, 1] > drive.max_rate).sum()),
        samples=len(a),
    )
    return a, metrics


COLUMNS = "t_s,command_mm_s,actual_mm_s,filament_mm,delta_filament_mm,actual_tcp_mm_s,planned_tcp_mm_s,ideal_mm_s,print,estimated_tcp_mm_s"


def save(out, name, trace, metrics):
    import gzip

    with gzip.open(out / (name + ".csv.gz"), "wt") as f:
        np.savetxt(f, trace, delimiter=",", header=COLUMNS, comments="", fmt="%.9g")
    (out / (name + ".json")).write_text(json.dumps(metrics, indent=2) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--trajectory", type=Path)
    ap.add_argument("--workspace", default=".")
    ap.add_argument("--head", default="sprite_pro_axial")
    ap.add_argument("--generate", action="store_true")
    ap.add_argument("--ros", choices=["planned", "feedback"])
    ap.add_argument("--display", action="store_true")
    ap.add_argument("--playback-speed", type=float, default=1.0)
    from rclpy.utilities import remove_ros_args

    args = ap.parse_args(remove_ros_args()[1:])
    args.out.mkdir(exist_ok=True, parents=True)
    path = args.trajectory or args.out / "trajectory.npz"
    if args.generate:
        from .motion import generate

        np.savez_compressed(path, **generate(args.workspace, args.head))
    with np.load(path) as archive:
        traj = dict(archive)
    if args.ros:
        drive = RosDrive()
        try:
            observer = None
            if args.display:
                from .display import LiveDisplay

                observer = LiveDisplay(drive.node, traj, args.playback_speed)
            save(
                args.out,
                "ros_" + args.ros,
                *synchronize(traj, args.ros, drive=drive, observer=observer),
            )
        finally:
            drive.close()
        return
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
    for strategy in ["planned", "feedback"]:
        for label, disturb, fail in [
            ("nominal", False, None),
            ("disturbed", True, None),
            ("fault", True, 6.0),
        ]:
            a, m = synchronize(traj, strategy, disturb, fail)
            save(args.out, label + "_" + strategy, a, m)
            if label == "disturbed":
                if strategy == "feedback":
                    deposition_figure(traj, a, args.out)
                axes[1].plot(a[:, 0], a[:, 2], label=strategy)
                axes[2].plot(a[:, 0], a[:, 3], label=strategy)
                if strategy == "planned":
                    axes[0].plot(a[:, 0], a[:, 6], label="planned")
                    axes[0].plot(a[:, 0], a[:, 5], label="simulated")
                    axes[1].plot(a[:, 0], a[:, 7], label="ideal", color=".6")
    for ax, y in zip(
        axes, ["TCP speed (mm/s)", "Filament rate (mm/s)", "Filament length (mm)"]
    ):
        ax.set_ylabel(y)
        ax.legend()
        ax.grid(alpha=0.2)
    axes[-1].set_xlabel("Simulation time (s)")
    fig.tight_layout()
    fig.savefig(args.out / "synchronization.png", dpi=150)
    plt.close(fig)


def deposition_figure(traj, trace, out):
    """Top view of each physical layer location, shaded by simulated delivered/ideal volume."""
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection
    from matplotlib.colors import Normalize
    from matplotlib.cm import ScalarMappable

    xyz = traj["sim_xyz_mm"][:, :2]
    xy = xyz - [0.0, -700.0]
    steps = np.diff(xy, axis=0)
    distance = np.linalg.norm(steps, axis=1)
    amount = trace[1:, 4]
    segments = np.stack([xy[:-1], xy[1:]], axis=1)
    fig, axes = plt.subplots(1, 3, figsize=(10, 4), constrained_layout=True)
    colors = Normalize(0, 2)
    for layer, ax in enumerate(axes):
        here = traj["layer"][1:] == layer
        deposited = here & (amount > 1e-10) & (distance > 0.001)
        travel = here & (amount <= 1e-10) & (traj["mode"][1:] == "travel")
        ax.add_collection(
            LineCollection(
                segments[travel], colors=".7", linewidths=0.6, linestyles="dotted"
            )
        )
        lines = LineCollection(
            segments[deposited], cmap="viridis", norm=colors, linewidths=2
        )
        lines.set_array(amount[deposited] / (distance[deposited] * RATIO))
        ax.add_collection(lines)
        stopped = here & (amount > 1e-10) & (distance <= 0.001)
        ax.scatter(*xy[1:][stopped].T, s=5, color="tomato")
        ax.set(
            xlim=(-14, 14),
            ylim=(-14, 14),
            aspect="equal",
            xlabel="X (mm)",
            title=f"Layer {layer+1}",
        )
    axes[0].set_ylabel("Y relative to bed centre (mm)")
    fig.colorbar(
        ScalarMappable(norm=colors, cmap="viridis"),
        ax=axes,
        orientation="horizontal",
        label="Simulated / ideal filament per unit distance",
    )
    fig.savefig(out / "material_by_layer.png", dpi=150)
    plt.close(fig)
