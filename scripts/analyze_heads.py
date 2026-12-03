#!/usr/bin/env python3
"""Quantitative comparison of print heads on the UR10e (headless, simulation only).

For each head (default: sigma_v3, meca500_ender3, sprite_pro_axial, sprite_pro_offset):
  1. geometry  : tool0 -> nozzle_tcp, flange-to-nozzle distance, lateral offset, mass, CoG (from the URDF)
  2. nozzle accessibility: for every tilt azimuth, the largest nozzle tilt before any head part other than
                 the nozzle itself (points within r 4.5 mm of the nozzle axis and 8 mm of the tip) crosses
                 the bed plane through the tip; and the height of the lowest non-nozzle part above the tip
  3. wrist clearance (FCL): distance head <-> wrist 3 / wrist 2 / wrist 1 / forearm over a q5 x q6 grid
                 (the plate bolted to the flange is excluded: it touches the flange by design)
  4. reachability (analytic UR IK, 8 branches, x 12 rotations about the nozzle axis): grid over a planar
                 bed in front of the robot; a point is feasible when a branch is within the joint limits,
                 free of collisions (self, head/arm, arm/bed, head/bed except the nozzle) and away from
                 singularities (|sin q5| > sin 10 deg, |sin q3| > sin 10 deg, wrist centre > 0.10 m from
                 the base axis). Done for a vertical nozzle and for 15/30/45/60 deg tilts towards 4 azimuths,
                 twice: on the flat bed (head/bed contact checked: the free rotation about the nozzle, sampled
                 every 5 deg, lets the robot put the head's low side uphill; for tilted poses the contact
                 test IS the accessibility profile of item 2, so both items use the same geometry and the
                 same 1 mm margin) and kinematic only (head/bed contact ignored, i.e. the
                 tilt is relative to a local surface the head can clear, e.g. non-planar layers).
  5. singularity / joint-limit margins of the vertical solutions, manipulability at nozzle_tcp.
Results: results/head_comparison/<date>/ (JSON, CSV, Markdown table, PNG figures, log).

Needs python-fcl (not a ROS dependency). Run with ROS sourced, in a venv that has fcl:
  python3 -m venv --system-site-packages ~/.venvs/analysis && ~/.venvs/analysis/bin/pip install python-fcl
  source /opt/ros/humble/setup.bash && source install/setup.bash
  ~/.venvs/analysis/bin/python scripts/analyze_heads.py [--head NAME ...] [--step 0.05] [--jobs 4]
"""
import argparse
import datetime
import json
import math
import multiprocessing as mp
import os
import subprocess
import sys
import time
import warnings
import xml.etree.ElementTree as ET

warnings.filterwarnings('ignore')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import fcl  # noqa: E402
import check_heads as ch  # noqa: E402
import render_heads as rh  # noqa: E402
import render_robot as rr  # noqa: E402

DEFAULT_HEADS = ['sigma_v3', 'meca500_ender3', 'sprite_pro_axial', 'sprite_pro_offset']
ARM_ORDER = ['shoulder_pan_joint', 'shoulder_lift_joint', 'elbow_joint', 'wrist_1_joint', 'wrist_2_joint',
             'wrist_3_joint']
# UR10e nominal DH (ur_description/config/ur10e/default_kinematics.yaml)
DH = dict(d1=0.1807, a2=-0.6127, a3=-0.57155, d4=0.17415, d5=0.11985, d6=0.11655)
PLATE_ITEMS = {'coupling_plate', 'adapter_plate'}     # bolted on the flange: excluded from wrist clearance
NOZZLE_R, NOZZLE_L = 0.0045, 0.008                    # "nozzle" region for accessibility
# Bed (base_link frame): robot on a table at z = 0, bed in front of it (base_link -y), top 50 mm above
BED = dict(x=(-0.50, 0.50), y=(-1.10, -0.30), top=0.05, thick=0.02, margin=0.10)
LAYER_GAP = 0.0003                                     # nozzle tip above the bed when printing [m]
TILTS = [0, 15, 30, 45, 60]
AZIMUTHS = [0, 90, 180, 270]
N_YAW = 12
SING_Q5 = math.sin(math.radians(10))
SING_Q3 = math.sin(math.radians(10))
SING_SHOULDER = 0.10
# Grid (v2, 2026-12-03): 'cells' = one sample at the CENTRE of each step x step cell, area = n_cells * step^2,
# exact for the region (n = (x1 - x0) / step cells per axis). 'nodes' = v1 behaviour (endpoint-inclusive
# nodes, each counted as a full cell): it over-counts by one row and one column of cells, e.g. the 1.0 x 0.8 m
# bed was reported as 0.8925 m2. Kept only to reproduce the v1 results.
GRID = {'mode': 'cells'}


def grid_axis(lo, hi, step):
    if GRID['mode'] == 'nodes':
        return np.arange(lo, hi + 1e-9, step)
    n = int(round((hi - lo) / step))
    if abs(n * step - (hi - lo)) > 1e-9:
        raise ValueError(f'region {lo}..{hi} is not a multiple of the step {step}')
    return lo + step * (np.arange(n) + 0.5)


def boundary_cells(f):
    """Feasible cells with at least one infeasible 4-neighbour inside the grid: the reach boundary crosses them,
    so each is between 0 and 1 cell of true area. Half of them is used as the discretisation uncertainty."""
    p = np.pad(f, 1, constant_values=True)          # region edge is a real edge, not a reach boundary
    nb_bad = (~p[:-2, 1:-1]) | (~p[2:, 1:-1]) | (~p[1:-1, :-2]) | (~p[1:-1, 2:])
    return int((f & nb_bad).sum())


# ------------------------------------------------------------------ kinematics
def dh_T(theta, d, a, alpha):
    ct, st, ca, sa = math.cos(theta), math.sin(theta), math.cos(alpha), math.sin(alpha)
    return np.array([[ct, -st * ca, st * sa, a * ct], [st, ct * ca, -ct * sa, a * st], [0, sa, ca, d], [0, 0, 0, 1.0]])


DH_ROWS = lambda: [(DH['d1'], 0, math.pi / 2), (0, DH['a2'], 0), (0, DH['a3'], 0),  # noqa: E731
                   (DH['d4'], 0, math.pi / 2), (DH['d5'], 0, -math.pi / 2), (DH['d6'], 0, 0)]


def fk_dh(q):
    T = np.eye(4)
    for qi, (d, a, al) in zip(q, DH_ROWS()):
        T = T @ dh_T(qi, d, a, al)
    return T


def ik_dh(T):
    """Analytic UR inverse kinematics (Keating / Hawkins). Returns up to 8 solutions (rad)."""
    d1, a2, a3, d4, d5, d6 = DH['d1'], DH['a2'], DH['a3'], DH['d4'], DH['d5'], DH['d6']
    sols = []
    p05 = T @ np.array([0, 0, -d6, 1.0])
    r = math.hypot(p05[0], p05[1])
    if r < abs(d4):
        return sols
    psi = math.atan2(p05[1], p05[0])
    phi = math.acos(d4 / r)
    R = T[:3, :3]
    for t1 in (psi + phi + math.pi / 2, psi - phi + math.pi / 2):
        s1, c1 = math.sin(t1), math.cos(t1)
        c5 = (T[0, 3] * s1 - T[1, 3] * c1 - d4) / d6
        if abs(c5) > 1:
            continue
        for t5 in (math.acos(c5), -math.acos(c5)):
            s5 = math.sin(t5)
            if abs(s5) < 1e-9:
                t6 = 0.0
            else:
                t6 = math.atan2((-R[0, 1] * s1 + R[1, 1] * c1) / s5, (R[0, 0] * s1 - R[1, 0] * c1) / s5)
            T01 = dh_T(t1, *DH_ROWS()[0])
            T45 = dh_T(t5, *DH_ROWS()[4])
            T56 = dh_T(t6, *DH_ROWS()[5])
            T14 = np.linalg.inv(T01) @ T @ np.linalg.inv(T45 @ T56)
            p14 = T14[:3, 3]
            # in frame 1 the planar arm lies in its x-y plane (z1 = shoulder axis)
            L = math.hypot(p14[0], p14[1])
            c3 = (L ** 2 - a2 ** 2 - a3 ** 2) / (2 * a2 * a3)
            if abs(c3) > 1:
                continue
            for t3 in (math.acos(c3), -math.acos(c3)):
                t2 = math.atan2(p14[1], p14[0]) - math.atan2(a3 * math.sin(t3), a2 + a3 * math.cos(t3))
                T13 = dh_T(t2, *DH_ROWS()[1]) @ dh_T(t3, *DH_ROWS()[2])
                T34 = np.linalg.inv(T13) @ T14
                t4 = math.atan2(T34[1, 0], T34[0, 0])
                q = np.array([t1, t2, t3, t4, t5, t6])
                sols.append((q + math.pi) % (2 * math.pi) - math.pi)
    return sols


class Kin:
    """Maps the URDF (base_link -> tool0) onto the DH model: T_urdf(q) = A @ fk_dh(q) @ B."""

    def __init__(self, robot):
        self.robot = robot
        self.Tbase = robot.fk(np.zeros(6), 'base_link')
        q0 = np.zeros(6)
        T0 = np.linalg.inv(self.Tbase) @ robot.fk(q0, 'tool0')
        # A from the base geometry (UR: base_link is DH base rotated by pi about z), B = rest
        self.A = np.diag([-1.0, -1.0, 1.0, 1.0])
        self.B = np.linalg.inv(fk_dh(q0)) @ np.linalg.inv(self.A) @ T0
        rng = np.random.default_rng(0)
        err = 0
        for _ in range(20):
            q = rng.uniform(-np.pi, np.pi, 6)
            Tu = np.linalg.inv(self.Tbase) @ robot.fk(q, 'tool0')
            err = max(err, np.abs(Tu - self.A @ fk_dh(q) @ self.B).max())
        if err > 1e-6:
            raise RuntimeError(f'URDF does not match the DH model (err {err})')
        self.T_tool0_tcp = np.linalg.inv(robot.fk(q0, 'tool0')) @ robot.fk(q0, 'nozzle_tcp')
        self.lim = {}
        for j in robot.root.findall('joint'):
            lim = j.find('limit')
            if j.get('name') in ARM_ORDER and lim is not None:
                self.lim[j.get('name')] = (float(lim.get('lower')), float(lim.get('upper')))
        self.lo = np.array([self.lim[n][0] for n in ARM_ORDER])
        self.hi = np.array([self.lim[n][1] for n in ARM_ORDER])

    def ik_tcp(self, T_base_tcp):
        T_tool0 = T_base_tcp @ np.linalg.inv(self.T_tool0_tcp)
        T = np.linalg.inv(self.A) @ T_tool0 @ np.linalg.inv(self.B)
        out = []
        for q in ik_dh(T):
            if np.all(q >= self.lo) and np.all(q <= self.hi):
                out.append(q)
        return out

    def fk_tcp(self, q):
        return self.A @ fk_dh(q) @ self.B @ self.T_tool0_tcp


# ------------------------------------------------------------------ collision world
def bvh(tris):
    v = tris.reshape(-1, 3).astype(np.float64)
    f = np.arange(len(v), dtype=np.int32).reshape(-1, 3)
    m = fcl.BVHModel()
    m.beginModel(len(v), len(f))
    m.addSubModel(v, f)
    m.endModel()
    return m


def fcl_tf(T):
    return fcl.Transform(T[:3, :3], T[:3, 3])


class World:
    ARM = ['base_link_inertia', 'shoulder_link', 'upper_arm_link', 'forearm_link', 'wrist_1_link',
           'wrist_2_link', 'wrist_3_link']

    def __init__(self, robot):
        self.robot = robot
        self.objs = {}     # link -> list of (name, fcl obj, T_local)
        for l in robot.root.findall('link'):
            name = l.get('name')
            if name not in self.ARM and not name.startswith('printhead_'):
                continue
            items = []
            for c in l.findall('collision'):
                tris = rh.geometry_triangles(c.find('geometry'))
                items.append((c.get('name') or '', fcl.CollisionObject(bvh(tris)), ch.T_from_origin(c.find('origin'))))
            if items:
                self.objs[name] = items
        self.head_links = [n for n in self.objs if n.startswith('printhead_')]
        bx, by = BED['x'], BED['y']
        m = BED['margin']
        size = [bx[1] - bx[0] + 2 * m, by[1] - by[0] + 2 * m, BED['thick']]
        self.bed = fcl.CollisionObject(fcl.Box(*size), fcl.Transform(
            np.eye(3), np.array([(bx[0] + bx[1]) / 2, (by[0] + by[1]) / 2, BED['top'] - BED['thick'] / 2])))
        self.Tbase_inv = np.linalg.inv(robot.fk(np.zeros(6), 'base_link'))

    def set_q(self, q):
        for link, items in self.objs.items():
            T = self.Tbase_inv @ self.robot.fk(q, link)
            for _, o, Tl in items:
                o.setTransform(fcl_tf(T @ Tl))

    def _items(self, links, exclude=()):
        return [o for l in links for n, o, _ in self.objs.get(l, []) if n not in exclude]

    @staticmethod
    def collide(a, b):
        return fcl.collide(a, b, fcl.CollisionRequest(), fcl.CollisionResult()) > 0

    @staticmethod
    def dist(a, b):
        return fcl.distance(a, b, fcl.DistanceRequest(), fcl.DistanceResult())

    def in_collision(self, with_bed=True, head_bed=True):
        head = self._items(self.head_links)
        head_no_plate = self._items(self.head_links, PLATE_ITEMS)
        # head vs arm (wrist 3 carries the head: only the parts not bolted to it are checked)
        for o in head_no_plate:
            for l in ['base_link_inertia', 'shoulder_link', 'upper_arm_link', 'forearm_link', 'wrist_1_link',
                      'wrist_2_link', 'wrist_3_link']:
                for a in self._items([l]):
                    if self.collide(o, a):
                        return f'head/{l}'
        # arm self-collision (non-adjacent pairs)
        for la, lb in [('base_link_inertia', 'forearm_link'), ('base_link_inertia', 'wrist_1_link'),
                       ('base_link_inertia', 'wrist_2_link'), ('base_link_inertia', 'wrist_3_link'),
                       ('shoulder_link', 'forearm_link'), ('shoulder_link', 'wrist_1_link'),
                       ('shoulder_link', 'wrist_2_link'), ('shoulder_link', 'wrist_3_link'),
                       ('upper_arm_link', 'wrist_1_link'), ('upper_arm_link', 'wrist_2_link'),
                       ('upper_arm_link', 'wrist_3_link')]:
            for a in self._items([la]):
                for b in self._items([lb]):
                    if self.collide(a, b):
                        return f'{la}/{lb}'
        if with_bed:
            for l in ['upper_arm_link', 'forearm_link', 'wrist_1_link', 'wrist_2_link', 'wrist_3_link']:
                for a in self._items([l]):
                    if self.collide(a, self.bed):
                        return f'{l}/bed'
            for n, o, _ in [it for l in self.head_links for it in self.objs[l]] if head_bed else []:
                if n == 'nozzle':
                    continue
                if self.collide(o, self.bed):
                    return f'head:{n}/bed'
        return None


# ------------------------------------------------------------------ analyses
def head_geometry(robot):
    """Return dict with TCP, nozzle axis, mass/cog, and the head visual points in the TCP frame."""
    q0 = np.zeros(6)
    T_tool0 = robot.fk(q0, 'tool0')
    Ti = np.linalg.inv(T_tool0)
    T_tcp = Ti @ robot.fk(q0, 'nozzle_tcp')
    pts, inertial = [], None
    for l in robot.root.findall('link'):
        if not l.get('name').startswith(ch.HEAD_LINKS):
            continue
        T = Ti @ robot.fk(q0, l.get('name'))
        for v in l.findall('visual'):
            tris = rh.geometry_triangles(v.find('geometry'))
            Tv = T @ ch.T_from_origin(v.find('origin'))
            p = tris.reshape(-1, 3) @ Tv[:3, :3].T + Tv[:3, 3]
            pts.append(p)
        if l.find('inertial') is not None and l.get('name') == 'printhead_base':
            i = l.find('inertial')
            Ti_ = T @ ch.T_from_origin(i.find('origin'))
            inertial = (float(i.find('mass').get('value')), Ti_[:3, 3])
    P = np.unique(np.vstack(pts), axis=0)
    Pt = (P - T_tcp[:3, 3]) @ T_tcp[:3, :3]      # head points in the TCP frame (+z = into the bed)
    return dict(T_tcp=T_tcp, points_tcp=Pt, points_tool0=P, mass=inertial[0], cog=inertial[1])


def accessibility(Pt):
    """Max tilt (deg) per azimuth before a non-nozzle head point crosses the bed plane through the tip."""
    r = np.hypot(Pt[:, 0], Pt[:, 1])
    body = Pt[~((r <= NOZZLE_R) & (Pt[:, 2] >= -NOZZLE_L))]
    lowest = float(-body[:, 2].max())             # height above the tip plane of the lowest non-nozzle point
    az = np.radians(np.arange(0, 360, 5))
    th = np.radians(np.arange(0, 90.01, 0.5))
    res = []
    for a in az:
        e = np.array([math.cos(a), math.sin(a), 0])
        best = 0.0
        for t in th:
            u = -math.cos(t) * np.array([0, 0, 1.0]) + math.sin(t) * e   # bed up-normal in the TCP frame
            if (body @ u).min() < 0.001:                                    # 1 mm margin
                break
            best = math.degrees(t)
        res.append(best)
    return lowest, np.degrees(az), np.array(res)


def limiting_point(Pt, az, max_tilt):
    """Head point (TCP frame) that first touches the bed in the worst tilt direction."""
    r = np.hypot(Pt[:, 0], Pt[:, 1])
    body = Pt[~((r <= NOZZLE_R) & (Pt[:, 2] >= -NOZZLE_L))]
    i = int(np.argmin(max_tilt))
    a, t = math.radians(az[i]), math.radians(max_tilt[i] + 0.5)
    u = -math.cos(t) * np.array([0, 0, 1.0]) + math.sin(t) * np.array([math.cos(a), math.sin(a), 0])
    return body[int(np.argmin(body @ u))]


def wrist_clearance(robot, world, q_base=(0.0, -1.2, 1.6, -1.97, -1.5708, 0.0)):
    """Min distance between the head (plate excluded) and the wrist/forearm links over q5 x q6."""
    head = world._items(world.head_links, PLATE_ITEMS)
    q5s = np.radians(np.arange(-180, 181, 10))
    q6s = np.radians(np.arange(-180, 180, 15))
    mins = {l: np.inf for l in ['wrist_3_link', 'wrist_2_link', 'wrist_1_link', 'forearm_link']}
    n_coll, n = 0, 0
    grid = np.zeros((len(q5s), len(q6s)))
    for i, q5 in enumerate(q5s):
        for k, q6 in enumerate(q6s):
            q = np.array(q_base, float)
            q[4], q[5] = q5, q6
            world.set_q(q)
            dmin = np.inf
            for l in mins:
                for a in world._items([l]):
                    for o in head:
                        d = world.dist(o, a)
                        mins[l] = min(mins[l], d)
                        dmin = min(dmin, d)
            grid[i, k] = dmin
            n += 1
            n_coll += dmin <= 0
    return {l: float(v) for l, v in mins.items()}, n_coll / n, np.degrees(q5s), np.degrees(q6s), grid


def rot_to(z_dir, yaw):
    """Rotation whose +z is z_dir, rotated by yaw about it."""
    z = np.asarray(z_dir, float) / np.linalg.norm(z_dir)
    ref = np.array([1.0, 0, 0]) if abs(z[0]) < 0.9 else np.array([0, 1.0, 0])
    x = np.cross(ref, z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    R = np.c_[x, y, z]
    c, s = math.cos(yaw), math.sin(yaw)
    return R @ np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def manipulability(kin, q, eps=1e-6):
    J = np.zeros((6, 6))
    T0 = kin.fk_tcp(q)
    for i in range(6):
        dq = np.zeros(6)
        dq[i] = eps
        T1 = kin.fk_tcp(q + dq)
        J[:3, i] = (T1[:3, 3] - T0[:3, 3]) / eps
        dR = T1[:3, :3] @ T0[:3, :3].T
        J[3:, i] = np.array([dR[2, 1] - dR[1, 2], dR[0, 2] - dR[2, 0], dR[1, 0] - dR[0, 1]]) / (2 * eps)
    return math.sqrt(max(np.linalg.det(J @ J.T), 0.0))


def singular(kin, q):
    T04 = np.eye(4)
    for qi, row in zip(q[:4], DH_ROWS()[:4]):
        T04 = T04 @ dh_T(qi, *row)
    wc = (kin.A @ T04)[:3, 3]                     # wrist centre ~ frame 4 origin
    return (abs(math.sin(q[4])) < SING_Q5 or abs(math.sin(q[2])) < SING_Q3
            or math.hypot(wc[0], wc[1]) < SING_SHOULDER)


def tilt_allowed(R_tcp, acc_az, acc_max):
    """Nozzle orientation R_tcp (base frame) -> (tilt deg, allowed by the accessibility profile?).
    The bed up-normal expressed in the TCP frame gives the tilt and its azimuth; the allowed tilt at that
    azimuth is the smaller of the two neighbouring 5-deg samples (conservative)."""
    n = R_tcp.T @ np.array([0.0, 0.0, 1.0])
    tilt = math.degrees(math.acos(max(-1.0, min(1.0, -n[2]))))
    a = math.degrees(math.atan2(n[1], n[0])) % 360.0
    step = acc_az[1] - acc_az[0]
    i = int(a // step) % len(acc_az)
    lim = min(acc_max[i], acc_max[(i + 1) % len(acc_az)])
    return tilt, tilt <= lim + 1e-6


def reachability(kin, world, step, access=None):
    xs = grid_axis(BED['x'][0], BED['x'][1], step)
    ys = grid_axis(BED['y'][0], BED['y'][1], step)
    out = {}
    ik_res = [0.0, 0.0]                  # max position [m] / orientation [rad] residual of accepted IK solutions
    vertical_q = []
    variants = [(t, hb) for t in TILTS for hb in ((True,) if t == 0 else (True, False))]
    acc_az, acc_max = access if access is not None else (None, None)
    for tilt, head_bed in variants:
        azs = [0] if tilt == 0 else AZIMUTHS
        feas = np.zeros((len(azs), len(ys), len(xs)), bool)
        reasons = {}
        for ia, az in enumerate(azs):
            t, a = math.radians(tilt), math.radians(az)
            z_dir = np.array([math.sin(t) * math.cos(a), math.sin(t) * math.sin(a), -math.cos(t)])
            for iy, y in enumerate(ys):
                for ix, x in enumerate(xs):
                    p = np.array([x, y, BED['top'] + LAYER_GAP])
                    ok = False
                    # flat bed, tilted: the head/bed contact is decided by the accessibility profile (same
                    # geometry and 1 mm margin as item 2), so the yaw is sampled finely and filtered first
                    flat_tilted = head_bed and tilt > 0 and acc_max is not None
                    n_yaw = 72 if flat_tilted else N_YAW
                    for k in range(n_yaw):
                        T = np.eye(4)
                        T[:3, :3] = rot_to(z_dir, 2 * math.pi * k / n_yaw)
                        T[:3, 3] = p
                        if flat_tilted and not tilt_allowed(T[:3, :3], acc_az, acc_max)[1]:
                            reasons['head/bed (accessibility)'] = reasons.get('head/bed (accessibility)', 0) + 1
                            continue
                        for q in kin.ik_tcp(T):
                            if singular(kin, q):
                                reasons['singular'] = reasons.get('singular', 0) + 1
                                continue
                            world.set_q(q)
                            c = world.in_collision(head_bed=head_bed and not flat_tilted)
                            if c:
                                reasons[c] = reasons.get(c, 0) + 1
                                continue
                            ok = True
                            Tq = kin.fk_tcp(q)
                            ik_res[0] = max(ik_res[0], float(np.linalg.norm(Tq[:3, 3] - T[:3, 3])))
                            dR = Tq[:3, :3].T @ T[:3, :3]
                            ik_res[1] = max(ik_res[1], float(np.linalg.norm(dR - np.eye(3)) / math.sqrt(2)))  # = angle, no acos noise
                            if tilt == 0:
                                vertical_q.append((x, y, q))
                            break
                        if ok:
                            break
                    feas[ia, iy, ix] = ok
        cell = step * step
        f_any, f_all = feas.any(0), feas.all(0)
        out[f'{tilt}' if head_bed else f'{tilt}_kin'] = dict(
            area_any_m2=float(f_any.sum() * cell), area_all_m2=float(f_all.sum() * cell),
            area_any_uncert_m2=0.5 * boundary_cells(f_any) * cell, area_all_uncert_m2=0.5 * boundary_cells(f_all) * cell,
            frac_pairs=float(feas.mean()), grid=feas.tolist(),
            top_rejections=sorted(reasons.items(), key=lambda kv: -kv[1])[:6])
    bed_area = len(xs) * len(ys) * step * step
    # margins of the vertical solutions
    if vertical_q:
        Q = np.array([q for _, _, q in vertical_q])
        lim_margin = np.minimum(Q - kin.lo, kin.hi - Q).min(1)
        manip = np.array([manipulability(kin, q) for q in Q])
        margins = dict(n=len(Q), min_abs_sin_q5=float(np.abs(np.sin(Q[:, 4])).min()),
                       min_abs_sin_q3=float(np.abs(np.sin(Q[:, 2])).min()),
                       min_joint_limit_margin_deg=float(np.degrees(lim_margin.min())),
                       manipulability_min=float(manip.min()), manipulability_median=float(np.median(manip)))
    else:
        margins = {}
    return dict(xs=xs.tolist(), ys=ys.tolist(), bed_area_m2=bed_area, grid_mode=GRID['mode'], per_tilt=out,
                vertical_margins=margins, ik_residual=dict(position_m=ik_res[0], orientation_rad=ik_res[1]))


# ------------------------------------------------------------------ driver
def analyze(head, step, out_dir, ypath=None):
    t0 = time.time()
    from ament_index_python.packages import get_package_share_directory
    xacro_file = os.path.join(get_package_share_directory('printhead_description'), 'urdf',
                              'ur_with_printhead.urdf.xacro')
    ypath = ypath or os.path.join(ch.HEADS_DIR, f'{head}.yaml')
    res = subprocess.run(['xacro', xacro_file, 'ur_type:=ur10e', 'name:=ur10e', f'head_yaml:={ypath}'],
                         capture_output=True, text=True, check=True)
    robot = rr.Robot(res.stdout)
    kin = Kin(robot)
    world = World(robot)
    g = head_geometry(robot)
    tcp = g['T_tcp'][:3, 3]
    lowest, az, max_tilt = accessibility(g['points_tcp'])
    wc, coll_frac, q5s, q6s, grid = wrist_clearance(robot, world)
    reach = reachability(kin, world, step, access=(az, max_tilt))
    r = dict(head=head, ur_type='ur10e', tcp_tool0_m=tcp.tolist(),
             nozzle_dir_tool0=g['T_tcp'][:3, 2].tolist(),
             flange_to_nozzle_m=float(tcp[2]), lateral_offset_m=float(math.hypot(tcp[0], tcp[1])),
             tcp_distance_m=float(np.linalg.norm(tcp)),
             mass_kg=g['mass'], cog_tool0_m=g['cog'].tolist(),
             static_moment_Nm=float(g['mass'] * 9.81 * math.hypot(*g['cog'][:2])),
             head_bbox_tool0_m=[g['points_tool0'].min(0).tolist(), g['points_tool0'].max(0).tolist()],
             lowest_non_nozzle_part_above_tip_m=lowest,
             max_tilt_deg=dict(min=float(max_tilt.min()), max=float(max_tilt.max()), mean=float(max_tilt.mean()),
                               limiting_point_tcp_m=limiting_point(g['points_tcp'], az, max_tilt).tolist(),
                               azimuth_deg=az.tolist(), per_azimuth=max_tilt.tolist()),
             wrist_clearance_m=wc, wrist_grid_collision_fraction=coll_frac,
             wrist_grid=dict(q5_deg=q5s.tolist(), q6_deg=q6s.tolist(), min_dist_m=grid.tolist()),
             reach=reach, runtime_s=round(time.time() - t0, 1))
    with open(os.path.join(out_dir, f'{head}.json'), 'w') as f:
        json.dump(r, f, indent=1)
    return r


def _job(args):
    head, step, out_dir, bed, grid, ypath = args
    BED.update(bed)                    # worker processes do not inherit a modified BED / GRID under spawn
    GRID['mode'] = grid
    try:
        r = analyze(head, step, out_dir, ypath)
        print(f'[{head}] done in {r["runtime_s"]} s', flush=True)
        return r
    except Exception as e:  # keep the other heads going
        import traceback
        traceback.print_exc()
        return dict(head=head, error=str(e))


def self_test():
    """Analytic IK vs DH forward kinematics on random configurations."""
    rng = np.random.default_rng(1)
    worst = 0
    for _ in range(200):
        q = rng.uniform(-np.pi, np.pi, 6)
        T = fk_dh(q)
        sols = ik_dh(T)
        errs = [np.abs(fk_dh(s) - T).max() for s in sols]
        if not errs:
            raise RuntimeError(f'IK found no solution for {q}')
        worst = max(worst, min(errs))
        if max(errs) > 1e-6:
            raise RuntimeError(f'IK returned a wrong solution (err {max(errs)})')
    return worst


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--head', action='append')
    ap.add_argument('--step', type=float, default=0.05, help='bed grid step [m]')
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--region', default='', help='xmin,xmax,ymin,ymax [m] of the reach grid and of the table '
                    '(default: the representative bed %s %s)' % (BED['x'], BED['y']))
    ap.add_argument('--head-yaml', action='append', default=[],
                    help='head YAML outside the catalogue (e.g. a sensitivity variant); its name: field is the head name')
    ap.add_argument('--grid', choices=['cells', 'nodes'], default='cells',
                    help="'cells' (v2, exact area) or 'nodes' (v1, over-counts the boundary; to reproduce v1 only)")
    ap.add_argument('--out', default=os.path.join(ch.WS, 'results', 'head_comparison',
                                                  datetime.date.today().isoformat()))
    args = ap.parse_args()
    if args.region:
        x0, x1, y0, y1 = [float(v) for v in args.region.split(',')]
        BED.update(x=(x0, x1), y=(y0, y1))
    os.makedirs(args.out, exist_ok=True)
    print(f'IK self-test: max FK error of the analytic IK = {self_test():.2e} m/rad')
    GRID['mode'] = args.grid
    import yaml
    extra = {yaml.safe_load(open(p))['name']: os.path.abspath(p) for p in args.head_yaml}
    heads = (args.head or ([] if extra else DEFAULT_HEADS)) + list(extra)
    meta = dict(date=datetime.datetime.now().isoformat(timespec='seconds'), heads=heads, step=args.step,
                bed=BED, layer_gap=LAYER_GAP, tilts=TILTS, azimuths=AZIMUTHS, n_yaw=N_YAW,
                grid=args.grid, head_yamls=extra,
                singularity=dict(sin_q5=SING_Q5, sin_q3=SING_Q3, shoulder_m=SING_SHOULDER),
                nozzle_region=dict(r=NOZZLE_R, l=NOZZLE_L), dh=DH)
    with mp.Pool(min(args.jobs, len(heads))) as pool:
        results = pool.map(_job, [(h, args.step, args.out, dict(BED), args.grid, extra.get(h)) for h in heads])
    with open(os.path.join(args.out, 'meta.json'), 'w') as f:
        json.dump(meta, f, indent=1)
    import report_head_comparison as rep
    rep.write_report(args.out)


if __name__ == '__main__':
    main()
