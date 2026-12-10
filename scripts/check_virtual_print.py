#!/usr/bin/env python3
"""Exercise the installed launch and verify observed ROS output against the offline run."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time

import numpy as np
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState
from visualization_msgs.msg import MarkerArray


def run(strategy, evidence, show):
    with tempfile.TemporaryDirectory() as output:
        out = Path(output)
        process = subprocess.Popen(
            [
                "ros2",
                "launch",
                "printing_pipeline",
                "virtual_print.launch.py",
                f"strategy:={strategy}",
                f"rviz:={str(show).lower()}",
                "speed:=5",
                f"output:={out}",
            ],
            stdout=(log := (evidence / f"launch_{strategy}.log").open("w")),
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        node = Node("virtual_print_verifier")
        counts = {}
        last_joint = []

        def joints(msg):
            last_joint[:] = list(msg.position)

        def markers(msg):
            counts.update({m.ns: len(m.points) for m in msg.markers})

        node.create_subscription(JointState, "joint_states", joints, 10)
        node.create_subscription(MarkerArray, "printing/material", markers, 10)
        try:
            path = out / f"ros_{strategy}.json"
            deadline = time.monotonic() + 100
            while not path.exists():
                rclpy.spin_once(node, timeout_sec=0.1)
                if process.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError(f"virtual print failed or timed out: {log.name}")
            for _ in range(10):
                rclpy.spin_once(node, timeout_sec=0.05)
            expected = json.loads((evidence / f"disturbed_{strategy}.json").read_text())
            actual = json.loads(path.read_text())
            assert actual == expected, (actual, expected)
            with np.load(evidence / "trajectory.npz") as trajectory:
                np.testing.assert_allclose(
                    last_joint, trajectory["sim_q_rad"][-1], atol=1e-8
                )
            assert all(
                counts.get(k, 0) > 0 for k in ("travel", "deposit", "stop_deposit")
            ), counts
            if show:
                log.flush()
                launch_log = Path(log.name).read_text()
                assert (
                    "OpenGl version" in launch_log
                    and "[ERROR] [rviz2" not in launch_log
                ), launch_log[-2000:]
            return dict(
                rviz_opened=show,
                strategy=strategy,
                samples=actual["samples"],
                ros_matches_offline=True,
                final_joint_state_matches=True,
                marker_points=counts,
            )
        finally:
            process.send_signal(signal.SIGINT)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
            log.close()
            node.destroy_node()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, default=Path("results/phase2/demo"))
    parser.add_argument("--rviz", action="store_true")
    args = parser.parse_args()
    os.environ.setdefault("ROS_DOMAIN_ID", "91")
    os.environ["ROS_LOCALHOST_ONLY"] = "1"
    rclpy.init()
    try:
        results = [run(s, args.evidence, args.rviz) for s in ("planned", "feedback")]
        (args.evidence / "ros_integration.json").write_text(
            json.dumps(results, indent=2) + "\n"
        )
        print(results)
    finally:
        rclpy.shutdown()
