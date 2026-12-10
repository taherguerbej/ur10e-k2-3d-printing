"""UR10e + A1 K2 head: official UR driver (URSim) or ros2_control mock hardware, its controllers, and MoveIt 2.

  ros2 launch k2_execution robot.launch.py hardware:=ursim        # UR's own controller software at 127.0.0.1
  ros2 launch k2_execution robot.launch.py hardware:=mock         # no UR software: kinematic echo, for quick tests
Arguments: hardware (mock, ursim), head (k2_plus_axial = mounting A1), moveit (true), rviz (false). Only 127.0.0.1 is accepted."""
import os
import re
import subprocess
import sys

import yaml
from ament_index_python.packages import get_package_share_directory as share
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, LogInfo, OpaqueFunction, SetLaunchConfiguration
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterFile

sys.path.insert(0, os.path.join(share('printing_bringup'), 'launch'))
import printhead_common as phc  # noqa: E402

HOME = dict(shoulder_pan_joint=0.0, shoulder_lift_joint=-1.2, elbow_joint=1.6, wrist_1_joint=-1.97, wrist_2_joint=-1.57, wrist_3_joint=0.0)


def setup(context):
    a = lambda n: LaunchConfiguration(n).perform(context)                                          # noqa: E731
    mock = a('hardware') == 'mock'
    _, head = phc.resolve_head(a('head'))
    cfg, drv = share('ur_moveit_config') + '/config/', share('ur_robot_driver')
    urdf = phc.xacro_robot_description('ur10e', phc.resolve_head(a('head'))[0], dict(
        use_fake_hardware=str(mock).lower(), robot_ip='127.0.0.1', reverse_ip='127.0.0.1', headless_mode='true',
        script_filename=share('ur_client_library') + '/resources/external_control.urscript',
        input_recipe_filename=drv + '/resources/rtde_input_recipe.txt', output_recipe_filename=drv + '/resources/rtde_output_recipe.txt'))
    if mock:
        # GenericSystem: start in the print-ready pose, speed scaling 1.0, and allow tests to write the scaling
        for j, q in HOME.items():
            urdf = re.sub(rf'(<joint name="{j}">\s*<command_interface name="position"/>.*?<param name="initial_value">)[^<]*', rf'\g<1>{q}', urdf, flags=re.S)
        urdf = urdf.replace('<state_interface name="speed_scaling_factor"/>', '<state_interface name="speed_scaling_factor"><param name="initial_value">1.0</param></state_interface><command_interface name="speed_scaling_factor"/>')
    rd = {'robot_description': urdf}
    files = [drv + '/config/ur10e_update_rate.yaml', ParameterFile(drv + '/config/ur_controllers.yaml', allow_substs=True), share('k2_execution') + '/config/robot.yaml']
    start = ['joint_state_broadcaster', 'speed_scaling_state_broadcaster', 'scaled_joint_trajectory_controller'] + ([] if mock else ['io_and_status_controller', 'tcp_pose_broadcaster'])
    v = re.search(r'<version>([\d.]+)<', open(share('ur_controllers') + '/package.xml').read()).group(1)
    old = [] if tuple(map(int, v.split('.'))) >= (2, 14, 0) else [LogInfo(msg=f'WARNING: ur_controllers {v}: below 100 % speed this version can jump to the LAST point of a trajectory (upstream issue 1749, corrected in 2.14.0). Simulation only. Update before any real arm moves.')]
    nodes = [*old, Node(package='robot_state_publisher', executable='robot_state_publisher', parameters=[rd], output='log'),
             Node(package='controller_manager' if mock else 'ur_robot_driver', executable='ros2_control_node' if mock else 'ur_ros2_control_node', parameters=[rd, *files], output='screen'),
             Node(package='controller_manager', executable='spawner', arguments=['--controller-manager-timeout', '60', *start], output='screen')]
    if mock:
        nodes.append(Node(package='controller_manager', executable='spawner', arguments=['mock_speed_scaling', '-t', 'forward_command_controller/ForwardCommandController', '--controller-manager-timeout', '60'], output='screen'))
    else:
        nodes.append(Node(package='ur_robot_driver', executable='robot_state_helper', name='ur_robot_state_helper', parameters=[dict(headless_mode=True, robot_ip='127.0.0.1')], output='screen'))
        nodes.append(Node(package='ur_robot_driver', executable='dashboard_client', name='dashboard_client', parameters=[dict(robot_ip='127.0.0.1')], output='log'))
    if a('moveit') == 'true':
        srdf = subprocess.run(['xacro', share('printhead_description') + '/srdf/ur_with_printhead.srdf.xacro', 'name:=ur10e'], capture_output=True, text=True, check=True).stdout
        y = lambda f: yaml.safe_load(open(cfg + f))                                                  # noqa: E731
        ctl = y('controllers.yaml')
        ompl = {'move_group': dict(planning_plugin='ompl_interface/OMPLPlanner', start_state_max_bounds_error=0.1, request_adapters=' '.join('default_planner_request_adapters/' + n for n in (
            'AddTimeOptimalParameterization', 'FixWorkspaceBounds', 'FixStartStateBounds', 'FixStartStateCollision', 'FixStartStatePathConstraints')), **y('ompl_planning.yaml'))}
        par = [rd, {'robot_description_semantic': srdf}, y('kinematics.yaml')['/**']['ros__parameters'], {'robot_description_planning': y('joint_limits.yaml')}, ompl,
               dict(moveit_simple_controller_manager=ctl, moveit_controller_manager='moveit_simple_controller_manager/MoveItSimpleControllerManager'),
               {'trajectory_execution.allowed_start_tolerance': 0.01, 'trajectory_execution.execution_duration_monitoring': False, 'publish_robot_description_semantic': True,
                'publish_planning_scene': True, 'publish_geometry_updates': True, 'publish_state_updates': True, 'publish_transforms_updates': True}]
        nodes.append(Node(package='moveit_ros_move_group', executable='move_group', parameters=par, output='log'))
    if a('rviz') == 'true':
        env = {k: v for k, v in os.environ.items() if '/snap/' not in v or k in ('PATH', 'LD_LIBRARY_PATH')}
        nodes.append(Node(package='rviz2', executable='rviz2', env=env, arguments=['-d', share('printing_pipeline') + '/config/k2_virtual_print.rviz'], output='log'))
    return nodes


def generate_launch_description():
    d = dict(hardware='mock', head='k2_plus_axial', moveit='true', rviz='false')
    return LaunchDescription([DeclareLaunchArgument(k, default_value=v) for k, v in d.items()] + [SetLaunchConfiguration('tf_prefix', ''), OpaqueFunction(function=setup)])
