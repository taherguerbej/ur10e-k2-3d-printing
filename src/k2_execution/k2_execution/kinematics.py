"""Batch kinematics of the URDF chain base_link -> nozzle_tcp (numpy only)."""
import subprocess
import xml.etree.ElementTree as ET

import numpy as np

JOINTS = ['shoulder_pan_joint', 'shoulder_lift_joint', 'elbow_joint', 'wrist_1_joint', 'wrist_2_joint', 'wrist_3_joint']
HOME = np.array([0.0, -1.2, 1.6, -1.97, -1.57, 0.0])                 # print-ready elbow-up pose, as in the earlier demos
NOZZLE_DOWN = np.diag([1.0, -1.0, -1.0])


def rpy(r, p, y):
    cr, sr, cp, sp, cy, sy = np.cos(r), np.sin(r), np.cos(p), np.sin(p), np.cos(y), np.sin(y)
    return np.array([[cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr], [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr], [-sp, cp * sr, cp * cr]])


def urdf(head='k2_plus_axial'):
    from ament_index_python.packages import get_package_share_directory as share
    return subprocess.check_output(['xacro', share('printhead_description') + '/urdf/ur_with_printhead.urdf.xacro', 'ur_type:=ur10e', 'name:=ur10e', f'head:={head}'], text=True)


class Chain:
    def __init__(self, xml, tip='nozzle_tcp', base='base_link'):
        root = ET.fromstring(xml); parent = {j.find('child').get('link'): j for j in root.findall('joint') if j.find('child') is not None}
        self.links, link = [], tip
        while link != base:
            j = parent[link]; o = j.find('origin'); f = lambda k: [float(v) for v in (o.get(k) if o is not None and o.get(k) else '0 0 0').split()]   # noqa: E731
            T = np.eye(4); T[:3, :3] = rpy(*f('rpy')); T[:3, 3] = f('xyz')
            if j.get('type') == 'revolute' and [float(v) for v in j.find('axis').get('xyz').split()] != [0, 0, 1]: raise ValueError('joint axis is not z')
            self.links.append((T, JOINTS.index(j.get('name')) if j.get('type') == 'revolute' else None)); link = j.find('parent').get('link')
        self.links.reverse()
        lim = [root.find(f"joint[@name='{j}']/limit") for j in JOINTS]
        self.lo, self.hi, self.vmax = (np.array([float(l.get(k)) for l in lim]) for k in ('lower', 'upper', 'velocity'))

    def fk(self, Q):
        """Poses (N,4,4) and geometric Jacobians (N,6,6)."""
        Q = np.atleast_2d(Q); n = len(Q); T = np.broadcast_to(np.eye(4), (n, 4, 4)).copy(); z, p = np.zeros((n, 6, 3)), np.zeros((n, 6, 3))
        for F, j in self.links:
            T = T @ F
            if j is not None:
                z[:, j], p[:, j] = T[:, :3, 2], T[:, :3, 3]; c, s = np.cos(Q[:, j]), np.sin(Q[:, j])
                R = np.zeros((n, 4, 4)); R[:, 0, 0] = R[:, 1, 1] = c; R[:, 0, 1], R[:, 1, 0] = -s, s; R[:, 2, 2] = R[:, 3, 3] = 1; T = T @ R
        J = np.zeros((n, 6, 6)); J[:, :3] = np.cross(z, T[:, None, :3, 3] - p).transpose(0, 2, 1); J[:, 3:] = z.transpose(0, 2, 1)
        return T, J

    def tcp_mm(self, Q): return self.fk(Q)[0][:, :3, 3] * 1e3

    def _newton(self, xyz, Q, n):
        for _ in range(n):
            T, J = self.fk(Q); E = NOZZLE_DOWN @ T[:, :3, :3].transpose(0, 2, 1)
            w = .5 * np.stack([E[:, 2, 1] - E[:, 1, 2], E[:, 0, 2] - E[:, 2, 0], E[:, 1, 0] - E[:, 0, 1]], 1)
            Q = Q + np.linalg.solve(J, np.concatenate([xyz / 1e3 - T[:, :3, 3], w], 1)[..., None])[..., 0]
        return Q

    def ik_path(self, xyz, q0=HOME, knot=100):
        """Joint path for a vertical nozzle along xyz [mm, base_link]. The branch of q0 is followed without jumps."""
        k = np.unique(np.r_[np.arange(0, len(xyz), knot), len(xyz) - 1]); q = np.asarray(q0, float)[None]; QK = []; x0 = self.tcp_mm(q)[0]
        for s in np.linspace(0, 1, 60)[1:]: q = self._newton((x0 + s * (xyz[0] - x0))[None], q, 2)           # walk from q0 to the start
        for i in k: q = self._newton(xyz[i:i + 1], q, 5); QK.append(q[0])
        QK = np.array(QK); Q = np.stack([np.interp(np.arange(len(xyz)), k, QK[:, j]) for j in range(6)], 1)
        return self._newton(xyz, Q, 5)

    def joint_velocity(self, Q, v_mm_s):
        return np.linalg.solve(self.fk(Q)[1], np.concatenate([v_mm_s / 1e3, np.zeros_like(v_mm_s)], 1)[..., None])[..., 0]

    def manipulability(self, Q): return np.linalg.svd(self.fk(Q)[1], compute_uv=False)[:, -1]
