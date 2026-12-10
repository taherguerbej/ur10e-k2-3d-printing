"""Shared library of the K2 toolhead CAD project: parameters, feature interpreter, component models, assembly trees.

Units mm and g. Frame K and frame tool0 are defined in parameters/dimensions.yaml. Custom parts come from
parameters/custom_parts.yaml; Creality components are modelled here as outer shapes plus the interfaces that matter.
Gear teeth, connector details and everything inside the extruder are NOT known: plain labelled solids stand for them.
"""
import ast
import math
import operator
import os

import cadquery as cq
import numpy as np
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WS = os.path.abspath(os.path.join(ROOT, '..', '..'))
PAR = os.path.join(ROOT, 'parameters')
CONFIGS = {'axial': ('bracket_axial_bridge', 'UR10e_K2_Axial_Bridge', 'A1 axial bridge'),
           'lbracket': ('bracket_l', 'UR10e_K2_L_Bracket', 'A2 L-bracket'),
           'offset': ('bracket_offset', 'UR10e_K2_Offset', 'A3 offset backplate')}


# ------------------------------------------------------------------ parameters and expressions
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
_FUN = {'COSD': lambda a: math.cos(math.radians(a)), 'SIND': lambda a: math.sin(math.radians(a)), 'SQRT': math.sqrt,
        'MIN': min, 'MAX': max}


def ev(e, v):
    """Evaluate an arithmetic expression on the variables v. The VBA macros implement the same small grammar."""
    if isinstance(e, (int, float)):
        return float(e)

    def go(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return float(n.value)
        if isinstance(n, ast.Name):
            return v[n.id]
        if isinstance(n, ast.BinOp):
            return _OPS[type(n.op)](go(n.left), go(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -go(n.operand)
        if isinstance(n, ast.Call) and n.func.id in _FUN:
            return _FUN[n.func.id](*[go(a) for a in n.args])
        raise ValueError(f'unsupported expression: {e}')
    try:
        return go(ast.parse(str(e), mode='eval').body)
    except KeyError as k:
        raise SystemExit(f'unknown parameter {k} in expression "{e}"')


def flatten(name, value):
    if isinstance(value, list):
        out = {}
        for i, x in enumerate(value, 1):
            out.update(flatten(f'{name}_{i}', x))
        return out
    return {name: float(value)}


class Params:
    """p.v = flat dict of numbers (dimensions, then derived); p.raw = dimensions.yaml; p.mass, p.mat, p.parts."""

    def __init__(self, overrides=()):
        load = lambda f: yaml.safe_load(open(os.path.join(PAR, f)))          # noqa: E731
        self.raw, self.mat, self.custom = load('dimensions.yaml'), load('materials.yaml'), load('custom_parts.yaml')
        self.overrides = {}
        for kv in overrides:
            k, x = kv.split('=', 1)
            tgt = self.raw['masses' if k.startswith('mass.') else 'dimensions']
            k = k.replace('mass.', '')
            if k not in tgt:
                raise SystemExit(f'unknown parameter {k}')
            tgt[k]['value'] = yaml.safe_load(x)
            self.overrides[k] = tgt[k]['value']
        self.base = {}
        for k, d in self.raw['dimensions'].items():
            self.base.update(flatten(k, d['value']))
        self.v = dict(self.base)
        for k, e in self.custom['derived'].items():
            self.v[k] = ev(e, self.v)
        self.mass = {k: float(d['value']) for k, d in self.raw['masses'].items()}
        self.parts = self.custom['parts']

    def __getattr__(self, k):
        try:
            return self.__dict__['v'][k]
        except KeyError:
            raise AttributeError(k)

    def holes(self):
        return [(-self.v[f'pcb_holes_{i}_1'], -self.v[f'pcb_holes_{i}_2']) for i in (1, 2, 3, 4)]      # frame E (x, z)

    def density(self, mat):
        return self.mat[mat]['density_g_cm3'] / 1000


# ------------------------------------------------------------------ primitives
def box(x0, x1, y0, y1, z0, z1):
    x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1)); z0, z1 = sorted((z0, z1))
    return cq.Workplane('XY').box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def cyl(axis, a, b, p0, p1, d):
    p0, p1 = sorted((p0, p1))
    o = {'x': (p0, a, b), 'y': (a, p0, b), 'z': (a, b, p0)}[axis]
    n = {'x': (1, 0, 0), 'y': (0, 1, 0), 'z': (0, 0, 1)}[axis]
    return cq.Workplane(cq.Plane(origin=o, normal=n)).circle(d / 2).extrude(p1 - p0)


def poly(axis, p0, p1, pts):
    p0, p1 = sorted((p0, p1))
    pl = {'x': cq.Plane(origin=(p0, 0, 0), xDir=(0, 1, 0), normal=(1, 0, 0)), 'z': cq.Plane(origin=(0, 0, p0)),
          'y': cq.Plane(origin=(0, p1, 0), xDir=(1, 0, 0), normal=(0, -1, 0))}[axis]
    return cq.Workplane(pl).polyline(pts).close().extrude(p1 - p0)


def comp(shapes):
    s = []
    for w in shapes:
        for x in w.vals():
            s += x.Solids()
    return cq.Workplane(obj=cq.Compound.makeCompound(s))


def screw(p, direction, length, d=3.0, head=(5.5, 3.0)):
    """Cap screw without thread or socket. p = underside of the head, direction = insertion direction."""
    n = np.asarray(direction, float)
    sh = cq.Workplane(cq.Plane(origin=tuple(p), normal=tuple(n))).circle(d / 2 - 0.05).extrude(length)
    hd = cq.Workplane(cq.Plane(origin=tuple(p), normal=tuple(-n))).circle(head[0] / 2).extrude(head[1])
    return hd.union(sh)


def nut(p, direction, af=5.5, h=2.4, d=3.0):
    n = cq.Workplane(cq.Plane(origin=tuple(p), normal=tuple(np.asarray(direction, float)))).polygon(6, af / math.cos(math.pi / 6)).extrude(h)
    return n.cut(cq.Workplane(cq.Plane(origin=tuple(p), normal=tuple(np.asarray(direction, float)))).circle(d / 2).extrude(h))


BEND = {}


def pipe(pts, d, r):
    """Round tube along a polyline whose corners are arcs of radius r (one value, or one per corner). A radius that does
    not fit between its neighbours is reduced; BEND keeps the smallest radius by tube diameter for the validation."""
    p = [np.array(q, float) for q in pts]
    r = [r] * (len(p) - 2) if np.isscalar(r) else list(r)
    V = lambda q: cq.Vector(*map(float, q))                        # noqa: E731
    edges, last, used = [], p[0], 0.0
    for i in range(1, len(p) - 1):
        u, v = p[i] - p[i - 1], p[i + 1] - p[i]
        lu, lv = np.linalg.norm(u), np.linalg.norm(v); u, v = u / lu, v / lv
        a = math.acos(max(-1, min(1, u @ v))); t = r[i - 1] * math.tan(a / 2)
        room = min(lu - used, lv * (1 if i == len(p) - 2 else .5 if t > lv else 1))
        if t > room:
            t = .98 * room; r[i - 1] = t / math.tan(a / 2)
        q0, q1 = p[i] - u * t, p[i] + v * t
        n = (v - u) / np.linalg.norm(v - u)
        m = p[i] + n * (r[i - 1] / math.cos(a / 2) - r[i - 1])
        if np.linalg.norm(q0 - last) > 1e-6:
            edges.append(cq.Edge.makeLine(V(last), V(q0)))
        edges.append(cq.Edge.makeThreePointArc(V(q0), V(m), V(q1)))
        last, used = q1, t
    edges.append(cq.Edge.makeLine(V(last), V(p[-1])))
    BEND[d] = min(r)
    u = p[1] - p[0]
    return cq.Workplane(cq.Plane(origin=tuple(p[0]), normal=tuple(u))).circle(d / 2).sweep(cq.Workplane(obj=cq.Wire.assembleEdges(edges)))


# ------------------------------------------------------------------ custom parts: the feature interpreter
def eval_features(P, name):
    """Feature list with numbers: [name, op, shape, axis or None, values or points]."""
    out = []
    for f in P.parts[name]['features']:
        n, op, shape, r = f[0], f[1], f[2], f[3:]
        if shape == 'box':
            out.append((n, op, shape, None, [ev(e, P.v) for e in r]))
        elif shape in ('cyl', 'edge'):
            out.append((n, op, shape, r[0], [ev(e, P.v) for e in r[1:]]))
        elif shape == 'poly':
            out.append((n, op, shape, r[0], [ev(r[1], P.v), ev(r[2], P.v), [[ev(a, P.v), ev(b, P.v)] for a, b in r[3]]]))
        else:
            raise SystemExit(f'{name}: unknown shape {shape}')
    return out


def build_custom(P, name):
    s = None
    for n, op, shape, ax, r in eval_features(P, name):
        if op == 'fillet':
            a, b, p, rad = r
            q = {'x': (p, a, b), 'y': (a, p, b), 'z': (a, b, p)}[ax]
            e = min(s.edges('|' + ax.upper()).vals(), key=lambda k: k.distance(cq.Vertex.makeVertex(*q)))
            if e.distance(cq.Vertex.makeVertex(*q)) > 0.05:
                raise SystemExit(f'{name}/{n}: no {ax} edge at {q}')
            s = cq.Workplane(obj=s.val().fillet(rad, [e]))
            continue
        t = box(*r) if shape == 'box' else cyl(ax, *r) if shape == 'cyl' else poly(ax, r[0], r[1], r[2])
        s = t if s is None else (s.union(t) if op == 'add' else s.cut(t))
    return s


# ------------------------------------------------------------------ colours and the Part record
BLACK, DARK, STEEL = (0.17, 0.17, 0.19), (0.33, 0.34, 0.37), (0.72, 0.73, 0.76)
BLUE, TEAL, GOLD = (0.14, 0.49, 0.87), (0.10, 0.62, 0.56), (0.85, 0.65, 0.20)
GREEN, ORANGE, PURPLE = (0.10, 0.42, 0.22), (0.95, 0.45, 0.19), (0.60, 0.35, 0.80)
CREAM, RED, SKY, WHITE = (0.93, 0.90, 0.78), (0.82, 0.20, 0.18), (0.55, 0.70, 0.90), (0.95, 0.95, 0.97)


class Part:
    """One component: shape in its own frame, colour, explode vector, mass, reference, evidence class."""

    def __init__(self, name, shape, color, label, explode=(0, 0, 0), kind='creality', mass=None, ref='', status='estimated'):
        self.name, self.shape, self.color, self.label, self.explode = name, shape, color, label, explode
        self.kind, self.mass, self.ref, self.status = kind, mass, ref, status


def custom_part(P, name, color, explode):
    d = P.parts[name]
    s = build_custom(P, name)
    return Part(name, s, color, d['title'], explode, 'custom', s.val().Volume() * P.density(d['material']), 'own design', 'design')


# ------------------------------------------------------------------ Creality components (frame K, boards in frame E)
def extrusion_parts(P):
    L = []
    W, yF, yR = P.extruder_width, P.extruder_front_y, P.ext_rear_y
    zT, zB, mx, mz = P.extruder_top_z, P.extruder_bottom_z, P.motor_axis_x, P.motor_axis_z
    ears = [(P.ear1_x, P.ear1_z), (P.ear2_x, P.ear2_z)]
    ys = -3.5                                                     # parting plane = filament gripping plane is y = 0
    yb0, yb1 = P.motor_rear_y, P.motor_rear_y + P.motor_encoder_l
    m = cyl('y', mx, mz, yb1, yR, P.motor_body_d)
    for ex, ez in ears:
        v = np.array([ex - mx, ez - mz]); u = v / np.hypot(*v); n = np.array([-u[1], u[0]])
        c, r = np.array([mx, mz]), P.motor_body_d / 2 - 2
        t = [c + n * 8 + u * r, np.array([ex, ez]) + n * 2.25, np.array([ex, ez]) - n * 2.25, c - n * 8 + u * r]
        m = m.union(cyl('y', ex, ez, yR - P.motor_ear_t, yR, 4.5)).union(poly('y', yR - P.motor_ear_t, yR, [tuple(map(float, q)) for q in t]))
    m = m.union(cyl('y', mx, mz, yR, yR + P.motor_boss_h, P.motor_boss_d)).union(cyl('y', mx, mz, yR, yR + P.motor_shaft_l, P.motor_shaft_d))
    for ex, ez in ears:
        m = m.cut(cyl('y', ex, ez, yR - 5, yR + 1, 3.0))
    L.append(Part('motor_4004100081', m, DARK, 'Closed-loop E-motor 4004100081', (0, -70, 0), mass=P.mass['motor'], ref='4004100081', status='recovered_cad'))
    L.append(Part('motor_encoder_board_concept', cyl('y', mx, mz, yb0, yb1, P.motor_body_d - 4), GREEN, 'Encoder/driver board of the motor', (0, -70, 0), mass=0, ref='4004100081', status='unknown'))
    yg0, yg1 = -P.gear_hob_l / 2 - (P.gear_l - P.gear_hob_l), -P.gear_hob_l / 2        # toothed ring behind, hob on the filament
    yp0 = yR + P.motor_boss_h + .4
    dr, dh = 2 * P.gear_x - .06, 2 * P.gear_x - 1.4             # pitch cylinders of the two meshing rings; hobs leave 1.4 mm for the filament
    pin = cyl('y', mx, mz, yp0, yp0 + P.pinion_l, P.pinion_d - .05).cut(cyl('y', mx, mz, yR, yF + 9, P.motor_shaft_d))
    L.append(Part('motor_pinion_concept', pin, STEEL, 'Helical pinion (teeth not modelled)', (0, -46, 0), mass=0, ref='4004100081', status='estimated'))

    yr0, yr1 = yR + P.motor_boss_h + .6, yg0 - .5                 # reduction stage: behind the rings, size unknown

    def hollow(s):
        for sx in (-1, 1):
            s = s.cut(cyl('y', sx * P.gear_x, P.gear_z, yg0 - .3, P.gear_hob_l / 2 + .3, P.gear_d + .6))
        s = s.cut(cyl('y', P.reduction_x, P.reduction_z, yr0 - .2, yr1 + .2, P.reduction_d + .6))
        s = s.cut(cyl('z', 0, 0, zT - 1, zB + 1, 4.8)).cut(cyl('y', mx, mz, yR - 1, yR + P.motor_boss_h + .5, P.motor_boss_d + .6))
        s = s.cut(cyl('y', mx, mz, yR - 1, yp0 + P.pinion_l + .5, P.pinion_d + 1)).cut(cyl('y', mx, mz, yR - 1, yR + P.motor_shaft_l + .5, P.motor_shaft_d + .6))
        s = s.cut(cyl('z', 0, 0, zT - .01, zT + 4.2, P.fitting_d + .4))
        for ex, ez in ears:
            s = s.cut(cyl('y', ex, ez, yR - 1, yF + 1, 3.4))
        s = s.cut(box(11.5, 19.5, -2.8, 5.8, zT - 1, P.gear_z - 3.5))                # idler arm slot
        return s
    boss = lambda a, b: union(*[cyl('y', x, z, a, b, 8.0) for x, z in ears])          # noqa: E731
    rear = hollow(box(-W / 2, W / 2, yR, ys, zT, zB).edges('|Y').fillet(3.0).union(boss(yR, ys))).cut(box(-9.5, 9.5, yR + 1.5, yR + 4.2, 26.3, zB + 1))
    front = hollow(box(-W / 2, W / 2, ys, yF, zT + 2, zB).edges('|Y').fillet(4.5).union(boss(ys, yF)))
    win = cyl('y', -P.gear_x - 1, P.gear_z + 1, yF - 5, yF + 1, 12).cut(union(box(-P.gear_x - 2.2, -P.gear_x + .2, 0, 20, 0, 60), box(-40, 40, 0, 20, P.gear_z - .2, P.gear_z + 2.2)))
    front = front.cut(win)
    L.append(Part('extruder_rear_housing', rear, (0.24, 0.25, 0.28), 'Extruder rear housing (kit 4001020083)', (0, -24, 0), mass=P.mass['extruder'] * .35, ref='4001020083'))
    rings, hobs = [], []
    for sx in (-1, 1):
        rings.append(cyl('y', sx * P.gear_x, P.gear_z, yg0, yg1, dr).cut(cyl('y', sx * P.gear_x, P.gear_z, yg0 - 1, yg1 + 1, 3)))
        hob = cyl('y', sx * P.gear_x, P.gear_z, yg1, P.gear_hob_l / 2, dh).cut(cyl('y', sx * P.gear_x, P.gear_z, yg1 - 1, 9, 3))
        hobs.append(hob.cut(cyl('z', 0, 0, 0, 60, 1.75)))
    L.append(Part('gear_rings_concept', comp(rings), BLACK, 'Toothed rings of the drive gears (teeth not modelled)', (0, 0, 0), mass=P.mass['extruder'] * .1, ref='4004120025', status='documented'))
    L.append(Part('reduction_gear_concept', cyl('y', P.reduction_x, P.reduction_z, yr0, yr1, P.reduction_d), CREAM, 'Reduction gear (position assumed, size unknown)', (0, -10, 0), mass=1, ref='4001020083', status='unknown'))
    L.append(Part('filament_drive_gears_concept', comp(hobs), STEEL, 'Filament drive gears 4004120025', (0, 12, 0), mass=P.mass['extruder'] * .2, ref='4004120025', status='documented'))
    arm = box(12, 19, -2.3, 5.3, zT - 6, zT + 8).union(box(12, 16, -2.3, 5.3, zT + 7, P.gear_z - P.gear_d / 2 + 4)).cut(
        cyl('y', P.gear_x, P.gear_z, -5, 9, P.gear_d + 1.2))
    L.append(Part('idler_lever_concept', arm, (0.40, 0.42, 0.47), 'Idler arm and release lever', (30, 6, -14), mass=2, ref='4001020083'))
    spr = cyl('x', 1.5, zT + 5, 16, 19.4, 3.5)
    arm2 = L[-1]
    arm2.shape = arm.cut(cyl('x', 1.5, zT + 5, 15.9, 20, 3.8))
    L.append(Part('idler_spring_concept', spr, STEEL, 'Idler spring (force unknown)', (44, 6, -14), mass=1, ref='4001020083', status='unknown'))
    L.append(Part('extruder_front_shell', front, BLACK, 'Front shell 4001020081', (0, 34, 0), mass=P.mass['extruder'] * .35, ref='4001020081'))
    L.append(Part('filament_sensor_4001090035', box(-9, 9, yR + 1.8, yR + 3.4, 26.8, zB - .2), GREEN, 'Filament sensor 4001090035', (30, -24, 8), mass=2, ref='4001090035'))
    g = P.gear_z
    guide = comp([cyl('z', 0, 0, zT + 4.4, g - 7.4, 4.2).cut(cyl('z', 0, 0, -9, 90, 2.0)), cyl('z', 0, 0, g + 7.4, zB - .1, 4.2).cut(cyl('z', 0, 0, -9, 90, 2.0))])
    L.append(Part('filament_guide_concept', guide, CREAM, 'Filament guide (above and below the gears)', (0, 12, 0), mass=1, ref='4001020083', status='unknown'))
    fit = cyl('z', 0, 0, zT, zT + 4, P.fitting_d).union(cyl('z', 0, 0, 0 if zT > 0 else zT - 2.5, zT, 8)).cut(cyl('z', 0, 0, -20, zT + 2.5, P.ptfe_od + .1)).cut(cyl('z', 0, 0, -20, 20, 2.0))
    L.append(Part('ptfe_connector_4004010261', fit, CREAM, 'PTFE push-in connector 4004010261', (0, 0, -24), mass=2, ref='4004010261'))
    d = yF - yR
    L.append(Part('screws_extruder_motor', comp([screw((x, yF, z), (0, -1, 0), d + 12) for x, z in ears] + [nut((x, P.car_rear_y, z), (0, -1, 0)) for x, z in ears]),
                  STEEL, '2 x M3 x 35 and nuts: extruder, motor ears, carrier', (0, 66, 0), 'fastener', 0, 'ISO 4762', 'design'))
    return L


def union(*s):
    r = s[0]
    for x in s[1:]:
        r = r.union(x)
    return r


def hotend_parts(P):
    L = []
    zG0, zG1, gl, gw = P.gauge_top_z, P.gauge_bottom_z, P.gauge_length, P.gauge_width
    g = box(-gl / 2, gl / 2, -gw / 2, gw / 2, zG0, zG1).edges('|Z').fillet(2.0)
    for sx in (-1, 1):
        g = g.cut(box(sx * 11 - 1, sx * 11 + 1, 0, gw / 2 + 1, zG0 - 1, zG1 + 1))
    g = g.cut(box(-12, 12, -7.2, -4.2, zG0 - 1, zG1 + 1)).cut(cyl('z', 0, 0, zG0 - 1, zG1 + 1, P.nozzle_tube_d + .6))
    cor = [(sx * P.gauge_corner_x / 2, y) for sx in (-1, 1) for y in (P.gauge_corner_y_1, P.gauge_corner_y_2)]
    top = [(sx * P.hs_top_scr_x / 2, P.hs_top_scr_y) for sx in (-1, 1)]
    for x, y in cor:
        g = g.cut(cyl('z', x, y, zG0 - 1, zG1 + 1, P.gauge_corner_d))
    for x, y in top:
        g = g.cut(cyl('z', x, y, zG0 - 1, zG1 + 1, 3.3))
    L.append(Part('strain_gauge_plate_4001010038', g, PURPLE, 'Strain-gauge plate 4001010038 (structural)', (44, 0, 12), mass=P.mass['gauge'], ref='4001010038'))
    L.append(Part('screws_gauge_carrier', comp([screw((x, y, zG1), (0, 0, -1), 6, 3, (5.2, 1.7)) for x, y in cor]), STEEL, '4 x M3 x 6, gauge plate to carrier', (44, 0, 26), 'fastener', 0, 'ISO 7380', 'estimated'))
    w, y0, y1, z0, z1 = P.hs_w, P.hs_back_y, P.hs_front_y, zG1, P.hs_bottom_z
    s = box(-w / 2, w / 2, y0, y1, z0, z1)
    for k in range(6):                                            # fin pattern of the team CAD: 4 mm pitch
        z = z1 - 4.9 - 4 * k
        for a, b in ((-w / 2 - 1, -3.2 * 1.0 - 2.5), (w / 2 + 1, 3.2 + 2.5)):
            s = s.cut(box(a, b, y0 + 1.5, y1 + 1, z, z + 2))
    for sx in (-1, 1):
        x = sx * P.hs_front_scr_x / 2
        s = s.union(cyl('y', x, P.hs_scr_z, y0, y1 - P.hs_front_cbore, 5.6)).cut(cyl('y', x, P.hs_scr_z, y0 - 1, y1 + 1, 3.5)).cut(cyl('y', x, P.hs_scr_z, y1 - P.hs_front_cbore, y1 + 1, 5.6))
    s = s.cut(cyl('z', 0, 0, z0 - 1, z1 + 1, P.nozzle_tube_d + .1))
    for x, y in top:
        s = s.cut(cyl('z', x, y, z0 - 1, z0 + 7, 3.0))
    L.append(Part('hotend_heatsink', s, TEAL, 'Heatsink of hotend 4001030145', (0, 36, 34), mass=P.mass['hotend'] * .6, ref='4001030145', status='recovered_cad'))
    zs0, zs1 = z1 + P.sock_gap, P.sock_bottom_z
    cer = cyl('z', 0, 0, z1, zs1 - 1.5, P.ceramic_d).cut(cyl('z', 0, 0, z1 - 1, zs1 + 1, P.nozzle_tube_d + .1))
    L.append(Part('ceramic_heater', cer, CREAM, 'Ceramic heating element', (0, 36, 62), mass=P.mass['hotend'] * .3, ref='4001030145', status='recovered_cad'))
    sock = cyl('z', 0, 0, zs0, zs1 - P.sock_cone_h, P.sock_d).union(
        cq.Workplane('XY', origin=(0, 0, zs1 - P.sock_cone_h)).circle(P.sock_d / 2).workplane(offset=P.sock_cone_h).circle(P.sock_cone_d / 2).loft())
    sock = sock.cut(cyl('z', 0, 0, zs0 - 1, zs1 - 1.5, P.ceramic_d + .1)).cut(cyl('z', 0, 0, zs0, zs1 + 1, P.nozzle_tube_d + .2))
    L.append(Part('silicone_sock_concept', sock, BLACK, 'Insulation sleeve / silicone sock', (0, 36, 96), mass=P.mass['hotend'] * .1, ref='4001030145'))
    n = cyl('z', 0, 0, z0 - P.nozzle_tube_top, zs1 + .05, P.nozzle_tube_d).union(
        cq.Workplane('XY', origin=(0, 0, zs1)).circle(2.9).workplane(offset=P.tip_z - zs1).circle(.5).loft()).cut(cyl('z', 0, 0, 20, P.tip_z - 1.2, 1.9)).cut(cyl('z', 0, 0, 20, P.tip_z + 1, .4))
    L.append(Part('unicorn_nozzle_with_heatbreak', n, GOLD, 'Unicorn nozzle, heatbreak in one piece', (0, 36, 140), mass=P.mass['nozzle'], ref='4008030073'))
    L.append(Part('screws_hotend_gauge', comp([screw((x, y, zG0), (0, 0, 1), 7, 3, (5.2, 1.7)) for x, y in top]), STEEL, '2 x M3 x 7, gauge plate to heatsink', (0, 36, 8), 'fastener', 0, 'ISO 7380', 'estimated'))
    L.append(Part('screws_hotend_carrier', comp([screw((sx * P.hs_front_scr_x / 2, y1 - P.hs_front_cbore, P.hs_scr_z), (0, -1, 0), 25) for sx in (-1, 1)]), STEEL,
                  '2 x M3 x 25, heatsink to carrier', (0, 78, 34), 'fastener', 0, 'ISO 4762', 'estimated'))
    hb = box(11, 11 + P.hpcb_w, -8, -6.4, zG1 + 2.2, zG1 + 2.2 + P.hpcb_h)
    for dz in (14, 24):
        hb = hb.cut(cyl('y', 22.5, zG1 + dz, -9, -5, 2.2))
    L.append(Part('hotend_adapter_board', hb, GREEN, 'Hotend adapter board', (48, 0, 20), mass=3, ref='not listed alone'))
    L.append(Part('hotend_adapter_connectors_concept', comp([box(12, 20, -6.4, -.6, zG1 + a, zG1 + a + 7) for a in (3, 12, 21)]), CREAM, 'Heater and thermistor connectors', (48, 0, 20), mass=0, ref='not listed alone', status='unknown'))
    return L


def fan_shape(axis_x0, axis_x1, w, hole, bore):
    """Axial fan, axis along x, centred on y = z = 0."""
    f = box(axis_x0, axis_x1, -w / 2, w / 2, -w / 2, w / 2).edges('|X').fillet(2.0).cut(cyl('x', 0, 0, axis_x0 - 1, axis_x1 + 1, bore))
    f = f.union(cyl('x', 0, 0, axis_x0 + .6, axis_x1 - .6, w * .5))
    for k in range(7):
        f = f.union(box(axis_x0 + 1.6, axis_x1 - 2, -.5, .5, w * .24, bore / 2 + .2).rotate((0, 0, 0), (1, 0, 0), 360 * k / 7))
    for a in (-1, 1):
        for b in (-1, 1):
            f = f.cut(cyl('x', a * hole / 2, b * hole / 2, axis_x0 - 1, axis_x1 + 1, 3.1))
    return f


def cooling_parts(P, blower=True, motor_fan=True):
    L = []
    f = fan_shape(P.fan_x1 - P.fan_hb_t, P.fan_x1, P.fan_hb_w, P.fan_hb_hole, 27).translate((0, P.fan_y, P.fan_z))
    L.append(Part('fan_heatbreak_4004110136', f, BLACK, 'Heatbreak fan 4004110136', (-46, 8, 12), mass=P.mass['fan_hb'], ref='4004110136', status='documented'))
    L.append(custom_part(P, 'fan_tab', SKY, (-30, -10, 26)))
    if motor_fan:
        m = fan_shape(-P.outer_x - P.fan_motor_t, -P.outer_x - .05, P.fan_motor_w, P.fan_motor_hole, 22).translate((0, P.motor_fan_y, P.motor_axis_z))
        L.append(Part('fan_motor_4004110135_option', m, BLACK, 'Motor fan 4004110135 (option: hot chamber)', (-78, -30, 0), mass=P.mass['fan_motor'], ref='4004110135', status='documented'))
    if blower:
        x0, x1, y0, z1 = P.blower_x, P.blower_x + P.blower_t, P.blower_y0, P.blower_z1
        c = (y0 + P.blower_w / 2, z1 - P.blower_w / 2)
        b = box(x0, x1, y0, y0 + P.blower_w, z1 - P.blower_w, z1).edges('|X').fillet(3).cut(cyl('x', *c, x1 - 3, x1 + 1, 25)).union(cyl('x', *c, x1 - 4, x1 - 1, 14))
        L.append(Part('fan_part_blower_4010', b, BLACK, 'Part-cooling blower 4010 (new part)', (62, 16, 4), mass=P.mass['blower'], ref='generic 4010, 24 V', status='design'))
        L.append(custom_part(P, 'blower_bracket', SKY, (44, 0, -8)))
        L.append(custom_part(P, 'air_duct', SKY, (62, 16, 32)))
    return L


def board_parts(P):
    """Electronics in frame E: origin at the centre of the tray face that looks at the motor, -y outwards."""
    L = []
    yp = -P.tray_t - P.pcb_standoff
    w, h, t = P.pcb_w, P.pcb_h, P.pcb_t
    pcb = box(-w / 2, w / 2, yp - t, yp, -h / 2, h / 2).union(box(-13, -3.5, yp - t, yp, h / 2 - .1, h / 2 + 4.8))
    for x, z in P.holes():
        pcb = pcb.cut(cyl('y', x, z, yp - t - 1, yp + 1, P.pcb_hole_d))
    L.append(custom_part(P, 'pcb_tray', SKY, (0, -16, 0)))
    L.append(Part('toolhead_board_4002010056', pcb, GREEN, 'Toolhead board 4002010056', (0, -44, 0), mass=P.mass['board'], ref='4002010056'))
    c = [box(-8.5, 7.5, yp - t - P.pcb_conn_h, yp - t, -h / 2 - 2, -h / 2 + 8)]
    for x0, x1, z0, z1, d in ((16, 21, -15, -3, 5), (16, 21, -2, 6, 5), (16, 21, 7, 15, 5), (6, 15, 6, 16, 6), (-21, -16, -9, 0, 5),
                              (-21, -16, 1, 9, 5), (-17, -10, 11.5, 16, 5), (-12, -4.5, 18, 26, 5), (9, 15, -18, -14, 5)):
        c.append(box(x0, x1, yp - t - d, yp - t, z0, z1))
    L.append(Part('board_connectors_concept', comp(c), CREAM, 'Connectors (7-pin: 24 V and RS-232)', (0, -44, 0), mass=0, ref='4002010056', status='estimated'))
    L.append(Part('screws_board', comp([screw((x, yp - t, z), (0, 1, 0), 6, 2, (3.8, 1.6)) for x, z in P.holes()]), STEEL, '4 x M2 x 6, board to tray', (0, -62, 0), 'fastener', 0, 'ISO 7380', 'documented'))
    L.append(custom_part(P, 'pcb_cover', (0.75, 0.80, 0.88), (0, -86, 0)))
    return L


def tray_mount(P, cfg):
    """Spacers and screws of the tray (frame E) for a configuration, and the location of frame E in K."""
    if cfg == 'offset':
        loc = cq.Location(cq.Vector(P.outer_x + P.a3_tray_spacer, P.a3_tray_y, P.pcb_centre_z), cq.Vector(0, 0, 1), 90)
        pts, gap, deep = [(sx * P.tray_side_x, sz * P.tray_scr_z) for sx in (-1, 1) for sz in (-1, 1)], P.a3_tray_spacer, 4.5
    else:
        loc = cq.Location(cq.Vector(0, P.tray_front_y, P.pcb_centre_z))
        pts = [(sx * P.tray_scr_x, sz * P.tray_scr_z) for sx in (-1, 1) for sz in (-1, 1)]
        seat = P.car_rear_y - (P.foot_t if cfg == 'lbracket' else 0)
        gap, deep = seat - P.tray_front_y, 0
    sp = comp([cyl('y', x, z, 0, gap, 5.5).cut(cyl('y', x, z, -1, gap + 1, 3)) for x, z in pts])
    s = [screw((x, 1.7 - P.tray_t, z), (0, 1, 0), P.tray_t - 1.7 + (gap / 2 - .5 if cfg != 'offset' else gap + deep), 3, (5.4, 1.65)) for x, z in pts]   # countersunk
    if cfg != 'offset':                                           # from the front: carrier (and L leg) into the spacers
        front = P.car_front_y - P.tray_front_y
        s += [screw((x, front, z), (0, -1, 0), front - gap / 2 - .5) for x, z in pts]
    n = 'M3 spacers {:.1f} mm'.format(gap)
    return loc, [Part('pcb_spacers', sp, STEEL, '4 x ' + n, (0, -6, 0), 'fastener', 4, n, 'design'),
                 Part('screws_tray', comp(s), STEEL, 'M3 screws, tray and carrier', (0, -28, 0), 'fastener', 0, 'ISO 7380 / 4762', 'design')]


def original_parts(P):
    """Conceptual shapes of the two ORIGINAL parts that this design replaces (frame K)."""
    y1, yC = P.motor_rear_y - 4, P.car_front_y
    b = box(-26, 26, y1, yC, -10, 33.5).cut(box(-23.5, 23.5, y1 - 1, yC + 1, -8, 31))
    for k in range(5):
        b = b.cut(box(-27, -23, y1 + 4 + 4 * k, y1 + 6 + 4 * k, -3, 26))
    b = b.cut(cyl('x', (y1 + yC) / 2, 11.3, 22, 27, 18))
    zb = P.hs_bottom_z
    nk = box(-19, 26, yC - 1, P.hs_back_y - .1, 33.4, zb + 5).cut(box(10.8, 27, -9, 0, 37, 99))
    for x in range(-15, 24, 8):
        for z in range(40, int(zb), 8):
            nk = nk.cut(box(x, x + 6, yC - 2, yC + 1.5, z, z + 6))
    sh = box(-18.6, 18.6, yC - .1, P.gauge_width / 2, P.extruder_bottom_z + .3, P.gauge_top_z).cut(box(-10.5, 10.5, -6, 40, 20, 40)).cut(cyl('z', 0, 0, 25, 40, 8))
    ties = union(*[box(x0, x1, yC - 8, yC, 27, 34) for x0, x1 in ((-26, -20), (20, 26))])
    car = b.union(ties).union(sh).union(nk)
    W, D, H = P.duct_orig_w, P.duct_orig_d, P.duct_orig_h
    zt, yf = P.tip_z - P.duct_orig_above_tip, 8.0
    s = box(-W / 2, W / 2, yf - D, yf, zt - H, zt).edges('|Z and <Y').fillet(8)
    s = s.cut(box(-W / 2 + 2, W / 2 - 2, yf - D + 2, yf + 1, zt - H - 1, zt - 20)).cut(box(-12, 12, -19, yf + 1, zt - 21, zt + 1))
    s = s.cut(box(-40, 40, -60, -19, zt - 14, zt + 1)).cut(box(-40, 40, -19, yf + 1, zt - H - 1, zt - 24))
    return [Part('original_carrier_concept', car, (0.28, 0.28, 0.31), 'Original moulded carrier (no spare number found)', (0, -30, 10), 'original', 0, 'none found', 'estimated'),
            Part('original_fan_module_4004110137', s, (0.80, 0.72, 0.10), 'Model-fan module 4004110137', (0, -96, 30), 'original', 0, '4004110137', 'estimated'),
            Part('original_module_fan_concept', cyl('y', 0, 55, yf - D + 2.2, yf - D + 4, 30), BLACK, 'Radial fan of the module', (0, -96, 30), 'original', 0, '4004110137', 'unknown')]


# ------------------------------------------------------------------ robot side (tool0)
def flange_parts(P):
    bolts = [(P.flange_pcd / 2 * math.cos(a), P.flange_pcd / 2 * math.sin(a)) for a in np.radians([45, 135, 225, 315])]
    t = P.plate_t
    s = cyl('z', 0, 0, 0, t, P.plate_d).union(box(-P.tab_w / 2, P.tab_w / 2, P.tab_edge - P.tab_l, P.tab_edge, 0, t)).union(cyl('z', 0, 0, -P.plate_boss_h, 0, P.plate_boss_d))
    tab = [(sx * P.tab_hole_x, y) for sx in (-1, 1) for y in (P.tab_hole_y_1, P.tab_hole_y_2)]
    for x, y in bolts + [(0, P.dowel_y)] + tab:
        s = s.cut(cyl('z', x, y, -5, t + 1, P.tab_hole_d))
    fl = cyl('z', 0, 0, -12, -.02, 63).cut(cyl('z', 0, 0, -P.plate_boss_h - .2, 1, P.plate_boss_d + .05))
    for x, y in bolts:
        fl = fl.cut(cyl('z', x, y, -9, 1, 5.0))
    fl = fl.cut(cyl('z', 0, P.dowel_y, -7, 1, 6))
    z1 = P.foot_z
    return ([Part('ur10e_flange_reference', fl, (0.60, 0.66, 0.72), 'UR10e tool flange (ISO 9409-1-50-4-M6, reference)', (0, 0, -120), 'reference', 0, 'ISO 9409-1', 'documented'),
             Part('sigma_coupling_plate', s, STEEL, 'SIGMA V3 coupling plate (reused)', (0, 0, -76), 'robot', P.mass['plate'], 'team drawing', 'documented'),
             Part('flange_dowel_6mm', cyl('z', 0, P.dowel_y, -6.5, t - .5, 5.95), STEEL, '6 mm dowel pin', (0, 0, -98), 'fastener', 0, 'ISO 2338', 'documented'),
             Part('screws_flange', comp([screw((x, y, t), (0, 0, -1), 14, 6, (P.m6_head_d, P.m6_head_h)) for x, y in bolts]), DARK, '4 x M6 x 14, plate to flange', (0, 0, -52), 'fastener', 0, 'ISO 4762', 'documented'),
             Part('screws_tab', comp([screw((x, y, 0), (0, 0, 1), 16, 5, (8.5, 5)) for x, y in tab] + [nut((x, y, z1), (0, 0, 1), 8, 4, 5) for x, y in tab]), STEEL,
                  '4 x M5 x 16 and nuts, plate to bracket', (0, 0, -96), 'fastener', 0, 'ISO 4762', 'documented')])


def mounting(P, cfg):
    """Bracket side of a configuration: (parts in tool0, location of K in tool0, flip)."""
    br, _, title = CONFIGS[cfg]
    ox = P.outer_x
    if cfg == 'axial':
        loc, flip, t = cq.Location(cq.Vector(0, 0, P.a1_tz), cq.Vector(0, 0, 1), 180), True, np.array([0, 0, P.a1_tz])
        r = P.ptfe_bend_r
        tube, tr = [(0, 0, t[2] - 1.6), (0, 0, P.a1_tube_z), (0, -84, P.a1_tube_z), (0, -100, -95)], [r, 25]
        yj = -P.tray_front_y + P.tray_t + P.pcb_standoff + P.pcb_t + P.pcb_conn_h * .6
        cl = cq.Location(cq.Vector(-ox, 36, P.foot_z + 1), cq.Vector(0, 0, 1), 180)
        har, hr = [(0, yj, t[2] - 13.2), (0, yj + 4, 34), (-ox - 5.5, yj + 4, 34), (-ox - 5.5, 36, 30), (-ox - 5.5, 36, -12), (-34, 54, -95)], [10, 10, 10, 25]
        guide, ge, be = 'filament_guide_a1', (40, -20, -10), (0, 34, -34)
        s3 = [screw((sx * ox, -P.joint_y, t[2] + z), (-sx, 0, 0), 10) for sx in (-1, 1) for z in (P.joint_z_1, P.joint_z_2, P.joint_z_3)]
        pins = [cyl('x', -P.joint_y, t[2] + P.pin_z, *sorted((sx * (ox - .2), sx * (ox - 9.5))), 2.95) for sx in (-1, 1)]
        gs = [screw((ox + 6, y, P.a1_tube_z + 3.5), (-1, 0, 0), 10) for y in (22, 30)]
        cs = [screw((-ox - 4, y, P.foot_z + 1), (1, 0, 0), 8) for y in (26.8, 45.2)]
    else:
        l2 = cfg == 'lbracket'
        t = np.array([0, P.a2_offset_y, P.a2_inlet_z]) if l2 else np.array([0, P.a3_ty, P.a3_inlet_z])
        loc, flip = cq.Location(cq.Vector(*t)), False
        tube, tr = [(0, t[1], t[2] - 1.6), (0, t[1], t[2] - 50), (0, t[1] - 6, t[2] - 105)], 60
        if l2:
            yj = t[1] + P.tray_front_y - P.tray_t - P.pcb_standoff - P.pcb_t - P.pcb_conn_h * .6
            cl = cq.Location(cq.Vector(ox, 31, P.foot_z + 8), cq.Vector(1, 0, 0), 90)
            har, hr = [(0, yj, t[2] - 13.2), (0, yj - 4, 10.5), (ox + 5.5, 6, 20), (ox + 5.5, 52, 20), (ox + 5.5, 54, -50), (34, 56, -95)], [8.5, 10, 10, 25]
            guide, ge, be = 'filament_guide_a2', (0, 26, -44), (0, -24, -36)
            s3 = [nut((sx * 22, 0, 0), (0, 1, 0)) for sx in ()]
            pins = [cyl('y', sx * 22, t[2] + 41, P.a2_leg_y0 + .2, P.a2_leg_y1 + 3.8, 2.95) for sx in (-1, 1)]
            gs = [screw((sx * 7, t[1] + 6, P.plate_t + P.foot_t / 2), (0, -1, 0), 21) for sx in (-1, 1)]
            cs = [screw((ox + 4, 31, P.foot_z + z), (-1, 0, 0), 8) for z in (-1.2, 17.2)]
        else:
            cl = cq.Location(cq.Vector(22, P.a3_wall_y0, P.a3_inlet_z + P.carrier_top_z - 8), cq.Vector(0, 0, 1), -90) * cq.Location(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), 90)
            xj = ox + P.a3_tray_spacer + P.tray_t + P.pcb_standoff + P.pcb_t + P.pcb_conn_h * .6
            yt = t[1] + P.a3_tray_y
            yc, zc = P.a3_wall_y0 - 5.5, t[2] + P.carrier_top_z - 8
            har, hr = [(xj, yt, t[2] - 13.2), (xj, yt, zc), (xj, yc, zc), (0, yc, zc), (0, yc + 2, t[2] - 80)], [9.8, 9.8, 10]
            guide, ge, be = 'filament_guide_a3', (0, 26, -44), (0, -60, 0)
            s3 = [screw((sx * ox, t[1] + P.joint_y, t[2] + z), (-sx, 0, 0), 10) for sx in (-1, 1) for z in (P.joint_z_1, P.joint_z_2, P.joint_z_3)]
            pins = [cyl('x', t[1] + P.joint_y, t[2] + P.pin_z, *sorted((sx * (ox - .2), sx * (ox - 9.5))), 2.95) for sx in (-1, 1)]
            zg = t[2] + P.carrier_top_z + 4
            gs = [screw((sx * 7, P.a3_wall_y1 + 4, zg), (0, -1, 0), 10) for sx in (-1, 1)]
            cs = [screw((22, P.a3_wall_y0 - 4, t[2] + P.carrier_top_z + z), (0, 1, 0), 9) for z in (-17.2, 1.2)]
    L = [custom_part(P, br, ORANGE, be)]
    if s3:
        L.append(Part('screws_bracket_carrier', comp(s3), STEEL, '6 x M3 x 10, bracket to carrier', tuple(np.array(be) * 1.0), 'fastener', 0, 'ISO 4762', 'design'))
    L += [Part('locating_pins_3mm', comp(pins), DARK, '2 x 3 mm pins, bracket to carrier', tuple(np.array(be) * .5), 'fastener', 0, 'ISO 2338', 'design'),
          custom_part(P, guide, SKY, ge),
          Part('screws_filament_guide', comp(gs), STEEL, '2 x M3, tube support', tuple(np.array(ge) * 1.5), 'fastener', 0, 'ISO 4762', 'design')]
    cc = custom_part(P, 'cable_clamp', SKY, (0, 0, 0))
    route = [Part('ptfe_tube', pipe(tube, P.ptfe_od, tr), WHITE, 'PTFE tube 4 / 2 mm', (0, 0, -60), 'routing', 0, '', 'design'),
             Part('harness', pipe(har, 5.5, hr), RED, 'Harness (24 V and RS-232)', (0, 0, -60), 'routing', 0, '', 'design')]
    ce = {'axial': (-34, 20, -20), 'lbracket': (34, -10, -30), 'offset': (0, -84, 0)}[cfg]
    return L, cc, cl, ce, Part('screws_cable_clamp', comp(cs), STEEL, '2 x M3, cable support', tuple(np.array(ce) * 1.4), 'fastener', 0, 'ISO 4762', 'design'), route, loc, flip, t


# ------------------------------------------------------------------ assembly trees: nested (name, location, parts, children)
class Node:
    def __init__(self, name, loc=None, parts=(), children=(), explode=(0, 0, 0)):
        self.name, self.loc, self.parts, self.children, self.explode = name, loc or cq.Location(), list(parts), list(children), explode

    def walk(self, loc=None):
        """Yield (path, part, location in the root frame)."""
        here = (loc or cq.Location()) * self.loc
        for q in self.parts:
            yield self.name, q, here * getattr(q, 'loc', cq.Location())
        for c in self.children:
            for n, q, l in c.walk(here):
                yield self.name + '/' + n, q, l


def place(q, loc):
    q.loc = loc
    return q


def toolhead(P, cfg='axial', blower=True, motor_fan=True, variant='custom'):
    """K2 toolhead in frame K. variant 'custom' = our carrier; 'original' = conceptual original carrier and fan module."""
    ext, hot, brd = extrusion_parts(P), hotend_parts(P), board_parts(P)
    if variant == 'original':
        o = {q.name: q for q in original_parts(P)}
        cool = [q for q in cooling_parts(P, False, False) if q.kind != 'custom'] + [o['original_fan_module_4004110137'], o['original_module_fan_concept']]
        brd = [q for q in brd if q.kind != 'custom']
        loc = cq.Location(cq.Vector(0, P.motor_rear_y - 4.2 + P.tray_t + P.pcb_standoff, P.pcb_centre_z))
        struct = [o['original_carrier_concept']]
    else:
        cool, struct = cooling_parts(P, blower, motor_fan), [custom_part(P, 'carrier', BLUE, (0, -24, 10))]
        loc, extra = tray_mount(P, cfg)
        brd = extra + brd
    e = Node('Electronics', loc, brd, explode=(44, 0, 0) if cfg == 'offset' else (0, -96, 0))
    return Node('K2_Toolhead', None, [], [Node('Structure', None, struct), Node('Extrusion_system', None, ext), Node('Hotend_assembly', None, hot), Node('Cooling_system', None, cool), e])


def robot_assembly(P, cfg, blower=True, motor_fan=True):
    L, cc, cl, ce, cs, route, loc, flip, t = mounting(P, cfg)
    cc.loc, cc.explode_parent = cl, ce
    th = toolhead(P, cfg, blower, motor_fan)
    th.loc = loc
    root = Node(CONFIGS[cfg][1], None, [], [Node('Robot_interface', None, flange_parts(P)), Node('Mounting_' + cfg, None, L + [place(cc, cl), cs]),
                                           th, Node('Routing', None, route)])
    return root, loc, t


def to_assembly(node, explode=0.0):
    """Nested cq.Assembly. Names, colours, hierarchy and placements are kept; no part is fused."""
    a = cq.Assembly(name=node.name, loc=cq.Location(cq.Vector(*(np.array(node.explode, float) * explode))) * node.loc)
    for q in node.parts:
        ev_ = np.array(getattr(q, 'explode_parent', q.explode), float) * explode
        a.add(q.shape, name=q.name, color=cq.Color(*q.color), loc=cq.Location(cq.Vector(*ev_)) * getattr(q, 'loc', cq.Location()))
    for c in node.children:
        a.add(to_assembly(c, explode), name=c.name)
    return a


def shape_at(q, loc):
    return cq.Workplane(obj=q.shape.val().moved(loc))


def mass_items(node):
    out = []
    for path, q, loc in node.walk():
        if q.mass:
            c = cq.Shape.centerOfMass(shape_at(q, loc).val())
            out.append((q.name, float(q.mass), np.array([c.x, c.y, c.z])))
    return out


def robot_mass(P, cfg, node):
    it = mass_items(node)
    it.append(('fasteners', P.mass['fasteners'], np.array([0, 40.0, P.foot_z])))
    har = [shape_at(q, l) for _, q, l in node.walk() if q.name == 'harness'][0].val()
    c = cq.Shape.centerOfMass(har)
    it.append(('harness_and_tube', P.mass['cable'], np.array([c.x, c.y, max(c.z, 0)])))
    M = sum(i[1] for i in it)
    return it, M, sum(i[1] * i[2] for i in it) / M
