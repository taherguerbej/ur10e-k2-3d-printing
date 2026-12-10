#!/usr/bin/env python3
"""Archive the Cartesian service and Pilz LIN output with independent FK and collision checks."""
import argparse
import json
from pathlib import Path
import numpy as np
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Pose, PoseStamped
from sensor_msgs.msg import JointState
from moveit_msgs.msg import (
    RobotState,
    Constraints,
    PositionConstraint,
    OrientationConstraint,
)
from moveit_msgs.srv import (
    GetPositionIK,
    GetPositionFK,
    GetCartesianPath,
    GetMotionPlan,
    GetStateValidity,
)
from shape_msgs.msg import SolidPrimitive
from rosidl_runtime_py.convert import message_to_ordereddict
from std_msgs.msg import Header

JOINTS = [
    "shoulder_pan_joint",
    "shoulder_lift_joint",
    "elbow_joint",
    "wrist_1_joint",
    "wrist_2_joint",
    "wrist_3_joint",
]


def state(q):
    return RobotState(joint_state=JointState(name=JOINTS, position=list(q)))


def pose(x, y):
    p = Pose()
    p.position.x, p.position.y, p.position.z = x, y, 0.0503
    p.orientation.x = 1.0
    p.orientation.w = 0.0
    return p


def run(out):
    n = Node("interpolation_probe")
    clients = {}

    def call(service, name, r):
        if name not in clients:
            clients[name] = n.create_client(service, name)
        c = clients[name]
        if not c.wait_for_service(timeout_sec=30):
            raise RuntimeError(name)
        f = c.call_async(r)
        rclpy.spin_until_future_complete(n, f, timeout_sec=30)
        if not f.done():
            raise TimeoutError(name)
        return f.result()

    header = Header(frame_id="base_link")
    link = "nozzle_tcp"
    group = "ur_manipulator"
    points = [
        pose(x, y)
        for x, y in [
            (-0.11, -0.81),
            (0.11, -0.81),
            (0.11, -0.59),
            (-0.11, -0.59),
            (-0.11, -0.81),
        ]
    ]
    req = GetPositionIK.Request()
    req.ik_request.group_name = group
    req.ik_request.ik_link_name = link
    req.ik_request.pose_stamped = PoseStamped(header=header, pose=points[0])
    req.ik_request.robot_state = state([0.0, -1.2, 1.6, -1.97, -1.57, 0.0])
    req.ik_request.avoid_collisions = True
    req.ik_request.timeout.sec = 2
    ik = call(GetPositionIK, "compute_ik", req)
    assert ik.error_code.val == 1, ik.error_code
    start = ik.solution

    def inspect(traj, waypoints):
        rows = []
        previous = None
        poly = np.array([[p.position.x, p.position.y, p.position.z] for p in waypoints])
        a, b = poly[:-1], poly[1:]
        for pt in traj.joint_trajectory.points:
            st = RobotState(
                joint_state=JointState(
                    name=traj.joint_trajectory.joint_names, position=pt.positions
                )
            )
            fk = call(
                GetPositionFK,
                "compute_fk",
                GetPositionFK.Request(
                    header=header, fk_link_names=[link], robot_state=st
                ),
            )
            assert fk.error_code.val == 1
            p = fk.pose_stamped[0].pose
            xyz = np.array([p.position.x, p.position.y, p.position.z])
            validity = call(
                GetStateValidity,
                "check_state_validity",
                GetStateValidity.Request(robot_state=st, group_name=group),
            )
            t = pt.time_from_start.sec + pt.time_from_start.nanosec * 1e-9
            delta = np.zeros(3) if previous is None else xyz - previous[0]
            speed = (
                delta / (t - previous[1])
                if previous is not None and t > previous[1]
                else np.zeros(3)
            )
            u = np.clip(
                np.sum((xyz - a) * (b - a), axis=1) / np.sum((b - a) ** 2, axis=1), 0, 1
            )
            rows.append(
                dict(
                    time_s=t,
                    xyz_m=xyz.tolist(),
                    quat_xyzw=[
                        p.orientation.x,
                        p.orientation.y,
                        p.orientation.z,
                        p.orientation.w,
                    ],
                    velocity_m_s=speed.tolist(),
                    spacing_mm=float(np.linalg.norm(delta) * 1000),
                    deviation_mm=float(
                        np.linalg.norm(xyz - a - u[:, None] * (b - a), axis=1).min()
                        * 1000
                    ),
                    collision_free=validity.valid,
                    contacts=[str(v) for v in validity.contacts],
                )
            )
            previous = xyz, t
        return dict(joints=message_to_ordereddict(traj.joint_trajectory), tcp=rows)

    result = {}
    for step in [0.005, 0.002]:
        req = GetCartesianPath.Request(
            header=header,
            group_name=group,
            link_name=link,
            start_state=start,
            waypoints=points[1:],
            max_step=step,
            avoid_collisions=True,
        )
        ans = call(GetCartesianPath, "compute_cartesian_path", req)
        result[str(step)] = dict(
            code=ans.error_code.val,
            fraction=ans.fraction,
            **inspect(ans.solution, points)
        )
    req = GetMotionPlan.Request()
    m = req.motion_plan_request
    m.group_name = group
    m.planner_id = "LIN"
    m.start_state = start
    m.allowed_planning_time = 5.0
    m.max_velocity_scaling_factor = 0.2
    m.max_acceleration_scaling_factor = 0.2
    pc = PositionConstraint(header=header, link_name=link, weight=1.0)
    sphere = SolidPrimitive(type=SolidPrimitive.SPHERE, dimensions=[0.0001])
    pc.constraint_region.primitives = [sphere]
    pc.constraint_region.primitive_poses = [points[1]]
    oc = OrientationConstraint(
        header=header,
        link_name=link,
        orientation=points[1].orientation,
        weight=1.0,
        absolute_x_axis_tolerance=0.001,
        absolute_y_axis_tolerance=0.001,
        absolute_z_axis_tolerance=0.001,
    )
    m.goal_constraints = [
        Constraints(position_constraints=[pc], orientation_constraints=[oc])
    ]
    ans = call(GetMotionPlan, "plan_kinematic_path", req).motion_plan_response
    result["pilz_lin"] = dict(
        code=ans.error_code.val, **inspect(ans.trajectory, points[:2])
    )
    out.write_text(json.dumps(result, indent=1))
    for k, v in result.items():
        print(
            k,
            v["code"],
            len(v["tcp"]),
            max((p["spacing_mm"] for p in v["tcp"]), default=0),
            max((p["deviation_mm"] for p in v["tcp"]), default=0),
        )
    n.destroy_node()
    if any(
        v["code"] != 1
        or v.get("fraction", 1) < 0.999999
        or not v["tcp"]
        or not all(p["collision_free"] for p in v["tcp"])
        for v in result.values()
    ):
        raise RuntimeError("planner/validity failure")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    rclpy.init()
    try:
        run(args.out)
    finally:
        rclpy.shutdown()
