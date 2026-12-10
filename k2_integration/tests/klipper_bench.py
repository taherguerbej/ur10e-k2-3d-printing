"""Unmodified klippy + virtual K2 board in their own process (so that they do not share Python's interpreter lock with ROS).

KlipperBench(klipper, kpy) -> .sock; .do('heater_works', False) and the other faults below; .steps() -> executed extruder steps."""
import multiprocessing as mp
import os
import signal
import sys
import threading
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))


def serve(pipe, klipper, kpy, temp, speedup, limit, ppm):
    from live_klippy import Session
    raw = lambda: time.clock_gettime(time.CLOCK_MONOTONIC_RAW)                                     # noqa: E731
    try: s = Session(Path(klipper), Path(kpy), temp=temp, hot=False, speedup=speedup, clock=raw, ppm=ppm)
    except BaseException as x: pipe.send(('error', str(x))); return
    m = s.mcu; pipe.send(('ok', s.sock)); stall = dict(on=limit is not None, pos=0.0, err=0.0, trip=None)

    def motor():
        """Optional invented motor: it follows the commanded steps with at most `limit` mm/s of filament and raises PB12 when 0.5 mm behind."""
        last = raw()
        while True:
            time.sleep(.02); t = raw(); st = m.steps(); cmd = sum(x[2] for x in st if x[0] <= t) / 463.768; d = cmd - stall['pos']; stall['pos'] += max(-limit * (t - last), min(limit * (t - last), d)); last = t; stall['err'] = cmd - stall['pos']
            if abs(stall['err']) > .5 and stall['trip'] is None and not m.stopped: stall['trip'] = raw(); m.press(0b10)
    if limit is not None: threading.Thread(target=motor, daemon=True).start()
    while True:
        try: c, a = pipe.recv()
        except EOFError: s.p.send_signal(signal.SIGCONT); s.close(); break                          # the test process died
        r = None
        if c in ('heater_works', 'sensor', 'mute'): setattr(m, c, a)
        elif c == 'press': m.press(a)
        elif c == 'board_off': m.vanish()
        elif c == 'pause_klippy': s.p.send_signal(signal.SIGSTOP)
        elif c == 'resume_klippy': s.p.send_signal(signal.SIGCONT)
        elif c == 'kill_klippy': s.kill()
        elif c == 'steps': r = np.array(m.steps(), float).reshape(-1, 3)
        elif c == 'stopped': z = m.stopped or (m.stops[-1] if m.stops else None); r = z
        elif c == 'pins': r = [(x[0], x[2]) for x in m.pin_events(a)]
        elif c == 'temps': r = [tuple(x) for x in list(m.temps)[::20]]
        elif c == 'motor': r = dict(stall)
        elif c == 'log': r = s.log.read_text()
        elif c == 'close': s.p.send_signal(signal.SIGCONT); s.close(); pipe.send(None); break
        pipe.send(r)


class KlipperBench:
    def __init__(self, klipper, kpy, temp=205.0, speedup=1.0, motor_limit=None, ppm=0.0):
        ctx = mp.get_context('spawn'); self.pipe, b = ctx.Pipe(); self.lock = threading.Lock()
        self.p = ctx.Process(target=serve, args=(b, str(klipper), str(kpy), temp, speedup, motor_limit, ppm), daemon=True); self.p.start(); k, v = self.pipe.recv()
        if k == 'error': raise RuntimeError(v)
        self.sock = v
    def do(self, c, a=None):
        with self.lock: self.pipe.send((c, a)); return self.pipe.recv()
    def steps(self): return self.do('steps')
    def close(self):
        try: self.do('close')
        except (EOFError, BrokenPipeError): pass
        self.p.join(10)
    def __enter__(self): return self
    def __exit__(self, *a): self.close()


if __name__ == '__main__':                                           # stand-alone virtual K2 head for trying the ROS nodes by hand
    import argparse
    a = argparse.ArgumentParser(description='Start unmodified klippy with a virtual K2 board; prints the API socket. Ctrl-C ends it.'); a.add_argument('klipper'); a.add_argument('python'); a.add_argument('--link', default='/tmp/k2_klippy.sock'); a.add_argument('--temperature', type=float, default=180.0); k = a.parse_args()
    with KlipperBench(k.klipper, k.python, temp=k.temperature) as b:
        if os.path.islink(k.link): os.unlink(k.link)
        os.symlink(b.sock, k.link); print('virtual K2 head ready, API socket', k.link, flush=True)
        try: signal.pause()
        except KeyboardInterrupt: pass
        os.unlink(k.link)
