#!/usr/bin/env python3
"""Check bed sample poses and a perimeter Cartesian path against the cell MoveIt collision model."""
import argparse
import json
import math
import os
import signal
import subprocess
import time
from pathlib import Path

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import PoseStamped
from moveit_msgs.msg import RobotState
from moveit_msgs.srv import GetCartesianPath, GetPositionIK, GetStateValidity
from sensor_msgs.msg import JointState

JOINTS = ['shoulder_pan_joint', 'shoulder_lift_joint', 'elbow_joint', 'wrist_1_joint',
          'wrist_2_joint', 'wrist_3_joint']


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', default='results/printing_cell/moveit_check.json')
    ap.add_argument('--cell-xyz', type=float, nargs=3, default=[0.0, -0.70, 0.05], metavar=('X','Y','Z'),
                    help='bed centre in base_link [m]')
    ap.add_argument('--cell-rpy', type=float, nargs=3, default=[0.0, 0.0, 0.0], metavar=('R','P','Y'),
                    help='bed roll, pitch, yaw [rad]')
    ap.add_argument('--size', type=float, default=0.22, help='square sampled path edge [m]')
    ap.add_argument('--clearance', type=float, default=0.0003, help='nozzle tip clearance above bed [m]')
    args = ap.parse_args()
    root = Path(__file__).resolve().parents[1]
    out = root / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, ROS_DOMAIN_ID='88', ROS_LOCALHOST_ONLY='1')
    # Keep each coordinate vector in one argv token; launch then passes the space-separated value to xacro.
    xyz_arg = 'printing_cell_xyz:=' + ' '.join(map(str, args.cell_xyz))
    rpy_arg = 'printing_cell_rpy:=' + ' '.join(map(str, args.cell_rpy))
    proc = subprocess.Popen(['ros2', 'launch', 'printing_bringup', 'moveit_cell.launch.py',
                             'launch_rviz:=false', xyz_arg, rpy_arg], cwd=root, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT, start_new_session=True)
    os.environ.update(ROS_DOMAIN_ID='88', ROS_LOCALHOST_ONLY='1')
    result = {'bed_centre_base_link_m': args.cell_xyz, 'bed_rpy_rad': args.cell_rpy,
              'usable_square_edge_m': args.size, 'nozzle_clearance_m': args.clearance,
              'head': 'sprite_pro_axial', 'poses': [], 'path': None,
              'warning': 'Pose sampling and one Cartesian perimeter path only; estimated head/cell geometry.'}
    try:
        time.sleep(5)
        rclpy.init()
        node = Node('printing_cell_pose_check')
        ik = node.create_client(GetPositionIK, '/compute_ik')
        valid = node.create_client(GetStateValidity, '/check_state_validity')
        cart = node.create_client(GetCartesianPath, '/compute_cartesian_path')
        for c in (ik, valid, cart):
            if not c.wait_for_service(timeout_sec=40):
                raise RuntimeError(f'{c.srv_name} did not become available')

        def call(client, request):
            future = client.call_async(request)
            rclpy.spin_until_future_complete(node, future, timeout_sec=30)
            if not future.done() or future.result() is None:
                raise RuntimeError(f'{client.srv_name} timed out')
            return future.result()

        def seed(q=None):
            s = RobotState()
            s.joint_state = JointState(name=JOINTS, position=q or [0.0, -1.2, 1.6, -1.97, -1.5708, 0.0])
            return s

        roll, pitch, yaw = args.cell_rpy
        cr, sr = math.cos(roll/2), math.sin(roll/2)
        cp, sp = math.cos(pitch/2), math.sin(pitch/2)
        cy, sy = math.cos(yaw/2), math.sin(yaw/2)
        q_bed = [sr*cp*cy-cr*sp*sy, cr*sp*cy+sr*cp*sy,
                 cr*cp*sy-sr*sp*cy, cr*cp*cy+sr*sp*sy]
        # R = Rz(yaw) Ry(pitch) Rx(roll), applied to local bed points.
        R = [[math.cos(yaw)*math.cos(pitch),
              math.cos(yaw)*math.sin(pitch)*math.sin(roll)-math.sin(yaw)*math.cos(roll),
              math.cos(yaw)*math.sin(pitch)*math.cos(roll)+math.sin(yaw)*math.sin(roll)],
             [math.sin(yaw)*math.cos(pitch),
              math.sin(yaw)*math.sin(pitch)*math.sin(roll)+math.cos(yaw)*math.cos(roll),
              math.sin(yaw)*math.sin(pitch)*math.cos(roll)-math.cos(yaw)*math.sin(roll)],
             [-math.sin(pitch), math.cos(pitch)*math.sin(roll), math.cos(pitch)*math.cos(roll)]]

        def qmul(a, b):
            ax, ay, az, aw = a; bx, by, bz, bw = b
            return [aw*bx+ax*bw+ay*bz-az*by, aw*by-ax*bz+ay*bw+az*bx,
                    aw*bz+ax*by-ay*bx+az*bw, aw*bw-ax*bx-ay*by-az*bz]

        q_nozzle = qmul(q_bed, [1.0, 0.0, 0.0, 0.0])
        def pose(x, y):
            local = [x, y, args.clearance]
            rotated = [sum(R[i][j]*local[j] for j in range(3)) for i in range(3)]
            p = PoseStamped(); p.header.frame_id = 'base_link'
            p.pose.position.x = float(args.cell_xyz[0]+rotated[0])
            p.pose.position.y = float(args.cell_xyz[1]+rotated[1])
            p.pose.position.z = float(args.cell_xyz[2]+rotated[2])
            p.pose.orientation.x, p.pose.orientation.y, p.pose.orientation.z, p.pose.orientation.w = q_nozzle
            return p

        half = args.size / 2
        points = [(-half, -half), (half, -half), (half, half), (-half, half), (-half, -half)]
        solutions = []
        for idx, (x, y) in enumerate(points[:-1]):
            req = GetPositionIK.Request(); req.ik_request.group_name = 'ur_manipulator'
            req.ik_request.ik_link_name = 'nozzle_tcp'; req.ik_request.avoid_collisions = True
            req.ik_request.timeout.sec = 2; req.ik_request.robot_state = seed()
            req.ik_request.pose_stamped = pose(x, y)
            ans = call(ik, req)
            row = {'xy_m': [x, y], 'error_code': int(ans.error_code.val)}
            if ans.error_code.val == 1:
                state = ans.solution
                vr = GetStateValidity.Request(); vr.group_name = 'ur_manipulator'; vr.robot_state = state
                vv = call(valid, vr)
                row['valid'] = bool(vv.valid)
                row['contacts'] = sorted({tuple(sorted((c.contact_body_1, c.contact_body_2))) for c in vv.contacts})
                solutions.append(state)
            result['poses'].append(row)

        if len(solutions) == 4:
            request = GetCartesianPath.Request()
            request.header.frame_id = 'base_link'; request.group_name = 'ur_manipulator'
            request.link_name = 'nozzle_tcp'; request.start_state = solutions[0]
            request.waypoints = [pose(x, y).pose for x, y in points[1:]]
            request.max_step = 0.005; request.jump_threshold = 0.0; request.avoid_collisions = True
            path = call(cart, request)
            result['path'] = {'fraction': float(path.fraction), 'error_code': int(path.error_code.val),
                              'trajectory_points': len(path.solution.joint_trajectory.points)}
        else:
            result['path'] = {'skipped': 'not all four corner IK targets solved'}
        node.destroy_node(); rclpy.shutdown()
    finally:
        os.killpg(proc.pid, signal.SIGINT)
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
    out.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
