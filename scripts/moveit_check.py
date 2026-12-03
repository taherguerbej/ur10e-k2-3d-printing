#!/usr/bin/env python3
"""MoveIt + TF compatibility check of a print head (simulation only, no hardware).

Starts `printing_bringup moveit_head.launch.py` for each head on an isolated ROS_DOMAIN_ID, then:
  1. TF: looks up tool0 -> nozzle_tcp and every head frame on /tf_static and compares it with the URDF;
  2. /compute_fk on nozzle_tcp in the UR default pose (vs the URDF chain);
  3. /compute_ik with ik_link_name = nozzle_tcp for vertical and 30 deg-tilted nozzle poses over the bed,
     avoid_collisions = true, then /compute_fk on the solution (position/orientation error);
  4. /check_state_validity on the IK solutions and on a pose that folds the wrist onto the head.
  5. if <out>/states_<head>.json exists (scripts/sample_head_collisions.py, FCL), checks that MoveIt flags the
     same states as colliding / free.
Writes results/moveit_check/<date>/<head>.json and a log.

  source /opt/ros/humble/setup.bash && source install/setup.bash
  python3 scripts/moveit_check.py [--head sprite_pro_axial --head sprite_pro_offset ...]
"""
import argparse
import datetime
import json
import math
import os
import signal
import subprocess
import sys
import time

import numpy as np

WS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOMAIN = '87'
POSES = [(0.0, -0.75, 0.0503), (0.35, -0.55, 0.0503), (-0.35, -1.0, 0.0503)]   # base_link, tip 0.3 mm over bed
JOINTS = ['shoulder_pan_joint', 'shoulder_lift_joint', 'elbow_joint', 'wrist_1_joint', 'wrist_2_joint',
          'wrist_3_joint']


def quat_from_R(R):
    w = math.sqrt(max(0, 1 + R[0, 0] + R[1, 1] + R[2, 2])) / 2
    x = math.copysign(math.sqrt(max(0, 1 + R[0, 0] - R[1, 1] - R[2, 2])) / 2, R[2, 1] - R[1, 2])
    y = math.copysign(math.sqrt(max(0, 1 - R[0, 0] + R[1, 1] - R[2, 2])) / 2, R[0, 2] - R[2, 0])
    z = math.copysign(math.sqrt(max(0, 1 - R[0, 0] - R[1, 1] + R[2, 2])) / 2, R[1, 0] - R[0, 1])
    return x, y, z, w


def R_from_quat(x, y, z, w):
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def nozzle_R(tilt_deg):
    """Nozzle +z pointing down (world -z), tilted about base x by tilt_deg."""
    t = math.radians(tilt_deg)
    z = np.array([0, math.sin(t), -math.cos(t)])
    x = np.array([1.0, 0, 0])
    y = np.cross(z, x)
    return np.c_[x, y, z]


def run_client(head, urdf_tcp, frames_expected, out):
    import rclpy
    from rclpy.node import Node
    from moveit_msgs.srv import GetPositionIK, GetPositionFK, GetStateValidity
    from moveit_msgs.msg import RobotState
    from sensor_msgs.msg import JointState
    from geometry_msgs.msg import PoseStamped
    import tf2_ros

    rclpy.init()
    node = Node('moveit_check')
    buf = tf2_ros.Buffer()
    tf2_ros.TransformListener(buf, node)
    ik = node.create_client(GetPositionIK, '/compute_ik')
    fk = node.create_client(GetPositionFK, '/compute_fk')
    sv = node.create_client(GetStateValidity, '/check_state_validity')
    res = {'head': head}
    for c in (ik, fk, sv):
        if not c.wait_for_service(timeout_sec=60.0):
            res['error'] = f'service {c.srv_name} not available'
            node.destroy_node()
            rclpy.shutdown()
            return res

    def call(client, req, timeout=10.0):
        fut = client.call_async(req)
        rclpy.spin_until_future_complete(node, fut, timeout_sec=timeout)
        return fut.result()

    # 1. TF
    tf = {}
    t_end = time.time() + 15
    for child, exp in frames_expected.items():
        while True:
            rclpy.spin_once(node, timeout_sec=0.1)
            try:
                tr = buf.lookup_transform('tool0', child, rclpy.time.Time())
                p = tr.transform.translation
                got = np.array([p.x, p.y, p.z])
                tf[child] = dict(xyz=got.tolist(), err_m=float(np.abs(got - np.array(exp)).max()))
                break
            except Exception:
                if time.time() > t_end:
                    tf[child] = dict(error='not found on TF')
                    break
    res['tf_tool0_to'] = tf

    def state(q):
        rs = RobotState()
        rs.joint_state = JointState(name=JOINTS, position=[float(v) for v in q])
        return rs

    def fk_tcp(q):
        req = GetPositionFK.Request()
        req.header.frame_id = 'base_link'
        req.fk_link_names = ['nozzle_tcp']
        req.robot_state = state(q)
        r = call(fk, req)
        p = r.pose_stamped[0].pose
        return np.array([p.position.x, p.position.y, p.position.z]), R_from_quat(
            p.orientation.x, p.orientation.y, p.orientation.z, p.orientation.w)

    # 2. FK in the UR default pose vs URDF
    q_home = [0.0, -1.57, 0.0, -1.57, 0.0, 0.0]
    p, _ = fk_tcp(q_home)
    res['fk_home'] = dict(q=q_home, nozzle_tcp_base=p.tolist(), urdf=urdf_tcp,
                          err_m=float(np.abs(p - np.array(urdf_tcp)).max()))

    # 3./4. IK on nozzle_tcp + validity
    ik_res = []
    for tilt in (0, 30):
        for xyz in POSES:
            req = GetPositionIK.Request()
            req.ik_request.group_name = 'ur_manipulator'
            req.ik_request.ik_link_name = 'nozzle_tcp'
            req.ik_request.avoid_collisions = True
            req.ik_request.robot_state = state([0.0, -1.2, 1.6, -1.97, -1.5708, 0.0])
            req.ik_request.timeout.sec = 2
            ps = PoseStamped()
            ps.header.frame_id = 'base_link'
            ps.pose.position.x, ps.pose.position.y, ps.pose.position.z = xyz
            R = nozzle_R(tilt)
            (ps.pose.orientation.x, ps.pose.orientation.y, ps.pose.orientation.z,
             ps.pose.orientation.w) = quat_from_R(R)
            req.ik_request.pose_stamped = ps
            r = call(ik, req, timeout=15.0)
            item = dict(tilt_deg=tilt, target=list(xyz), error_code=int(r.error_code.val))
            if r.error_code.val == 1:
                names = list(r.solution.joint_state.name)
                q = [r.solution.joint_state.position[names.index(j)] for j in JOINTS]
                pf, Rf = fk_tcp(q)
                ang = math.degrees(math.acos(max(-1, min(1, (np.trace(Rf.T @ R) - 1) / 2))))
                vreq = GetStateValidity.Request()
                vreq.group_name = 'ur_manipulator'
                vreq.robot_state = state(q)
                v = call(sv, vreq)
                item.update(q_deg=np.degrees(q).round(2).tolist(), pos_err_mm=float(np.linalg.norm(pf - xyz) * 1000),
                            rot_err_deg=ang, valid=bool(v.valid))
            ik_res.append(item)
    res['ik'] = ik_res

    # a pose that folds the wrist 1 onto the head (q5 = 0 brings tool0 axis along wrist 1)
    checks = []
    for name, q in (('home', q_home), ('wrist_folded_q5_0_q4_0', [0.0, -1.57, 1.57, 0.0, 0.0, 0.0]),
                    ('wrist_folded_q5_pi2_q4_pi', [0.0, -1.57, 1.57, 3.0, 1.5708, 0.0])):
        vreq = GetStateValidity.Request()
        vreq.group_name = 'ur_manipulator'
        vreq.robot_state = state(q)
        v = call(sv, vreq)
        contacts = sorted({tuple(sorted((c.contact_body_1, c.contact_body_2))) for c in v.contacts})
        checks.append(dict(name=name, q=q, valid=bool(v.valid), contacts=[list(c) for c in contacts]))
    res['validity'] = checks

    # FCL (scripts/sample_head_collisions.py) vs MoveIt on sampled states
    sp = os.path.join(out, f'states_{head}.json')
    if os.path.isfile(sp):
        st = json.load(open(sp))
        agree = {'colliding': [0, 0], 'free': [0, 0]}
        head_contact = 0
        for kind, states in st.items():
            for q in states:
                vreq = GetStateValidity.Request()
                vreq.group_name = 'ur_manipulator'
                vreq.robot_state = state(q)
                v = call(sv, vreq)
                agree[kind][1] += 1
                agree[kind][0] += int(v.valid == (kind == 'free'))
                if kind == 'colliding' and any('printhead_base' in (c.contact_body_1, c.contact_body_2)
                                               for c in v.contacts):
                    head_contact += 1
        res['fcl_vs_moveit'] = dict(agree=agree, colliding_with_printhead_contact=head_contact)
    node.destroy_node()
    rclpy.shutdown()
    return res


def urdf_frames(head):
    """Expected tool0 -> frame translations, from the URDF (same code path as check_heads.py)."""
    sys.path.insert(0, os.path.join(WS, 'scripts'))
    import render_robot as rr
    from ament_index_python.packages import get_package_share_directory
    x = os.path.join(get_package_share_directory('printhead_description'), 'urdf', 'ur_with_printhead.urdf.xacro')
    u = subprocess.run(['xacro', x, 'ur_type:=ur10e', 'name:=ur10e', f'head:={head}'], capture_output=True,
                       text=True, check=True).stdout
    rob = rr.Robot(u)
    q0 = np.zeros(6)
    Ti = np.linalg.inv(rob.fk(q0, 'tool0'))
    frames = {}
    for j in rob.root.findall('joint'):
        child = j.find('child').get('link')
        if j.get('type') == 'fixed' and (child.startswith(('printhead_', 'nozzle_tcp', 'coupling_plate', 'sprite_'))):
            frames[child] = (Ti @ rob.fk(q0, child))[:3, 3].tolist()
    q_home = [0.0, -1.57, 0.0, -1.57, 0.0, 0.0]
    Tb = np.linalg.inv(rob.fk(q0, 'base_link'))
    tcp_home = (Tb @ rob.fk(np.array(q_home), 'nozzle_tcp'))[:3, 3].tolist()
    return frames, tcp_home


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--head', action='append')
    ap.add_argument('--out', default=os.path.join(WS, 'results', 'moveit_check', datetime.date.today().isoformat()))
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    env = dict(os.environ, ROS_DOMAIN_ID=DOMAIN, ROS_LOCALHOST_ONLY='1')
    os.environ.update(ROS_DOMAIN_ID=DOMAIN, ROS_LOCALHOST_ONLY='1')
    summary = []
    for head in args.head or ['sigma_v3', 'meca500_ender3', 'sprite_pro_axial', 'sprite_pro_offset']:
        frames, tcp_home = urdf_frames(head)
        log = open(os.path.join(args.out, f'{head}_launch.log'), 'w')
        proc = subprocess.Popen(['ros2', 'launch', 'printing_bringup', 'moveit_head.launch.py', 'ur_type:=ur10e',
                                 f'head:={head}', 'launch_rviz:=false'], stdout=log, stderr=subprocess.STDOUT,
                                env=env, start_new_session=True)
        try:
            time.sleep(4)
            res = run_client(head, tcp_home, frames, args.out)
        finally:
            os.killpg(proc.pid, signal.SIGINT)
            try:
                proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
            log.close()
        with open(os.path.join(args.out, f'{head}.json'), 'w') as f:
            json.dump(res, f, indent=1)
        ok_tf = all('err_m' in v and v['err_m'] < 1e-6 for v in res.get('tf_tool0_to', {}).values())
        n_ik = sum(1 for i in res.get('ik', []) if i.get('error_code') == 1)
        max_pos = max([i.get('pos_err_mm', 0) for i in res.get('ik', [])] or [float('nan')])
        line = (f"{head:20s} TF {'OK' if ok_tf else 'FAIL'} ({len(res.get('tf_tool0_to', {}))} frames) | "
                f"FK home err {res.get('fk_home', {}).get('err_m', float('nan')) * 1000:.4f} mm | "
                f"IK nozzle_tcp {n_ik}/{len(res.get('ik', []))} solved, max pos err {max_pos:.4f} mm | validity "
                + ', '.join(f"{c['name']}={'valid' if c['valid'] else 'COLLIDING ' + str(c['contacts'][:3])}"
                            for c in res.get('validity', []))
                + (f" | FCL vs MoveIt: colliding {res['fcl_vs_moveit']['agree']['colliding'][0]}/"
                   f"{res['fcl_vs_moveit']['agree']['colliding'][1]} (printhead contact in "
                   f"{res['fcl_vs_moveit']['colliding_with_printhead_contact']}), free "
                   f"{res['fcl_vs_moveit']['agree']['free'][0]}/{res['fcl_vs_moveit']['agree']['free'][1]} agree"
                   if 'fcl_vs_moveit' in res else '')
                + (f" | ERROR {res['error']}" if 'error' in res else ''))
        print(line, flush=True)
        summary.append(line)
    with open(os.path.join(args.out, 'summary.txt'), 'w') as f:
        f.write('\n'.join(summary) + '\n')


if __name__ == '__main__':
    main()
