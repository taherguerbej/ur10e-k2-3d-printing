#!/usr/bin/env python3
"""Parametric, preliminary mechanical cell envelope; dimensions come from YAML (mm)."""
from pathlib import Path
import yaml
import cadquery as cq
from cadquery import exporters

HERE = Path(__file__).resolve().parent
P = yaml.safe_load((HERE / 'printing_cell_params.yaml').read_text())
OUT = HERE / 'generated'
OUT.mkdir(exist_ok=True)


def box(x, y, z, center, name):
    shape = cq.Workplane('XY').box(x, y, z).translate(center).val()
    shape.label = name
    return shape


def cylinder(r, h, center, axis='Z', name='cylinder'):
    c = cq.Vector(*center)
    if axis == 'X':
        shape = cq.Solid.makeCylinder(r, h, c-cq.Vector(h/2, 0, 0), cq.Vector(1, 0, 0))
    elif axis == 'Y':
        shape = cq.Solid.makeCylinder(r, h, c-cq.Vector(0, h/2, 0), cq.Vector(0, 1, 0))
    else:
        shape = cq.Solid.makeCylinder(r, h, c-cq.Vector(0, 0, h/2), cq.Vector(0, 0, 1))
    shape.label = name
    return shape


def tube_frame(points, radius, label):
    """Coarse CAD placeholder for flexible guide/harness; use only for visualization."""
    parts = []
    for a, b in zip(points[:-1], points[1:]):
        a, b = cq.Vector(*a), cq.Vector(*b)
        d = b - a
        parts.append(cq.Solid.makeCylinder(radius, d.Length, a, d.normalized()))
    shape = cq.Compound.makeCompound(parts)
    shape.label = label
    return shape


bed = P['bed']
surface_stack = bed['magnetic_base_t'] + bed['pei_sheet_t']
plate = box(*bed['outer_xy'], bed['aluminium_plate_t'], (0, 0, -surface_stack-bed['aluminium_plate_t']/2), 'bed_plate_est_6mm')
magnet_z = bed['magnetic_base_t']
magnet = box(*bed['outer_xy'], magnet_z, (0, 0, -bed['pei_sheet_t']-magnet_z/2), 'magnetic_base_est')
pei = box(*bed['outer_xy'], bed['pei_sheet_t'], (0, 0, -bed['pei_sheet_t']/2), 'pei_sheet_est')
heater_top = -surface_stack - bed['aluminium_plate_t']
heater = box(*bed['outer_xy'], bed['heater_t'], (0, 0, heater_top-bed['heater_t']/2), 'heater_pad_est')
ins_top = heater_top - bed['heater_t']
ins = box(*bed['outer_xy'], bed['insulation_t'], (0, 0, ins_top-bed['insulation_t']/2), 'thermal_insulation_est')
support_xy = bed['support_plate_xy']
support_z = ins_top - bed['insulation_t'] - bed['support_plate_t']/2
support_plate = box(*support_xy, bed['support_plate_t'], (0, 0, support_z), 'support_plate_est')

parts = [plate, magnet, pei, heater, ins, support_plate]
# Three independently adjusted M6 support points. Screw and knob are schematic envelopes.
r = bed['support_points_radius']
for i, angle in enumerate((90, 210, 330), 1):
    import math
    x, y = r*math.cos(math.radians(angle)), r*math.sin(math.radians(angle))
    z_top = support_z - bed['support_plate_t']/2
    parts.append(cylinder(3, 32, (x, y, z_top-16), name=f'M6_adjuster_{i}_est'))
    parts.append(cylinder(8, 8, (x, y, z_top-36), name=f'silicone_mount_{i}_est'))

# Rigid square lower support frame, open centre for access and heat dissipation.
fx, fy = P['support']['frame_xy']
prof = P['support']['extrusion_profile']
frame_z = -P['support']['frame_z']
rail_z = frame_z + 20
for i, (sx, sy, cx, cy) in enumerate(((fx, prof[1], 0, fy/2-prof[1]/2),
                                      (fx, prof[1], 0, -fy/2+prof[1]/2),
                                      (prof[0], fy-2*prof[1], -fx/2+prof[0]/2, 0),
                                      (prof[0], fy-2*prof[1], fx/2-prof[0]/2, 0)), 1):
    parts.append(box(sx, sy, prof[0], (cx, cy, rail_z), f'40x40_cell_rail_{i}_placeholder'))
# Three risers land below the adjustable points.
for i, angle in enumerate((90, 210, 330), 1):
    import math
    x, y = r*math.cos(math.radians(angle)), r*math.sin(math.radians(angle))
    h = max(40, abs(rail_z - support_z))
    parts.append(box(30, 30, h, (x, y, (rail_z + support_z)/2), f'bed_riser_{i}_placeholder'))

# Spool holder and spool envelope are located from base_link, then translated into bed-local CAD.
base_bed = bed['bed_surface_base_xyz_m']
spool_xyz = P['spool']['location_base_xyz_m']
sx = (spool_xyz[0]-base_bed[0])*1000
sy = (spool_xyz[1]-base_bed[1])*1000
sz = (spool_xyz[2]-base_bed[2])*1000
spool_r = P['spool']['spool_diameter']/2
spool_w = P['spool']['spool_width']
parts += [box(100, 100, 12, (sx, sy, sz-70), 'spool_holder_base_placeholder'),
          box(16, 16, 115, (sx, sy, sz-8), 'spool_holder_mast_placeholder'),
          cylinder(8, spool_w+25, (sx, sy, sz+spool_w/2), axis='Y', name='spool_axle_placeholder'),
          cylinder(spool_r, spool_w, (sx, sy, sz+spool_w/2), axis='Y', name='spool_max_envelope_placeholder')]
guide = tube_frame([(sx, sy, sz+45), (sx+80, sy, sz+45), (sx+120, sy-100, sz+25), (0, -80, 145)], 3,
                   'PTFE_guide_route_visual_only')
parts.append(guide)

# Fixed electronics cabinet and internal component envelopes; PSU is deliberately a placeholder.
ex, ey, ez = P['enclosure']['location_base_xyz_m']
ex, ey, ez = (ex-base_bed[0])*1000, (ey-base_bed[1])*1000, (ez-base_bed[2])*1000
ox, oy, oz = P['enclosure']['outer_xyz']
wall = 2.5
parts += [box(ox, oy, wall, (ex, ey, ez-oz/2), 'enclosure_bottom_est'),
          box(ox, wall, oz, (ex, ey-oy/2, ez), 'enclosure_rear_est'),
          box(ox, wall, oz, (ex, ey+oy/2, ez), 'enclosure_door_est'),
          box(wall, oy, oz, (ex-ox/2, ey, ez), 'enclosure_left_est'),
          box(wall, oy, oz, (ex+ox/2, ey, ez), 'enclosure_right_est')]
board = P['enclosure']['skr_board_xyz']
psu = P['enclosure']['psu_xyz']
board_target = (ex-ox/2+wall+board[0]/2+15, ey, ez-oz/2+25+board[2]/2)
btt_step = HERE.parents[1] / 'electronics/skr_mini_e3_v3/original/BTT E3 SKR MINI V3.0.step'
if btt_step.is_file():
    model = cq.importers.importStep(str(btt_step)).val()
    bb = model.BoundingBox()
    model = model.translate((board_target[0]-(bb.xmin+bb.xmax)/2,
                             board_target[1]-(bb.ymin+bb.ymax)/2,
                             board_target[2]-(bb.zmin+bb.zmax)/2))
    model.label = 'BTT_SKR_MINI_E3_V3_official_project_STEP'
    parts.append(model)
else:
    parts.append(box(*board, board_target, 'SKR_MINI_E3_V3_outline_fallback'))
parts.append(box(*psu, (ex+ox/2-wall-psu[0]/2-15, ey, ez-oz/2+25+psu[2]/2), 'PSU_placeholder_envelope'))

# Robot harness graphic: no link-wise motion/collision claim; replace with selected product model.
parts.append(tube_frame([(-90, -20, 230), (-20, 0, 210), (0, -30, 180), (0, -70, 145)], 5,
                        'robot_harness_nominal_pose_visual_only'))

assembly = cq.Compound.makeCompound(parts)
assembly.label = 'UR10e_robotic_printing_cell_preliminary'
exporters.export(assembly, str(OUT / 'printing_cell.step'))
exporters.export(assembly, str(OUT / 'printing_cell.stl'), tolerance=0.15, angularTolerance=0.1)
for p in parts:
    if p.label.startswith('BTT_SKR_MINI'):
        continue  # the official source STEP already exists in hardware/electronics/.../original
    safe = ''.join(c if c.isalnum() or c in '-_' else '_' for c in p.label)
    exporters.export(p, str(OUT / f'{safe}.step'))

# Lightweight CAD review figure. Flexible paths and the detailed board STEP are omitted intentionally.
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
fig = plt.figure(figsize=(10, 7))
ax = fig.add_subplot(111, projection='3d')
palette = {'bed': '#77838f', 'support': '#515a62', 'frame': '#343e46',
           'enclosure': '#54748c', 'spool': '#477c9c', 'holder': '#7d6754',
           'heater': '#c65c47', 'insulation': '#c9b986'}
for p in parts:
    label = p.label.lower()
    if 'visual_only' in label or label.startswith('btt_'):
        continue
    name = p.label.split('_')[0].lower()
    color = next((v for k, v in palette.items() if k in label or k == name), '#9aa2a9')
    try:
        verts, faces = p.tessellate(1.2)
        xyz = [[(verts[i].x, verts[i].y, verts[i].z) for i in f] for f in faces]
        ax.add_collection3d(Poly3DCollection(xyz, facecolor=color, edgecolor='#4a4a4a',
                                             linewidth=0.05, alpha=0.8))
    except Exception:
        pass
ax.set_xlim(-550, 500); ax.set_ylim(-250, 1000); ax.set_zlim(-400, 500)
ax.set_box_aspect((1.05, 1.25, .95)); ax.view_init(elev=27, azim=-54); ax.set_axis_off()
ax.set_title('Cell peripherals relative to bed datum — envelopes and placeholders')
fig.tight_layout(); fig.savefig(OUT / 'printing_cell_isometric.png', dpi=180); plt.close(fig)
print(f'Wrote {len(parts)} components to {OUT}')
