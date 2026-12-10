"""Run upstream Klipper in batch mode (stock K2 dictionary) and decode extruder steps and output pins. No MCU, no hardware."""
import os, re, shutil, subprocess, tempfile
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DICT = ROOT / 'analysis/firmware_dicts/noz0_130_G30-noz0_021_000.dict.json'
CLK, SPM = 120e6, 200 * 16 / 6.9
# TEST-ONLY pin: which free contact of the real board could be used is unknown (see the report)
ROBOT_IO = '\n[output_pin robot_start]\npin: PA8\nvalue: 0\nshutdown_value: 0\n'

DIR_INVERTED = int(bool(re.search(r'^dir_pin:\s*!', (ROOT / 'klipper_config/k2_toolhead_standalone.cfg').read_text(), re.M)))


def config(work, batch=True, serial=None, extra=''):
    shutil.copy(ROOT / 'klipper_config/k2_toolhead_standalone.cfg', work)
    shutil.copy(ROOT / 'klipper_config/variants/hotend_k2_k2pro_100k.cfg', work / 'hotend_variant.cfg')
    s = '[include k2_toolhead_standalone.cfg]\n' + ROBOT_IO
    if batch: s += (ROOT / 'tests/batch_test_overrides.cfg').read_text()
    if serial: s += f'\n[mcu]\nserial: {serial}\n'
    (work / 'printer.cfg').write_text(s + extra)
    return work / 'printer.cfg'


def decode(text):
    """Absolute time and sign of every extruder step, and every scheduled change of a digital output."""
    so = re.search(r'config_stepper oid=(\d+)', text)[1]
    pins = {m[0]: m[1] for m in re.findall(r'config_digital_out oid=(\d+) pin=(\S+)', text)}
    clock, sign, ts, sg, ev = 0, 1, [], [], []
    for l in text.splitlines():
        if g := re.search(rf'reset_step_clock oid={so} clock=(\d+)', l): clock = int(g[1])
        elif g := re.search(rf'set_next_step_dir oid={so} dir=(\d)', l):
            sign = 1 if int(g[1]) ^ DIR_INVERTED else -1                    # wire level and the '!' of dir_pin, as in stepcompress.c
        elif g := re.search(rf'queue_step oid={so} interval=(\d+) count=(\d+) add=(-?\d+)', l):
            iv, n, add = map(int, g.groups())
            for _ in range(n): clock += iv; ts.append(clock); sg.append(sign); iv += add
        elif g := re.search(r'queue_digital_out oid=(\d+) clock=(\d+) on_ticks=(\d+)', l):
            ev.append((int(g[2]) / CLK, pins[g[1]], int(g[3])))
    return np.array(ts, float) / CLK, np.array(sg, int), ev


def run(gcode, klipper, kpy, want_mm=None, extra=''):
    """want_mm: net filament; batch mode can drop the tail of its output, then the run is repeated."""
    env = {k: v for k, v in os.environ.items() if k != 'PYTHONPATH'}
    for _ in range(10):
        with tempfile.TemporaryDirectory(prefix='k2_fv_') as w:
            w = Path(w); cfg = config(w, extra=extra); (w / 'in.gcode').write_text(gcode)
            subprocess.run([kpy, ROOT / 'tools/klippy_batch_logged.py', klipper, w / 'moves.csv', cfg, '-i', w / 'in.gcode', '-o', w / 'o.serial', '-d', DICT, '-l', w / 'klippy.log'],
                           env=env, check=True, capture_output=True, timeout=120)
            txt = subprocess.run([kpy, klipper / 'klippy/parsedump.py', DICT, w / 'o.serial'], env=env, capture_output=True, text=True).stdout
            ts, sg, ev = decode(txt); m = np.genfromtxt(w / 'moves.csv', delimiter=',', names=True)
            log = (w / 'klippy.log').read_text()
        if want_mm is None or abs(sg.sum() - want_mm * SPM) <= 1.5: return dict(ts=ts, sg=sg, ev=ev, moves=np.atleast_1d(m), log=log)
    raise SystemExit(f'Klipper batch output is incomplete: {sg.sum()} steps, expected {want_mm * SPM:.1f}')
