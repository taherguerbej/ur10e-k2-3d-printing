#!/usr/bin/env python3
"""Assemblies (STEP AP214, GLB), meshes, SolidWorks placement table, mass properties and ROS head catalogue entries.

  generate_assemblies.py                                    the committed project
  generate_assemblies.py --variant NAME --set KEY=VALUE     robot models only, for sensitivity studies, into --variant-dir
Options for variants: --no-cooling, --original-duct (adds the Creality fan module), --set mass.motor=150."""
import argparse
import csv
import json
import math
import os
import shutil

import cadquery as cq
import numpy as np
import trimesh

import k2cad as k
import stepio

VIS = {  # visual mesh groups: name -> (colour, component names)
    'motor': (k.DARK, ['motor_4004100081']),
    'black': (k.BLACK, ['extruder_rear_housing', 'extruder_front_shell', 'gear_rings_concept', 'reduction_gear_concept', 'fan_heatbreak_4004110136', 'fan_motor_4004110135_option', 'fan_part_blower_4010', 'silicone_sock_concept']),
    'metal': (k.STEEL, ['motor_pinion_concept', 'filament_drive_gears_concept', 'idler_lever_concept', 'idler_spring_concept', 'screws_extruder_motor', 'screws_gauge_carrier', 'screws_hotend_gauge', 'screws_hotend_carrier']),
    'boards': (k.GREEN, ['motor_encoder_board_concept', 'filament_sensor_4001090035', 'hotend_adapter_board']),
    'cream': (k.CREAM, ['filament_guide_concept', 'ptfe_connector_4004010261', 'ceramic_heater', 'hotend_adapter_connectors_concept']),
    'gauge': (k.PURPLE, ['strain_gauge_plate_4001010038']), 'heatsink': (k.TEAL, ['hotend_heatsink']), 'nozzle': (k.GOLD, ['unicorn_nozzle_with_heatbreak']),
    'carrier': (k.BLUE, ['carrier']), 'printed': (k.SKY, ['fan_tab', 'blower_bracket', 'air_duct']), 'origduct': ((0.80, 0.72, 0.10), ['original_fan_module_4004110137'])}
ELEC = {'elec_printed': (k.SKY, ['pcb_tray', 'pcb_cover']), 'elec_board': (k.GREEN, ['toolhead_board_4002010056']), 'elec_cream': (k.CREAM, ['board_connectors_concept'])}
COL = {  # collision meshes: convex hulls of component groups, frame K
    'motor': ['motor_4004100081', 'motor_encoder_board_concept'], 'extruder': ['extruder_rear_housing', 'extruder_front_shell', 'ptfe_connector_4004010261'], 'lever': ['idler_lever_concept'],
    'gauge': ['strain_gauge_plate_4001010038'], 'heatsink': ['hotend_heatsink'], 'sock': ['silicone_sock_concept'], 'fan_heatbreak': ['fan_heatbreak_4004110136'], 'fan_motor': ['fan_motor_4004110135_option'],
    'hotend_board': ['hotend_adapter_board', 'hotend_adapter_connectors_concept'], 'blower': ['fan_part_blower_4010'], 'duct': ['air_duct']}


def stl(shape, path, tol=0.1):
    cq.exporters.export(shape, path, tolerance=tol, angularTolerance=0.35)


def hull(shape, path):
    v, _ = shape.val().tessellate(0.2, 0.4)
    trimesh.Trimesh([p.toTuple() for p in v], process=False).convex_hull.export(path) if False else \
        trimesh.convex.convex_hull(np.array([p.toTuple() for p in v])).export(path)


def fmt(v):
    return '[' + ', '.join(f'{x:.6f}'.rstrip('0').rstrip('.') if abs(x) > 1e-9 else '0.0' for x in v) + ']'


def xyz_rpy(loc):
    (t, r) = loc.toTuple()
    return np.array(t) / 1000, np.radians(r)


def meshes(P, out, uri_ok=True, opt=None):
    """Write all meshes of the robot models into out/visual and out/collision; return the group names present."""
    opt = opt or {}
    vd, cd = os.path.join(out, 'visual'), os.path.join(out, 'collision')
    for d in (vd, cd):
        shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    th = k.toolhead(P, 'axial', opt.get('blower', True))
    K = {q.name: q for _, q, _ in th.walk()}
    for q in k.original_parts(P) if opt.get('orig') else []:
        K[q.name] = q
    for name, (_, ns) in {**VIS, **ELEC}.items():
        ns = [n for n in ns if n in K]
        if ns:
            stl(k.comp([K[n].shape for n in ns]), os.path.join(vd, name + '.stl'))
    for name, ns in COL.items():
        ns = [n for n in ns if n in K]
        if ns:
            hull(k.comp([K[n].shape for n in ns]), os.path.join(cd, name + '.stl'))
    stl(K['carrier'].shape, os.path.join(cd, 'carrier.stl'), 0.2)
    hull(k.comp([K['pcb_tray'].shape, K['pcb_cover'].shape]), os.path.join(cd, 'electronics.stl'))
    if opt.get('orig'):
        stl(K['original_fan_module_4004110137'].shape, os.path.join(cd, 'origduct.stl'), 0.3)
    for cfg, (br, _, _) in k.CONFIGS.items():
        root, _, _ = k.robot_assembly(P, cfg, opt.get('blower', True))
        Q = {q.name: (q, l) for _, q, l in root.walk()}
        at = lambda n: k.shape_at(*Q[n])                                  # noqa: E731
        stl(at(br), os.path.join(vd, f'bracket_{cfg}.stl')); stl(at(br), os.path.join(cd, f'bracket_{cfg}.stl'), 0.2)
        g = [n for n in Q if n.startswith('filament_guide_a')] + ['cable_clamp']
        stl(k.comp([at(n) for n in g]), os.path.join(vd, f'supports_{cfg}.stl'))
        hull(at(g[0]), os.path.join(cd, f'guide_{cfg}.stl')); hull(at('cable_clamp'), os.path.join(cd, f'clamp_{cfg}.stl'))
        stl(k.comp([at(n) for n in ('screws_flange', 'screws_tab', 'pcb_spacers', 'screws_tray')]), os.path.join(vd, f'fasteners_{cfg}.stl'))
        stl(at('ptfe_tube'), os.path.join(vd, f'tube_{cfg}.stl')); stl(at('harness'), os.path.join(vd, f'harness_{cfg}.stl'))
        if cfg == 'axial':
            stl(at('sigma_coupling_plate'), os.path.join(vd, 'coupling_plate.stl')); stl(at('sigma_coupling_plate'), os.path.join(cd, 'coupling_plate.stl'))


def head_yaml(P, cfg, mesh_dir, uri, variant, note):
    root, loc, t = k.robot_assembly(P, cfg, os.path.exists(os.path.join(mesh_dir, 'visual', 'printed.stl')) and os.path.exists(os.path.join(mesh_dir, 'collision', 'blower.stl')))
    _, M, cog = k.robot_mass(P, cfg, root)
    _, rpy = xyz_rpy(loc)
    eloc = loc * k.tray_mount(P, cfg)[0]
    et, er = xyz_rpy(eloc)
    tcp = t + [0, 0, P.tip_z]
    bb = [k.shape_at(q, l).val().BoundingBox() for _, q, l in root.walk() if q.kind not in ('routing', 'fastener', 'reference')]
    ext = [max(b.xmax for b in bb) - min(b.xmin for b in bb), max(b.ymax for b in bb) - min(b.ymin for b in bb), max(b.zmax for b in bb) - min(b.zmin for b in bb)]
    name = f'k2_plus_{cfg}' + (f'__{variant}' if variant else '')
    L = [f"""# GENERATED by k2_integration/mechanical_design/scripts/generate_assemblies.py from parameters/*.yaml. Do not edit.
# Creality K2 Plus native toolhead on our carrier, {k.CONFIGS[cfg][2]}, SIGMA V3 coupling plate.
# CONCEPTUAL GEOMETRY: recovered team CAD, official renders, listings and estimates. No part has been measured.
# Variant: {note or 'none'}
name: {name}
description: "Creality K2 Plus native toolhead, {k.CONFIGS[cfg][2]} (conceptual digital prototype)"
source: "Own parametric model (k2_integration/mechanical_design); SIGMA V3 coupling plate from its drawing"
license: "Apache-2.0 (own geometry; no third-party mesh)"
status: estimated
warning: >-
  {name}: reconstructed K2 geometry, no part measured. Shows conditional integration potential, not
  verified physical fit. Not for manufacture, not for path release.

mount_offset: {{xyz: [0.0, 0.0, 0.0], rpy: [0.0, 0.0, 0.0]}}   # printhead_base = tool0

frames:
  - name: coupling_plate
    parent: printhead_base
    xyz: {fmt([0, 0, P.plate_t / 1000])}
    rpy: [0.0, 0.0, 0.0]
  - name: k2_toolhead_link     # frame K: filament inlet, +z to the nozzle, +y front of the toolhead
    parent: coupling_plate
    xyz: {fmt((t - [0, 0, P.plate_t]) / 1000)}
    rpy: {fmt(rpy)}

visuals:"""]

    def mesh(n, sub, origin=None, color=None, pad=''):
        s = f'  - name: {n}\n    geometry: {{type: mesh, uri: "{uri}/{sub}.stl", scale: [0.001, 0.001, 0.001]}}'
        if origin is not None:
            s += f'\n    origin: {{xyz: {fmt(origin[0])}, rpy: {fmt(origin[1])}}}'
        if color:
            s += f'\n    color: [{color[0]}, {color[1]}, {color[2]}, 1.0]'
        return s
    ok = (t / 1000, rpy)
    have = lambda s: os.path.exists(os.path.join(mesh_dir, s + '.stl'))          # noqa: E731
    L.append(mesh('coupling_plate', 'visual/coupling_plate', None, k.STEEL))
    for n, c in (('bracket', k.ORANGE), ('supports', k.SKY), ('fasteners', k.DARK), ('tube', k.WHITE), ('harness', k.RED)):
        L.append(mesh(n, f'visual/{n}_{cfg}', None, c))
    L += [mesh(n, 'visual/' + n, ok, c) for n, (c, _) in VIS.items() if have('visual/' + n)]
    L += [mesh(n, 'visual/' + n, (et, er), c) for n, (c, _) in ELEC.items()]
    L.append('\n# Collision: exact meshes for our metal parts, convex hulls for the components. The tube and harness are not included.\ncollisions:')
    L.append(mesh('coupling_plate', 'collision/coupling_plate'))
    L += [mesh(n, f'collision/{n}_{cfg}') for n in ('bracket', 'guide', 'clamp')]
    L += [mesh(n, 'collision/' + n, ok) for n in list(COL) + ['carrier', 'origduct'] if have('collision/' + n)]
    L.append(mesh('electronics', 'collision/electronics', (et, er)))
    nl = max(P.nozzle_protrusion, 1.0)
    L.append(f"""  - name: nozzle
    geometry: {{type: cylinder, radius: 0.0029, length: {nl / 1000:.5f}}}
    origin: {{xyz: {fmt((tcp - [0, 0, nl / 2]) / 1000)}, rpy: [0.0, 0.0, 0.0]}}
    collision_padding: 0.0
collision_padding: 0.002

nozzle_tcp:                    # nozzle tip, +z out of the nozzle. From the CAD transforms.
  parent: k2_toolhead_link
  xyz: {fmt([0, 0, P.tip_z / 1000])}
  rpy: [0.0, 0.0, 0.0]

# Component masses are estimates (parameters/dimensions.yaml, masses); our parts = CAD volume x density.
inertial:
  mass: {M / 1000:.4f}
  cog: {fmt(cog / 1000)}
  box_size: {fmt(np.array(ext) / 1000)}
""")
    return name, '\n'.join(L), dict(tcp=tcp, M=M, cog=cog, ext=ext, root=root)


def sw_tables(P):
    """placements.csv: one line per component instance, for BuildAssemblies.bas (mm, row-major rotation)."""
    data = os.path.join(k.ROOT, 'solidworks', 'data')
    with open(os.path.join(data, 'placements.csv'), 'w', newline='') as f:
        w = csv.writer(f, lineterminator='\r\n')
        w.writerow(['assembly', 'component', 'source_folder', 'kind', 'x_mm', 'y_mm', 'z_mm', 'r11', 'r12', 'r13', 'r21', 'r22', 'r23', 'r31', 'r32', 'r33', 'subassembly'])

        def rows(name, node, skip_head=False):
            for path, q, loc in node.walk():
                if skip_head and '/K2_Toolhead' in path:
                    continue
                m = loc.wrapped.Transformation()
                R = [m.Value(i, j) for i in (1, 2, 3) for j in (1, 2, 3)]
                t = [m.Value(i, 4) for i in (1, 2, 3)]
                folder = 'custom_brackets' if q.kind == 'custom' else 'assembly_specific' if q.name in SPECIFIC else 'generated_components'
                fn = q.name + (f'__{name}' if q.name in SPECIFIC else '')
                w.writerow([name, fn, folder, q.kind] + [f'{x:.6f}' for x in t] + [f'{x:.9f}' for x in R] + [path.split('/')[-1]])
        rows('K2_Toolhead_Complete', k.toolhead(P, 'axial'))
        for cfg, (_, fn, _) in k.CONFIGS.items():
            rows(fn, k.robot_assembly(P, cfg)[0])


SPECIFIC = {'screws_bracket_carrier', 'locating_pins_3mm', 'screws_filament_guide', 'screws_cable_clamp', 'ptfe_tube', 'harness', 'pcb_spacers', 'screws_tray'}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--set', action='append', default=[], metavar='KEY=VALUE')
    ap.add_argument('--variant'); ap.add_argument('--variant-dir', default=os.path.join(k.ROOT, 'validation', 'variants'))
    ap.add_argument('--no-cooling', action='store_true'); ap.add_argument('--original-duct', action='store_true')
    ap.add_argument('--configs', default='axial,lbracket,offset')
    a = ap.parse_args()
    P = k.Params(a.set)
    if a.variant:
        d = os.path.join(os.path.abspath(a.variant_dir), a.variant)
        meshes(P, d, opt=dict(blower=not a.no_cooling, orig=a.original_duct))
        for cfg in a.configs.split(','):
            n, txt, s = head_yaml(P, cfg, d, 'file://' + d, a.variant, f"{a.set} no_cooling={a.no_cooling} original_duct={a.original_duct}")
            open(os.path.join(d, n + '.yaml'), 'w').write(txt)
            print(f"{n}: TCP {s['tcp'].round(1)}, {s['M']:.0f} g")
        return
    if a.set or a.no_cooling or a.original_duct:
        raise SystemExit('overrides need --variant NAME: the committed project always comes from the parameter files')
    adir = os.path.join(k.ROOT, 'cad', 'assemblies')
    os.makedirs(adir, exist_ok=True)
    th = k.toolhead(P)
    for n, node, e in [('K2_Toolhead_Complete', th, 0), ('K2_Toolhead_Exploded', th, 1), ('K2_Original_Head_Concept', k.toolhead(P, variant='original'), 0)]:
        asm = k.to_assembly(node, e)
        stepio.write_assembly(asm, os.path.join(adir, n + '.step')); asm.export(os.path.join(adir, n + '.glb'), tolerance=.15, angularTolerance=.4)
    exploded = cq.Assembly(name='UR10e_K2_Mounting_Exploded')
    spec = os.path.join(adir, 'assembly_specific')
    shutil.rmtree(spec, ignore_errors=True); os.makedirs(spec)
    for i, (cfg, (_, fn, _)) in enumerate(k.CONFIGS.items()):
        root, _, _ = k.robot_assembly(P, cfg)
        asm = k.to_assembly(root)
        stepio.write_assembly(asm, os.path.join(adir, fn + '.step')); asm.export(os.path.join(adir, fn + '.glb'), tolerance=.15, angularTolerance=.4)
        ex = k.to_assembly(root, 1)
        ex.name = fn + '_Exploded'
        exploded.add(ex, name=fn + '_Exploded', loc=cq.Location(cq.Vector(320 * i, 0, 0)))
        for _, q, _ in root.walk():
            if q.name in SPECIFIC:
                stepio.write_part(q.shape, f'{q.name}__{fn}', q.color, os.path.join(spec, f'{q.name}__{fn}.step'))
    for _, q, _ in th.walk():
        if q.name in SPECIFIC:
            stepio.write_part(q.shape, f'{q.name}__K2_Toolhead_Complete', q.color, os.path.join(spec, f'{q.name}__K2_Toolhead_Complete.step'))
    stepio.write_assembly(exploded, os.path.join(adir, 'UR10e_K2_Mounting_Exploded.step'))
    exploded.export(os.path.join(adir, 'UR10e_K2_Mounting_Exploded.glb'), tolerance=.15, angularTolerance=.4)
    sw_tables(P)
    md = os.path.join(k.ROOT, 'meshes')
    meshes(P, md)
    ros = os.path.join(k.WS, 'src', 'printhead_description', 'meshes', 'k2_plus')
    shutil.rmtree(ros, ignore_errors=True); shutil.copytree(md, ros)
    summ = {'units': 'mm, g; tool0 frame', 'status': 'conceptual geometry, not measured', 'configs': {}}
    for cfg in k.CONFIGS:
        n, txt, s = head_yaml(P, cfg, md, 'package://printhead_description/meshes/k2_plus', None, None)
        open(os.path.join(k.WS, 'src', 'printhead_catalog', 'config', 'heads', n + '.yaml'), 'w').write(txt)
        it, M, cog = k.robot_mass(P, cfg, s['root'])
        summ['configs'][cfg] = {'head': n, 'tcp_tool0_mm': s['tcp'].round(3).tolist(), 'lateral_offset_mm': round(float(math.hypot(*s['tcp'][:2])), 2), 'total_mass_g': round(M, 1), 'cog_tool0_mm': cog.round(2).tolist(),
                                'static_moment_flange_down_Nm': round(M * 9.81e-6 * math.hypot(cog[0], cog[1]), 4), 'static_moment_flange_horizontal_Nm': round(M * 9.81e-6 * float(np.linalg.norm(cog[1:])), 4),
                                'extent_mm': np.round(s['ext'], 1).tolist(), 'items_g': [[a_, round(b_, 1), c_.round(1).tolist()] for a_, b_, c_ in it]}
        print(f"{n}: TCP {s['tcp'].round(1)}, {M:.0f} g, CoG {cog.round(1)}, extent {np.round(s['ext'], 0)}")
    json.dump(summ, open(os.path.join(k.ROOT, 'validation', 'mass_properties.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
