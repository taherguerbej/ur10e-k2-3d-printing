"""Run typed ROS extrusion services, simulated joint execution, robot TF and material markers."""

from pathlib import Path
import os
import subprocess
import numpy as np
from ament_index_python.packages import get_package_share_directory as share
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch.conditions import IfCondition
from launch_ros.actions import Node


def setup(context):
    out = Path(LaunchConfiguration("output").perform(context)).resolve()
    out.mkdir(exist_ok=True, parents=True)
    plan = Path(LaunchConfiguration("trajectory").perform(context)).resolve()
    with np.load(plan) as trace:
        head = str(trace["head"])
    xml = subprocess.check_output(
        [
            "xacro",
            str(
                Path(share("printhead_description"))
                / "urdf/ur_with_printhead.urdf.xacro"
            ),
            "ur_type:=ur10e",
            "name:=ur10e",
            f"head:={head}",
        ],
        text=True,
    )
    # System Qt must not load GTK/GIO plugins linked to the VS Code Snap's glibc.
    viewer_env = dict(os.environ)
    for key in (
        "GTK_PATH",
        "GTK_EXE_PREFIX",
        "GIO_MODULE_DIR",
        "GDK_PIXBUF_MODULE_FILE",
        "GDK_PIXBUF_MODULEDIR",
        "GTK_IM_MODULE_FILE",
        "LOCPATH",
    ):
        if "/snap/" in viewer_env.get(key, ""):
            viewer_env.pop(key)
    return [
        Node(
            package="robot_state_publisher",
            executable="robot_state_publisher",
            parameters=[{"robot_description": xml}],
        ),
        Node(
            package="printing_pipeline",
            executable="mock_extruder",
            parameters=[{"external_clock": True}],
        ),
        Node(
            package="rviz2",
            executable="rviz2",
            env=viewer_env,
            arguments=[
                "-d",
                str(Path(share("printing_pipeline")) / "config/virtual_print.rviz"),
            ],
            condition=IfCondition(LaunchConfiguration("rviz")),
        ),
        Node(
            package="printing_pipeline",
            executable="virtual_print",
            output="screen",
            arguments=[
                "--ros",
                LaunchConfiguration("strategy"),
                "--trajectory",
                str(plan),
                "--out",
                str(out),
                "--display",
                "--playback-speed",
                LaunchConfiguration("speed"),
            ],
        ),
    ]


def generate_launch_description():
    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "strategy", default_value="feedback", choices=["planned", "feedback"]
            ),
            DeclareLaunchArgument("rviz", default_value="true"),
            DeclareLaunchArgument("speed", default_value="1"),
            DeclareLaunchArgument(
                "trajectory",
                default_value=str(
                    Path(share("printing_pipeline")) / "config/trajectory.npz"
                ),
            ),
            DeclareLaunchArgument("output", default_value="/tmp/virtual-print"),
            OpaqueFunction(function=setup),
        ]
    )
