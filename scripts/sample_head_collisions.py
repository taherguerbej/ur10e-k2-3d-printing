#!/usr/bin/env python3
"""Sample UR10e states where the head collides with the arm, and states that are clearly free (FCL).

Used by scripts/moveit_check.py to verify that MoveIt sees the same head collision geometry.
Run with the analysis venv (python-fcl) and ROS sourced:
  python scripts/sample_head_collisions.py --out results/moveit_check/<date> [--head NAME ...] [-n 10]
Writes <out>/states_<head>.json: {"colliding": [[q...]...], "free": [[q...]...]}.
Colliding = a head collision object (plate excluded) intersects an arm link; free = no collision anywhere
(arm, head) and every head object > 10 mm from every arm link.
"""
import argparse
import json
import os
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze_heads as a  # noqa: E402
import render_robot as rr  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--head', action='append')
    ap.add_argument('--out', required=True)
    ap.add_argument('-n', type=int, default=10)
    args = ap.parse_args()
    from ament_index_python.packages import get_package_share_directory
    x = os.path.join(get_package_share_directory('printhead_description'), 'urdf', 'ur_with_printhead.urdf.xacro')
    os.makedirs(args.out, exist_ok=True)
    rng = np.random.default_rng(7)
    arm = ['shoulder_link', 'upper_arm_link', 'forearm_link', 'wrist_1_link', 'wrist_2_link']
    for head in args.head or a.DEFAULT_HEADS:
        u = subprocess.run(['xacro', x, 'ur_type:=ur10e', 'name:=ur10e', f'head:={head}'], capture_output=True,
                           text=True, check=True).stdout
        w = a.World(rr.Robot(u))
        head_objs = w._items(w.head_links, a.PLATE_ITEMS)
        coll, free = [], []
        for _ in range(20000):
            if len(coll) >= args.n and len(free) >= args.n:
                break
            q = rng.uniform(-np.pi, np.pi, 6)
            q[1] = rng.uniform(-np.pi, 0)
            w.set_q(q)
            hit = any(w.collide(o, b) for o in head_objs for b in w._items(arm))
            if hit and len(coll) < args.n:
                coll.append(q.tolist())
            elif not hit and len(free) < args.n and w.in_collision(with_bed=False) is None:
                if min(w.dist(o, b) for o in head_objs for b in w._items(arm)) > 0.010:
                    free.append(q.tolist())
        with open(os.path.join(args.out, f'states_{head}.json'), 'w') as f:
            json.dump(dict(colliding=coll, free=free), f)
        print(f'{head}: {len(coll)} colliding, {len(free)} free states')


if __name__ == '__main__':
    main()
