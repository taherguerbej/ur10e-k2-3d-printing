"""RViz visualization of the UR10e, Sprite Pro and preliminary cell obstacles."""
import os
import yaml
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
    head_yaml, data = phc.resolve_head(head, LaunchConfiguration('head_yaml').perform(context))
    mappings = {}
    for arg, prefix in (('printing_cell_xyz', 'printing_cell'), ('spool_xyz', 'spool'),
                        ('enclosure_xyz', 'enclosure')):
        values = LaunchConfiguration(arg).perform(context).split()
        if len(values) != 3:
            raise RuntimeError(f'{arg} must contain three coordinates in metres')
        mappings.update({f'{prefix}_{axis}': value for axis, value in zip(('x', 'y', 'z'), values)})
    rpy = LaunchConfiguration('printing_cell_rpy').perform(context).split()
    if len(rpy) != 3:
        raise RuntimeError('printing_cell_rpy must contain roll, pitch and yaw in radians')
    mappings.update({f'printing_cell_{axis}': value for axis, value in zip(('roll', 'pitch', 'yaw'), rpy)})
    urdf = phc.xacro_robot_description(ur_type, head_yaml, {
        'include_printing_cell': 'true', **mappings})
    positions_path = LaunchConfiguration('initial_positions_file').perform(context)
    with open(positions_path) as f:
        zeros = {f'zeros.{j}': float(v) for j, v in (yaml.safe_load(f) or {}).items()}
    rviz = os.path.join(get_package_share_directory('printing_bringup'), 'rviz', 'view_head.rviz')
    actions = [LogInfo(msg=f'[printing_cell] {ur_type} + {data.get("name")} + preliminary static cell'),
               *[LogInfo(msg=f'[printhead] WARNING: {m}') for m in phc.head_messages(data)],
               Node(package='robot_state_publisher', executable='robot_state_publisher',
                    parameters=[{'robot_description': urdf}], output='screen'),
               Node(package='joint_state_publisher_gui', executable='joint_state_publisher_gui',
                    parameters=[zeros], output='screen'),
               Node(package='rviz2', executable='rviz2', arguments=['-d', rviz], output='log',
                    condition=IfCondition(LaunchConfiguration('launch_rviz')))]
    return actions


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('ur_type', default_value='ur10e', choices=['ur3e', 'ur10e']),
        DeclareLaunchArgument('head', default_value='sprite_pro_axial'),
        DeclareLaunchArgument('head_yaml', default_value=''),
        DeclareLaunchArgument('launch_rviz', default_value='true'),
        DeclareLaunchArgument('printing_cell_xyz', default_value='0 -0.70 0.05', description='Bed centre in base_link, m'),
        DeclareLaunchArgument('printing_cell_rpy', default_value='0 0 0', description='Bed roll, pitch, yaw in radians'),
        DeclareLaunchArgument('spool_xyz', default_value='0.38 0.82 0.30', description='Spool centre in printing_cell, m'),
        DeclareLaunchArgument('enclosure_xyz', default_value='-0.38 0.88 -0.33', description='Enclosure centre in printing_cell, m'),
        DeclareLaunchArgument('initial_positions_file', default_value=os.path.join(
            get_package_share_directory('ur_description'), 'config', 'initial_positions.yaml')),
        OpaqueFunction(function=_setup),
    ])
