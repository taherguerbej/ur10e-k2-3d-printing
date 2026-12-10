#!/usr/bin/env python3
"""Individual STEP files of the Creality components, the original-head concepts, the fasteners and the robot interface.
Output: cad/generated_components/*.step (frame K; boards in frame E; flange parts in tool0), component_index.csv."""
import csv
import os

import k2cad as k
import stepio

FRAMES = {'E': 'E (board tray)', 'K': 'K (k2_toolhead_link)', 'tool0': 'tool0'}


def components(P):
    ext, hot, cool, brd = k.extrusion_parts(P), k.hotend_parts(P), k.cooling_parts(P), k.board_parts(P)
    rows = [('Extrusion system', 'K', q) for q in ext] + [('Hotend assembly', 'K', q) for q in hot] + [('Cooling system', 'K', q) for q in cool]
    rows += [('Electronics', 'E', q) for q in brd + k.tray_mount(P, 'axial')[1]]
    rows += [('Original head, concept', 'K', q) for q in k.original_parts(P)] + [('Robot interface', 'tool0', q) for q in k.flange_parts(P)]
    return [r for r in rows if r[2].kind != 'custom']


def main():
    P = k.Params()
    out = os.path.join(k.ROOT, 'cad', 'generated_components')
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(out):
        if f.endswith('.step'):
            os.remove(os.path.join(out, f))
    rows = components(P)
    with open(os.path.join(out, 'component_index.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['file', 'subassembly', 'reference', 'description', 'frame', 'geometry_status', 'solids', 'volume_mm3', 'size_x_mm', 'size_y_mm', 'size_z_mm'])
        for sub, frame, q in rows:
            stepio.write_part(q.shape, q.name, q.color, os.path.join(out, q.name + '.step'))
            b = q.shape.val().BoundingBox()
            w.writerow([q.name + '.step', sub, q.ref, q.label, FRAMES[frame], q.status, len(q.shape.val().Solids()), round(q.shape.val().Volume(), 1), round(b.xlen, 2), round(b.ylen, 2), round(b.zlen, 2)])
    print(f'{len(rows)} component STEP files -> cad/generated_components')


if __name__ == '__main__':
    main()
