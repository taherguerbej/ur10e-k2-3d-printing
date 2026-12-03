#!/usr/bin/env python3
"""Render every print head mounted on the full UR arm, in a printing pose, headless (no RViz).

For each (ur_type, head): xacro -> URDF -> forward kinematics -> a small IK that puts nozzle_tcp
just above a bed in front of the robot with its +z (deposition direction) pointing down (world -z).
Two views are drawn: isometric and side. The arm uses UR's collision meshes (no colours),
the head uses its own visuals.

Usage (after `colcon build` and `source install/setup.bash`):
  python3 scripts/render_robot.py [--ur ur3e|ur10e ...] [--head NAME ...] [--out renders/robot]
Output: renders/robot/<ur>_<head>.png and renders/robot/overview_<ur>.png (gitignored).
UR_Slicer renders show meshes with an unclear licence: keep them local.
"""
import argparse
import os
import subprocess
import sys
import warnings
import xml.etree.ElementTree as ET

warnings.filterwarnings('ignore')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_heads as rh  # noqa: E402  (sets the Agg backend)
import check_heads as ch  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.collections import PolyCollection  # noqa: E402
from scipy.optimize import least_squares  # noqa: E402

# nozzle target in base_link: (horizontal reach in front of the robot [m], height above the base plane [m])
TARGETS = {'ur10e': (0.75, 0.10), 'ur3e': (0.30, 0.05)}  # ur10e first: the project robot
BED = {'ur3e': 0.22, 'ur10e': 0.45}           # square bed side [m]
SEED = np.array([0.0, -1.57, 1.57, -1.57, -1.57, 0.0])  # elbow-up, tool down
ARM_RGBA = [0.72, 0.75, 0.80, 1.0]
BED_RGBA = [0.25, 0.55, 0.30, 1.0]


def rot_axis(axis, q):
    a = np.asarray(axis, float)
    a /= np.linalg.norm(a)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    T = np.eye(4)
    T[:3, :3] = np.eye(3) + np.sin(q) * K + (1 - np.cos(q)) * K @ K
    return T


class Robot:
    def __init__(self, urdf_xml):
        self.root = ET.fromstring(urdf_xml)
        self.joints = {}  # child -> (parent, T_origin, type, axis, name)
        for j in self.root.findall('joint'):
            ax = j.find('axis')
            self.joints[j.find('child').get('link')] = (
                j.find('parent').get('link'), ch.T_from_origin(j.find('origin')), j.get('type'),
                [float(v) for v in ax.get('xyz').split()] if ax is not None else [0, 0, 1], j.get('name'))
        self.active = [n for _, _, t, _, n in self.joints.values() if t in ('revolute', 'continuous')]
        self.order = ['shoulder_pan_joint', 'shoulder_lift_joint', 'elbow_joint',
                      'wrist_1_joint', 'wrist_2_joint', 'wrist_3_joint']
        assert set(self.order) <= set(self.active), self.active

    def fk(self, q, link):
        qd = dict(zip(self.order, q))
        chain = [link]
        while chain[-1] in self.joints:
            chain.append(self.joints[chain[-1]][0])
        T = np.eye(4)
        for l in reversed(chain[:-1]):
            parent, To, typ, axis, name = self.joints[l]
            T = T @ To
            if name in qd:
                T = T @ rot_axis(axis, qd[name])
        return T

    def ik_print_pose(self, target):
        T_base = self.fk(np.zeros(6), 'base_link')

        def res(q, w=0.02):
            T = np.linalg.inv(T_base) @ self.fk(q, 'nozzle_tcp')
            return np.r_[10 * (T[:3, 3] - target), T[:3, 2] - [0, 0, -1], w * (q - SEED)]

        lo = np.full(6, -2 * np.pi)
        hi = np.full(6, 2 * np.pi)
        lo[1], hi[1] = -np.pi, 0.0      # shoulder_lift: upper arm above the base plane
        lo[2], hi[2] = -np.pi, np.pi    # elbow
        best = None
        for s in (SEED, SEED + [0, 0.3, -0.3, 0, 0, 0], SEED + [0, 0, 0, 0, 3.14, 0], SEED + [0.5, 0, 0, 0, 0, 1.57]):
            r = least_squares(res, np.clip(s, lo + 1e-6, hi - 1e-6), bounds=(lo, hi))  # stay near a natural pose
            r = least_squares(res, r.x, bounds=(lo, hi), kwargs={'w': 1e-5})  # then exact
            err = np.linalg.norm(r.fun[:6])
            if best is None or err < best[1]:
                best = (r.x, err)
        return best

    def scene(self, q):
        parts = []
        for l in self.root.findall('link'):
            name = l.get('name')
            is_head = name.startswith(ch.HEAD_LINKS)
            elems = l.findall('visual') if is_head else l.findall('collision')
            if not elems:
                continue
            T = self.fk(q, name)
            for e in elems:
                Tv = T @ ch.T_from_origin(e.find('origin'))
                tris = rh.geometry_triangles(e.find('geometry'))
                tris = tris @ Tv[:3, :3].T + Tv[:3, 3]
                col = e.find('material/color')
                rgba = ([float(x) for x in col.get('rgba').split()] if is_head and col is not None
                        else ([0.6, 0.6, 0.6, 1] if is_head else ARM_RGBA))
                parts.append((tris, rgba))
        return parts


def bed_tris(cx, cy, top, side, thick=0.008, n=10):
    # tiled so that the painter's algorithm sorts it correctly against the arm
    t = rh.box_triangles(side / n, side / n, thick)
    offs = (np.arange(n) - (n - 1) / 2) * side / n
    return np.vstack([t + [cx + dx, cy + dy, top - thick / 2] for dx in offs for dy in offs])


VIEWS = {}
for _name, _d in (('isometric', [1.0, -1.3, 0.9]), ('side (profile)', [1.0, 0.0, 0.0])):
    _d = np.array(_d) / np.linalg.norm(_d)
    _up = np.array([0, 0, 1.0]) - _d * _d[2]
    _up /= np.linalg.norm(_up)
    VIEWS[_name] = (np.cross(_d, _up) * -1, _up, _d)


def draw(ax, parts, T_tcp, view, max_tris=200000):
    right, up, cam = view
    tris_l, cols_l = [], []
    for tris, rgba in parts:
        if len(tris) > max_tris:
            tris = tris[np.linspace(0, len(tris) - 1, max_tris).astype(int)]
        n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        light = cam + 0.4 * up
        light /= np.linalg.norm(light)
        shade = 0.30 + 0.70 * np.abs(n @ light)
        c = np.clip(np.outer(shade, rgba[:3]), 0, 1)
        tris_l.append(tris)
        cols_l.append(np.c_[c, np.full(len(c), rgba[3])])
    tris, cols = np.vstack(tris_l), np.vstack(cols_l)
    order = np.argsort(tris.mean(1) @ cam)
    tris, cols = tris[order], cols[order]
    xy = np.stack([tris @ right, tris @ up], -1)
    ax.add_collection(PolyCollection(xy, facecolors=cols, edgecolors=cols, linewidths=0.15))
    p, z = T_tcp[:3, 3], T_tcp[:3, 2]
    tip = p + 0.06 * z
    ax.plot(p @ right, p @ up, 'o', color='red', ms=4, zorder=5)
    ax.annotate('', xy=(tip @ right, tip @ up), xytext=(p @ right, p @ up),
                arrowprops=dict(arrowstyle='-|>', color='red', lw=1.8), zorder=6)
    ax.set_aspect('equal')
    ax.autoscale_view()
    ax.margins(0.04)
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--ur', action='append', choices=list(TARGETS))
    ap.add_argument('--head', action='append')
    ap.add_argument('--out', default=os.path.join(ch.WS, 'renders', 'robot'))
    args = ap.parse_args()
    from ament_index_python.packages import get_package_share_directory
    xacro_file = os.path.join(get_package_share_directory('printhead_description'), 'urdf',
                              'ur_with_printhead.urdf.xacro')
    heads = sorted(f[:-5] for f in os.listdir(ch.HEADS_DIR) if f.endswith('.yaml'))
    heads = [h for h in heads if not args.head or h in args.head]
    os.makedirs(args.out, exist_ok=True)
    for ur in args.ur or list(TARGETS):
        reach, height = TARGETS[ur]
        target = np.array([0.0, -reach, height])  # in front of the robot = base_link -y
        overview = []
        for head in heads:
            ypath = os.path.join(ch.HEADS_DIR, f'{head}.yaml')
            res = subprocess.run(['xacro', xacro_file, f'ur_type:={ur}', f'name:={ur}', f'head_yaml:={ypath}'],
                                 capture_output=True, text=True)
            if res.returncode:
                print(f'{ur}/{head}: xacro failed, skipped\n{res.stderr}')
                continue
            robot = Robot(res.stdout)
            q, err = robot.ik_print_pose(target)
            T_base = robot.fk(np.zeros(6), 'base_link')
            try:
                parts = robot.scene(q)
            except FileNotFoundError as e:
                print(f'{ur}/{head}: mesh missing ({e.filename}), skipped')
                continue
            T_tcp = robot.fk(q, 'nozzle_tcp')
            bed_top = (T_base @ np.r_[target, 1])[2]
            parts.append((bed_tris(*(T_base @ np.r_[target, 1])[:2], bed_top, BED[ur]), BED_RGBA))
            ok = 'OK' if err < 1e-3 else f'NOT REACHED (residual {err:.3f})'
            qdeg = ', '.join(f'{v:.0f}' for v in np.degrees(q))
            title = f'{ur} + {head}'
            sub = f'printing pose: nozzle at {reach * 1000:.0f} mm reach, pointing down; IK {ok}\nq [deg] = ({qdeg})'

            fig, axes = plt.subplots(1, 2, figsize=(14, 7))
            for ax, (vname, view) in zip(axes, VIEWS.items()):
                draw(ax, parts, T_tcp, view)
                ax.set_title(vname, fontsize=10)
            fig.suptitle(f'{title}\n{sub}', fontsize=11)
            fig.tight_layout()
            out = os.path.join(args.out, f'{ur}_{head}.png')
            fig.savefig(out, dpi=110)
            plt.close(fig)
            overview.append((head, parts, T_tcp, ok))
            print(f'{ur}/{head}: IK {ok}, q = ({qdeg}) deg -> {out}')

        if overview:
            n = len(overview)
            fig, axes = plt.subplots(1, n, figsize=(4.2 * n, 5.2))
            for ax, (head, parts, T_tcp, ok) in zip(np.atleast_1d(axes), overview):
                draw(ax, parts, T_tcp, VIEWS['isometric'], max_tris=80000)
                ax.set_title(head + ('' if ok == 'OK' else '\n(IK not reached)'), fontsize=10)
            fig.suptitle(f'{ur}: every head in the printing pose', fontsize=12)
            fig.tight_layout()
            out = os.path.join(args.out, f'overview_{ur}.png')
            fig.savefig(out, dpi=100)
            plt.close(fig)
            print(f'{ur}: overview -> {out}')


if __name__ == '__main__':
    main()
