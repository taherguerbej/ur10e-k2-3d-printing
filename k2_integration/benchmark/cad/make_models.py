#!/usr/bin/env python3
"""Parametric benchmark parts (CadQuery) -> STEP + binary STL + parts.json. Units mm. Usage: make_models.py [OUT_DIR]"""
import json, sys
from pathlib import Path
import cadquery as cq

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent
WALL = 0.90                       # two beads of 0.45 mm: the slicer fills it exactly, without gap fill
P = dict(
    square=dict(size=(30.0, 30.0, 0.3)),
    cube=dict(size=(20.0, 20.0, 10.0), wall=WALL, floor=0.9),                        # open top: no bridging needed
    towers=dict(size=(10.0, 10.0, 10.0), wall=WALL, floor=0.0, gap=15.0, n=2))       # square tubes, open at both ends


def shell(size, wall=0.0, floor=0.0):
    x, y, z = size; b = cq.Workplane().box(x, y, z, centered=(True, True, False))
    if wall: b = b.cut(cq.Workplane(origin=(0, 0, floor)).box(x - 2 * wall, y - 2 * wall, z, centered=(True, True, False)))
    return b


def build(p):
    a = shell(p['size'], p.get('wall', 0), p.get('floor', 0)); n = p.get('n', 1)
    if n == 1: return a
    d = p['size'][0] + p['gap']
    return cq.Workplane(obj=cq.Compound.makeCompound([a.translate(((i - (n - 1) / 2) * d, 0, 0)).val() for i in range(n)]))


OUT.mkdir(parents=True, exist_ok=True); R = {}
for k, p in P.items():
    s = build(p); cq.exporters.export(s, str(OUT / f'{k}.step')); cq.exporters.export(s, str(OUT / f'{k}.stl'), tolerance=0.01, angularTolerance=0.1)
    v = s.val(); bb = v.BoundingBox(); R[k] = dict(parameters=p, volume_mm3=round(sum(x.Volume() for x in s.solids().vals()), 4), bounding_box_mm=[round(x, 4) for x in (bb.xlen, bb.ylen, bb.zlen)], solids=len(s.solids().vals()), valid=all(x.isValid() for x in s.solids().vals()))
    print(k, R[k])
(OUT / 'parts.json').write_text(json.dumps(R, indent=1) + '\n')
