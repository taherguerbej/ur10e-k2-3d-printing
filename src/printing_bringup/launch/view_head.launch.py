"""View a UR arm with a catalogue print head in RViz (no controllers, no MoveIt).

  ros2 launch printing_bringup view_head.launch.py ur_type:=ur3e head:=sigma_v3

Starts robot_state_publisher, joint_state_publisher_gui and RViz (TF + enlarged nozzle_tcp axes).
"""
import os
import sys

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, LogInfo, OpaqueFunction
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import printhead_common as phc  # noqa: E402


def _setup(context, *args, **kwargs):
    ur_type = LaunchConfiguration('ur_type').perform(context)
    head = LaunchConfiguration('head').perform(context)
    head_yaml_arg = LaunchConfiguration('head_yaml').perform(context)

    head_yaml, data = phc.resolve_head(head, head_yaml_arg)
    actions = [LogInfo(msg=f"[printhead] {ur_type} + head '{data.get('name')}' "
                           f"(status: {data.get('status')}) from {head_yaml}")]
    actions += [LogInfo(msg=f"[printhead] WARNING: {m}") for m in phc.head_messages(data)]

    urdf = phc.xacro_robot_description(ur_type, head_yaml)
    rviz_cfg = os.path.join(get_package_share_directory('printing_bringup'), 'rviz', 'view_head.rviz')

    actions += [
        Node(package='robot_state_publisher', executable='robot_state_publisher',
             parameters=[{'robot_description': urdf}], output='screen'),
        Node(package='joint_state_publisher_gui', executable='joint_state_publisher_gui',
             output='screen'),
        Node(package='rviz2', executable='rviz2', arguments=['-d', rviz_cfg], output='log',
             condition=IfCondition(LaunchConfiguration('launch_rviz'))),
    ]
    return actions


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('ur_type', default_value='ur3e', choices=['ur3e', 'ur10e'],
                              description='UR robot model'),
        DeclareLaunchArgument('head', default_value='sigma_v3',
                              description='Head name in printhead_catalog/config/heads (without .yaml)'),
        DeclareLaunchArgument('head_yaml', default_value='',
                              description='Optional absolute path to a head YAML (overrides head)'),
        DeclareLaunchArgument('launch_rviz', default_value='true'),
        OpaqueFunction(function=_setup),
    ])
