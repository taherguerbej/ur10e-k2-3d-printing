#!/usr/bin/env python3
"""Pseudo-terminal that answers like the toolhead MCU, and tests for k2_toolhead_probe.py.

The application side serves the STOCK firmware dictionary through Klipper's identify protocol.
The bootloader side implements OUR READING of mcu_util, so these tests prove that the probe is
self-consistent and that it sends nothing else. They do not prove that a real board agrees.
Usage: mock_toolhead.py KLIPPY_PYTHON
"""
import json, os, pty, subprocess, sys, threading, tty, zlib
from pathlib import Path
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tools'))
import k2_toolhead_probe as P                                           # noqa: E402
DICT = root / 'analysis/firmware_dicts/noz0_130_G30-noz0_021_000.dict.json'


class Mock:
    def __init__(self, boot=False, noisy=False, dictionary=None):
        self.m, s = pty.openpty(); tty.setraw(s); self.name, self.slave = os.ttyname(s), s
        self.blob = zlib.compress(json.dumps(dictionary or json.loads(DICT.read_text())).encode())
        self.boot, self.noisy, self.rx, self.ids = boot, noisy, bytearray(), set()
        threading.Thread(target=self.loop, daemon=True).start()

    def loop(self):
        seq, buf = 5 if self.noisy else 0, bytearray()                  # noisy: wrong start sequence
        while True:
            try: r = os.read(self.m, 256)
            except OSError: return
            self.rx += r; buf += r
            if self.boot:
                while buf:
                    if buf[0] == 0x75: os.write(self.m, b'\x75'); del buf[0]
                    elif len(buf) < 2: break
                    else:
                        c = bytes(buf[:2]); del buf[:2]
                        body = {b'\x00\xff': b'noz0_130_G30-noz0_021_000', b'\x02\xfd': b'\x75'}[c]
                        os.write(self.m, body + bytes([~sum(body) & 0xff]))
                        if c == b'\x02\xfd': self.boot = False; buf.clear()
                continue
            for s, p in P.frames(buf):
                if s != seq: os.write(self.m, P.frame(seq, b'')); continue   # NAK with expected sequence
                seq = (seq + 1) & 15
                mid, q = P.unvlq(p, 0); self.ids.add(mid)
                off, q = P.unvlq(p, q); n, q = P.unvlq(p, q)
                d = self.blob[off:off + n]
                if self.noisy: os.write(self.m, b'\x00\xff\x7e')
                os.write(self.m, P.frame(seq, b'') + P.frame(seq, P.vlq(0) + P.vlq(off) + bytes([len(d)]) + d))


def probe(m, *args):
    r = subprocess.run([sys.argv[1], '-I', str(root / 'tools/k2_toolhead_probe.py'), m.name, *args],
                       capture_output=True, text=True, timeout=60)
    return r.returncode, r.stdout + r.stderr


fails = 0
def check(name, ok, info=''):
    global fails; fails += not ok; print('PASS' if ok else 'FAIL', name, '' if ok else info)


m = Mock(); rc, o = probe(m, 'listen', '--seconds', '1'); check('listen transmits nothing', rc == 0 and not m.rx, o)
m = Mock(); rc, o = probe(m, 'identify', '--expect', str(DICT))
check('identify reads the stock dictionary', rc == 0 and 'IDENTICAL' in o, o)
check('identify sends only message id 1', m.ids == {1}, m.ids)
m = Mock(noisy=True); rc, o = probe(m, 'identify', '--expect', str(DICT)); check('identify survives noise and a wrong sequence', rc == 0, o)
d = json.loads(DICT.read_text()); d['version'] = 'other'
m = Mock(dictionary=d); rc, o = probe(m, 'identify', '--expect', str(DICT)); check('different firmware is reported', rc == 3, o)
m = Mock(boot=True); rc, o = probe(m, 'bootloader'); check('bootloader refused without approval flag', rc == 2 and not m.rx, o)
m = Mock(boot=True); rc, o = probe(m, 'bootloader', '--i-have-lab-approval')
check('bootloader version read', rc == 0 and 'noz0_130' in o, o)
check('bootloader mode sends only 75 and 00 FF', m.rx.replace(b'\x75', b'') == b'\x00\xff', m.rx.hex())
m = Mock(boot=True); rc, o = probe(m, 'start-app', '--i-have-lab-approval'); check('start-app acknowledged', rc == 0, o)
check('start-app never sends the update opcode', b'\x01\xfe' not in m.rx, m.rx.hex())
rc2, o2 = probe(m, 'identify', '--expect', str(DICT)); check('identify works after start-app', rc2 == 0, o2)
sys.exit(1 if fails else 0)
