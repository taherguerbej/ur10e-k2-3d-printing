#!/usr/bin/env python3
"""First-contact diagnostics for the K2 toolhead MCU. Cannot move, heat or flash anything.

  listen      (default) transmits NOTHING, prints received bytes for a few seconds
  identify    sends only Klipper's "identify" request (message id 1) and reads the firmware
              data dictionary: version, MCU, baud, command table. No configuration is sent.
  bootloader  handshake and version request of Creality's serial bootloader (0x75, 00 FF)
  start-app   the same, then "start application" (02 FD)

The bootloader bytes come from a STATIC reading of Creality's mcu_util (2026-12-10). They have
never been tried on a board. The firmware-update opcode is deliberately absent from this file.
bootloader / start-app also need --i-have-lab-approval.

Tested only against tests/mock_toolhead.py. Use on hardware only after validation stage 2.
"""
import argparse, json, sys, time, zlib

SYNC = 0x7E


def crc16(buf):
    crc = 0xffff
    for d in buf:
        d ^= crc & 0xff; d ^= (d & 0x0f) << 4
        crc = ((d << 8) | (crc >> 8)) ^ (d >> 4) ^ (d << 3)
    return bytes([crc >> 8 & 0xff, crc & 0xff])


def vlq(v):
    out = [v & 0x7f]; v >>= 7
    while v: out.insert(0, (v & 0x7f) | 0x80); v >>= 7
    if out[0] & 0x60 == 0x60: out.insert(0, 0x80)      # keep the value positive
    return bytes(out)


def unvlq(b, p):
    c = b[p]; p += 1; v = c & 0x7f
    if c & 0x60 == 0x60: v |= -0x20
    while c & 0x80:
        c = b[p]; p += 1; v = (v << 7) | (c & 0x7f)
    return v, p


def frame(seq, payload):
    h = bytes([len(payload) + 5, 0x10 | (seq & 0x0f)]) + payload
    return h + crc16(h) + bytes([SYNC])


def frames(buf):
    """Yield (seq, payload) of valid frames and remove them from buf."""
    while len(buf) >= 5:
        n = buf[0]
        if n < 5 or n > 64 or (len(buf) > 1 and buf[1] & 0xf0 != 0x10): del buf[0]; continue
        if len(buf) < n: return
        f = bytes(buf[:n])
        if f[-1] != SYNC or crc16(f[:-3]) != f[-3:-1]: del buf[0]; continue
        del buf[:n]
        yield f[1] & 0x0f, f[2:-3]


def identify(port, timeout):
    data, seq, buf, end = b'', 0, bytearray(), time.monotonic() + timeout
    while time.monotonic() < end:
        port.write(frame(seq, vlq(1) + vlq(len(data)) + vlq(40)))
        wait = time.monotonic() + .25
        got = None
        while time.monotonic() < wait and got is None:
            buf += port.read(256)
            for s, p in frames(buf):
                seq = s                               # the MCU states the sequence it expects next
                if not p: continue
                mid, q = unvlq(p, 0)
                if mid != 0: continue
                off, q = unvlq(p, q); n = p[q]
                if off == len(data): got = p[q + 1:q + 1 + n]
        if got is None: continue
        if not got: return json.loads(zlib.decompress(data))
        data += got; end = time.monotonic() + timeout
    return None


def handshake(port):
    for _ in range(50):
        port.write(b'\x75'); r = port.read(1)
        if r == b'\x75': time.sleep(.1); port.reset_input_buffer(); return True
    return False


def checked(port, n):
    r = port.read(n + 1)
    return r[:n] if len(r) == n + 1 and (~sum(r[:n])) & 0xff == r[n] else None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('port'); ap.add_argument('mode', nargs='?', default='listen',
                                             choices=('listen', 'identify', 'bootloader', 'start-app'))
    ap.add_argument('--baud', type=int, help='default 230400 (application) or 115200 (bootloader)')
    ap.add_argument('--seconds', type=float, default=5)
    ap.add_argument('--expect', help='data dictionary JSON to compare with')
    ap.add_argument('--save', help='write the dictionary that was read to this file')
    ap.add_argument('--i-have-lab-approval', action='store_true')
    a = ap.parse_args()
    boot = a.mode in ('bootloader', 'start-app')
    if boot and not a.i_have_lab_approval:
        ap.error('bootloader traffic needs --i-have-lab-approval')
    import serial
    # DTR/RTS low: some adapters wire them to reset or boot pins
    port = serial.Serial(None, a.baud or (115200 if boot else 230400), timeout=.1, exclusive=True)
    port.dtr = port.rts = False; port.port = a.port; port.open()
    if a.mode == 'listen':
        end, n = time.monotonic() + a.seconds, 0
        while time.monotonic() < end:
            r = port.read(256); n += len(r)
            if r: print('%8.3f  %s' % (a.seconds - end + time.monotonic(), r.hex(' ')))
        print('listen: %d byte(s) received, 0 transmitted' % n); return 0
    if a.mode == 'identify':
        d = identify(port, a.seconds)
        if d is None:
            print('identify: no valid answer. Check wiring, levels, baud, or the board is in its bootloader.'); return 2
        c = d.get('config', {})
        print('version    ', d.get('version')); print('MCU        ', c.get('MCU'), ' clock', c.get('CLOCK_FREQ'),
              ' baud', c.get('SERIAL_BAUD'), ' initial pins', c.get('INITIAL_PINS'))
        if a.save: open(a.save, 'w').write(json.dumps(d, indent=1, sort_keys=True))
        if a.expect:
            e = json.load(open(a.expect))
            same = all(d.get(k) == e.get(k) for k in ('version', 'commands', 'responses', 'config'))
            print('dictionary ', 'IDENTICAL to ' + a.expect if same else 'DIFFERENT from ' + a.expect + ': stop and review')
            return 0 if same else 3
        return 0
    if not handshake(port): print('bootloader: no handshake'); return 2
    print('bootloader: handshake ok')
    port.timeout = 1; port.write(b'\x00\xff'); v = checked(port, 25)
    print('bootloader version:', v.decode('ascii', 'replace') if v else 'invalid or no reply')
    if v is None: return 2
    if a.mode == 'start-app':
        port.write(b'\x02\xfd'); ok = checked(port, 1) == b'\x75'
        print('start application:', 'acknowledged' if ok else 'NOT acknowledged'); return 0 if ok else 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
