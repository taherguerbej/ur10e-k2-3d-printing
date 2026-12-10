#!/usr/bin/env python3
"""Video of a recorded run: RViz shows the recorded joint states of the simulated UR10e; the material is drawn from the recorded steps and the measured
nozzle path (same rule as deposition.py). A replay of recorded data, frame by frame; nothing is taken from the plan or from the CAD model.

  DISPLAY=:2 make_video.py RUN_DIR OUT.webm [--speed 12] [--fps 15] [--until S] [--snapshots DIR]
Needs an X display of at least 1280 x 840 that RViz may use (a virtual one: Xvfb :2 -screen 0 1280x840x24)."""
import argparse, os, subprocess, sys, tempfile, time                  # noqa: E401
from pathlib import Path
import cv2
import numpy as np
import rclpy
import yaml
from ament_index_python.packages import get_package_share_directory as share
from geometry_msgs.msg import Point
from PIL import ImageGrab
from rclpy.qos import DurabilityPolicy, QoSProfile
from sensor_msgs.msg import JointState
from std_msgs.msg import ColorRGBA
from visualization_msgs.msg import Marker, MarkerArray
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, os.path.join(share('printing_pipeline'), 'launch'))
from analysis import Run                                              # noqa: E402
from k2_execution.kinematics import JOINTS                             # noqa: E402
W, HT, BAR, TOP, SCREEN = 1280, 656, 64, 66, 800                       # RViz's menu and tool bar (TOP) are cut off


def view(base, x, width, focal, distance, pitch, yaw, f):
    c = yaml.safe_load(Path(base).read_text()); V = c['Visualization Manager']; V['Views']['Current'].update({'Focal Point': dict(zip('XYZ', focal)), 'Distance': distance, 'Pitch': pitch, 'Yaw': yaw}); V['Global Options']['Background Color'] = '250; 250; 250'
    for d in V['Displays']:
        if d['Class'].endswith(('TF', 'Axes')): d['Enabled'] = False
        if d['Class'].endswith('RobotModel'): d['Alpha'] = 1.0
    c['Panels'] = []; c['Window Geometry'] = {'Height': SCREEN, 'Width': width, 'X': x, 'Y': 0, 'Hide Left Dock': True, 'Hide Right Dock': True}; Path(f).write_text(yaml.safe_dump(c)); return f


def segments(R, until):
    """Deposited pieces of about 0.3 mm: start, end, time."""
    e = np.maximum.accumulate(np.maximum(R.e, 0)); k = (R.t >= 0) & (R.t <= until); t, x, e = R.t[k], R.x[k], e[k]; out = []; a = None
    for i in range(1, len(t)):
        fed = e[i] > e[i - 1]
        if fed and a is None: a = i - 1
        if a is not None and (not fed and t[i] - t[i - 1] > 0 and e[min(i + 12, len(e) - 1)] <= e[i] or np.linalg.norm(x[i] - x[a]) > .3):
            if np.linalg.norm(x[i] - x[a]) < 1.0: out.append((t[i], *x[a], *x[i]))
            a = i if fed else None
    return np.array(out)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('run', type=Path); ap.add_argument('out', type=Path); ap.add_argument('--speed', type=float, default=12); ap.add_argument('--fps', type=float, default=15); ap.add_argument('--until', type=float); ap.add_argument('--snapshots', type=Path); ap.add_argument('--title', default='')
    a = ap.parse_args(); R = Run(a.run); end = a.until or R.t[-1]; S = segments(R, end); o = np.array(R.p.meta['bed_origin_base_mm']); lay = np.clip(np.round((S[:, 6] - o[2]) / .3).astype(int), 1, 99); n = int(end / a.speed * a.fps) + 1
    import importlib.util as iu
    sp = iu.spec_from_file_location('kv', share('printing_pipeline') + '/launch/k2_virtual_print.launch.py'); kv = iu.module_from_spec(sp); sp.loader.exec_module(kv); one_link_per_visual = kv.one_link_per_visual
    xml = one_link_per_visual(subprocess.check_output(['xacro', share('printhead_description') + '/urdf/ur_with_printhead.urdf.xacro', 'ur_type:=ur10e', 'name:=ur10e', 'head:=' + R.p.meta['head']], text=True)); w = Path(tempfile.mkdtemp(prefix='k2_video_')); (w / 'p.yaml').write_text(yaml.safe_dump({'robot_state_publisher': {'ros__parameters': {'robot_description': xml}}}))
    c = [float(v) for v in (o[0] / 1e3 + .11, o[1] / 1e3 + .11, o[2] / 1e3)]; base = share('printing_pipeline') + '/config/k2_virtual_print.rviz'; env = {k: v for k, v in os.environ.items() if '/snap/' not in v or k in ('PATH', 'LD_LIBRARY_PATH')}; env['LIBGL_ALWAYS_SOFTWARE'] = '1'; [env.pop(k, None) for k in ('QT_QPA_PLATFORM_PLUGIN_PATH', 'QT_QPA_FONTDIR')]          # set by cv2, breaks RViz
    P = [subprocess.Popen(['ros2', 'run', 'robot_state_publisher', 'robot_state_publisher', '--ros-args', '--params-file', w / 'p.yaml'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)]
    for f, g in ((view(base, 0, W // 2, [0, -.35, .35], 2.1, .25, 4.9, w / 'wide.rviz'), 0), (view(base, W // 2, W // 2, [c[0], c[1], c[2] + .012], .16, .42, 4.2, w / 'close.rviz'), 1)): P.append(subprocess.Popen(['rviz2', '-d', str(f)], env=env, stdout=open(w / f'rviz{g}.log', 'w'), stderr=subprocess.STDOUT, start_new_session=True)); time.sleep(3)
    rclpy.init(); node = rclpy.create_node('k2_video'); pj = node.create_publisher(JointState, '/joint_states', 10); pm = node.create_publisher(MarkerArray, '/printing/material', QoSProfile(depth=400, durability=DurabilityPolicy.TRANSIENT_LOCAL))
    time.sleep(8); a.out.parent.mkdir(parents=True, exist_ok=True); vw = cv2.VideoWriter(str(a.out), cv2.VideoWriter_fourcc(*('VP80' if a.out.suffix == '.webm' else 'mp4v')), a.fps, (W, HT + BAR)); done = 0
    bed = Marker(ns='bed', id=0, type=Marker.CUBE, action=Marker.ADD, color=ColorRGBA(r=.82, g=.84, b=.86, a=1.0)); bed.header.frame_id = 'base_link'; bed.pose.position = Point(x=c[0], y=c[1], z=c[2] - .0031); bed.scale.x = bed.scale.y = .22; bed.scale.z = .006; bed.pose.orientation.w = 1.0
    try:
        for i in range(n):
            t = min(i / a.fps * a.speed, end); q = [float(np.interp(t, R.t, R.q[:, j])) for j in range(6)]; m = JointState(name=JOINTS, position=q); m.header.stamp = node.get_clock().now().to_msg(); j = np.searchsorted(S[:, 0], t); ms = [bed] if i < 4 else []
            for l in np.unique(lay[done:j]):
                s = S[done:j][lay[done:j] == l]; k = Marker(ns='material', id=i * 100 + int(l), type=Marker.LINE_LIST, action=Marker.ADD, color=ColorRGBA(r=.96, g=.45 if l % 2 else .56, b=.19 if l % 2 else .28, a=1.0)); k.header.frame_id = 'base_link'; k.scale.x = .00045; k.pose.orientation.w = 1.0
                k.points = [Point(x=p[0] / 1e3, y=p[1] / 1e3, z=p[2] / 1e3 - .00015) for r in s for p in (r[1:4], r[4:7])]; ms.append(k)
            if ms: pm.publish(MarkerArray(markers=ms))
            done = j; pj.publish(m); time.sleep(1.5 if i == 0 else .12); f = np.array(ImageGrab.grab(xdisplay=os.environ['DISPLAY']).convert('RGB'))[TOP:TOP + HT, :W, ::-1]; g = np.full((HT + BAR, W, 3), 255, np.uint8); g[BAR:] = f
            mo = str(R.mode[min(np.searchsorted(R.t, t), len(R.t) - 1)]); L = int(R.layer[min(np.searchsorted(R.t, t), len(R.t) - 1)]) + 1; put = lambda s, x, y, z=.55, col=(25, 25, 25): cv2.putText(g, s, (x, y), cv2.FONT_HERSHEY_SIMPLEX, z, col, 1, cv2.LINE_AA)           # noqa: E731
            put(a.title or R.p.meta['name'], 12, 26, .7); put(f'replay of recorded data, x{a.speed:g}: URSim joint states + decoded Klipper steps. Geometric deposit, no melt physics. No hardware.', 12, 52, .46, (90, 90, 90)); put(f't {t:6.1f} s   layer {L}/{R.p.meta["layers"]}   {mo:8}   filament {R.filament(t):7.2f} mm', 700, 26, .6); vw.write(g)
            if a.snapshots and i in {int(n * u) for u in (.12, .45, .999)}: a.snapshots.mkdir(parents=True, exist_ok=True); cv2.imwrite(str(a.snapshots / f'{a.out.stem}_{t:05.0f}s.png'), g)
    finally:
        vw.release(); [os.killpg(p.pid, 15) for p in P]; node.destroy_node(); rclpy.shutdown()
    print(a.out, n, 'frames', f'{n / a.fps:.0f} s', a.out.stat().st_size // 1024, 'kB')
