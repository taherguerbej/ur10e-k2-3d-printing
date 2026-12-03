"""MoveIt 2 move_group for a UR arm + catalogue print head (planning only: no controllers, no hardware).

  ros2 launch printing_bringup moveit_head.launch.py ur_type:=ur10e head:=sprite_pro_axial [launch_rviz:=true]

Starts robot_state_publisher, joint_state_publisher (UR default pose), move_group and optionally RViz.
Reuses ur_moveit_config unchanged (group `ur_manipulator` = base_link -> tool0, KDL, OMPL, joint limits);
the SRDF is printhead_description/srdf/ur_with_printhead.srdf.xacro (UR's SRDF + head/wrist 3 adjacency).
Request IK/FK on the nozzle with ik_link_name / fk_link_names = nozzle_tcp. Test: scripts/moveit_check.py.
This is a preview of roadmap Phase 2 (no printing_moveit_config package yet).
"""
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
    actions = [LogInfo(msg=f"[printhead] MoveIt: {ur_type} + head '{data.get('name')}' from {head_yaml}")]
    actions += [LogInfo(msg=f"[printhead] WARNING: {m}") for m in phc.head_messages(data)]

    urdf = phc.xacro_robot_description(ur_type, head_yaml)
    srdf_file = os.path.join(get_package_share_directory('printhead_description'), 'srdf',
                             'ur_with_printhead.srdf.xacro')
    res = subprocess.run(['xacro', srdf_file, f'name:={ur_type}'], capture_output=True, text=True)
    if res.returncode:
        raise RuntimeError(f'xacro (SRDF) failed:\n{res.stderr}')
    srdf = res.stdout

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
    limits = _yaml('ur_moveit_config', 'config/joint_limits.yaml')
    if LaunchConfiguration('planner').perform(context) == 'pilz':
        ompl = {'move_group': {'planning_plugin': 'pilz_industrial_motion_planner/CommandPlanner',
                               'request_adapters': ''}}
        limits['cartesian_limits'] = {'max_trans_vel': 0.1, 'max_trans_acc': 0.2,
                                      'max_trans_dec': -0.2, 'max_rot_vel': 0.5}
        for limit in limits['joint_limits'].values():
            limit.update(has_deceleration_limits=True, max_deceleration=-5.0)
    common = [{'robot_description': urdf}, {'robot_description_semantic': srdf}, kin,
              {'robot_description_planning': limits}, ompl]

    with open(os.path.join(get_package_share_directory('ur_description'), 'config', 'initial_positions.yaml')) as f:
        zeros = {f'zeros.{j}': float(v) for j, v in (yaml.safe_load(f) or {}).items()}

    actions += [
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
             arguments=['-d', os.path.join(get_package_share_directory('ur_moveit_config'), 'rviz',
                                           'view_robot.rviz')],
             parameters=common, condition=IfCondition(LaunchConfiguration('launch_rviz'))),
    ]
    return actions


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('ur_type', default_value='ur10e', choices=['ur3e', 'ur10e']),
        DeclareLaunchArgument('head', default_value='sprite_pro_axial',
                              description='Head name in printhead_catalog/config/heads (without .yaml)'),
        DeclareLaunchArgument('planner', default_value='ompl', choices=['ompl', 'pilz']),
        DeclareLaunchArgument('head_yaml', default_value='', description='Absolute path to a head YAML'),
        DeclareLaunchArgument('launch_rviz', default_value='false'),
        OpaqueFunction(function=_setup),
    ])
