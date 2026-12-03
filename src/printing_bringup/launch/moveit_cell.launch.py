"""MoveIt planning scene containing the robot, print head and static cell envelopes."""
import os
import subprocess
import sys
import yaml
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, LogInfo, OpaqueFunction
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import printhead_common as phc  # noqa: E402


def _yaml(pkg, rel):
    with open(os.path.join(get_package_share_directory(pkg), rel)) as f:
        return yaml.safe_load(f)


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
    srdf_file = os.path.join(get_package_share_directory('printhead_description'), 'srdf',
                             'ur_with_printhead.srdf.xacro')
    result = subprocess.run(['xacro', srdf_file, f'name:={ur_type}'], capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f'xacro (SRDF) failed:\n{result.stderr}')
    kin = _yaml('ur_moveit_config', 'config/kinematics.yaml')['/**']['ros__parameters']
    ompl = {'move_group': {
        'planning_plugin': 'ompl_interface/OMPLPlanner',
        'request_adapters': 'default_planner_request_adapters/AddTimeOptimalParameterization '
                            'default_planner_request_adapters/FixWorkspaceBounds '
                            'default_planner_request_adapters/FixStartStateBounds '
                            'default_planner_request_adapters/FixStartStateCollision '
                            'default_planner_request_adapters/FixStartStatePathConstraints',
        'start_state_max_bounds_error': 0.1}}
    ompl['move_group'].update(_yaml('ur_moveit_config', 'config/ompl_planning.yaml'))
    common = [{'robot_description': urdf}, {'robot_description_semantic': result.stdout}, kin,
              {'robot_description_planning': _yaml('ur_moveit_config', 'config/joint_limits.yaml')}, ompl]
    with open(os.path.join(get_package_share_directory('ur_description'), 'config', 'initial_positions.yaml')) as f:
        zeros = {f'zeros.{j}': float(v) for j, v in (yaml.safe_load(f) or {}).items()}
    actions = [LogInfo(msg=f'[printing_cell] MoveIt: {ur_type} + {data.get("name")} + static cell'),
               *[LogInfo(msg=f'[printhead] WARNING: {m}') for m in phc.head_messages(data)],
               Node(package='robot_state_publisher', executable='robot_state_publisher',
                    parameters=[{'robot_description': urdf}], output='log'),
               Node(package='joint_state_publisher', executable='joint_state_publisher',
                    parameters=[{'robot_description': urdf}, zeros], output='log'),
               Node(package='moveit_ros_move_group', executable='move_group', output='screen',
                    parameters=common + [{'publish_robot_description_semantic': True,
                                          'moveit_manage_controllers': False,
                                          'publish_planning_scene': True, 'publish_geometry_updates': True,
                                          'publish_state_updates': True, 'publish_transforms_updates': True}]),
               Node(package='rviz2', executable='rviz2', name='rviz2_moveit', output='log',
                    arguments=['-d', os.path.join(get_package_share_directory('ur_moveit_config'),
                                                  'rviz', 'view_robot.rviz')], parameters=common,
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
        OpaqueFunction(function=_setup),
    ])
