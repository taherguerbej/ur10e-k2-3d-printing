#!/usr/bin/env python3
"""Convert the previous SIGMA team's print-head CAD (STEP, 3DEXPERIENCE R2026x) into grouped STL meshes.

Input (the team's "Dossier technique/Prototype_final" folder):
  Projet_mrs_tete_vf A.1.stp           head assembly (bracket, extruder, NEMA 14, heat block, fans, screws)
  Projet_MRS_plaque_support_vf A.1.stp coupling plate (UR ISO 9409-1-50-4-M6 side + tab for the bracket)
Output: third_party/sigma_v3_cad/*.stl (mm, all in the head assembly's STEP frame) + parts.json (volumes).
third_party/ is gitignored: the team's CAD is not redistributed with this workspace.

The plate is moved into the head assembly frame using the bolt pattern (measured 2026-11-19):
  plate tab holes (x -51.16 / -35.16, y +-15) <- bracket top-face holes (x 10 / 40, y 12 / 28);
  head frame -> plate frame = Rz(+90 deg), then translate (-23.16, -25.0, 0) mm.
  The bracket's top face (z = 0) lies on the plate's free face (z = 0); the plate's centring boss
  (z 6..9) goes into the UR flange.

Needs gmsh (OpenCASCADE STEP import), which is not a ROS dependency. Use a throwaway venv:
  python3 -m venv /tmp/cadvenv && /tmp/cadvenv/bin/pip install gmsh numpy
  /tmp/cadvenv/bin/python scripts/convert_sigma_cad.py "<.../Prototype_final>"
"""
import json
import os
import re
import struct
import sys

import gmsh
import numpy as np

WS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(WS, 'third_party', 'sigma_v3_cad')
HEAD = 'Projet_mrs_tete_vf A.1.stp'
PLATE = 'Projet_MRS_plaque_support_vf A.1.stp'

# group by solid name (first match wins); unnamed small solids are screws/bolts
GROUPS = [
    ('bracket', r'equerre'),
    ('motor', r'moteur'),
    ('hotend', r'Blocchauffant'),
    ('fans', r'3010|D3010|DC3010'),
    ('extruder', r'extrud|reglage|Spur gear|spring|axe'),
    ('hardware', r'.*'),
]

# plate (its own STEP frame) -> head frame: inverse of  p_plate = Rz(90) p_head + t
T_PLATE_IN_HEAD = np.eye(4)
_R = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])  # Rz(+90)
_t = np.array([-23.16, -25.0, 0.0])
T_PLATE_IN_HEAD[:3, :3] = _R.T
T_PLATE_IN_HEAD[:3, 3] = -_R.T @ _t


def mesh_step(path):
    """Return a list of (name, triangles[n,3,3] mm, volume mm3, centroid mm) per solid."""
    gmsh.initialize()
    gmsh.option.setNumber('General.Terminal', 0)
    gmsh.option.setNumber('Geometry.OCCImportLabels', 1)
    gmsh.option.setNumber('Mesh.MeshSizeMin', 0.3)
    gmsh.option.setNumber('Mesh.MeshSizeMax', 3.0)
    gmsh.option.setNumber('Mesh.MeshSizeFromCurvature', 12)
    gmsh.model.occ.importShapes(path)
    gmsh.model.occ.synchronize()
    gmsh.model.mesh.generate(2)
    tags, coords, _ = gmsh.model.mesh.getNodes()
    nodes = dict(zip(tags, coords.reshape(-1, 3)))
    solids = []
    for _, tag in gmsh.model.getEntities(3):
        name = gmsh.model.getEntityName(3, tag) or f'solid{tag}'
        tris = []
        for _, s in gmsh.model.getBoundary([(3, tag)], oriented=False, combined=False):
            etypes, _, enodes = gmsh.model.mesh.getElements(2, abs(s))
            for et, en in zip(etypes, enodes):
                if et == 2:  # 3-node triangle
                    tris.append(np.array([nodes[k] for k in en]).reshape(-1, 3, 3))
        solids.append((name, np.vstack(tris), gmsh.model.occ.getMass(3, tag),
                       np.array(gmsh.model.occ.getCenterOfMass(3, tag))))
    gmsh.finalize()
    return solids


def write_stl(path, tris):
    with open(path, 'wb') as f:
        f.write(b'\0' * 80 + struct.pack('<I', len(tris)))
        for t in tris:
            f.write(struct.pack('<12fH', 0, 0, 0, *t.ravel(), 0))


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    src = sys.argv[1]
    os.makedirs(OUT, exist_ok=True)
    groups = {g: {'tris': [], 'volume_cm3': 0.0, 'moment': np.zeros(3), 'solids': []} for g, _ in GROUPS}
    groups['plate'] = {'tris': [], 'volume_cm3': 0.0, 'moment': np.zeros(3), 'solids': []}

    for name, tris, vol, com in mesh_step(os.path.join(src, HEAD)):
        short = name.split('/')[-1]
        g = next(g for g, rx in GROUPS if re.search(rx, short, re.I))
        groups[g]['tris'].append(tris)
        groups[g]['volume_cm3'] += vol / 1000
        groups[g]['moment'] += vol / 1000 * com
        groups[g]['solids'].append(short)
    for name, tris, vol, com in mesh_step(os.path.join(src, PLATE)):
        R, t = T_PLATE_IN_HEAD[:3, :3], T_PLATE_IN_HEAD[:3, 3]
        groups['plate']['tris'].append(tris @ R.T + t)
        groups['plate']['volume_cm3'] += vol / 1000
        groups['plate']['moment'] += vol / 1000 * (R @ com + t)
        groups['plate']['solids'].append(name.split('/')[-1])

    summary = {}
    for g, d in groups.items():
        tris = np.vstack(d['tris'])
        write_stl(os.path.join(OUT, f'{g}.stl'), tris)
        v = tris.reshape(-1, 3)
        summary[g] = {'volume_cm3': round(d['volume_cm3'], 3),
                      'centroid_mm': np.round(d['moment'] / d['volume_cm3'], 2).tolist(),
                      'bbox_mm': [np.round(v.min(0), 2).tolist(), np.round(v.max(0), 2).tolist()],
                      'triangles': len(tris), 'solids': d['solids']}
        print(f"{g:9s} {d['volume_cm3']:7.2f} cm3  {len(tris):6d} tris  bbox {summary[g]['bbox_mm']}")
    with open(os.path.join(OUT, 'parts.json'), 'w') as f:
        json.dump({'source': src, 'files': [HEAD, PLATE], 'frame': 'head assembly STEP frame (mm)',
                   'groups': summary}, f, indent=1)
    print(f'-> {OUT}')


if __name__ == '__main__':
    main()
