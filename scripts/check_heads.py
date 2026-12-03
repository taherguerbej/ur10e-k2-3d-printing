#!/usr/bin/env python3
"""Headless validation of every print-head YAML on every supported UR type.

For each head YAML in src/printhead_catalog/config/heads x {ur3e, ur10e}:
  1. validate the YAML schema;
  2. run xacro on ur_with_printhead.urdf.xacro, then check_urdf;
  3. check that nozzle_tcp exists and that its chain reaches base_link;
  4. check that printhead_mount coincides with tool0 (frame convention);
  5. check that every mesh path resolves;
  6. print tool0 -> nozzle_tcp (xyz, rpy) and the head bounding box in tool0;
  7. warn (does not fail) on suspicious geometry: nozzle +z pointing back at the flange, geometry
     behind the flange face, geometry beyond the tip along nozzle +z, mesh size suggesting wrong units.
     Side-mounted heads (nozzle perpendicular to the flange axis) are allowed.
Heads whose third-party meshes are not fetched yet are SKIPPED, not failed.

Usage (after `colcon build` and `source install/setup.bash`):
  python3 scripts/check_heads.py                 # all heads, ur3e + ur10e
  python3 scripts/check_heads.py --head sigma_v3 --ur-type ur10e
Exit code: 0 if everything passed (skips allowed), 1 otherwise.
"""
import argparse
import math
import os
import re
import struct
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

import numpy as np
import yaml

WS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HEADS_DIR = os.path.join(WS, 'src', 'printhead_catalog', 'config', 'heads')
UR_TYPES = ['ur3e', 'ur10e']
STATUSES = {'placeholder', 'estimated', 'measured'}
GEOM_TYPES = {'box', 'cylinder', 'sphere', 'mesh'}
HEAD_LINKS = ('printhead_', 'nozzle_tcp')


# ---------------------------------------------------------------- math helpers
def rpy_to_R(r, p, y):
    cr, sr, cp, sp, cy, sy = math.cos(r), math.sin(r), math.cos(p), math.sin(p), math.cos(y), math.sin(y)
    return np.array([[cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr],
                     [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr],
                     [-sp, cp * sr, cp * cr]])


def R_to_rpy(R):
    p = math.atan2(-R[2, 0], math.hypot(R[0, 0], R[1, 0]))
    if abs(math.cos(p)) < 1e-9:  # gimbal lock
        return 0.0, p, math.atan2(-R[0, 1], R[1, 1])
    return math.atan2(R[2, 1], R[2, 2]), p, math.atan2(R[1, 0], R[0, 0])


def T_from_origin(el):
    T = np.eye(4)
    if el is not None:
        T[:3, 3] = [float(v) for v in el.get('xyz', '0 0 0').split()]
        T[:3, :3] = rpy_to_R(*[float(v) for v in el.get('rpy', '0 0 0').split()])
    return T


# ---------------------------------------------------------------- mesh loading
_mesh_cache = {}


def load_stl(path):
    if path not in _mesh_cache:
        with open(path, 'rb') as f:
            b = f.read()
        if b[:5] == b'solid' and b'facet' in b[:2000]:
            v = np.array(re.findall(rb'vertex\s+(\S+)\s+(\S+)\s+(\S+)', b), dtype=float)
        else:
            n = struct.unpack('<I', b[80:84])[0]
            dt = np.dtype([('n', '<3f4'), ('v', '<9f4'), ('a', '<u2')])
            v = np.frombuffer(b[84:84 + 50 * n], dtype=dt)['v'].reshape(-1, 3).astype(float)
        _mesh_cache[path] = np.unique(v, axis=0)
    return _mesh_cache[path]


def resolve_uri(uri):
    if uri.startswith('file://'):
        return uri[len('file://'):]
    if uri.startswith('package://'):
        from ament_index_python.packages import get_package_share_directory
        pkg, rel = uri[len('package://'):].split('/', 1)
        return os.path.join(get_package_share_directory(pkg), rel)
    return uri


def geometry_points(geom):
    """Sample points of a URDF <geometry> element in its own frame, plus a mesh path if any."""
    g = list(geom)[0]
    if g.tag == 'box':
        sx, sy, sz = [float(v) / 2 for v in g.get('size').split()]
        return np.array([[x, y, z] for x in (-sx, sx) for y in (-sy, sy) for z in (-sz, sz)]), None
    if g.tag == 'cylinder':
        r, h = float(g.get('radius')), float(g.get('length')) / 2
        a = np.linspace(0, 2 * math.pi, 33)[:-1]
        ring = np.stack([r * np.cos(a), r * np.sin(a)], 1)
        return np.vstack([np.c_[ring, np.full(len(a), z)] for z in (-h, h)]), None
    if g.tag == 'sphere':
        r = float(g.get('radius'))
        return np.array([[s * r if i == j else 0 for j in range(3)] for i in range(3) for s in (-1, 1)]), None
    if g.tag == 'mesh':
        path = resolve_uri(g.get('filename'))
        scale = np.array([float(v) for v in g.get('scale', '1 1 1').split()])
        return load_stl(path) * scale, path
    raise ValueError(f'unknown geometry {g.tag}')


# ---------------------------------------------------------------- YAML schema
def validate_yaml(name, d):
    errs = []
    if not isinstance(d, dict):
        return ['top level must be a mapping']
    if d.get('name') != name:
        errs.append(f"name '{d.get('name')}' must match the file name '{name}'")
    if d.get('status') not in STATUSES:
        errs.append(f"status must be one of {sorted(STATUSES)}")
    for k in ('source', 'license'):
        if not d.get(k):
            errs.append(f"missing metadata '{k}'")

    def check_pose(key, p):
        if not isinstance(p, dict):
            errs.append(f'{key} must be a mapping with xyz/rpy')
            return
        for k in ('xyz', 'rpy'):
            v = p.get(k, [0, 0, 0])
            if not (isinstance(v, list) and len(v) == 3 and all(isinstance(x, (int, float)) for x in v)):
                errs.append(f'{key}.{k} must be a list of 3 numbers')

    check_pose('mount_offset', d.get('mount_offset', {}))
    if 'nozzle_tcp' not in d:
        errs.append('missing nozzle_tcp')
    else:
        check_pose('nozzle_tcp', d['nozzle_tcp'])
    for k, v in (d.get('correction') or {}).items():
        if k not in ('mount', 'nozzle_tcp'):
            errs.append(f'correction.{k}: only mount / nozzle_tcp allowed')
        check_pose(f'correction.{k}', v)

    vis = d.get('visuals')
    if not isinstance(vis, list) or not vis:
        errs.append('visuals must be a non-empty list')
        vis = []
    coll = d.get('collisions', 'from_visuals')
    items = [('visuals', v) for v in vis]
    if isinstance(coll, list):
        items += [('collisions', c) for c in coll]
    elif coll != 'from_visuals':
        errs.append("collisions must be 'from_visuals' or a list")
    names = set()
    for where, it in items:
        nm = it.get('name', '?')
        if where == 'visuals':
            if nm in names:
                errs.append(f"duplicate visual name '{nm}'")
            names.add(nm)
        g = it.get('geometry') or {}
        t = g.get('type')
        if t not in GEOM_TYPES:
            errs.append(f"{where}[{nm}]: geometry.type must be one of {sorted(GEOM_TYPES)}")
        elif t == 'box' and not (isinstance(g.get('size'), list) and len(g['size']) == 3):
            errs.append(f"{where}[{nm}]: box needs size [x, y, z]")
        elif t == 'cylinder' and not ('radius' in g and 'length' in g):
            errs.append(f"{where}[{nm}]: cylinder needs radius and length")
        elif t == 'mesh' and not ('uri' in g or ('third_party' in g and 'path' in g)):
            errs.append(f"{where}[{nm}]: mesh needs uri, or third_party + path")
        if 'origin' in it:
            check_pose(f'{where}[{nm}].origin', it['origin'])
    inr = d.get('inertial') or {}
    if not isinstance(inr.get('mass', 0.1), (int, float)) or inr.get('mass', 0.1) <= 0:
        errs.append('inertial.mass must be > 0')
    return errs


def third_party_missing(d, tp_dir):
    items = list(d.get('visuals') or [])
    if isinstance(d.get('collisions'), list):
        items += d['collisions']
    missing = []
    for it in items:
        g = it.get('geometry') or {}
        if g.get('type') == 'mesh' and 'third_party' in g:
            p = os.path.join(tp_dir, g['third_party'], g['path'])
            if not os.path.isfile(p):
                missing.append(p)
    return missing


# ---------------------------------------------------------------- per-URDF checks
def check_urdf_tree(urdf_xml):
    """Return (errors, warnings, info) for one generated URDF."""
    errs, warns, info = [], [], {}
    root = ET.fromstring(urdf_xml)
    links = {l.get('name'): l for l in root.findall('link')}
    joints = {}
    for j in root.findall('joint'):
        joints[j.find('child').get('link')] = (j.find('parent').get('link'), T_from_origin(j.find('origin')))

    for req in ('nozzle_tcp', 'printhead_mount', 'printhead_base', 'tool0', 'flange', 'base_link'):
        if req not in links:
            errs.append(f'link {req} missing')
    if errs:
        return errs, warns, info

    def chain(link):
        out = [link]
        while link in joints:
            link = joints[link][0]
            out.append(link)
        return out

    def T_world(link):
        T = np.eye(4)
        for l in reversed(chain(link)[:-1]):
            T = T @ joints[l][1]
        return T

    if 'base_link' not in chain('nozzle_tcp'):
        errs.append('nozzle_tcp chain does not reach base_link')
    info['chain'] = ' <- '.join(chain('nozzle_tcp')[:6]) + ' ...'

    T_tool0 = T_world('tool0')
    T_inv = np.linalg.inv(T_tool0)

    T_mount = T_inv @ T_world('printhead_mount')
    if not np.allclose(T_mount, np.eye(4), atol=1e-9):
        errs.append('printhead_mount does not coincide with tool0 (frame convention broken)')

    T_tcp = T_inv @ T_world('nozzle_tcp')
    info['tcp_xyz'] = T_tcp[:3, 3]
    info['tcp_rpy'] = np.array(R_to_rpy(T_tcp[:3, :3]))
    z_tcp = T_tcp[:3, 2]
    info['tcp_z'] = z_tcp
    if z_tcp[2] < -0.1:
        warns.append(f'nozzle_tcp +z in tool0 = {np.round(z_tcp, 3)} points back towards the flange '
                     f'(convention: +z points out of the nozzle, away from the flange)')

    pts_all = []
    for lname, l in links.items():
        if not lname.startswith(HEAD_LINKS):
            continue
        T = T_inv @ T_world(lname)
        for v in l.findall('visual'):
            try:
                pts, mesh_path = geometry_points(v.find('geometry'))
            except FileNotFoundError as e:
                errs.append(f'mesh not found: {e.filename}')
                continue
            if mesh_path is not None:
                ext = np.ptp(pts, 0)
                if ext.max() > 1.0 or ext.max() < 0.002:
                    warns.append(f'visual {v.get("name")}: mesh extent {np.round(ext, 4)} m (units?)')
            Tv = T @ T_from_origin(v.find('origin'))
            pts_all.append(pts @ Tv[:3, :3].T + Tv[:3, 3])
    for c in [c for lname, l in links.items() if lname.startswith(HEAD_LINKS) for c in l.findall('collision')]:
        m = c.find('geometry/mesh')
        if m is not None and not os.path.isfile(resolve_uri(m.get('filename'))):
            errs.append(f'collision mesh not found: {m.get("filename")}')
    if pts_all:
        P = np.vstack(pts_all)
        info['bbox_min'], info['bbox_max'] = P.min(0), P.max(0)
        if P[:, 2].min() < -0.001:
            warns.append(f'head geometry reaches z = {P[:, 2].min() * 1000:.1f} mm in tool0, behind the '
                         f'flange face: intended (e.g. a skirt around the wrist) or a misplaced mount?')
        # nothing should stick out past the tip along the deposition direction (nozzle_tcp +z)
        beyond = ((P - info['tcp_xyz']) @ z_tcp).max()
        if beyond > 0.002:
            warns.append(f'geometry extends {beyond * 1000:.1f} mm beyond nozzle_tcp along its +z '
                         f'(tip not at the end of the nozzle, or +z not out of the nozzle)')
    return errs, warns, info


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--head', action='append', help='only this head (repeatable)')
    ap.add_argument('--ur-type', action='append', choices=UR_TYPES, help='only this UR type (repeatable)')
    args = ap.parse_args()

    try:
        from ament_index_python.packages import get_package_share_directory
        desc_share = get_package_share_directory('printhead_description')
        cat_share = get_package_share_directory('printhead_catalog')
    except Exception:
        print('ERROR: printhead_description not found. Run `colcon build` and '
              '`source install/setup.bash` first.', file=sys.stderr)
        return 1
    xacro_file = os.path.join(desc_share, 'urdf', 'ur_with_printhead.urdf.xacro')
    with open(os.path.join(cat_share, 'config', 'paths.yaml')) as f:
        tp_dir = yaml.safe_load(f)['third_party_dir']

    heads = sorted(f[:-5] for f in os.listdir(HEADS_DIR) if f.endswith('.yaml'))
    if args.head:
        unknown = set(args.head) - set(heads)
        if unknown:
            print(f'ERROR: unknown head(s) {sorted(unknown)}; available: {heads}', file=sys.stderr)
            return 1
        heads = [h for h in heads if h in args.head]
    ur_types = args.ur_type or UR_TYPES

    results = []  # (head, ur_type, status, details)
    tcp_table = {}
    for head in heads:
        ypath = os.path.join(HEADS_DIR, f'{head}.yaml')
        print(f'\n=== {head}')
        try:
            with open(ypath) as f:
                d = yaml.safe_load(f)
        except yaml.YAMLError as e:
            results.append((head, '-', 'FAIL', f'YAML parse error: {e}'))
            print(f'  FAIL YAML parse error: {e}')
            continue
        errs = validate_yaml(head, d)
        if errs:
            for e in errs:
                print(f'  FAIL schema: {e}')
            results.append((head, '-', 'FAIL', '; '.join(errs)))
            continue
        print(f"  status: {d['status']}   licence: {d['license']}")
        if d.get('warning'):
            print(f"  WARNING: {d['warning']}")
        missing = third_party_missing(d, tp_dir)
        if missing:
            print(f'  SKIP: {len(missing)} third-party mesh(es) not fetched, e.g. {missing[0]}')
            print('        run scripts/fetch_third_party_heads.sh')
            for ur in ur_types:
                results.append((head, ur, 'SKIP', 'third-party meshes not fetched'))
            continue

        for ur in ur_types:
            res = run(['xacro', xacro_file, f'ur_type:={ur}', f'name:={ur}', f'head_yaml:={ypath}'])
            if res.returncode != 0 or res.stderr.strip():
                msg = (res.stderr.strip().splitlines() or ['xacro failed'])[0]
                print(f'  [{ur}] FAIL xacro: {msg}')
                results.append((head, ur, 'FAIL', f'xacro: {msg}'))
                continue
            with tempfile.NamedTemporaryFile('w', suffix='.urdf', delete=False) as tf:
                tf.write(res.stdout)
            cu = run(['check_urdf', tf.name])
            os.unlink(tf.name)
            if cu.returncode != 0:
                msg = (cu.stderr.strip() or cu.stdout.strip()).splitlines()[-1]
                print(f'  [{ur}] FAIL check_urdf: {msg}')
                results.append((head, ur, 'FAIL', f'check_urdf: {msg}'))
                continue
            errs, warns, info = check_urdf_tree(res.stdout)
            status = 'FAIL' if errs else 'PASS'
            print(f'  [{ur}] {status}  check_urdf OK, chain: {info.get("chain", "?")}')
            for e in errs:
                print(f'    ERROR: {e}')
            if 'tcp_xyz' in info:
                xyz, rpy = info['tcp_xyz'], info['tcp_rpy']
                z = info['tcp_z']
                print(f'    tool0 -> nozzle_tcp: xyz = ({xyz[0]:.5f}, {xyz[1]:.5f}, {xyz[2]:.5f}) m, '
                      f'rpy = ({rpy[0]:.4f}, {rpy[1]:.4f}, {rpy[2]:.4f}) rad, '
                      f'nozzle direction (+z) in tool0 = ({z[0]:.3f}, {z[1]:.3f}, {z[2]:.3f})')
                tcp_table.setdefault(head, {})[ur] = (xyz, rpy)
            if 'bbox_min' in info:
                mn, mx = info['bbox_min'] * 1000, info['bbox_max'] * 1000
                print(f'    head bbox in tool0 [mm]: min ({mn[0]:.1f}, {mn[1]:.1f}, {mn[2]:.1f}) '
                      f'max ({mx[0]:.1f}, {mx[1]:.1f}, {mx[2]:.1f}) size ({mx[0]-mn[0]:.1f}, '
                      f'{mx[1]-mn[1]:.1f}, {mx[2]-mn[2]:.1f})')
            for w in warns:
                print(f'    WARNING: {w}')
            results.append((head, ur, status, '; '.join(errs)))

    # the tcp transform must not depend on the robot
    for head, per_ur in tcp_table.items():
        vals = list(per_ur.values())
        if len(vals) > 1 and not all(np.allclose(np.r_[v[0], v[1]], np.r_[vals[0][0], vals[0][1]], atol=1e-9)
                                     for v in vals):
            results.append((head, 'all', 'FAIL', 'tool0 -> nozzle_tcp differs between UR types'))

    print('\n=== summary')
    for head, ur, st, det in results:
        print(f'  {st:4s}  {head:24s} {ur:6s} {det}')
    n_fail = sum(r[2] == 'FAIL' for r in results)
    n_skip = sum(r[2] == 'SKIP' for r in results)
    print(f'\n{len(results) - n_fail - n_skip} passed, {n_skip} skipped, {n_fail} failed')
    return 1 if n_fail else 0


if __name__ == '__main__':
    sys.exit(main())
