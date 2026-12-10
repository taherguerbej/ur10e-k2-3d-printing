"""Generate and validate the Cartesian reference and simulated UR10e motion."""

from pathlib import Path
import math
import subprocess
import sys
import numpy as np
from scipy.spatial.transform import Rotation


def primitives():
    """Millimetres in XY, centred around base_link (0,-700). Each primitive ends at rest."""
    current = np.array([-12.0, -12.0, 50.3])
    for layer in range(3):
        z = 50.3 + 0.3 * layer

        def line(x, y, height, kind):
            nonlocal current
            goal = np.array([x, y, height], float)
            points = np.vstack([current, goal])
            current = goal
            return layer, kind, points

        if layer:
            yield line(current[0], current[1], z + 1, "lift")
            yield line(-12, -12, z + 1, "travel")
            yield line(-12, -12, z, "lower")
        for x, y in [(12, -12), (12, 12), (-12, 12), (-12, -12)]:
            yield line(x, y, z, "perimeter")
        for n, y in enumerate([-8.0, -4.0, 0.0, 4.0, 8.0]):
            start, end = (-8, 8) if n % 2 == 0 else (8, -8)
            yield line(start, y, z, "travel")
            yield line(end, y, z, "raster")
        yield line(4, 0, z, "travel")
        a = np.linspace(0, 2 * np.pi, 81)
        circle = np.column_stack([4 * np.cos(a), 4 * np.sin(a), np.full(len(a), z)])
        yield layer, "circle", circle
        current = circle[-1].copy()


def generate(root, head, dt=0.04):
    sys.path.insert(0, str(Path(root).resolve() / "scripts"))
    import analyze_heads as ah
    import trajectory_feasibility as tf
    from ament_index_python.packages import get_package_share_directory
    import yaml

    path = (
        Path(get_package_share_directory("printhead_description"))
        / "urdf/ur_with_printhead.urdf.xacro"
    )
    xml = subprocess.check_output(
        ["xacro", str(path), "ur_type:=ur10e", "name:=ur10e", f"head:={head}"],
        text=True,
    )
    robot = ah.rr.Robot(xml)
    kin, world = ah.Kin(robot), ah.World(robot)
    vel_limits = np.array(
        [
            float(robot.root.find(f"joint[@name='{j}']/limit").get("velocity"))
            for j in ah.ARM_ORDER
        ]
    )
    cfg = (
        Path(get_package_share_directory("ur_moveit_config"))
        / "config/joint_limits.yaml"
    )
    acc_limits = np.array(
        [
            yaml.safe_load(cfg.read_text())["joint_limits"][j]["max_acceleration"]
            for j in ah.ARM_ORDER
        ]
    )
    reference = []
    executed = []
    targets = []
    segments = []
    actual_targets = []
    prev = np.array([0.0, -1.2, 1.6, -1.97, -1.57, 0.0])

    def solve(xyz):
        transform = np.diag([1.0, -1.0, -1.0, 1.0])
        transform[:3, 3] = xyz / 1000
        solutions = [tf.unwrap_to(q, prev) for q in kin.ik_tcp(transform)]
        return min(solutions, key=lambda q: np.linalg.norm(q - prev))

    def check(q):
        if (
            np.any(q < kin.lo)
            or np.any(q > kin.hi)
            or ah.singular(kin, q)
            or abs(q[5]) > np.pi
        ):
            raise RuntimeError(f"joint range, singularity or wrist window at {q}")
        world.set_q(q)
        contact = world.in_collision()
        if contact:
            raise RuntimeError(contact)

    for layer, kind, curve in primitives():
        curve = curve.copy()
        curve[:, 1] -= 700
        arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(curve, axis=0), axis=1))]
        n = max(12, math.ceil(1.875 * arc[-1] / (24 * dt)))
        local = []
        for u in np.linspace(0, 1, n + 1):
            # Minimum-jerk time scaling; zero velocity and acceleration at primitive ends.
            s = arc[-1] * u**3 * (10 + u * (-15 + 6 * u))
            point = np.array([np.interp(s, arc, curve[:, axis]) for axis in range(3)])
            q = solve(point)
            if (reference or local) and np.max(np.abs(q - prev)) > tf.JUMP:
                raise RuntimeError("IK branch jump")
            check(q)
            prev = q
            local.append((point, q))
        # Simulated speed disturbance and short standstill, then recovery within each print stroke.
        phase = np.arange(n + 1, dtype=float)
        if kind in ("perimeter", "raster", "circle"):
            scale = np.ones(n)
            scale[n // 4 : n // 2] = 0.40
            scale[n // 2 : n // 2 + max(1, n // 12)] = 0
            phase = np.r_[0, np.cumsum(scale)] / scale.sum() * n
        qlocal = np.array([q for p, q in local])
        for i in range(1 if reference else 0, n + 1):
            p, q = local[i]
            k = min(n - 1, int(phase[i]))
            weight = phase[i] - k
            actual = (1 - weight) * qlocal[k] + weight * qlocal[k + 1]
            check(actual)
            reference.append(q)
            executed.append(actual)
            targets.append(p)
            actual_targets.append((1 - weight) * local[k][0] + weight * local[k + 1][0])
            segments.append((layer, kind))
        for _ in range(5):
            reference.append(q)
            executed.append(actual)
            targets.append(p)
            actual_targets.append(p)
            segments.append((layer, "stop"))
    ts = np.arange(len(reference)) * dt
    data = {
        "time_s": ts,
        "layer": np.array([a for a, b in segments]),
        "mode": np.array([b for a, b in segments]),
        "ref_xyz_mm": np.array(targets),
        "joint_names": np.array(ah.ARM_ORDER),
        "head": head,
    }
    for prefix, qs, desired in [
        ("plan", reference, targets),
        ("sim", executed, actual_targets),
    ]:
        qs = np.array(qs)
        dq = np.gradient(qs, dt, axis=0)
        ddq = np.gradient(dq, dt, axis=0)
        if np.max(np.abs(np.diff(qs, axis=0))) > tf.JUMP:
            raise RuntimeError(f"{prefix} branch discontinuity")
        if np.any(np.abs(dq) > vel_limits) or np.any(np.abs(ddq) > acc_limits):
            raise RuntimeError(f"{prefix} exceeds joint speed or acceleration limit")
        transforms = np.array([kin.fk_tcp(q) for q in qs])
        pos = transforms[:, :3, 3] * 1000
        quat = Rotation.from_matrix(transforms[:, :3, :3]).as_quat()
        data.update(
            {
                prefix + "_q_rad": qs,
                prefix + "_qd_rad_s": dq,
                prefix + "_qdd_rad_s2": ddq,
                prefix + "_xyz_mm": pos,
                prefix + "_quat_xyzw": quat,
                prefix
                + "_velocity_mm_s": np.vstack([np.zeros(3), np.diff(pos, axis=0) / dt]),
                prefix + "_deviation_mm": np.linalg.norm(pos - desired, axis=1),
                prefix + "_collision_free": np.ones(len(qs), bool),
            }
        )
    return data
