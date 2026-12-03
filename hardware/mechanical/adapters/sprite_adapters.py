#!/usr/bin/env python3
"""Parametric CAD of the Creality Sprite Pro integration on the UR10e (CadQuery / OpenCascade).

Everything comes from hardware/mechanical/sprite_pro/sprite_pro_params.yaml. This script builds:
  - the Sprite Pro ENVELOPE model (no manufacturer CAD is available: estimated, see the params file)
  - a replica of the SIGMA V3 coupling plate from its dimensioned drawing (reused unchanged)
  - adapter A (axial: nozzle on the flange axis) and adapter B (offset: Sprite beside the wrist)
  - assemblies A and B (STEP, tool0 frame), SVG views of the adapters
  - mass properties (JSON) and the two head YAMLs of the ROS catalogue:
      src/printhead_catalog/config/heads/sprite_pro_axial.yaml
      src/printhead_catalog/config/heads/sprite_pro_offset.yaml
    with their meshes in src/printhead_description/meshes/sprite_pro/

Frames (mm here, m in the YAMLs). tool0: +z out of the flange. The coupling plate's dowel hole is at
tool0 (0, -25), its tab points along tool0 +y (see sigma_v3.yaml).
  tool0 -> coupling_plate (plate front face, z = +6) -> sprite_adapter (back face of the Sprite, at its
  top-face height, on the nozzle's x) -> sprite_pro_link (filament inlet, +z to the nozzle) -> nozzle_tcp

Run (CadQuery is not a ROS dependency; use a venv):
  python3 -m venv ~/.venvs/cad && ~/.venvs/cad/bin/pip install cadquery pyyaml numpy
  ~/.venvs/cad/bin/python hardware/mechanical/adapters/sprite_adapters.py
"""
import datetime
import json
import math
import os

import cadquery as cq
import numpy as np
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
PARAMS = os.path.join(WS, 'hardware', 'mechanical', 'sprite_pro', 'sprite_pro_params.yaml')
OUT_SPRITE = os.path.join(WS, 'hardware', 'mechanical', 'sprite_pro', 'processed_cad')
OUT_ADP = os.path.join(HERE, 'generated')
OUT_ASM = os.path.join(WS, 'hardware', 'mechanical', 'assemblies')
OUT_DWG = os.path.join(WS, 'hardware', 'mechanical', 'sprite_pro', 'drawings')
MESH_DIR = os.path.join(WS, 'src', 'printhead_description', 'meshes', 'sprite_pro')
MESH_URI = 'package://printhead_description/meshes/sprite_pro'
HEADS_DIR = os.path.join(WS, 'src', 'printhead_catalog', 'config', 'heads')

with open(PARAMS) as f:
    P = yaml.safe_load(f)

# ------------------------------------------------------------------ variants (sensitivity studies)
# --set section.key=value overrides a params value (YAML syntax, e.g. sprite_pro.nozzle_protrusion=9 or
# sprite_pro.cog=[0,13,30]); --variant NAME writes EVERYTHING (meshes, STEP, head YAMLs) to --variant-dir/NAME
# with file:// mesh URIs and head names sprite_pro_<config>__NAME, so the committed catalogue is never touched.
# Like this the params file stays the single source and every variant is a recorded diff of it.
import argparse  # noqa: E402

_ap = argparse.ArgumentParser(add_help=False)
_ap.add_argument('--set', action='append', default=[])
_ap.add_argument('--variant')
_ap.add_argument('--variant-dir', default=os.path.join(WS, 'results', 'sensitivity', 'variants'))
ARGS, _ = _ap.parse_known_args()
OVERRIDES = {}
for kv in ARGS.set:
    k, v = kv.split('=', 1)
    sec, key = k.split('.', 1)
    P[sec][key]['value'] = yaml.safe_load(v)
    OVERRIDES[k] = P[sec][key]['value']
VARIANT = ARGS.variant
if VARIANT:
    _vd = os.path.join(os.path.abspath(ARGS.variant_dir), VARIANT)
    OUT_SPRITE = OUT_ADP = OUT_ASM = OUT_DWG = MESH_DIR = HEADS_DIR = _vd
    MESH_URI = 'file://' + _vd
elif OVERRIDES:
    raise SystemExit('--set without --variant would overwrite the committed catalogue: add --variant NAME')


def val(section, key, sub=None):
    d = P[section][sub][key] if sub else P[section][key]
    return d['value']


# ------------------------------------------------------------------ helpers
def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane('XY').box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def cyl_z(x, y, z0, z1, d):
    return cq.Workplane('XY').circle(d / 2).extrude(z1 - z0).translate((x, y, z0))


def cyl_y(x, y0, y1, z, d):
    # cylinder along +y from y0 to y1, axis through (x, z)
    return cq.Workplane('XZ').circle(d / 2).extrude(-(y1 - y0)).translate((x, y0, z))


def gusset_yz(x0, x1, pts):
    """Triangular rib in the y-z plane, extruded along x from x0 to x1. pts = [(y, z), ...]."""
    return cq.Workplane('YZ').polyline(pts).close().extrude(x1 - x0).translate((x0, 0, 0))


def rpy_from_R(R):
    p = math.atan2(-R[2, 0], math.hypot(R[0, 0], R[1, 0]))
    return [math.atan2(R[2, 1], R[2, 2]), p, math.atan2(R[1, 0], R[0, 0])]


def Rz(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


def place(shape, R, t):
    """Apply p' = R p + t (R a rotation about z only, enough here) to a CadQuery shape."""
    ang = math.degrees(math.atan2(R[1, 0], R[0, 0]))
    return shape.rotate((0, 0, 0), (0, 0, 1), ang).translate(tuple(t))


def mass_props(shape, density_g_mm3):
    s = shape.val() if isinstance(shape, cq.Workplane) else shape
    vol = s.Volume()
    com = s.Center() if hasattr(s, 'Center') else None
    c = cq.Shape.centerOfMass(s)
    return vol, density_g_mm3 * vol, np.array([c.x, c.y, c.z])


# ------------------------------------------------------------------ Sprite Pro envelope (sprite_pro_link)
W, D, H = val('sprite_pro', 'body_width'), val('sprite_pro', 'body_depth'), val('sprite_pro', 'body_height')
NB = val('sprite_pro', 'nozzle_from_back_face')
NL = val('sprite_pro', 'nozzle_lateral')
PROT = val('sprite_pro', 'nozzle_protrusion')
BX, BY, BZ = val('sprite_pro', 'hotend_block')
HEX_AF, HEX_H = val('sprite_pro', 'nozzle_hex')
TIP = H + PROT                               # nozzle tip z in sprite_pro_link

sp_body = box(-W / 2 - NL, W / 2 - NL, -NB, D - NB, 0, H).edges('|Z').fillet(3.0)
sp_inlet = cyl_z(0, 0, -3.0, 0.0, 6.0)       # filament inlet fitting (estimate)
# Hot-end stack built UP FROM THE TIP: cone (>= CONE_MIN), hex, block. With the nominal params the cone is exactly
# CONE_MIN and the block hangs right under the shroud (same geometry as before). A shorter protrusion recesses the
# block into the body (as on a real part where less of the hot end shows), instead of producing a negative cone.
CONE_MIN = 2.5                                # nozzle cone length [mm] (estimate, M6 MK8-type nozzle)
cone_len = max(TIP - (H + BZ + HEX_H), CONE_MIN)
z_hex = TIP - cone_len - HEX_H                # hex top face = block bottom face
if z_hex + HEX_H > TIP or z_hex - BZ < 0:
    raise SystemExit(f'inconsistent hot-end params: protrusion {PROT} mm cannot hold block {BZ} + hex {HEX_H} + cone')
sp_block = box(-BX / 2, BX / 2, -BY / 2, BY / 2, z_hex - BZ, z_hex)
hex_r = HEX_AF / math.sqrt(3)
sp_hex = cq.Workplane('XY').polygon(6, 2 * hex_r).extrude(HEX_H).translate((0, 0, z_hex))
sp_cone = cq.Workplane('XY').circle(3.0).workplane(offset=cone_len).circle(0.5).loft().translate((0, 0, z_hex + HEX_H))
sp_hotend = sp_block.union(sp_hex).union(sp_cone)
sp_body_all = sp_body.union(sp_inlet)
holes_xz = val('sprite_pro', 'mount_holes_xz')

# ------------------------------------------------------------------ SIGMA coupling plate replica (tool0)
CPd = val('coupling_plate', 'disc_diameter')
CPt = val('coupling_plate', 'thickness')
TAB_EDGE = val('coupling_plate', 'tab_edge')
TAB_W = val('coupling_plate', 'tab_width')
TAB_L = val('coupling_plate', 'tab_length')
TAB_HOLES = val('coupling_plate', 'tab_holes')
PCD = val('coupling_plate', 'bolt_pcd')
HEAD_D, HEAD_H = val('coupling_plate', 'bolt_head')
bolt_xy = [(PCD / 2 * math.cos(a), PCD / 2 * math.sin(a)) for a in np.radians([45, 135, 225, 315])]
plate = (cq.Workplane('XY').circle(CPd / 2).extrude(CPt)
         .union(box(-TAB_W / 2, TAB_W / 2, TAB_EDGE - TAB_L, TAB_EDGE, 0, CPt))
         .union(cyl_z(0, 0, -val('coupling_plate', 'boss_height'), 0, val('coupling_plate', 'boss_diameter'))))
for x, y in bolt_xy + [tuple(val('coupling_plate', 'dowel_hole'))] + [tuple(h) for h in TAB_HOLES]:
    plate = plate.cut(cyl_z(x, y, -5, CPt + 1, 6.0))
bolt_heads = None
for x, y in bolt_xy:
    c = cyl_z(x, y, CPt, CPt + HEAD_H, HEAD_D)
    bolt_heads = c if bolt_heads is None else bolt_heads.union(c)

# ------------------------------------------------------------------ adapters (tool0)
T_PL = val('adapters', 'plate_thickness')
T_W = val('adapters', 'web_thickness')
Z0 = CPt                          # coupling plate front face
AW = 50.0                         # adapter width along x (Sprite is 54 wide)
M5, M3, M3_CB = 5.5, 3.4, 6.5


def tab_holes(shape, z0, z1):
    for x, y in TAB_HOLES:
        shape = shape.cut(cyl_z(x, y, z0 - 1, z1 + 1, M5))
    return shape


def sprite_holes(shape, R, t, y_from, y_to, cb_side_y):
    """Drill the Sprite back-face holes (sprite frame xz on y = -NB) through a wall spanning y_from..y_to."""
    for xs, zs in holes_xz:
        p = R @ np.array([xs, -NB, zs]) + t
        shape = shape.cut(cyl_y(p[0], y_from - 1, y_to + 1, p[2], M3))
        if cb_side_y >= y_to:      # counterbore 3 mm deep from the face opposite the Sprite
            shape = shape.cut(cyl_y(p[0], y_to - 3.0, y_to + 1, p[2], M3_CB))
        else:
            shape = shape.cut(cyl_y(p[0], y_from - 1, y_from + 3.0, p[2], M3_CB))
    return shape


configs = {}

# A: axial. Sprite rotated 180 deg about z: its back face (sprite -y) faces tool0 +y (the tab side).
gap = val('adapters', 'filament_gap', 'axial')
R_A = Rz(math.pi)
zA = Z0 + T_PL + gap                         # Sprite top face (inlet) z
t_A = np.array([0.0, 0.0, zA])               # sprite_pro_link origin in tool0
yA0 = NB                                     # web inner face (against the Sprite back)
yA1 = NB + T_W
adpA = box(-AW / 2, AW / 2, yA0, TAB_EDGE, Z0, Z0 + T_PL)            # top plate on the coupling plate face
adpA = adpA.union(box(-AW / 2, AW / 2, yA0, yA1, Z0, zA + 48.0))     # web carrying the Sprite
for sx in (-1, 1):                                                   # side ribs
    x0 = sx * AW / 2 - (5.0 if sx > 0 else 0)
    adpA = adpA.union(gusset_yz(x0, x0 + 5.0, [(yA1, Z0 + T_PL), (yA1 + 28.0, Z0 + T_PL), (yA1, Z0 + T_PL + 45.0)]))
adpA = tab_holes(adpA, Z0, Z0 + T_PL)
for x, y in bolt_xy:                                                 # clear the M6 flange screw heads
    adpA = adpA.cut(cyl_z(x, y, Z0 - 1, Z0 + T_PL + 1, HEAD_D + 2.0))
adpA = sprite_holes(adpA, R_A, t_A, yA0, yA1, yA1)
configs['axial'] = dict(R=R_A, t=t_A, adapter=adpA,
                        adapter_frame=(R_A, R_A @ np.array([0, -NB, 0]) + t_A))

# B: offset. Sprite beside wrist 3 on the tab side, back face towards the flange axis, not rotated.
zB = val('adapters', 'top_z', 'offset')
yB0 = TAB_EDGE + val('adapters', 'wall_gap', 'offset')               # wall inner face
yB1 = yB0 + T_W                                                      # wall outer face = Sprite back face
R_B = np.eye(3)
t_B = np.array([0.0, yB1 + NB, zB])
adpB = box(-AW / 2, AW / 2, 27.0, yB1, Z0, Z0 + T_PL)                # foot on the tab
RIB_B = 8.0                                                          # wall/rib height on the bed side of the foot
B_OK = Z0 + T_PL + RIB_B < zB + H - 2.0                              # wall must stay above the Sprite bottom face
if not B_OK:
    if not VARIANT:
        raise AssertionError('adapter B must stay above the Sprite bottom face')
    print(f'[variant {VARIANT}] configuration B is geometrically invalid with these params '
          '(adapter wall would reach below the Sprite bottom face): skipped')
else:
    adpB = adpB.union(box(-AW / 2, AW / 2, yB0, yB1, zB - 2.0, Z0 + T_PL + RIB_B))  # wall
    for sx in (-1, 1):
        x0 = sx * AW / 2 - (5.0 if sx > 0 else 0)
        adpB = adpB.union(gusset_yz(x0, x0 + 5.0, [(yB0, Z0 + T_PL), (yB0 - 20.0, Z0 + T_PL), (yB0, Z0 + T_PL + RIB_B)]))
    adpB = tab_holes(adpB, Z0, Z0 + T_PL)
    adpB = sprite_holes(adpB, R_B, t_B, yB0, yB1, yB0)
    configs['offset'] = dict(R=R_B, t=t_B, adapter=adpB,
                             adapter_frame=(R_B, R_B @ np.array([0, -NB, 0]) + t_B))


# ------------------------------------------------------------------ export + analysis
def export(shape, path_noext, tol=0.05, step=True, stl=True):
    os.makedirs(os.path.dirname(path_noext), exist_ok=True)
    if step:
        cq.exporters.export(shape, path_noext + '.step')
    if stl:
        cq.exporters.export(shape, path_noext + '.stl', tolerance=tol, angularTolerance=0.2)


def main():
    for d in (OUT_SPRITE, OUT_ADP, OUT_ASM, OUT_DWG, MESH_DIR):
        os.makedirs(d, exist_ok=True)
    rho_al = val('adapters', 'density_g_cm3') / 1000.0          # g/mm3

    # Sprite envelope (sprite_pro_link frame) + plate (tool0)
    export(sp_body_all, os.path.join(OUT_SPRITE, 'sprite_pro_envelope_body'))
    export(sp_hotend, os.path.join(OUT_SPRITE, 'sprite_pro_envelope_hotend'), tol=0.02)
    export(plate, os.path.join(OUT_ADP, 'coupling_plate_sigma_replica'))
    cq.exporters.export(sp_body_all, os.path.join(MESH_DIR, 'sprite_pro_body.stl'), tolerance=0.1, angularTolerance=0.3)
    cq.exporters.export(sp_hotend, os.path.join(MESH_DIR, 'sprite_pro_hotend.stl'), tolerance=0.02, angularTolerance=0.2)
    cq.exporters.export(plate, os.path.join(MESH_DIR, 'coupling_plate_sigma.stl'), tolerance=0.1, angularTolerance=0.3)

    _, plate_mass_cad, plate_com = mass_props(plate, rho_al)
    summary = {'generated': datetime.datetime.now().isoformat(timespec='seconds'),
               'params': os.path.relpath(PARAMS, WS), 'units': 'mm, g; tool0 frame',
               'coupling_plate_replica': {'mass_cad_g': round(plate_mass_cad, 1), 'com': plate_com.round(2).tolist(),
                                          'mass_used_g': val('coupling_plate', 'mass')},
               'configs': {}}

    for name, c in configs.items():
        R, t, adp = c['R'], c['t'], c['adapter']
        export(adp, os.path.join(OUT_ADP, f'adapter_{name}'))
        cq.exporters.export(adp, os.path.join(MESH_DIR, f'adapter_{name}.stl'), tolerance=0.1, angularTolerance=0.3)
        cq.exporters.export(adp, os.path.join(OUT_DWG, f'adapter_{name}_iso.svg'),
                            opt={'projectionDir': (1, -1, 0.8), 'showHidden': False, 'width': 700, 'height': 520})
        for view, pdir in (('front', (0, -1, 0)), ('side', (1, 0, 0)), ('top', (0, 0, -1))):
            cq.exporters.export(adp, os.path.join(OUT_DWG, f'adapter_{name}_{view}.svg'),
                                opt={'projectionDir': pdir, 'showHidden': True, 'width': 500, 'height': 400})

        body_w = place(sp_body_all, R, t)
        hot_w = place(sp_hotend, R, t)
        # interference volumes (must be ~0)
        inter = {}
        for a_name, a in (('adapter', adp), ('plate', plate), ('flange_screw_heads', bolt_heads)):
            for b_name, b in (('sprite_body', body_w), ('sprite_hotend', hot_w), ('adapter', adp)):
                if a_name == b_name:
                    continue
                v = a.intersect(b).val().Volume() if a.intersect(b).vals() else 0.0
                inter[f'{a_name}&{b_name}'] = round(v, 3)

        asm = (cq.Assembly(name=f'sprite_pro_{name}')
               .add(plate, name='coupling_plate_sigma', color=cq.Color(0.78, 0.79, 0.82))
               .add(bolt_heads, name='flange_screw_heads', color=cq.Color(0.2, 0.2, 0.2))
               .add(adp, name=f'adapter_{name}', color=cq.Color(0.35, 0.55, 0.85))
               .add(body_w, name='sprite_pro_envelope_body', color=cq.Color(0.12, 0.12, 0.13))
               .add(hot_w, name='sprite_pro_envelope_hotend', color=cq.Color(0.85, 0.65, 0.2)))
        asm.export(os.path.join(OUT_ASM, f'sprite_pro_{name}_assembly.step'))

        # mass properties (tool0)
        v_adp, m_adp, c_adp = mass_props(adp, rho_al)
        tcp = R @ np.array([0, 0, TIP]) + t
        cog_sp = R @ np.array(val('sprite_pro', 'cog')) + t
        items = [('coupling_plate', val('coupling_plate', 'mass'), plate_com),
                 (f'adapter_{name}', m_adp, c_adp),
                 ('sprite_pro', val('sprite_pro', 'mass'), cog_sp),
                 ('cable', val('misc', 'cable_mass'), R @ np.array([0, -NB + 3, 5.0]) + t),
                 ('fasteners', val('misc', 'fasteners_mass'), np.array([0, (TAB_HOLES[0][1] + TAB_HOLES[2][1]) / 2, Z0 + T_PL]))]
        m_tot = sum(m for _, m, _ in items)
        cog = sum(m * np.asarray(p) for _, m, p in items) / m_tot
        bb = cq.Workplane('XY').add(plate.val()).add(adp.val()).add(body_w.val()).add(hot_w.val()).combine().val().BoundingBox()
        summary['configs'][name] = {
            'tcp_tool0_mm': tcp.round(2).tolist(),
            'nozzle_direction_tool0': (R @ [0, 0, 1]).round(3).tolist(),
            'flange_to_nozzle_axial_mm': round(float(tcp[2]), 2),
            'lateral_offset_mm': round(float(math.hypot(tcp[0], tcp[1])), 2),
            'sprite_inlet_tool0_mm': t.round(2).tolist(),
            'adapter_volume_cm3': round(v_adp / 1000, 2), 'adapter_mass_g': round(m_adp, 1),
            'adapter_com_mm': c_adp.round(2).tolist(),
            'mass_items': [{'item': n, 'mass_g': round(m, 1), 'com_mm': np.round(p, 2).tolist()} for n, m, p in items],
            'total_mass_g': round(m_tot, 1), 'cog_tool0_mm': cog.round(2).tolist(),
            'static_moment_about_flange_Nm': round(m_tot / 1000 * 9.81 * math.hypot(cog[0], cog[1]) / 1000, 4),
            'bbox_tool0_mm': [[round(bb.xmin, 2), round(bb.ymin, 2), round(bb.zmin, 2)],
                              [round(bb.xmax, 2), round(bb.ymax, 2), round(bb.zmax, 2)]],
            'cad_interference_mm3': inter,
        }
        write_head_yaml(name, c, summary['configs'][name], bb)
        print(f'{name}: TCP {tcp.round(2)} mm, mass {m_tot:.0f} g, CoG {cog.round(1)} mm, interference {inter}')

    with open(os.path.join(OUT_ASM, 'sprite_pro_mass_properties.json'), 'w') as f:
        json.dump(summary, f, indent=1)
    print('->', os.path.relpath(OUT_ASM, WS), os.path.relpath(MESH_DIR, WS), os.path.relpath(HEADS_DIR, WS))


def fmt(v, n=6):
    return '[' + ', '.join(f'{x:.{n}f}'.rstrip('0').rstrip('.') if abs(x) > 1e-12 else '0.0' for x in v) + ']'


def write_head_yaml(name, c, s, bb):
    R, t = c['R'], c['t']
    Ra, ta = c['adapter_frame']
    rpy = rpy_from_R(R)
    m = 0.001
    plate_face = np.array([0, 0, Z0])
    hb = val('sprite_pro', 'hotend_block')
    tcp = np.array(s['tcp_tool0_mm'])
    HNAME = f'sprite_pro_{name}' + (f'__{VARIANT}' if VARIANT else '')
    title = {'axial': 'A, axial: nozzle on the flange axis, Sprite under the coupling plate',
             'offset': 'B, offset: Sprite beside wrist 3 on the tab side, nozzle parallel to the flange axis'}[name]
    body_c = R @ np.array([-NL, (D / 2 - NB), H / 2]) + t
    block_c = R @ np.array([0, 0, z_hex - hb[2] / 2]) + t
    nozzle_c = R @ np.array([0, 0, z_hex + (TIP - z_hex) / 2]) + t   # hex + cone
    body_size = (np.abs(R) @ np.array([W, D, H]))
    block_size = (np.abs(R) @ np.array(hb))
    txt = f"""# GENERATED by hardware/mechanical/adapters/sprite_adapters.py from
# hardware/mechanical/sprite_pro/sprite_pro_params.yaml -- do not edit by hand, edit the params and re-run.
#
# sprite_pro_{name}: Creality Sprite Extruder Pro on the SIGMA V3 coupling plate, configuration {title}.
# Values in the params file are tagged manufacturer / drawing / third_party_measured / estimate / placeholder.
# The Sprite Pro body is an ENVELOPE ({W} x {D} x {H} mm + hot end), not manufacturer CAD (none is public:
# GrabCAD needs a login). Nozzle position in the body: estimate (+-5 mm). Back-face hole pattern: unknown.
#
# Variant: {VARIANT or 'none (nominal params)'}; overrides: {OVERRIDES or 'none'}
# tool0 -> nozzle_tcp = ({tcp[0]:.2f}, {tcp[1]:.2f}, {tcp[2]:.2f}) mm, nozzle along tool0 +z.
# Mass {s['total_mass_g']:.0f} g (estimate), CoG tool0 {s['cog_tool0_mm']} mm.

name: {HNAME}
description: "Creality Sprite Extruder Pro, config {name}: {title}"
source: "Own design (hardware/mechanical/adapters/sprite_adapters.py); Sprite envelope from public dimensions; SIGMA V3 coupling plate from its drawing"
license: "Apache-2.0 (own geometry; no third-party mesh)"
status: estimated
warning: >-
  sprite_pro_{name}: Sprite Pro geometry is an estimated envelope (nozzle position +-5 mm, mount holes
  unknown); adapter NOT released for manufacture. Calibrate the TCP on the robot.

mount_offset: {{xyz: [0.0, 0.0, 0.0], rpy: [0.0, 0.0, 0.0]}}   # printhead_base = tool0

frames:
  - name: coupling_plate       # SIGMA plate front face (the boss sits in the flange recess, z -3..0)
    parent: printhead_base
    xyz: {fmt(plate_face * m)}
    rpy: [0.0, 0.0, 0.0]
  - name: sprite_adapter       # Sprite back face, at its top-face height, on the nozzle's x
    parent: coupling_plate
    xyz: {fmt((ta - plate_face) * m)}
    rpy: {fmt(rpy_from_R(Ra))}
  - name: sprite_pro_link      # filament inlet on the Sprite top face, +z towards the nozzle
    parent: sprite_adapter
    xyz: {fmt(np.array([0, NB, 0]) * m)}
    rpy: [0.0, 0.0, 0.0]

visuals:
  - name: coupling_plate
    geometry: {{type: mesh, uri: "{MESH_URI}/coupling_plate_sigma.stl", scale: [0.001, 0.001, 0.001]}}
    color: [0.78, 0.79, 0.82, 1.0]
  - name: adapter
    geometry: {{type: mesh, uri: "{MESH_URI}/adapter_{name}.stl", scale: [0.001, 0.001, 0.001]}}
    color: [0.35, 0.55, 0.85, 1.0]
  - name: sprite_body
    geometry: {{type: mesh, uri: "{MESH_URI}/sprite_pro_body.stl", scale: [0.001, 0.001, 0.001]}}
    origin: {{xyz: {fmt(t * m)}, rpy: {fmt(rpy)}}}
    color: [0.12, 0.12, 0.13, 1.0]
  - name: sprite_hotend
    geometry: {{type: mesh, uri: "{MESH_URI}/sprite_pro_hotend.stl", scale: [0.001, 0.001, 0.001]}}
    origin: {{xyz: {fmt(t * m)}, rpy: {fmt(rpy)}}}
    color: [0.85, 0.65, 0.20, 1.0]

# Simplified collisions: plate and adapter meshes (coarse, ~1-2k triangles), boxes for the Sprite.
collisions:
  - name: coupling_plate
    geometry: {{type: mesh, uri: "{MESH_URI}/coupling_plate_sigma.stl", scale: [0.001, 0.001, 0.001]}}
  - name: adapter
    geometry: {{type: mesh, uri: "{MESH_URI}/adapter_{name}.stl", scale: [0.001, 0.001, 0.001]}}
  - name: sprite_body
    geometry: {{type: box, size: {fmt(body_size * m)}}}
    origin: {{xyz: {fmt(body_c * m)}, rpy: [0.0, 0.0, 0.0]}}
  - name: sprite_inlet
    geometry: {{type: cylinder, radius: 0.003, length: 0.003}}
    origin: {{xyz: {fmt((R @ np.array([0, 0, -1.5]) + t) * m)}, rpy: [0.0, 0.0, 0.0]}}
  - name: heater_block
    geometry: {{type: box, size: {fmt(block_size * m)}}}
    origin: {{xyz: {fmt(block_c * m)}, rpy: [0.0, 0.0, 0.0]}}
  - name: nozzle
    geometry: {{type: cylinder, radius: 0.0035, length: {(TIP - z_hex) * m:.5f}}}
    origin: {{xyz: {fmt(nozzle_c * m)}, rpy: [0.0, 0.0, 0.0]}}
    collision_padding: 0.0
collision_padding: 0.002

nozzle_tcp:                    # nozzle tip, +z out of the nozzle (= tool0 +z here)
  parent: sprite_pro_link
  xyz: {fmt(np.array([0, 0, TIP]) * m)}
  rpy: [0.0, 0.0, 0.0]

# Estimated: Sprite {val('sprite_pro', 'mass'):.0f} g (public figure, 288-397 g quoted), adapter {s['adapter_mass_g']:.0f} g (CAD volume x 2.70),
# coupling plate {val('coupling_plate', 'mass'):.0f} g, cable {val('misc', 'cable_mass'):.0f} g, fasteners {val('misc', 'fasteners_mass'):.0f} g. Weigh the real assembly.
inertial:
  mass: {s['total_mass_g'] / 1000:.4f}
  cog: {fmt(np.array(s['cog_tool0_mm']) * m)}
  box_size: {fmt(np.array([bb.xlen, bb.ylen, bb.zlen]) * m)}
"""
    with open(os.path.join(HEADS_DIR, f'{HNAME}.yaml'), 'w') as f:
        f.write(txt)


if __name__ == '__main__':
    main()
