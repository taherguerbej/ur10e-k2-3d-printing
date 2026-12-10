"""Replay of the three-layer print with a native K2 head. Three things are kept apart, in the topics and on screen:

  command     the extruder steps that Klipper scheduled (decoded offline from its MCU stream)     k2/klipper_steps
  motor       SIMULATED: an ideal motor that makes every scheduled step at its scheduled time      k2/simulated_filament_mm
  deposition  SIMULATED: a line of fixed width drawn at the TCP while the motor makes steps        printing/material

The robot follows the planned joint trajectory (SIMULATED). Nothing is sent to a device and nothing is measured."""
import argparse
import json
import time
from pathlib import Path

import numpy as np


def compare(traj, ts, sg, spm, ratio, print_modes):
    """Step timeline against the TCP: displacement and timing consistency."""
    t, xyz, mode = traj['time_s'], traj['plan_xyz_mm'], traj['mode']
    ds = np.linalg.norm(np.diff(xyz, axis=0), axis=1)
    on = np.isin(mode[1:], print_modes)
    e = np.r_[0, np.cumsum(np.where(on, ds * ratio, 0))]
    # time at which the TCP has travelled the print length that belongs to step k (Klipper emits it at k - 0.5)
    i = np.nonzero(np.diff(e) > 0)[0]
    te = np.interp((np.arange(len(ts)) + .5) / spm, np.c_[e[i], e[i + 1]].ravel(), np.c_[t[i], t[i + 1]].ravel())
    err = 1e3 * (ts - te)
    j = np.clip(np.searchsorted(t, ts) - 1, 0, len(on) - 1)
    end = np.flatnonzero(on & ~np.r_[on[1:], False])[-1] + 1                # end of the last printing stroke
    return dict(samples=len(t), duration_s=float(t[-1]), virtual_x_mm=float(ds.sum()), klipper_steps=int(len(ts)), filament_klipper_mm=float(sg.sum() / spm),
                filament_for_tcp_path_mm=float(e[-1]), filament_difference_mm=float(sg.sum() / spm - e[-1]), step_time_error_max_ms=float(np.abs(err).max()),
                step_time_error_median_ms=float(np.median(err)), last_step_s=float(ts[-1]), last_print_stroke_end_s=float(t[end]),
                steps_outside_print_strokes=int((~on[j] & (np.abs(ts - t[j]) > .002) & (np.abs(ts - t[j + 1]) > .002)).sum()))


def intervals(traj, ts, sg, spm):
    """For every trajectory interval: net filament (mm) and the part of the TCP segment that received steps."""
    t, xyz = traj['time_s'], traj['plan_xyz_mm']
    k = np.searchsorted(ts, t, side='right')
    cum = np.r_[0, np.cumsum(sg)] / spm
    pos = np.stack([np.interp(ts, t, xyz[:, a]) for a in range(3)], axis=1) if len(ts) else np.zeros((0, 3))
    seg = []
    for i in range(1, len(t)):
        a, b = k[i - 1], k[i]
        if b > a:
            start = pos[a - 1] if a and ts[a] - ts[a - 1] < .06 else pos[a]      # joins the bead of the previous interval
            seg.append((i, start, pos[b - 1]))
    return k, cum, {i: (p, q) for i, p, q in seg}


def main():
    import rclpy
    from geometry_msgs.msg import Point
    from rclpy.node import Node
    from rclpy.qos import DurabilityPolicy, QoSProfile
    from rclpy.utilities import remove_ros_args
    from sensor_msgs.msg import JointState
    from std_msgs.msg import Float64, Int64, String
    from visualization_msgs.msg import Marker, MarkerArray
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--trajectory', type=Path, required=True); ap.add_argument('--timeline', type=Path, required=True)
    ap.add_argument('--speed', type=float, default=1.0); ap.add_argument('--out', type=Path)
    args = ap.parse_args(remove_ros_args()[1:])
    traj, tl = dict(np.load(args.trajectory, allow_pickle=False)), dict(np.load(args.timeline, allow_pickle=False))
    ts, sg, spm = tl['step_time_s'], tl['step_sign'], float(tl['steps_per_mm'])
    k, cum, seg = intervals(traj, ts, sg, spm)
    t = traj['time_s']
    rclpy.init()
    node = Node('k2_klipper_replay')
    latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
    P = {n: node.create_publisher(ty, n, q) for n, ty, q in (('joint_states', JointState, 10), ('printing/material', MarkerArray, latched), ('k2/klipper_steps', Int64, 10),
                                                              ('k2/simulated_filament_mm', Float64, 10), ('k2/summary', String, latched))}
    M = {}
    for n, (typ, w, c) in enumerate(((Marker.LINE_LIST, .0008, (1.0, .62, .1)), (Marker.LINE_LIST, .0003, (.2, .6, 1.0)), (Marker.TEXT_VIEW_FACING, 0.0, (1., 1., 1.)))):
        m = Marker(ns=('simulated deposition', 'travel', 'status')[n], id=n, type=typ, action=Marker.ADD)
        m.header.frame_id = 'base_link'; m.pose.orientation.w = 1.0
        m.scale.x = w; m.color.r, m.color.g, m.color.b = c; m.color.a = 1.0
        M[n] = m
    M[2].scale.z = .011; M[2].pose.position.x, M[2].pose.position.y, M[2].pose.position.z = -.13, -.58, .17
    pt = lambda p: Point(x=float(p[0]) / 1000, y=float(p[1]) / 1000, z=float(p[2]) / 1000)                  # noqa: E731
    time.sleep(1.0)                                                  # let RViz and the recorder subscribe
    t0 = time.monotonic()
    for i in range(len(t)):
        time.sleep(max(0.0, t0 + t[i] / args.speed - time.monotonic()))
        js = JointState(name=traj['joint_names'].tolist(), position=traj['plan_q_rad'][i].tolist(), velocity=traj['plan_qd_rad_s'][i].tolist())
        js.header.stamp = node.get_clock().now().to_msg()
        P['joint_states'].publish(js)
        P['k2/klipper_steps'].publish(Int64(data=int(k[i]))); P['k2/simulated_filament_mm'].publish(Float64(data=float(cum[k[i]])))
        if i in seg:
            M[0].points += [pt(seg[i][0]), pt(seg[i][1])]
        elif i and traj['mode'][i] in ('lift', 'travel', 'lower'):
            M[1].points += [pt(traj['plan_xyz_mm'][i - 1]), pt(traj['plan_xyz_mm'][i])]
        if i % 5 == 0 or i + 1 == len(t):
            # one word per line: RViz 2 (Humble) draws the space character far too wide
            M[2].text = f"{traj['head']}\nlayer:{int(traj['layer'][i]) + 1}/3\ntime:{t[i]:.1f}s\nKlipper-step:{k[i]}/{len(ts)}\nsimulated-filament:{cum[k[i]]:.2f}mm\nno-hardware"
            P['printing/material'].publish(MarkerArray(markers=list(M.values())))
    end = dict(head=str(traj['head']), samples=len(t), duration_s=float(t[-1]), klipper_steps=int(k[-1]), simulated_filament_mm=float(cum[k[-1]]),
               deposition_segments=len(M[0].points) // 2, deposited_length_mm=float(sum(np.linalg.norm(b - a) for a, b in seg.values())), final_joints=traj['plan_q_rad'][-1].tolist())
    P['k2/summary'].publish(String(data=json.dumps(end)))
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / f"replay_{traj['head']}.json").write_text(json.dumps(end, indent=1) + '\n')
    node.get_logger().info('finished: ' + json.dumps(end))

    def hold():                                                      # robot_state_publisher drops messages above 20 Hz: repeat the last pose
        js.header.stamp = node.get_clock().now().to_msg()
        P['joint_states'].publish(js)
    node.create_timer(0.5, hold)
    try:
        rclpy.spin(node)                                             # keep the picture and the summary available
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
