"""Shared helpers for printing_bringup launch files: resolve a head, warn, build robot_description.

Not a launch file itself. It is imported by the *.launch.py files in this folder.
"""
import os
import subprocess

import yaml
from ament_index_python.packages import get_package_share_directory

SIM_ROBOT_IPS = ('localhost', '127.0.0.1')  # rule: simulation only (mock hardware / local URSim)


def heads_dir():
    return os.path.join(get_package_share_directory('printhead_catalog'), 'config', 'heads')


def available_heads():
    return sorted(f[:-5] for f in os.listdir(heads_dir()) if f.endswith('.yaml'))


def third_party_dir():
    paths = os.path.join(get_package_share_directory('printhead_catalog'), 'config', 'paths.yaml')
    with open(paths) as f:
        return yaml.safe_load(f)['third_party_dir']


def resolve_head(head, head_yaml=''):
    """Return (yaml_path, data). `head_yaml` (absolute path) overrides the `head` name."""
    path = head_yaml or os.path.join(heads_dir(), f'{head}.yaml')
    if not os.path.isfile(path):
        raise RuntimeError(
            f"Unknown head '{head}' (no file {path}). Available: {', '.join(available_heads())}")
    with open(path) as f:
        return path, yaml.safe_load(f)


def head_messages(data):
    """Warnings to print when a head is loaded (licence, missing meshes, placeholder status)."""
    msgs = []
    if data.get('warning'):
        msgs.append(str(data['warning']))
    if data.get('status') == 'placeholder':
        msgs.append(f"head '{data.get('name')}' has status 'placeholder': geometry and TCP are not verified.")
    tp = third_party_dir()
    for item in (data.get('visuals') or []) + (data.get('collisions') if isinstance(data.get('collisions'), list) else []):
        g = item.get('geometry', {})
        if g.get('type') == 'mesh' and 'third_party' in g:
            p = os.path.join(tp, g['third_party'], g['path'])
            if not os.path.isfile(p):
                msgs.append(f"mesh not found: {p}. Run scripts/fetch_third_party_heads.sh")
                break
    return msgs


def xacro_robot_description(ur_type, head_yaml, extra_mappings=None):
    """Run xacro on ur_with_printhead.urdf.xacro and return the URDF string."""
    xacro_file = os.path.join(get_package_share_directory('printhead_description'),
                              'urdf', 'ur_with_printhead.urdf.xacro')
    mappings = {'ur_type': ur_type, 'name': ur_type, 'head_yaml': head_yaml}
    mappings.update(extra_mappings or {})
    if 'robot_ip' in mappings and mappings['robot_ip'] not in SIM_ROBOT_IPS:
        raise RuntimeError(f"robot_ip {mappings['robot_ip']} refused: simulation only")
    cmd = ['xacro', xacro_file] + [f'{k}:={v}' for k, v in mappings.items()]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"xacro failed:\n{res.stderr}")
    return res.stdout
