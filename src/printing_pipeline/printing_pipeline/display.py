"""Publish simulated joints and actual filament increments on the virtual plane."""

import time
from geometry_msgs.msg import Point
from sensor_msgs.msg import JointState
from visualization_msgs.msg import Marker, MarkerArray
from rclpy.qos import QoSProfile, DurabilityPolicy


def classify_segment(filament_mm, movement_mm, travel):
    if filament_mm > 1e-10:
        return "deposit" if movement_mm > 0.001 else "stop_deposit"
    return "travel" if travel else None


class LiveDisplay:
    def __init__(self, node, traj, speed):
        if speed <= 0:
            raise ValueError("playback speed must be positive")
        self.node, self.traj, self.speed = node, traj, speed
        self.joints = node.create_publisher(JointState, "joint_states", 10)
        self.pub = node.create_publisher(
            MarkerArray,
            "printing/material",
            QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL),
        )
        self.markers = {}
        for i, (name, typ, width, color) in enumerate(
            [
                ("deposit", Marker.LINE_LIST, 0.0008, (0.1, 0.85, 0.45)),
                ("stop_deposit", Marker.POINTS, 0.0018, (1.0, 0.25, 0.1)),
                ("travel", Marker.LINE_LIST, 0.00035, (0.2, 0.6, 1.0)),
            ]
        ):
            m = Marker(ns=name, id=i, type=typ, action=Marker.ADD)
            m.header.frame_id = "base_link"
            m.pose.orientation.w = 1.0
            m.scale.x = m.scale.y = width
            m.color.r, m.color.g, m.color.b = color
            m.color.a = 1.0
            self.markers[name] = m
        self.start = None

    def __call__(self, i, filament_mm, fault):
        t = float(self.traj["time_s"][i])
        if self.start is None:
            self.start = time.monotonic()
        time.sleep(max(0, self.start + t / self.speed - time.monotonic()))
        stamp = self.node.get_clock().now().to_msg()
        msg = JointState(
            name=self.traj["joint_names"].tolist(),
            position=self.traj["sim_q_rad"][i].tolist(),
            velocity=self.traj["sim_qd_rad_s"][i].tolist(),
        )
        msg.header.stamp = stamp
        self.joints.publish(msg)
        if i:
            import numpy as np

            a, b = self.traj["sim_xyz_mm"][i - 1 : i + 1]
            kind = classify_segment(
                filament_mm,
                np.linalg.norm(b - a),
                self.traj["mode"][i] in ("lift", "travel", "lower"),
            )

            def point(p):
                return Point(
                    x=float(p[0] / 1000), y=float(p[1] / 1000), z=float(p[2] / 1000)
                )

            if kind:
                self.markers[kind].points.extend(
                    [point(b)] if kind == "stop_deposit" else [point(a), point(b)]
                )
        if i % 5 == 0 or i + 1 == len(self.traj["time_s"]) or fault:
            self.pub.publish(MarkerArray(markers=list(self.markers.values())))
