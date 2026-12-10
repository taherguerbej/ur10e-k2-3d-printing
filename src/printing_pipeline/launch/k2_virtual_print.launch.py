"""Three-layer virtual print with a native K2 head: planned UR10e motion + extruder steps scheduled by Klipper.

ros2 launch printing_pipeline k2_virtual_print.launch.py head:=k2_plus_axial speed:=4
Arguments: head (k2_plus_axial, k2_plus_lbracket, k2_plus_offset), speed, rviz, data (folder of build_k2_demo.py), output."""
import os
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

from ament_index_python.packages import get_package_share_directory as share
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def one_link_per_visual(xml):
    """RViz 2 (Humble) draws all meshes of a link in the colour of the first one: give every head visual its own display link."""
    root = ET.fromstring(xml)
    base = root.find("link[@name='printhead_base']")
    for v in base.findall('visual')[1:]:
        base.remove(v)
        n = 'view_' + v.get('name')
        ET.SubElement(root, 'link', name=n).append(v)
        j = ET.SubElement(root, 'joint', name=n + '_joint', type='fixed')
        ET.SubElement(j, 'parent', link='printhead_base'); ET.SubElement(j, 'child', link=n)
    return ET.tostring(root, encoding='unicode')


def setup(context):
    arg = lambda n: LaunchConfiguration(n).perform(context)                                    # noqa: E731
    head, data = arg('head'), Path(arg('data'))
    xml = subprocess.check_output(['xacro', str(Path(share('printhead_description')) / 'urdf/ur_with_printhead.urdf.xacro'), 'ur_type:=ur10e', 'name:=ur10e', f'head:={head}'], text=True)
    env = {k: v for k, v in os.environ.items() if '/snap/' not in v or k in ('PATH', 'LD_LIBRARY_PATH')}        # Qt must not load the GTK plugins of a Snap
    cmd = ['--trajectory', str(data / f'trajectory_{head}.npz'), '--timeline', str(data / 'klipper_step_timeline.npz'), '--speed', arg('speed')]
    if arg('output'):
        cmd += ['--out', arg('output')]
    return [Node(package='robot_state_publisher', executable='robot_state_publisher', parameters=[{'robot_description': one_link_per_visual(xml)}]),
            Node(package='printing_pipeline', executable='k2_klipper_replay', output='screen', arguments=cmd),
            Node(package='rviz2', executable='rviz2', env=env, arguments=['-d', str(Path(share('printing_pipeline')) / 'config/k2_virtual_print.rviz')], condition=IfCondition(LaunchConfiguration('rviz')))]


def generate_launch_description():
    d = {'head': 'k2_plus_axial', 'speed': '1.0', 'rviz': 'true', 'data': str(Path(share('printing_pipeline')) / 'k2_demo'), 'output': ''}
    return LaunchDescription([DeclareLaunchArgument(k, default_value=v) for k, v in d.items()] + [OpaqueFunction(function=setup)])
