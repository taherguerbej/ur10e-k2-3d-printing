"""Deterministic stand-ins for the tests of the adapters: ROS action clients whose answers are delivered by hand, and a Klipper API socket whose answers can be held back."""
import json
import os
import socket
import threading
import time
from types import SimpleNamespace as NS

import numpy as np

from k2_execution.interfaces import now


class Future:
    def __init__(self): self.f, self.r, self.ok = [], None, False
    def add_done_callback(self, f): f(self) if self.ok else self.f.append(f)
    def set_result(self, r): self.r, self.ok = r, True; [f(self) for f in self.f]
    def result(self): return self.r
    def exception(self): return None
    def done(self): return self.ok


class Handle:
    """A goal accepted (or not) by the action server. Cancel requests are only recorded; the test answers them."""
    def __init__(self, accepted=True): self.accepted, self.result, self.cancels = accepted, Future(), []
    def get_result_async(self): return self.result
    def cancel_goal_async(self): f = Future(); self.cancels.append(f); return f
    # the server's side
    def answer_cancel(self, yes=True): self.cancels[-1].set_result(NS(return_code=0 if yes else 1, goals_canceling=[1] if yes else []))
    def end(self, status, **r): self.result.set_result(NS(status=status, result=NS(**{**dict(error_string='', error_code=NS(val=1)), **r})))       # 4 succeeded, 5 canceled, 6 aborted


class ActionClient:
    """Replaces rclpy's client. sent: [(name, goal, future of the acceptance)] of every client, in order."""
    sent = []
    def __init__(self, node, ty, name, callback_group=None): self.name = name
    def wait_for_server(self, t=None): return True
    def send_goal_async(self, g): f = Future(); ActionClient.sent.append((self.name, g, f)); return f


class Node:
    """services: name -> function(request) that returns the response (called at once) or a Future. topics: callbacks by topic; published: [(topic, message)]."""
    def __init__(self, services=None, **parameters): self.services, self.calls, self.topics, self.published, self.parameters, self.served, self.timers, self.lines = services or {}, [], {}, [], parameters, {}, [], []
    def create_subscription(self, ty, name, f, *a, **k): self.topics[name] = f
    def create_publisher(self, ty, name, *a, **k): return NS(publish=lambda m: self.published.append((name, m)))
    def create_service(self, ty, name, f): self.served[name] = f
    def create_timer(self, dt, f): self.timers.append((dt, f))
    def declare_parameter(self, n, v): self.parameters.setdefault(n, v)
    def get_parameter(self, n): return NS(value=self.parameters[n])
    def get_logger(self): f = lambda s: self.lines.append(s); return NS(info=f, error=f, warning=f, warn=f)                       # noqa: E731
    def get_clock(self):
        from rclpy.clock import Clock
        return Clock()
    def create_client(self, ty, name, callback_group=None):
        def call(rq):
            self.calls.append((name, rq)); r = self.services[name](rq) if name in self.services else NS(ok=True, success=True); f = Future()
            if isinstance(r, Future): return r
            f.set_result(r); return f
        return NS(srv_type=ty, wait_for_service=lambda t=None: True, service_is_ready=lambda: True, call_async=call)


def ur_robot(monkeypatch, moveit=False, services=None):
    from k2_execution import robot_ur
    ActionClient.sent = []; monkeypatch.setattr(robot_ur, 'ActionClient', ActionClient); r = robot_ur.UrRobot(Node(services), use_moveit=moveit, status_topics=False); return r


def feed(r, q, v=0.0):
    """A joint state as the driver would send it."""
    r._take((now(), now(), np.array(q, float), np.full(6, float(v))))


def wait(f, t=3.0, what='condition'):
    end = time.monotonic() + t
    while time.monotonic() < end:
        if x := f(): return x
        time.sleep(.002)
    raise AssertionError(f'{what} not reached within {t} s')


class Klippy:
    """API socket of a Klipper host: one G-code lock, queries answered at once. hold: a script containing this text waits for `gate`."""
    def __init__(self, path):
        self.path, self.target, self.temp, self.state, self.scripts, self.hold, self.gate = str(path), 0.0, 25.0, 'ready', [], None, threading.Event(); self.mutex = threading.Lock(); self.up = True; self.refuse = None; self.arrived = []; self.connections = []
        self.s = socket.socket(socket.AF_UNIX); self.s.bind(self.path); self.s.listen(16); threading.Thread(target=self._accept, daemon=True).start()
    def _accept(self):
        while True:
            try: c, _ = self.s.accept()
            except OSError: return
            self.connections.append(c); threading.Thread(target=self._serve, args=(c,), daemon=True).start()
    def _serve(self, c):
        b = b''
        try:
            while True:
                while b'\x03' not in b:
                    r = c.recv(1 << 16)
                    if not r: return
                    b += r
                m, b = b.split(b'\x03', 1); d = json.loads(m); a = self._do(d)
                if a is not None: c.sendall(json.dumps(dict(id=d['id'], **a)).encode() + b'\x03')
        except OSError: return
    def _do(self, d):
        if d['method'] == 'objects/query':
            return dict(result=dict(eventtime=now(), status=dict(webhooks=dict(state=self.state, state_message=self.state), toolhead=dict(print_time=0.0, estimated_print_time=now(), stalls=0, position=[0, 0, 0, 0]), extruder=dict(temperature=self.temp, target=self.target, power=0.0))))
        if d['method'] == 'emergency_stop': self.state = 'shutdown'; return dict(result={})
        if d['method'] == 'gcode/script':
            t = d['params']['script']; self.arrived.append(t)
            with self.mutex:
                if self.hold and self.hold in t: self.gate.wait(20)
                for x in t.splitlines():
                    if self.refuse and x.startswith(self.refuse): return dict(error=dict(message=f'Unknown command: {x}'))
                    if x.startswith('M104 S'): self.target = float(x[6:])
                    self.scripts.append(x)
        return dict(result={})
    def down(self):
        self.s.close(); os.unlink(self.path)
        for c in self.connections:
            try: c.shutdown(socket.SHUT_RDWR); c.close()
            except OSError: pass


def moveit_services(valid=lambda q: True, scene=True, head_error_mm=0.0):
    """MoveIt as the adapter sees it. valid: joint angles -> bool. head_error_mm: MoveIt was started with another head."""
    from k2_execution.kinematics import Chain, urdf
    ch = Chain(urdf()); world = []

    def apply(rq):
        if scene: world[:] = rq.scene.world.collision_objects
        return NS(success=scene)

    def fk(rq):
        x = (ch.tcp_mm(np.array(rq.robot_state.joint_state.position)[None])[0] + [0, 0, head_error_mm]) / 1e3; return NS(error_code=NS(val=1), pose_stamped=[NS(pose=NS(position=NS(x=x[0], y=x[1], z=x[2])))])

    def check(rq):
        ok = valid(np.array(rq.robot_state.joint_state.position)); return NS(valid=ok, contacts=[] if ok else [NS(contact_body_1='nozzle', contact_body_2='print_bed')])
    return {'/apply_planning_scene': apply, '/compute_fk': fk, '/check_state_validity': check, '/get_planning_scene': lambda rq: NS(scene=NS(world=NS(collision_objects=list(world))))}
