#!/usr/bin/env python3
"""List the hole features of a STEP file, to feed sprite_pro_params.yaml from real CAD (or a 3D scan model).

Use it when a manufacturer / measured STEP of the Sprite Pro becomes available (e.g. downloaded by hand from
GrabCAD, or modelled in SolidWorks / MecAgent from caliper measurements):
  1. python step_features.py part.step                      # bbox + cylindrical faces grouped by diameter/axis
  2. pick the frame: --origin = filament inlet on the top face (model coordinates), --axes = how the model axes
     map to sprite_pro_link (+z towards the nozzle, +y back face -> motor side), e.g. --axes x,-z,y
  3. python step_features.py part.step --origin X,Y,Z --axes ... --max-dia 4 --yaml
     prints candidate params lines (status third_party_measured or measured, as you declare with --status)
  4. copy the values into hardware/mechanical/sprite_pro/sprite_pro_params.yaml, re-run sprite_adapters.py,
     then the simulation (scripts/run_v2_simulation.sh). Nothing is written automatically: a human checks.
Needs cadquery (same venv as sprite_adapters.py).
"""
import argparse
import collections

import cadquery as cq
import numpy as np


def axes_matrix(spec):
    """'x,-z,y' -> rows of sprite_pro_link axes expressed in model axes."""
    unit = {'x': np.array([1., 0, 0]), 'y': np.array([0, 1., 0]), 'z': np.array([0, 0, 1.])}
    rows = []
    for s in spec.split(','):
        s = s.strip()
        rows.append(-unit[s[1]] if s.startswith('-') else unit[s])
    M = np.array(rows)
    if abs(abs(np.linalg.det(M)) - 1) > 1e-9:
        raise SystemExit('--axes must be a permutation with signs')
    return M


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('step')
    ap.add_argument('--origin', default='0,0,0')
    ap.add_argument('--axes', default='x,y,z')
    ap.add_argument('--min-dia', type=float, default=1.5, help='ignore fillets and tiny arcs')
    ap.add_argument('--max-dia', type=float, default=8.0)
    ap.add_argument('--yaml', action='store_true')
    ap.add_argument('--status', default='third_party_measured', choices=['third_party_measured', 'measured'])
    a = ap.parse_args()
    s = cq.importers.importStep(a.step)
    bb = s.val().BoundingBox()
    o = np.array([float(v) for v in a.origin.split(',')])
    M = axes_matrix(a.axes)
    print(f'bbox (model) x {bb.xmin:.2f}..{bb.xmax:.2f}  y {bb.ymin:.2f}..{bb.ymax:.2f}  z {bb.zmin:.2f}..{bb.zmax:.2f}'
          f'  size {bb.xlen:.2f} x {bb.ylen:.2f} x {bb.zlen:.2f} mm')
    groups = collections.defaultdict(set)
    for f in s.faces().vals():
        if f.geomType() != 'CYLINDER':
            continue
        cyl = f._geomAdaptor().Cylinder()
        ax = cyl.Axis()
        d = M @ np.array([ax.Direction().X(), ax.Direction().Y(), ax.Direction().Z()])
        p = M @ (np.array([ax.Location().X(), ax.Location().Y(), ax.Location().Z()]) - o)
        dia = round(2 * cyl.Radius(), 2)
        if dia > a.max_dia or dia < a.min_dia:
            continue
        ax_name = 'xyz'[int(np.argmax(np.abs(d)))]
        # a hole axis is a line: keep the two coordinates across the axis
        across = tuple(round(float(v), 2) for i, v in enumerate(p) if 'xyz'[i] != ax_name)
        groups[(dia, ax_name)].add(across)
    for (dia, ax_name), pts in sorted(groups.items()):
        pts = sorted(pts)
        print(f'Ø{dia} mm, axis {ax_name} (sprite_pro_link), {len(pts)} distinct: {pts}')
        if len(pts) >= 2:
            P = np.array(pts)
            dd = np.linalg.norm(P[:, None] - P[None], axis=2)
            print(f'   pairwise distances [mm]: {sorted(set(float(x) for x in np.round(dd[np.triu_indices(len(P), 1)], 2)))}')
        if a.yaml and ax_name == 'y':
            print(f'   candidate: mount_holes_xz: {{value: {[list(p) for p in pts]}, status: {a.status}, '
                  f'src: "{a.step.split("/")[-1]}, Ø{dia} holes, axis y"}}')


if __name__ == '__main__':
    main()
