#!/usr/bin/env python3
"""Slicer G-code -> one shared time law -> TCP samples + Klipper virtual X/E program.

The slicer file is read once. One planner gives every move a trapezoidal speed profile; the robot samples and the Klipper
lines are both derived from it, so they cannot disagree about time. Unsupported commands are refused, never skipped silently.
Every command is executed, recorded as "no effect" with a reason, or rejected with a reason: see audit().
Exact stop at corners sharper than 15 degrees; no arcs, no tool change, no temperature wait during the print.

Usage: python3 -m k2_execution.gcode_plan IN.gcode [OUT_DIR] [--pa 0.038]      (joint angles: plan.py)"""
import argparse, json, math, re
from dataclasses import dataclass, field, asdict
from pathlib import Path
import numpy as np

EXECUTED = {'G0', 'G1', 'G4', 'G90', 'G91', 'G92', 'M82', 'M83', 'M104', 'M106', 'M107', 'M109', 'M204', 'M220', 'M221'}
NO_EFFECT = {'G21': 'millimetres are the only unit', 'M73': 'progress display', 'M117': 'display text',
             'M84': 'motors are released by the supervisor after the run', 'T0': 'the only tool'}
REJECTED = {'G2': 'arc: switch off arc fitting in the slicer', 'G3': 'arc: switch off arc fitting in the slicer',
            'G10': 'firmware retraction: let the slicer write the retraction', 'G11': 'firmware retraction: let the slicer write the retraction',
            'G20': 'inches', 'G28': 'homing: Klipper has no axes here and the UR10e knows its position',
            'G29': 'bed probing: not available, the bed plane must be taught to the robot', 'M0': 'pause', 'M1': 'pause', 'M600': 'filament change', 'M601': 'pause',
            'M112': 'emergency stop inside a program', 'M140': 'bed heater: none in this architecture', 'M190': 'bed heater: none in this architecture',
            'M205': 'changes the corner speed of a printer', 'M900': 'pressure advance in Marlin units: set it in the plan instead', 'M572': 'pressure advance: set it in the plan instead'}
FIL_AREA = math.pi * 1.75 ** 2 / 4


@dataclass
class Limits:
    dt: float = 0.010                 # robot / program sampling [s]
    robot_accel: float = 500.0        # TCP, mm/s^2 (planning choice, not a UR datum)
    robot_vmax: float = 100.0         # TCP, mm/s
    bed_centre: tuple = (110.0, 110.0)
    base_at_centre: tuple = (0.0, -700.0, 50.0)                      # same place as the three-layer demo
    # from klipper_config/k2_toolhead_standalone.cfg and klippy/kinematics/extruder.py
    k_accel: float = 3000.0
    k_vmax: float = 300.0
    e_vmax: float = 20.0
    e_accel: float = 3000.0 * 4 * 0.4 ** 2 / FIL_AREA                # default max_extrude_only_accel
    corner_v_e: float = 1.0                                          # default instantaneous_corner_velocity
    max_section: float = 5.0                                         # max_extrude_cross_section


class GcodeError(ValueError):
    pass


@dataclass
class Op:
    kind: str                         # print, travel, lift, lower, wipe, retract, prime, dwell, event
    line: int
    p0: tuple = None
    p1: tuple = None
    de: float = 0.0
    v: float = 0.0                    # requested speed, mm/s (path, or filament for E-only)
    text: str = ''
    T: float = 0.0
    a: float = 500.0                  # path acceleration, mm/s^2
    feature: str = ''                 # slicer feature (;TYPE:), for the analysis only
    layer: int = 0
    prof: tuple = field(default=None, repr=False)                    # v0, vc, v1


def command(raw):
    """(command, parameter text) of one line, or None for an empty or comment line."""
    s = raw.split(';')[0].strip().upper()
    m = re.match(r'([GMT])0*(\d+(?:\.\d+)?)\s*(.*)$', s)
    return None if not s else (m[1] + m[2], m[3]) if m else (s.split()[0], s)


def verdict(c, par):
    """How a command is treated: (class, reason)."""
    if c in ('M140', 'M190') and re.search(r'[SR]0*(\.0*)?$', par): return 'no effect', 'bed heater off: there is none'
    if c in EXECUTED: return 'executed', ''
    if c in NO_EFFECT: return 'no effect', NO_EFFECT[c]
    return 'rejected', REJECTED.get(c, 'unknown command: its effect on motion, extrusion or safety cannot be judged')


def audit(text):
    """Every distinct command of a file with its treatment; nothing is dropped silently."""
    out = {}
    for n, raw in enumerate(text.splitlines(), 1):
        if not (k := command(raw)): continue
        v, why = verdict(*k); r = out.setdefault((k[0], v), dict(command=k[0], treatment=v, reason=why, count=0, first_line=n)); r['count'] += 1
    return sorted(out.values(), key=lambda r: (r['treatment'], r['command']))


def parse(text, L=Limits()):
    """G-code semantics as Klipper's gcode_move.py: base position, M82/M83 under G90/G91, G92, M220, M221."""
    last, base = np.zeros(4), np.zeros(4)
    absxyz, abse, speed, sf, ef = True, True, 25.0, 1.0, 1.0
    prepare, ops, finish = [], [], []
    known_xyz = [False] * 3; accel, feature = L.robot_accel, ''
    if bad := [r for r in audit(text) if r['treatment'] == 'rejected']:
        raise GcodeError('not supported: ' + '; '.join(f"{r['command']} (line {r['first_line']}, {r['count']}x): {r['reason']}" for r in bad))
    for n, raw in enumerate(text.splitlines(), 1):
        if raw.startswith(';TYPE:'): feature = raw[6:].strip()
        if not (k := command(raw)): continue
        c, rest = k; s = f'{c} {rest}'.strip()
        if verdict(c, rest)[0] == 'no effect': continue
        par = {w[0]: w[1:] for w in rest.split()}
        try:
            par = {k: float(v) for k, v in par.items()}
        except ValueError:
            raise GcodeError(f'line {n}: bad number in "{raw}"')
        moved = any(o.kind != 'event' for o in ops)
        if c in ('G0', 'G1'):
            new = last.copy()
            for i, a in enumerate('XYZE'):
                if a in par:
                    v = par[a] * (ef if a == 'E' else 1)
                    absolute = absxyz and (abse or a != 'E')
                    new[i] = v + base[i] if absolute else last[i] + v
            if 'F' in par:
                if par['F'] <= 0: raise GcodeError(f'line {n}: F must be positive')
                speed = par['F'] / 60 * sf
            d, de = new[:3] - last[:3], float(new[3] - last[3])
            if not all(known_xyz):                                   # position is unknown until X, Y and Z were given once
                known_xyz = [k or a in par for k, a in zip(known_xyz, 'XYZ')]
                if de: raise GcodeError(f'line {n}: extrusion before the position is known')
                last = new
                continue
            dist = float(np.linalg.norm(d))
            if dist > 1e-9:
                if de > 0:
                    if de / dist * FIL_AREA > L.max_section: raise GcodeError(f'line {n}: bead section above max_extrude_cross_section')
                    kind = 'print'
                elif de < 0: kind = 'wipe'
                else: kind = 'lift' if d[2] > 0 and not d[:2].any() else 'lower' if d[2] < 0 and not d[:2].any() else 'travel'
                ops.append(Op(kind, n, tuple(last[:3]), tuple(new[:3]), de, speed, a=accel, feature=feature))
            elif de:
                ops.append(Op('prime' if de > 0 else 'retract', n, tuple(last[:3]), tuple(last[:3]), de, speed, feature=feature))
            last = new
        elif c == 'G4':
            ops.append(Op('dwell', n, tuple(last[:3]), tuple(last[:3]), T=par['P'] / 1000 if 'P' in par else par.get('S', 0.0)))
        elif c == 'G90': absxyz = True
        elif c == 'G91': absxyz = False
        elif c == 'M82': abse = True
        elif c == 'M83': abse = False
        elif c == 'G92':
            for i, a in enumerate('XYZE'):
                if a in par: base[i] = last[i] - par[a] * (ef if a == 'E' else 1)
            if not par: base = last.copy()
        elif c == 'M220':
            speed, sf = speed / sf * par.get('S', 100.0) / 100, par.get('S', 100.0) / 100
        elif c == 'M221':
            new = par.get('S', 100.0) / 100
            base[3] = last[3] - (last[3] - base[3]) / ef * new; ef = new
        elif c in ('M104', 'M109'):
            if c == 'M109' and moved:
                raise GcodeError(f'line {n}: temperature wait after motion has started: split the program here')
            (finish if moved and not par.get('S') else ops if moved else prepare).append(s if not moved or not par.get('S') else Op('event', n, text=s))
        elif c in ('M106', 'M107'): ops.append(Op('event', n, text=s))
        elif c == 'M204':                                            # as Klipper: S, or the smaller of P and T; never above our own limit
            v = par.get('S') or min(par.get('P', 0), par.get('T', 0))
            if v <= 0: raise GcodeError(f'line {n}: M204 without a usable acceleration')
            accel = min(L.robot_accel, v)
    if any(o.kind not in ('event', 'dwell') for o in ops) is False: raise GcodeError('no motion')
    z = sorted({round(o.p1[2], 4) for o in ops if o.kind == 'print'}); i = 0
    for o in ops:
        if o.kind == 'print': i = z.index(round(o.p1[2], 4))
        o.layer = i
    return prepare, ops, finish


def plan(ops, L=Limits()):
    """Trapezoid per move with look-ahead. Corners: full stop if the direction change needs more than one sample at robot_accel."""
    mv = [o for o in ops if o.kind != 'event']
    for o in mv:
        if o.kind in ('prime', 'retract'):                           # same arithmetic as Klipper's extrude-only move
            d, v = abs(o.de), min(o.v, L.e_vmax)
            o.v = v
            o.T = d / v + v / L.e_accel if d >= v * v / L.e_accel else 2 * math.sqrt(d / L.e_accel)
    kin = [o if o.kind in ('print', 'travel', 'lift', 'lower', 'wipe') else None for o in mv]
    vj = [0.0] * (len(mv) + 1)
    u = [None if o is None else (np.subtract(o.p1, o.p0) / math.dist(o.p0, o.p1)) for o in kin]
    vc, ac = [0.0] * len(mv), [o.a for o in mv]
    for i, o in enumerate(kin):
        if o is None: continue
        vc[i] = min(o.v, L.robot_vmax, L.k_vmax)
        if o.de < 0:                                                 # Klipper limits a retracting move by its filament speed
            vc[i] = min(vc[i], 0.9 * L.e_vmax * math.dist(o.p0, o.p1) / -o.de)          # 10 % margin for the ramp compensation in compile_xe
        if i and kin[i - 1] is not None:
            dv = float(np.linalg.norm(u[i] - u[i - 1]))
            v = min(vc[i], vc[i - 1], min(ac[i], ac[i - 1]) * L.dt / dv if dv > 1e-9 else 1e9)
            vj[i] = v if dv < 2 * math.sin(math.radians(15)) else 0.0
    for i in range(1, len(mv)):
        if kin[i - 1] is not None: vj[i] = min(vj[i], math.sqrt(vj[i - 1] ** 2 + 2 * ac[i - 1] * math.dist(kin[i - 1].p0, kin[i - 1].p1)))
    for i in range(len(mv) - 1, -1, -1):
        if kin[i] is not None: vj[i] = min(vj[i], math.sqrt(vj[i + 1] ** 2 + 2 * ac[i] * math.dist(kin[i].p0, kin[i].p1)))
    for i, o in enumerate(kin):
        if o is None: continue
        d, a = math.dist(o.p0, o.p1), o.a
        v = min(vc[i], math.sqrt((2 * a * d + vj[i] ** 2 + vj[i + 1] ** 2) / 2))
        o.prof = (vj[i], v, vj[i + 1])
        o.T = (v - vj[i]) / a + (v - vj[i + 1]) / a + (d - (2 * v * v - vj[i] ** 2 - vj[i + 1] ** 2) / (2 * a)) / v
    return ops


def sample(ops, L=Limits()):
    """Time samples of the shared plan. Interval i-1..i carries mode[i], de[i], op[i]. Move ends are always samples."""
    T, X, M, E, O, V = [0.0], [None], ['start'], [0.0], [-1], [0.0]
    for k, o in enumerate(ops):
        if o.kind == 'event': continue
        if X[0] is None: X[0] = o.p0
        t0 = T[-1]
        if o.prof is None:
            n = max(1, math.ceil(o.T / L.dt - 1e-9))
            frac = np.linspace(0, 1, n + 1)[1:]
            if o.kind == 'dwell': ef = frac * 0
            else:                                                    # filament position inside the extrude-only trapezoid
                d, a = abs(o.de), L.e_accel; v = min(o.v, math.sqrt(a * d)); ta = v / a; t = frac * o.T
                ef = np.where(t < ta, a * t * t / 2, np.where(t < o.T - ta, v * (t - ta / 2), d - a * (o.T - t) ** 2 / 2)) / d
            P = np.repeat([o.p0], n, axis=0); sp = np.zeros(n)
        else:
            n = max(1, math.ceil(o.T / L.dt - 1e-9)); t = np.linspace(0, o.T, n + 1)[1:]
            v0, v, v1 = o.prof; a = o.a; d = math.dist(o.p0, o.p1); ta, td = (v - v0) / a, (v - v1) / a
            s = np.where(t < ta, v0 * t + a * t * t / 2, np.where(t < o.T - td, (v0 + v) / 2 * ta + v * (t - ta), d - v1 * (o.T - t) - a * (o.T - t) ** 2 / 2))
            ef = np.clip(s / d, 0, 1); ef[-1] = 1.0
            sp = np.where(t < ta, v0 + a * t, np.where(t < o.T - td, v, v1 + a * (o.T - t)))
            P = np.array(o.p0) + ef[:, None] * np.subtract(o.p1, o.p0)
        T += list(t0 + np.linspace(0, o.T, n + 1)[1:]); X += list(P); M += [o.kind] * n; E += list(np.diff(np.r_[0, ef]) * o.de); O += [k] * n; V += list(sp)
    return dict(t=np.array(T), xyz=np.array(X, float), mode=np.array(M), de=np.array(E), op=np.array(O), v=np.array(V))


def to_base(xyz, L=Limits()):
    return xyz - np.array([*L.bed_centre, 0.0]) + np.array(L.base_at_centre)


def compile_xe(ops, S, L=Limits(), compensate=True, timed=False):
    """One G1 X E F per moving sample. F is corrected so that Klipper's own ramps end every interval on time.
    timed: also return the plan time at which each line ends."""
    ds = np.r_[0, np.linalg.norm(np.diff(S['xyz'], axis=0), axis=1)]; dt = np.r_[1, np.diff(S['t'])]
    moving = ds > 1e-9
    want = np.where(moving, ds / dt, 0.0); v = want.copy()
    r = np.where(moving, S['de'] / np.where(moving, ds, 1), 0.0)
    nxt = lambda a: np.r_[a[1:], 0.0]                                                                             # noqa: E731
    prv = lambda a: np.r_[0.0, a[:-1]]                                                                            # noqa: E731
    acc = np.where(r < 0, np.minimum(L.k_accel, L.e_accel / np.maximum(np.abs(r), 1e-9)), L.k_accel)                # extruder.py check_move: slower ramps while retracting
    if compensate:
        lim = np.where(r != prv(r), L.corner_v_e / np.maximum(np.abs(r - prv(r)), 1e-12), 1e9)                    # extruder junction rule
        for _ in range(60):
            js = np.minimum(np.minimum(prv(v), v), lim) * (moving & np.r_[False, moving[:-1]])
            lost = ((v - js) ** 2 + (v - nxt(js)) ** 2) / (2 * acc)
            v = np.where(moving, (ds + lost) / dt, 0.0)
        if np.any(lost[moving] > ds[moving]): raise GcodeError('a sample is too short for Klipper acceleration')
    out, at, x, k = [], [], 0.0, -1
    for i in range(1, len(S['t'])):
        new = S['op'][i] != S['op'][i - 1]
        if new:
            out += [o.text for o in ops[k + 1:S['op'][i]] if o.kind == 'event']; k = S['op'][i]; o = ops[k]
            out.append(f'; line {o.line} {o.kind} t={S["t"][i - 1]:.6f}')
            if o.kind == 'dwell': out.append(f'G4 P{1000 * o.T:.6f}')
            elif o.kind in ('prime', 'retract'): out.append(f'G1 E{o.de:.9f} F{60 * o.v:.6f}')
            at += [S['t'][i - 1]] * (len(out) - len(at))
            if o.prof is None: at[-1] = S['t'][i - 1] + o.T
        if moving[i]:
            x += ds[i]; out.append(f'G1 X{x:.9f}' + (f' E{S["de"][i]:.9f}' if S['de'][i] else '') + f' F{60 * v[i]:.6f}'); at.append(S['t'][i])
    out += [o.text for o in ops[k + 1:] if o.kind == 'event']; at += [S['t'][-1]] * (len(out) - len(at))
    return (out, np.array(at)) if timed else out


LEAD_S = 1.0


def program(prepare, body, finish, pa=0.0, trigger=True):
    """prepare: before the robot is armed. run: pin edge, fixed lead, motion. The edge and the motion share Klipper print time."""
    pre = [*prepare, 'G21', 'G90', 'M83', f'SET_PRESSURE_ADVANCE ADVANCE={pa:g}', 'G92 X0 E0']
    run = (['SET_PIN PIN=robot_start VALUE=1'] if trigger else []) + [f'G4 P{1000 * LEAD_S:g}', *body, 'M400'] + (['SET_PIN PIN=robot_start VALUE=0'] if trigger else []) + finish
    return pre, run


def build(text, L=Limits(), pa=0.0, compensate=True):
    prepare, ops, finish = parse(text, L)
    S = sample(plan(ops, L), L)
    pre, run = program(prepare, compile_xe(ops, S, L, compensate), finish, pa)
    return ops, S, pre, run


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('gcode', type=Path); ap.add_argument('out', type=Path, nargs='?'); ap.add_argument('--pa', type=float, default=0.0)
    a = ap.parse_args(); L = Limits(); txt = a.gcode.read_text()
    for r in audit(txt): print(f"{r['command']:6s}{r['count']:6d}x  {r['treatment']:10s} {r['reason']}")
    ops, S, pre, run = build(txt, L, a.pa)
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)
        (a.out / 'prepare.gcode').write_text('\n'.join(pre) + '\n'); (a.out / 'run.gcode').write_text('\n'.join(run) + '\n')
        np.savez_compressed(a.out / 'tcp_samples.npz', time_s=S['t'], plan_xyz_mm=to_base(S['xyz'], L), mode=S['mode'], de_mm=S['de'])
        (a.out / 'moves.json').write_text(json.dumps([asdict(o) for o in ops], indent=0) + '\n')
    print(f"{len(ops)} operations, {len(S['t'])} samples, {S['t'][-1]:.3f} s, net filament {S['de'].sum():.5f} mm")
