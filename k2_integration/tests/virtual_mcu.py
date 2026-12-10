"""Real-time VIRTUAL K2 toolhead board on a pseudo-terminal, for tests of unmodified klippy without hardware.

It serves the STOCK firmware dictionary and speaks Klipper's serial protocol (klippy's own msgproto does the coding).
It records every command with its arrival time. It is a test double, NOT the firmware: pins do nothing, steps are only logged.
Modelled: clock, sequence/ack, configuration, thermistor input and its range check, a first-order hotend, emergency stop, one button line.
Firmware rules not executed here are applied to the log afterwards (heater max_duration, src/gpiocmds.c)."""
import json, os, pty, sys, threading, time, tty, zlib

FREQ = 120_000_000


class VirtualMCU:
    def __init__(self, klipper, dict_path, link, start_temp=25.0, speedup=1.0, dir_inverted=1, clock=time.monotonic, ppm=0.0):
        self.dir_inverted, self.now, self.freq = dir_inverted, clock, FREQ * (1 + 1e-6 * ppm)          # ppm: error of the board's crystal
        sys.path.insert(0, os.path.join(klipper, 'klippy'))
        import msgproto
        from extras.thermistor import Thermistor
        raw = open(dict_path, 'rb').read(); self.blob = zlib.compress(raw)
        self.mp = msgproto.MessageParser(); self.mp.process_identify(raw, decompress=False); self.msgproto = msgproto
        self.th = Thermistor(4700.0, 0.0); self.th.setup_coefficients(25, 98633, 220, 377, 320, 73)       # variants/hotend_k2_k2pro_100k.cfg
        self.m, self.s = pty.openpty(); tty.setraw(self.s)
        if os.path.islink(link): os.unlink(link)
        os.symlink(os.ttyname(self.s), link); self.link = link
        self.t0 = self.now() - 5.0; self.seq = 0
        self.level = 0; self.lock = threading.Lock(); self.log = []; self.cfg = {}; self.crc = None; self.adc = None; self.buttons = None
        self.temp = start_temp; self.heater_works = True; self.sensor = 'ok'; self.speedup = speedup; self.pwm = []; self.duty = 0.0; self.cycle = {}
        self.stopped = None; self.stops = []; self.alive = True; self.mute = False; self.temps = []; self.bytes = 0; self.heater_oid = None
        for f in (self.reader, self.physics): threading.Thread(target=f, daemon=True).start()

    # time
    def clock(self, t=None): return int(((self.now() if t is None else t) - self.t0) * self.freq)
    def clock64(self, c32, near=None):
        n = self.clock() if near is None else near
        return n + ((c32 - n + 0x80000000) & 0xffffffff) - 0x80000000
    def to_mono(self, clock): return self.t0 + clock / self.freq

    # link
    def send(self, name, **p):
        msg = self.mp.messages_by_name[name]; cmd = list(msg.encode_by_name(**p))
        with self.lock: self._write(cmd)
    def _write(self, cmd):
        if self.mute: return                                         # cut receive line
        b = [5 + len(cmd), self.seq & 15 | 0x10] + cmd; b += list(self.msgproto.crc16_ccitt(b)) + [0x7e]
        try: os.write(self.m, bytes(b))
        except OSError: pass
    def reader(self):
        buf = bytearray()
        while self.alive:
            try: r = os.read(self.m, 4096)
            except OSError: time.sleep(.01); continue
            now = self.now(); buf += r; self.bytes += len(r)
            while buf:
                n = self.mp.check_packet(buf)
                if n == 0: break
                if n < 0:                                            # noise (for example the stk500 probe at connect): resynchronise
                    k = buf.find(0x7e); del buf[:k + 1 if k >= 0 else len(buf)]; continue
                pkt = bytes(buf[:n]); del buf[:n]
                if pkt[1] & 15 != self.seq & 15:
                    with self.lock: self._write([])
                    continue
                self.seq = (self.seq + 1) & 15
                pos, end, cmds = 2, n - 3, []
                while pos < end:
                    mid, _ = self.mp.msgid_parser.parse(pkt, pos); h = self.mp.messages_by_id[mid]; par, pos = h.parse(pkt, pos); cmds.append((h.name, par))
                for c, par in cmds: self.command(now, c, par)
                with self.lock: self._write([])

    # commands
    def command(self, now, c, p):
        if c == 'identify': d = self.blob[p['offset']:p['offset'] + p['count']]; self.send('identify_response', offset=p['offset'], data=d); return
        if c == 'get_clock': self.send('clock', clock=self.clock(now) & 0xffffffff); return
        if c == 'get_uptime': k = self.clock(now); self.send('uptime', high=k >> 32, clock=k & 0xffffffff); return
        if c == 'get_config': self.send('config', is_config=int(self.crc is not None), crc=self.crc or 0, is_shutdown=int(self.stopped is not None), move_count=500); return
        if c == 'stepper_get_position': self.send('stepper_position', oid=p['oid'], pos=0); return       # only asked at connect
        if c == 'reset':                                             # FIRMWARE_RESTART: forget the configuration and the shutdown
            self.stops.append(self.stopped); self.crc = self.stopped = self.adc = self.buttons = None; self.cfg = {}; self.pwm = []; self.duty = 0.0; self.seq = 0; self.ack = 0; self.log = []; return
        self.log.append((now, c, p))
        if c == 'finalize_config': self.crc = p['crc']
        elif c == 'config_digital_out': self.cfg[p['oid']] = dict(pin=p['pin'], max=p['max_duration'])
        elif c == 'config_stepper': self.cfg[p['oid']] = dict(pin='stepper')
        elif c == 'set_digital_out_pwm_cycle': self.cycle[p['oid']] = p['cycle_ticks']
        elif c == 'queue_digital_out' and self.cfg[p['oid']]['pin'] == 'PB8': self.heater_oid = p['oid']; self.pwm.append((self.to_mono(self.clock64(p['clock'])), p['on_ticks'] / self.cycle[p['oid']], now))
        elif c == 'query_analog_in' and p['sample_count']: self.adc = dict(p, next=self.to_mono(self.clock64(p['clock'])), bad=0)
        elif c == 'buttons_query': self.buttons = p['oid']; self.ack = 0; threading.Timer(1.0, lambda: self.press(self.level)).start()      # raw levels: PA11 low = filament present, PB12 low = no fault. The inputs keep their level over a restart
        elif c == 'emergency_stop' and not self.stopped: self.shutdown('Command request', now)
    def shutdown(self, reason, now=None):
        now = now or self.now(); self.stopped = (now, reason); self.duty = 0.0
        self.send('shutdown', clock=self.clock(now) & 0xffffffff, static_string_id=reason)
    def press(self, state): self.level = state; self.send('buttons_state', oid=self.buttons, ack_count=getattr(self, 'ack', 0), state=bytes([state])); self.ack = (getattr(self, 'ack', 0) + 1) & 255
    def vanish(self): self.alive = False

    # hotend and thermistor
    def physics(self):
        last = self.now()
        while self.alive:
            time.sleep(.01); now = self.now(); dt = (now - last) * self.speedup; last = now
            while self.pwm and self.pwm[0][0] <= now and not self.stopped: self.duty = self.pwm.pop(0)[1]
            u = self.duty if self.heater_works and not self.stopped else 0.0
            self.temp += dt * (6.0 * u - (self.temp - 25.0) / 75.0)  # invented plant: 6 degC/s at full power, 75 s time constant
            self.temps.append((now, self.temp, self.duty))
            a = self.adc
            if a and now >= a['next'] and not self.stopped:
                f = dict(ok=self.th.calc_adc(self.temp), open=1.0, short=0.0)[self.sensor]
                v = int(f * 4095 * a['sample_count']); a['next'] += a['rest_ticks'] / self.freq
                a['bad'] = 0 if a['min_value'] <= v <= a['max_value'] else a['bad'] + 1
                if a['bad'] >= max(1, a['range_check_count']): self.shutdown('noz0 ADC out of range'); continue
                self.send('analog_in_state', oid=a['oid'], next_clock=self.clock(a['next']) & 0xffffffff, value=v)

    # results
    def steps(self, since=0.0):
        """(execution time, arrival time, sign) of each step, host monotonic seconds."""
        oid = next(o for o, c in self.cfg.items() if c['pin'] == 'stepper'); clk, sign, out = 0, 1, []
        for now, c, p in list(self.log):
            if p.get('oid') != oid: continue
            if c == 'reset_step_clock': clk = self.clock64(p['clock'], self.clock(now))
            elif c == 'set_next_step_dir': sign = 1 if p['dir'] ^ self.dir_inverted else -1                    # wire level and the '!' of dir_pin, as in stepcompress.c
            elif c == 'queue_step':
                iv = p['interval']
                for _ in range(p['count']): clk += iv; iv += p['add']; out.append((self.to_mono(clk), now, sign))
        return [x for x in out if x[0] >= since]
    def pin_events(self, pin): return [(self.to_mono(self.clock64(p['clock'], self.clock(now))), now, p['on_ticks']) for now, c, p in list(self.log) if c == 'queue_digital_out' and self.cfg[p['oid']]['pin'] == pin]
