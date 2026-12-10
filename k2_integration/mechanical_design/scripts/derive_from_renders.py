#!/usr/bin/env python3
"""Dimensions of the Creality K2 Plus toolhead recovered from Creality's own exploded-view renders.

Source pages (official renders of Creality's CAD, 1500 x 1500 px; images are NOT stored in this repository):
  https://vip.creality.com/en/exploded-view-detail/174 /175 /176   ("K2 Plus Parts Explosive View" 1/3, 2/3, 3/3)
Board photo: shop photo of toolhead board 4002010056 (PCB CR1FN200338C16), 1080 x 1106 px.

Method. The assembled head in render 2/3 is an orthographic view. Azimuth: slopes of the width and depth edges
(0.26 and 0.95) give 27.6 deg. Scale: front cover 40 mm wide (seller listing 47 x 40 x 23.5). Elevation: 27 +-3 deg, the
value that best satisfies three facts from the previous team's CAD of the same motor and hotend together: motor ears
44 mm apart, hotend screws 11 mm apart, 34.8 mm from the heatsink underside to the nozzle tip.
World axes here: X right, Yd depth (away from the viewer), Z up from the nozzle tip.

    python3 derive_from_renders.py        # prints the table, writes validation/render_dimensions.json
"""
import json
import math
import os

S, AZ, EL = 2.054, math.radians(27.6), math.radians(27.0)         # px/mm, azimuth, elevation
TIP = (711.0, 692.0)                                              # nozzle tip pixel
CU, SU = S * math.cos(AZ), S * math.sin(AZ)
CV, SVX, SVY = S * math.cos(EL), S * math.sin(AZ) * math.sin(EL), S * math.cos(AZ) * math.sin(EL)


def z_of(v, x, yd):
    """Height above the tip of a pixel row v, for a point at known X and depth Yd."""
    return (TIP[1] - SVX * x - SVY * yd - v) / CV


def x_of(u, yd):
    return (u - TIP[0] + SU * yd) / CU


def main():
    r = {}
    r['gauge_plate_mm_per_px'] = None
    # strain gauge plate, render 1/3 (plan view of the plate; its own scale). Scale from the hotend screw pair seen
    # in BOTH views: 22.9 px across in the assembled view, 33.5 px in the plan view.
    pitch = 22.9 / CU
    g = pitch / 33.5
    r['gauge_plate_mm_per_px'] = g
    r['gauge_hotend_screw_pitch_x'] = pitch
    r['gauge_length_x'] = 98 * g
    r['gauge_width_y'] = 62 * g
    r['gauge_corner_pitch_x'] = 79 * g
    r['gauge_corner_pitch_y'] = 42 * g
    r['gauge_corner_hole_d'] = 6 * g
    r['gauge_hotend_hole_d'] = 8 * g
    r['gauge_filament_hole_d'] = 9 * g
    y_screw = (1253 - 1230) * g                           # hotend screws in front of the filament hole
    r['gauge_hotend_screws_front_of_filament'] = y_screw
    r['gauge_front_edge_front_of_filament'] = (1253 - 1222) * g
    # assembled head
    yh = r['gauge_front_edge_front_of_filament']          # heatsink front face ~ plate front edge
    r['heatsink_width_x'] = (738 - 705) / CU
    r['heatsink_depth_y'] = (705 - 689) / SU
    r['heatsink_top_above_tip'] = z_of(602, -9, -yh)
    r['heatsink_bottom_above_tip'] = z_of(645, -9, -yh)
    r['heatsink_front_screw_pitch_x'] = (729.8 - 710.7) / CU
    r['heatsink_front_screws_above_tip'] = z_of(631, -5.25, -yh)
    r['heater_diameter'] = (727 - 697) / S
    r['heater_top_above_tip'] = z_of(650.5, 0, -7.3)
    r['heater_bottom_above_tip'] = z_of(686, 0, -7.3)
    r['cover_bottom_above_tip'] = z_of(590, -19, -9)
    r['cover_top_front_corner_above_tip'] = z_of(527, -19, -9)
    r['inlet_fitting_top_above_tip'] = z_of(519.5, 0, 0)
    r['motor_axis_above_tip'] = z_of((527 + 570) / 2, -3.4, -9)
    r['motor_axis_x'] = x_of((684 + 743) / 2, -9)
    r['duct_lowest_point_above_tip'] = z_of(701, -17, -5)
    r['window_centre_x'] = x_of(704, -9)
    r['window_centre_above_tip'] = z_of(565.7, r['window_centre_x'], -9)
    # board 4002010056, photo perpendicular to the board. Scale from two standard pitches.
    soic, j4 = 27 / 1.27, 42 / 2.0                        # px/mm: SOIC pin pitch 1.27; 7-pin header assumed 2.0 mm
    b = (soic + j4) / 2
    cx, cy = (54 + 1034) / 2, (82 + 1017) / 2
    r['pcb_px_per_mm'] = b
    r['pcb_width'] = (1034 - 54) / b
    r['pcb_height_without_tab'] = (1017 - 82) / b
    r['pcb_hole_d'] = 47 / b
    r['pcb_holes_xy_from_centre'] = [[round((x - cx) / b, 1), round((cy - y) / b, 1)]
                                     for x, y in ((104.8, 132.4), (976.5, 133.2), (987.3, 837.1), (96.3, 954.9))]
    ex, ez = (743 - 684) / CU, (570 - 527 + SVX * (743 - 684) / CU) / CV
    checks = {                                            # render value / independent value [mm]
        'motor ears, distance (team CAD)': [round(math.hypot(ex, ez), 1), 44.0],
        'heatsink width (team CAD)': [round(r['heatsink_width_x'], 1), 19.0],
        'heatsink depth (team CAD)': [round(r['heatsink_depth_y'], 1), 24.3],
        'heatsink height (team CAD)': [round(r['heatsink_top_above_tip'] - r['heatsink_bottom_above_tip'], 1), 30.0],
        'heatsink underside to tip (team CAD)': [round(r['heatsink_bottom_above_tip'], 1), 34.8],
        'two front hotend screws, pitch (team CAD)': [round(r['heatsink_front_screw_pitch_x'], 1), 11.0],
        'two top hotend screws, pitch (team CAD)': [round(pitch, 1), 10.6],
        'top hotend screws in front of the filament (team CAD)': [round(y_screw, 1), 9.15],
        'gauge corner screws, pitch x (assembled view / plan view)': [round((744 - 691.4) / CU, 1), round(r['gauge_corner_pitch_x'], 1)],
        'board photo scale from 1.27 mm and 2.0 mm pitches [px/mm]': [round(soic, 2), round(j4, 2)],
    }
    out = {k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()}
    for k, v in out.items():
        print(f'{k:44s} {v}')
    print('\nRender value / independent value:')
    for k, v in checks.items():
        print(f'  {k}: {v[0]} / {v[1]}')
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(here, 'validation', 'render_dimensions.json'), 'w') as f:
        json.dump({'assumptions': ['front cover 40 mm wide (seller listing)', 'elevation 27 deg'],
                   'dimensions_mm': out, 'cross_checks': checks}, f, indent=1)


if __name__ == '__main__':
    main()
