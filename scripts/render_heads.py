#!/usr/bin/env python3
"""Render every print head on the UR flange to PNG, headless (no RViz).

For each head: xacro -> URDF -> head visuals in the tool0 frame -> three shaded orthographic views
(side X-Z, front Y-Z, isometric). The flange is drawn at the top, with +z of tool0 pointing down
(towards the bed when printing). The nozzle_tcp is drawn as a red dot plus an arrow along its +z
(the deposition direction).

Usage (after `colcon build` and `source install/setup.bash`):
  python3 scripts/render_heads.py [--head NAME ...] [--out renders]
Output: renders/<head>.png (gitignored). UR_Slicer renders show meshes with an unclear licence:
keep them local.
"""
import argparse
import os
import struct
import subprocess
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import xml.etree.ElementTree as ET  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_heads as ch  # noqa: E402

WS = ch.WS


def stl_triangles(path):
    with open(path, 'rb') as f:
        b = f.read()
    if b[:5] == b'solid' and b'facet' in b[:2000]:
        import re
        v = np.array(re.findall(rb'vertex\s+(\S+)\s+(\S+)\s+(\S+)', b), dtype=float)
        return v.reshape(-1, 3, 3)
    n = struct.unpack('<I', b[80:84])[0]
    dt = np.dtype([('n', '<3f4'), ('v', '<9f4'), ('a', '<u2')])
    return np.frombuffer(b[84:84 + 50 * n], dtype=dt)['v'].reshape(-1, 3, 3).astype(float)


def box_triangles(sx, sy, sz):
    c = np.array([[x, y, z] for x in (-sx / 2, sx / 2) for y in (-sy / 2, sy / 2) for z in (-sz / 2, sz / 2)])
    quads = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return np.array([[c[a], c[b], c[d]] for a, b, d, _ in quads] + [[c[a], c[d], c[e]] for a, _, d, e in quads])


def cylinder_triangles(r, h, n=32):
    a = np.linspace(0, 2 * np.pi, n + 1)
    tris = []
    for i in range(n):
        p0, p1 = np.array([np.cos(a[i]), np.sin(a[i])]) * r, np.array([np.cos(a[i + 1]), np.sin(a[i + 1])]) * r
        b0, b1, t0, t1 = [*p0, -h / 2], [*p1, -h / 2], [*p0, h / 2], [*p1, h / 2]
        tris += [[b0, b1, t1], [b0, t1, t0], [[0, 0, -h / 2], b1, b0], [[0, 0, h / 2], t0, t1]]
    return np.array(tris)


def geometry_triangles(geom):
    g = list(geom)[0]
    if g.tag == 'box':
        return box_triangles(*[float(v) for v in g.get('size').split()])
    if g.tag == 'cylinder':
        return cylinder_triangles(float(g.get('radius')), float(g.get('length')))
    if g.tag == 'sphere':
        r = float(g.get('radius'))
        return box_triangles(2 * r, 2 * r, 2 * r)
    if g.tag == 'mesh':
        scale = np.array([float(v) for v in g.get('scale', '1 1 1').split()])
        return stl_triangles(ch.resolve_uri(g.get('filename'))) * scale
    raise ValueError(g.tag)


def head_scene(urdf_xml):
    """Return list of (triangles in tool0 [m], rgba) and the tool0 -> nozzle_tcp transform."""
    root = ET.fromstring(urdf_xml)
    joints = {j.find('child').get('link'): (j.find('parent').get('link'), ch.T_from_origin(j.find('origin')))
              for j in root.findall('joint')}

    def T_world(link):
        T, chain = np.eye(4), [link]
        while chain[-1] in joints:
            chain.append(joints[chain[-1]][0])
        for l in reversed(chain[:-1]):
            T = T @ joints[l][1]
        return T

    T_inv = np.linalg.inv(T_world('tool0'))
    parts = []
    for l in root.findall('link'):
        if not l.get('name').startswith(ch.HEAD_LINKS):
            continue
        T = T_inv @ T_world(l.get('name'))
        for v in l.findall('visual'):
            Tv = T @ ch.T_from_origin(v.find('origin'))
            tris = geometry_triangles(v.find('geometry'))
            tris = tris @ Tv[:3, :3].T + Tv[:3, 3]
            col = v.find('material/color')
            rgba = [float(x) for x in col.get('rgba').split()] if col is not None else [0.6, 0.6, 0.6, 1]
            parts.append((tris, rgba))
    return parts, T_inv @ T_world('nozzle_tcp')


VIEWS = {  # name: (right axis, up axis, view direction towards the camera), in tool0
    'side (tool0 X-Z)': (np.array([1, 0, 0]), np.array([0, 0, -1]), np.array([0, -1, 0])),
    'front (tool0 Y-Z)': (np.array([0, 1, 0]), np.array([0, 0, -1]), np.array([1, 0, 0])),
}
_iso_dir = np.array([1.0, -1.0, -0.8]) / np.linalg.norm([1.0, -1.0, -0.8])
_iso_up = np.array([0, 0, -1.0]) - _iso_dir * np.dot([0, 0, -1.0], _iso_dir)
_iso_up /= np.linalg.norm(_iso_up)
VIEWS['isometric'] = (np.cross(_iso_up, _iso_dir), _iso_up, _iso_dir)


def draw_view(ax, parts, T_tcp, view, title, max_tris=60000):
    right, up, cam = view
    all_tris, cols = [], []
    for tris, rgba in parts:
        if len(tris) > max_tris:  # decimate very dense meshes for speed
            tris = tris[np.linspace(0, len(tris) - 1, max_tris).astype(int)]
        n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        shade = 0.35 + 0.65 * np.abs(n @ cam)
        c = np.clip(np.outer(shade, rgba[:3]), 0, 1)
        all_tris.append(tris)
        cols.append(np.c_[c, np.full(len(c), rgba[3])])
    tris, cols = np.vstack(all_tris), np.vstack(cols)
    order = np.argsort(tris.mean(1) @ cam)  # painter's algorithm: far first
    tris, cols = tris[order], cols[order]
    xy = np.stack([tris @ right, tris @ up], -1) * 1000  # mm
    from matplotlib.collections import PolyCollection
    ax.add_collection(PolyCollection(xy, facecolors=cols, edgecolors=cols, linewidths=0.2))

    # flange: Ø63 disc at z = 0, drawn as an outline
    a = np.linspace(0, 2 * np.pi, 100)
    disc = np.c_[0.0315 * np.cos(a), 0.0315 * np.sin(a), np.zeros_like(a)]
    ax.plot(disc @ right * 1000, disc @ up * 1000, color='#1f77b4', lw=1.5, label='UR flange Ø63 (z = 0)')
    # wrist side: a short stub behind the flange
    stub = np.array([[0, 0, 0], [0, 0, -0.04]])
    ax.plot(stub @ right * 1000, stub @ up * 1000, color='#1f77b4', lw=6, alpha=0.35, solid_capstyle='butt')

    p, z = T_tcp[:3, 3], T_tcp[:3, 2]
    ax.plot(p @ right * 1000, p @ up * 1000, 'o', color='red', ms=6, zorder=5, label='nozzle_tcp')
    tip = p + 0.04 * z
    ax.annotate('', xy=(tip @ right * 1000, tip @ up * 1000), xytext=(p @ right * 1000, p @ up * 1000),
                arrowprops=dict(arrowstyle='-|>', color='red', lw=2), zorder=6)
    ax.set_title(title, fontsize=10)
    ax.set_aspect('equal')
    ax.autoscale_view()
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    pad = 15
    tx, ty = tip @ right * 1000, tip @ up * 1000
    ax.set_xlim(min(x0, -40, tx) - pad, max(x1, 40, tx) + pad)
    ax.set_ylim(min(y0, ty) - pad, max(y1, 45, ty) + pad)
    ax.grid(alpha=0.25)
    if 'isometric' not in title:
        ax.set_xlabel(f"tool0 {'XYZ'[int(np.argmax(np.abs(right)))]} [mm]")
        ax.set_ylabel('tool0 −Z [mm] (flange at top)')
    else:
        ax.set_xticks([])
        ax.set_yticks([])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--head', action='append')
    ap.add_argument('--out', default=os.path.join(WS, 'renders'))
    args = ap.parse_args()
    from ament_index_python.packages import get_package_share_directory
    xacro_file = os.path.join(get_package_share_directory('printhead_description'), 'urdf',
                              'ur_with_printhead.urdf.xacro')
    heads = sorted(f[:-5] for f in os.listdir(ch.HEADS_DIR) if f.endswith('.yaml'))
    heads = [h for h in heads if not args.head or h in args.head]
    os.makedirs(args.out, exist_ok=True)
    for head in heads:
        ypath = os.path.join(ch.HEADS_DIR, f'{head}.yaml')
        res = subprocess.run(['xacro', xacro_file, 'ur_type:=ur10e', 'name:=ur10e', f'head_yaml:={ypath}'],
                             capture_output=True, text=True)
        if res.returncode:
            print(f'{head}: xacro failed, skipped\n{res.stderr}')
            continue
        try:
            parts, T_tcp = head_scene(res.stdout)
        except FileNotFoundError as e:
            print(f'{head}: mesh missing ({e.filename}), skipped')
            continue
        fig, axes = plt.subplots(1, 3, figsize=(16, 6.2), gridspec_kw={'width_ratios': [1, 1, 1]})
        for ax, (name, view) in zip(axes, VIEWS.items()):
            draw_view(ax, parts, T_tcp, view, name)
        axes[0].legend(loc='lower left', fontsize=8)
        xyz = T_tcp[:3, 3] * 1000
        z = T_tcp[:3, 2]
        fig.suptitle(f"{head}   tool0 → nozzle_tcp = ({xyz[0]:.1f}, {xyz[1]:.1f}, {xyz[2]:.1f}) mm,"
                     f"   nozzle direction = ({z[0]:.2f}, {z[1]:.2f}, {z[2]:.2f})", fontsize=12)
        fig.tight_layout()
        out = os.path.join(args.out, f'{head}.png')
        fig.savefig(out, dpi=110)
        plt.close(fig)
        print(f'{head}: {out}')


if __name__ == '__main__':
    main()
