"""Start unmodified klippy in real time against the virtual board and talk to its API socket."""
import json, os, re, signal, socket, subprocess, tempfile, threading, time
from pathlib import Path
import klipper_batch as K
from virtual_mcu import VirtualMCU


class Client:
    """One API connection. Klippy answers a gcode/script request when the script has been queued."""
    def __init__(self, path):
        self.s = socket.socket(socket.AF_UNIX); self.s.connect(path); self.buf = b''; self.n = 0; self.lock = threading.Lock()
    def call(self, method, timeout=120, **params):
        with self.lock:
            self.n += 1; self.s.sendall(json.dumps(dict(id=self.n, method=method, params=params)).encode() + b'\x03'); self.s.settimeout(timeout)
            while True:
                while b'\x03' in self.buf:
                    m, self.buf = self.buf.split(b'\x03', 1); d = json.loads(m)
                    if d.get('id') == self.n:
                        if 'error' in d: raise RuntimeError(d['error'].get('message', str(d['error'])))
                        return d['result']
                r = self.s.recv(65536)
                if not r: raise ConnectionError('klippy closed the socket')
                self.buf += r
    def g(self, script, **k): return self.call('gcode/script', script=script, **k)
    def state(self): return self.call('objects/query', objects=dict(toolhead=None, extruder=None, webhooks=None, idle_timeout=None))['status']


class Session:
    def __init__(self, klipper, kpy, temp=25.0, extra='', hot=True, speedup=1.0, **board):
        self.dir = tempfile.TemporaryDirectory(prefix='k2_live_'); w = Path(self.dir.name); link = str(w / 'virtual_board')
        self.mcu = VirtualMCU(str(klipper), str(K.DICT), link, 210.0 if hot else temp, speedup, K.DIR_INVERTED, **board); self.log = w / 'klippy.log'
        cfg = K.config(w, batch=False, serial=link, extra=extra)
        env = {k: v for k, v in os.environ.items() if k != 'PYTHONPATH'}
        self.p = subprocess.Popen([str(kpy), str(klipper / 'klippy/klippy.py'), str(cfg), '-l', str(self.log), '-a', str(w / 'sock')], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try: self._wait(w, hot)
        except BaseException: self.close(); raise                    # __exit__ is not called when the constructor fails
    def _wait(self, w, hot):
        end = time.monotonic() + 40
        while True:
            if time.monotonic() > end or self.p.poll() is not None: raise RuntimeError('klippy did not start:\n' + '\n'.join(l for l in self.log.read_text().splitlines() if 'webhooks client' not in l)[-3000:])
            try:
                if not hasattr(self, 'c'): self.c = Client(str(w / 'sock'))
                i = self.c.call('info')
                if i['state'] == 'ready': break
                if i['state'] == 'error': raise SystemExit(i['state_message'])
            except (OSError, ConnectionError): pass
            time.sleep(.1)
        self.sock = str(w / 'sock')
        if hot:
            self.c.g('M104 S210')
            while not self.c.state()['extruder']['can_extrude']: time.sleep(.1)
    def client(self): return Client(self.sock)
    def kill(self): self.p.send_signal(signal.SIGKILL); self.p.wait()
    def close(self):
        if self.p.poll() is None: self.p.terminate()
        try: self.p.wait(5)
        except subprocess.TimeoutExpired: self.p.kill(); self.p.wait()
        self.mcu.vanish(); self.dir.cleanup()
    def __enter__(self): return self
    def __exit__(self, *a): self.close()
