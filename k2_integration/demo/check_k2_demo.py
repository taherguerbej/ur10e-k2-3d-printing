#!/usr/bin/env python3
"""Run k2_virtual_print.launch.py (no RViz) for each K2 head, record the ROS topics and compare them with metrics.json.
Needs ROS and the workspace sourced. Usage: check_k2_demo.py [--speed 20] [--head NAME ...]"""
import argparse
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import rclpy
from rclpy.qos import DurabilityPolicy, QoSProfile
from sensor_msgs.msg import JointState
from std_msgs.msg import Float64, Int64, String
from tf2_ros import Buffer, TransformListener
from visualization_msgs.msg import MarkerArray

RATIO = 0.45 * 0.30 / (np.pi * 1.75 ** 2 / 4)                  # bead section / filament section
DATA = Path(__file__).resolve().parents[1] / 'results/k2_virtual_print'


def run(head, speed):
    want = json.loads((DATA / 'metrics.json').read_text())['heads'][head]
    node = rclpy.create_node('k2_demo_check')
    got = dict(js=[], steps=[], mm=[], mk=None, end=None)
    latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
    tf = Buffer(); TransformListener(tf, node)
    node.create_subscription(JointState, 'joint_states', lambda m: got['js'].append(list(m.position)), 100)
    node.create_subscription(Int64, 'k2/klipper_steps', lambda m: got['steps'].append(m.data), 100)
    node.create_subscription(Float64, 'k2/simulated_filament_mm', lambda m: got['mm'].append(m.data), 100)
    node.create_subscription(MarkerArray, 'printing/material', lambda m: got.update(mk=m), latched)
    node.create_subscription(String, 'k2/summary', lambda m: got.update(end=json.loads(m.data)), latched)
    p = subprocess.Popen(['ros2', 'launch', 'printing_pipeline', 'k2_virtual_print.launch.py', f'head:={head}', 'rviz:=false', f'speed:={speed}'], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    stop = time.time() + want['duration_s'] / speed + 40
    while time.time() < stop and got['end'] is None:
        rclpy.spin_once(node, timeout_sec=.05)
    for _ in range(40):
        rclpy.spin_once(node, timeout_sec=.05)
    tr = tf.lookup_transform('base_link', 'nozzle_tcp', rclpy.time.Time()).transform.translation if got['end'] else None
    os.killpg(p.pid, signal.SIGINT); p.wait(20)
    node.destroy_node()
    traj = np.load(DATA / f'trajectory_{head}.npz', allow_pickle=False)
    e = got['end'] or {}
    tip = float(np.linalg.norm(np.array([tr.x, tr.y, tr.z]) * 1000 - traj['plan_xyz_mm'][-1])) if tr else 1e9
    text = [m.text for m in got['mk'].markers if m.text][0] if got['mk'] else ''
    c = {'summary received': bool(e), 'all steps replayed': got['steps'][-1:] == [want['klipper_steps']], 'filament': abs(got['mm'][-1] - want['filament_klipper_mm']) < 1e-6 if got['mm'] else False,
         'step count never decreases': bool(np.all(np.diff(got['steps']) >= 0)), 'last joint pose': bool(got['js']) and np.abs(np.array(got['js'][-1]) - traj['plan_q_rad'][-1]).max() < 1e-9,
         f'TF nozzle_tcp at the last trajectory point ({tip:.4f} mm)': tip < .02, 'deposited length = print strokes': abs(want['filament_for_tcp_path_mm'] / RATIO - e.get('deposited_length_mm', 0)) < 3.0,
         'screen text says simulated': 'simulated' in text and 'no-hardware' in text}
    print(head, f"joint messages {min(len(got['js']), want['samples'])} of {want['samples']}, deposited length {e.get('deposited_length_mm', 0):.1f} mm, {e.get('deposition_segments')} segments")
    for n, ok in c.items():
        print('  ', 'PASS' if ok else 'FAIL', n)
    return {'checks': {n: bool(v) for n, v in c.items()}, **e}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--speed', type=float, default=20.0); ap.add_argument('--head', action='append')
    a = ap.parse_args()
    rclpy.init()
    out = {h: run(h, a.speed) for h in a.head or ['k2_plus_axial', 'k2_plus_lbracket', 'k2_plus_offset']}
    (DATA / 'ros_check.json').write_text(json.dumps(out, indent=1) + '\n')
    sys.exit(not all(all(r['checks'].values()) for r in out.values()))


if __name__ == '__main__':
    main()
