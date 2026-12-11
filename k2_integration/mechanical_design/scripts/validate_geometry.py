#!/usr/bin/env python3
"""Geometry checks of the generated project. Writes validation/validation_report.md and validation_report.json.
Exit code 1 if a check fails. Checks geometry against the parameter files, NOT against physical parts."""
import csv
import glob
import json
import multiprocessing
import os
import sys

import cadquery as cq
import numpy as np
import trimesh
import yaml

import k2cad as k
import stepio
from generate_components import components

# Pairs that overlap on purpose: a screw core in its tapped hole, the filament gripped between the two hobs.
THREAD = 'fastener'
BR = {'bracket_axial_bridge', 'bracket_l', 'bracket_offset'}
TAPPED = {'screws_gauge_carrier': {'carrier'}, 'screws_hotend_carrier': {'carrier'}, 'screws_hotend_gauge': {'hotend_heatsink'}, 'screws_board': {'pcb_tray'},
          'screws_tray': {'pcb_spacers'} | BR, 'screws_bracket_carrier': {'carrier'}, 'screws_flange': {'ur10e_flange_reference'}, 'screws_filament_guide': BR, 'screws_cable_clamp': BR}


REMOVABLE = {'blower_bracket', 'fan_part_blower_4010', 'air_duct', 'board_connectors_concept', 'pcb_cover', 'pcb_tray', 'toolhead_board_4002010056', 'screws_board',
             'fan_heatbreak_4004110136', 'hotend_adapter_board', 'hotend_adapter_connectors_concept'}


def _boxes(shape):
    return [(x, x.BoundingBox()) for x in shape.Solids()]


def _near(A, B, m=0.0):
    return not (A.xmax < B.xmin - m or B.xmax < A.xmin - m or A.ymax < B.ymin - m or B.ymax < A.ymin - m or A.zmax < B.zmin - m or B.zmax < A.zmin - m)


def volume(a, b):
    """Common volume, solid by solid, with a bounding-box test first."""
    v, bs = 0.0, _boxes(b)
    for s, A in _boxes(a):
        for t, B in bs:
            if _near(A, B):
                x = s.intersect(t)
                v += sum(q.Volume() for q in x.Solids()) if x else 0.0
    return v


def pairs(node):
    """Unintended overlaps, screw/tapped-hole overlaps, and parts that sit against each other (gap < 0.03 mm)."""
    it = [(q, k.shape_at(q, l).val()) for _, q, l in node.walk()]
    bb = [s.BoundingBox() for _, s in it]
    bad, thread, contact = [], [], []
    for i in range(len(it)):
        for j in range(i + 1, len(it)):
            if not _near(bb[i], bb[j], 0.03):
                continue
            (q, s), (r, t) = it[i], it[j]
            v = volume(s, t)
            if v > 0.05:
                (thread if r.name in TAPPED.get(q.name, ()) or q.name in TAPPED.get(r.name, ()) else bad).append((q.name, r.name, round(v, 2)))
            elif THREAD not in (q.kind, r.kind) and s.distance(t) < 0.03:
                contact.append((q.name, r.name))
    return bad, thread, contact


def _job(c):
    P = k.Params()
    return pairs(k.toolhead(P) if c == 'head' else k.robot_assembly(P, c)[0])


def filament_path(P, node):
    """A straight 1.75 mm filament from the fitting to the nozzle seat must not touch anything except the two hobs."""
    Q = {q.name: k.shape_at(q, l).val() for _, q, l in node.walk()}
    f = k.cyl('z', 0, 0, P.extruder_top_z - 2.4, P.tip_z - 1.4, 1.74).val()
    return {n: round(volume(f, s), 2) for n, s in Q.items() if volume(f, s) > 0.01}


def main():
    P = k.Params()
    R, lines, fail = {}, [], []

    def check(group, name, ok, detail=''):
        R.setdefault(group, []).append({'check': name, 'ok': bool(ok), 'detail': detail})
        if not ok:
            fail.append(f'{group}: {name} {detail}')

    nodes = {'K2_Toolhead_Complete': k.toolhead(P), 'K2_Original_Head_Concept': k.toolhead(P, variant='original')}
    nodes.update({fn: k.robot_assembly(P, c)[0] for c, (_, fn, _) in k.CONFIGS.items()})

    # 1 solids
    shapes = {q.name: q.shape.val() for _, _, q in components(P)} | {n: k.build_custom(P, n).val() for n in P.parts}
    for n, s in shapes.items():
        check('Solids', n, s.isValid() and s.Volume() > 0 and len(s.Solids()) > 0, f'{len(s.Solids())} solid(s), {s.Volume():.0f} mm3')
    # 2 STEP round trip of every file
    for f in sorted(glob.glob(os.path.join(k.ROOT, 'cad', '*', '*.step'))):
        n = os.path.splitext(os.path.basename(f))[0]
        got = stepio.read_assembly(f)
        sch = stepio.schema_of(f)
        if n in shapes:
            v = sum(s.Volume() for _, s, _ in got)
            b0, b1 = shapes[n].BoundingBox(), got[0][1].BoundingBox()
            db = max(abs(getattr(b0, a) - getattr(b1, a)) for a in ('xmin', 'ymin', 'zmin', 'xmax', 'ymax', 'zmax'))
            check('STEP parts', n, len(got) == 1 and abs(v - shapes[n].Volume()) < 1e-3 * shapes[n].Volume() and db < 0.02 and got[0][0].split('/')[-1] == n and got[0][2] is not None,
                  f'volume {v:.0f}, box error {db:.4f} mm, name {got[0][0]}, colour {"kept" if got[0][2] else "LOST"}')
    for fn, node in list(nodes.items()) + [('K2_Toolhead_Exploded', nodes['K2_Toolhead_Complete']), ('UR10e_K2_Mounting_Exploded', None)]:
        f = os.path.join(k.ROOT, 'cad', 'assemblies', fn + '.step')
        got = stepio.read_assembly(f)
        want = [(p + '/' + q.name, k.shape_at(q, l).val(), q.color) for p, q, l in node.walk()] if node else \
            [(None, None, None)] * sum(len(list(nodes[x].walk())) for x in (v[1] for v in k.CONFIGS.values()))
        check('STEP assemblies', fn + ': components', len(got) == len(want), f'{len(got)} of {len(want)}, {stepio.schema_of(f)}')
        check('STEP assemblies', fn + ': one fused solid?', len(got) > 1, f'{sum(len(s.Solids()) for _, s, _ in got)} separate solids')
        check('STEP assemblies', fn + ': colours', all(c for _, _, c in got), '')
        if node and 'Exploded' not in fn:
            gm = {g[0].split('/')[-1]: g for g in got}
            worst, miss = 0, []
            for p, s, _ in want:
                n = p.split('/')[-1]
                if n not in gm:
                    miss.append(n); continue
                worst = max(worst, (s.Center() - gm[n][1].Center()).Length)
                if [x for x in p.split('/')][-2] not in gm[n][0]:
                    miss.append('hierarchy of ' + n)
            check('STEP assemblies', fn + ': names, hierarchy', not miss, ', '.join(miss))
            check('STEP assemblies', fn + ': placements', worst < 0.01, f'largest centre error {worst:.4f} mm')
    # 3 interference
    tables = {}
    todo = [c for c in ['head'] + list(k.CONFIGS)]
    with multiprocessing.get_context('spawn').Pool(4) as pool:
        res = pool.map(_job, todo)
    for c, (bad, thread, contact) in zip(todo, res):
        fn = 'K2_Toolhead_Complete' if c == 'head' else k.CONFIGS[c][1]
        tables[fn] = dict(unintended=bad, threads=thread, contacts=contact)
        check('Interference', fn, not bad, f'{len(bad)} unintended, {len(thread)} screws in tapped holes, {len(contact)} face contacts' + ('' if not bad else ': ' + '; '.join(f'{a} / {b} {v} mm3' for a, b, v in bad)))
    # 4 filament path, TCP, axis
    fp = filament_path(P, nodes['K2_Toolhead_Complete'])
    check('Filament', 'straight 1.75 mm path from connector to nozzle', set(fp) <= {'filament_drive_gears_concept'}, f'touches {fp or "nothing"}')
    for cfg, (_, fn, _) in k.CONFIGS.items():
        root, loc, t = k.robot_assembly(P, cfg)
        check('Routing', fn + ': bend radii', k.BEND[P.ptfe_od] >= 24.9 and k.BEND[5.5] >= 8, f'PTFE tube {k.BEND[P.ptfe_od]:.0f} mm, harness {k.BEND[5.5]:.1f} mm (smallest corner)')
        Q = {q.name: k.shape_at(q, l).val() for _, q, l in root.walk()}
        b = Q['unicorn_nozzle_with_heatbreak'].BoundingBox()
        tip = np.array([(b.xmin + b.xmax) / 2, (b.ymin + b.ymax) / 2, b.zmax])
        y = yaml.safe_load(open(os.path.join(k.WS, 'src', 'printhead_catalog', 'config', 'heads', f'k2_plus_{cfg}.yaml')))
        fr = {f['name']: f for f in y['frames']}
        ros = 1000 * (np.array(fr['coupling_plate']['xyz']) + fr['k2_toolhead_link']['xyz'] + np.array(y['nozzle_tcp']['xyz']))
        check('TCP', fn, np.linalg.norm(tip - ros) < 0.01, f'CAD {tip.round(3).tolist()}, ROS {ros.round(3).tolist()} mm')
        low = max((s.BoundingBox().zmax, n) for n, s in Q.items() if n not in ('unicorn_nozzle_with_heatbreak', 'ptfe_tube', 'harness'))
        check('TCP', fn + ': nozzle is the lowest point', low[0] < tip[2], f'next is {low[1]}, {tip[2] - low[0]:.1f} mm above the tip')
        d = min((Q['ptfe_tube'].distance(s), n) for n, s in Q.items() if n not in ('ptfe_tube', 'ptfe_connector_4004010261') and not n.startswith('filament_guide_a'))
        check('Routing', fn + ': PTFE tube clearance', d[0] > 1.0, f'{d[0]:.1f} mm to {d[1]}')
        d = min((Q['harness'].distance(s), n) for n, s in Q.items() if n not in ('harness', 'board_connectors_concept', 'cable_clamp', 'pcb_cover', 'toolhead_board_4002010056'))
        check('Routing', fn + ': harness clearance', d[0] > 0.5, f'{d[0]:.1f} mm to {d[1]}')
        # screwdriver access: a 6 mm tool, 60 mm long, behind the head of the assembly screws
        for nm, pts in access_points(P, cfg, t).items():
            hit = []
            for p0, d0 in pts:
                tool = cq.Workplane(cq.Plane(origin=tuple(np.array(p0) - np.array(d0) * 3.3), normal=tuple(-np.array(d0, float)))).circle(2.2).extrude(60).val()
                hit += [n for n, s in Q.items() if n not in ('ptfe_tube', 'harness') and volume(tool, s) > 0.5]
            hit = sorted(set(hit))
            # removable modules are an assembly-order constraint, anything else is a design error
            check('Screw access', f'{fn}: {nm}', set(hit) <= REMOVABLE, 'free for a 4.4 mm driver' if not hit else 'only after removing ' + ', '.join(hit))
        # 5 ROS meshes
        for f in y['visuals']:
            u = f['geometry']['uri'].split('k2_plus/')[-1]
            p1, p2 = (os.path.join(d_, u) for d_ in (os.path.join(k.ROOT, 'meshes'), os.path.join(k.WS, 'src', 'printhead_description', 'meshes', 'k2_plus')))
            same = open(p1, 'rb').read() == open(p2, 'rb').read()
            if not same:
                check('ROS meshes', f'{fn}: {u}', False, 'differs from the CAD export')
        m = trimesh.load(os.path.join(k.ROOT, 'meshes', 'visual', f'bracket_{cfg}.stl'))
        bb = Q[k.CONFIGS[cfg][0]].BoundingBox()
        e = np.abs(np.array(m.bounds).ravel() - [bb.xmin, bb.ymin, bb.zmin, bb.xmax, bb.ymax, bb.zmax]).max()
        check('ROS meshes', f'{fn}: bracket mesh bounds', e < 0.1, f'{e:.3f} mm from the CAD box; all visual meshes identical to the CAD export')
    # 6 tables for SolidWorks agree with the files
    need = {(r['source_folder'], r['component']) for r in csv.DictReader(open(os.path.join(k.ROOT, 'solidworks', 'data', 'placements.csv')))}
    miss = [c for f, c in need if not os.path.exists(os.path.join(k.ROOT, 'cad', 'assemblies' if f == 'assembly_specific' else '', f, c + '.step'))]
    check('SolidWorks tables', 'every placed component has a STEP file', not miss, ', '.join(miss) or f'{len(need)} files')

    mp = json.load(open(os.path.join(k.ROOT, 'validation', 'mass_properties.json')))['configs']
    n_ok = sum(c['ok'] for g in R.values() for c in g); n = sum(len(g) for g in R.values())
    lines += ['# Geometry report: CAD consistency checks', '', f'**{n_ok} of {n} CAD consistency checks pass.** Generated by `scripts/validate_geometry.py`; do not edit.', '',
              'These checks compare the CAD, STEP, meshes and robot model with the parameter files. They do not show that the parts fit real Creality components: no component has been measured.', '',
              '| Configuration | TCP in tool0 (mm) | Lateral offset (mm) | Mass (g) | Centre of gravity (mm) | Extent (mm) |', '|---|---|---|---|---|---|']
    for c, d in mp.items():
        lines.append(f"| {k.CONFIGS[c][2]} | {d['tcp_tool0_mm']} | {d['lateral_offset_mm']} | {d['total_mass_g']:.0f} | {d['cog_tool0_mm']} | {d['extent_mm']} |")
    lines.append('')
    for g, cs in R.items():
        good = [c for c in cs if c['ok']]
        lines += [f'## {g}: {len(good)} of {len(cs)} pass', '']
        show = cs if g not in ('Solids', 'STEP parts') else [c for c in cs if not c['ok']]
        if not show:
            lines += [f'All {len(cs)} files pass; details in the JSON file.', '']
            continue
        lines += ['| Check | Result | Detail |', '|---|---|---|'] + [f"| {c['check']} | {'pass' if c['ok'] else '**FAIL**'} | {c['detail']} |" for c in show] + ['']
    lines += ['## Intended contacts and thread engagements', '', 'Screws overlap their tapped holes because the hole is drawn at core diameter. Full lists are in the JSON file.', '']
    for fn, t in tables.items():
        lines.append(f"- **{fn}**: {len(t['threads'])} thread engagements, {len(t['contacts'])} face contacts.")
    open(os.path.join(k.ROOT, 'validation', 'validation_report.md'), 'w').write('\n'.join(lines) + '\n')
    json.dump({'checks': R, 'interference': tables}, open(os.path.join(k.ROOT, 'validation', 'validation_report.json'), 'w'), indent=1)
    print(f'{n_ok}/{n} checks pass')
    for f in fail:
        print('FAIL', f)
    sys.exit(bool(fail))


def access_points(P, cfg, t):
    """Head position and insertion direction of the screws used for service, in tool0."""
    s = -1 if cfg == 'axial' else 1
    W = lambda x, y, z: (s * x, t[1] + s * y, t[2] + z)                                # noqa: E731
    f = (0, -s, 0)
    d = {'extruder (2 front screws)': [(W(P.ear1_x, P.extruder_front_y, P.ear1_z), f), (W(P.ear2_x, P.extruder_front_y, P.ear2_z), f)],
         'hotend (2 front screws)': [(W(q * P.hs_front_scr_x / 2, P.hs_front_y - P.hs_front_cbore, P.hs_scr_z), f) for q in (-1, 1)]}
    d['hotend with strain-gauge plate (4 screws from below)'] = [(W(x, y, P.gauge_bottom_z), (0, 0, -1)) for x in (-P.gauge_corner_x / 2, P.gauge_corner_x / 2) for y in (P.gauge_corner_y_1, P.gauge_corner_y_2)]
    if cfg != 'lbracket':
        d['carrier (6 side screws)'] = [((q * P.outer_x, t[1] + s * P.joint_y, t[2] + z), (-q, 0, 0)) for q in (-1, 1) for z in (P.joint_z_1, P.joint_z_2, P.joint_z_3)]
    else:
        d['carrier (4 front screws)'] = [(W(a * P.tray_scr_x, P.car_front_y, P.pcb_centre_z + b * P.tray_scr_z), f) for a in (-1, 1) for b in (-1, 1)]
    return d


if __name__ == '__main__':
    main()
