#!/usr/bin/env python3
"""STEP files of our own parts (cad/custom_brackets) and the neutral tables read by the SolidWorks macros
(solidworks/data): parameters.csv, derived.csv, parts.csv, features.csv. Also parameters/dimension_sources.csv."""
import csv
import os

import k2cad as k
import stepio

COLORS = {'carrier': k.BLUE, 'bracket_axial_bridge': k.ORANGE, 'bracket_l': k.ORANGE, 'bracket_offset': k.ORANGE}


PLACING = ['a1_tz', 'a2_offset_y', 'a2_inlet_z', 'a3_ty', 'a3_inlet_z', 'tray_front_y', 'pcb_centre_z', 'outer_x', 'a3_tray_spacer', 'a3_tray_y', 'foot_z', 'a3_wall_y0',
           'plate_t', 'car_rear_y', 'car_front_y', 'tray_t', 'tray_scr_x', 'tray_scr_z', 'tray_side_x', 'joint_y', 'joint_z_1', 'joint_z_2', 'joint_z_3', 'pin_z', 'a1_tube_z', 'a2_leg_y0',
           'a2_leg_y1', 'a3_wall_y1', 'carrier_top_z', 'blower_x', 'blower_y0', 'blower_t', 'blower_w', 'blower_z1', 'tip_z', 'pcb_standoff', 'foot_t']


def moves(P, name):
    """True if a change of this parameter moves or reshapes a component that only the Python scripts generate."""
    v = dict(P.base)
    v[name] += 1.0
    for n, e in P.custom['derived'].items():
        v[n] = k.ev(e, v)
    return any(abs(v[n] - P.v[n]) > 1e-9 for n in PLACING)


def main():
    P = k.Params()
    out, data = os.path.join(k.ROOT, 'cad', 'custom_brackets'), os.path.join(k.ROOT, 'solidworks', 'data')
    os.makedirs(out, exist_ok=True); os.makedirs(data, exist_ok=True)
    W = lambda n: csv.writer(open(os.path.join(data, n), 'w', newline=''), lineterminator='\r\n')          # noqa: E731
    w = W('parameters.csv')
    w.writerow(['name', 'value', 'unit', 'status', 'moves_components'])
    raw = P.raw['dimensions']
    owner = {}
    for n, d in raw.items():
        for m in k.flatten(n, d['value']):
            owner[m] = d
    for n, x in P.base.items():
        w.writerow([n, repr(x), owner[n]['unit'], owner[n]['status'], 'yes' if moves(P, n) or owner[n]['status'] != 'design' else 'no'])
    w = W('derived.csv')
    w.writerow(['name', 'expression', 'value_mm_for_checking'])
    for n, e in P.custom['derived'].items():
        w.writerow([n, e, repr(round(P.v[n], 6))])
    wp, wf = W('parts.csv'), W('features.csv')
    wp.writerow(['part', 'title', 'frame', 'material', 'volume_mm3', 'xmin', 'ymin', 'zmin', 'xmax', 'ymax', 'zmax', 'feature_count'])
    wf.writerow(['part', 'feature', 'operation', 'shape', 'axis', 'arguments (expressions, separated by ; and points by |)'])
    for n, d in P.parts.items():
        s = k.build_custom(P, n)
        v = s.val()
        if len(v.Solids()) != 1 or not v.isValid():
            raise SystemExit(f'{n}: {len(v.Solids())} solids, valid={v.isValid()}')
        stepio.write_part(s, n, COLORS.get(n, k.SKY), os.path.join(out, n + '.step'))
        b = v.BoundingBox()
        wp.writerow([n, d['title'].replace(', ', ' - '), d['frame'], P.mat[d['material']]['solidworks_name'], round(v.Volume(), 2)] +
                    [round(x, 4) for x in (b.xmin, b.ymin, b.zmin, b.xmax, b.ymax, b.zmax)] + [len(d['features'])])
        for f in d['features']:
            if f[2] == 'box':
                ax, args = '', ';'.join(str(a) for a in f[3:])
            elif f[2] == 'poly':
                ax, args = f[3], ';'.join([str(f[4]), str(f[5])] + [f'{a}|{b_}' for a, b_ in f[6]])
            else:
                ax, args = f[3], ';'.join(str(a) for a in f[4:])
            wf.writerow([n, f[0], f[1], f[2], ax, args.replace(' ', '')])
    with open(os.path.join(k.PAR, 'dimension_sources.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['name', 'value', 'unit', 'status', 'confidence', 'physical_verification_required', 'checklist_line', 'source', 'note'])
        src = P.raw['sources']
        for n, d in raw.items():
            w.writerow([n, d['value'], d['unit'], d['status'], d['confidence'], 'yes' if d['verify'] else 'no', d.get('cl', ''), src[d['source']], d.get('note', '')])
        for n, d in P.raw['masses'].items():
            w.writerow(['mass_' + n, d['value'], 'g', d['status'], d['confidence'], 'yes' if d['verify'] else 'no', d.get('cl', ''), src[d['source']], d.get('note', '')])
    print(f'{len(P.parts)} custom parts -> cad/custom_brackets, solidworks/data')


if __name__ == '__main__':
    main()
