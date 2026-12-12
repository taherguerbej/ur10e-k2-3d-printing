# Measurement checklist

Projet 3A -- S9 · 2026-12-10. **Not one K2 part has been measured yet.** Fill in the last column, then copy the values to `parameters/dimensions.yaml` (key in the table) and set `status: measured`, `verify: false`. Codes are drawn in the two figures below.

Tools: caliper 0.02 mm, small square, scale 0.1 g, feeler or 1.5–3 mm pins for holes, M2 and M3 screws as thread gauges. No power, no heating. Photograph every part next to the caliper.

## Do now: parts already in our hands

**First three, about 15 minutes. They decide the carrier.** The team CAD and the Creality render disagree on them.

| Order | Code | What | Model value | Other source | Key | Measured |
|---|---|---|---|---|---|---|
| 1 | H1 d | Hotend heatsink depth (front to back) | 24.3 mm | render 16.8 | `hs_d` | |
| 2 | H1 h | Heatsink height, top face to underside | 30.0 mm | render 23.5 | `hs_h` | |
| 3 | M2 | Motor length from mounting face to the end of its board | 18 + 5 mm | none | `motor_body_l`, `motor_encoder_l` | |

Then the rest of the recovered parts:

| Code | What | Model value | Key | Measured |
|---|---|---|---|---|
| H1 w | Heatsink width | 19.0 mm | `hs_w` | |
| H2 | Filament axis to the rear face of the heatsink | 12.15 mm | `hs_axis_from_back` | |
| H3 | Two top screws: pitch, distance in front of the filament axis, thread | 10.6 and 9.15 mm, M3 | `hs_top_scr_x`, `hs_top_scr_y` | |
| H4 | Two front holes: pitch, height above the underside, diameter, head recess depth | 11.0, 8.25, 3.5, 7.0 mm | `hs_front_scr_x`, `hs_front_scr_h`, `hs_front_cbore` | |
| H5 | Heatsink underside to nozzle tip, nozzle mounted | 34.8 mm | `hs_to_tip` | |
| H6 | Sleeve: diameter, gap under the heatsink, cone | 15, 3, 4.5 mm | `sock_d`, `sock_gap`, `sock_cone_h`, `sock_cone_d` | |
| H7 | Nozzle tip below the sleeve | 3.8 mm | `nozzle_protrusion` | |
| H8 | Nozzle tube: diameter, height above the heatsink | 4.5 and 5.1 mm | `nozzle_tube_d`, `nozzle_tube_top` | |
| M1 | Motor diameter | 36.0 mm | `motor_body_d` | |
| M3 | Motor ears: hole pitch, thickness, thread or plain hole, angle | 44.0 mm, 2.0 mm, 42° | `motor_ear_pitch`, `motor_ear_t`, `motor_ear_angle` | |
| M4 | Centring boss: diameter and height; shaft diameter | 16 × 2 mm; 3 mm | `motor_boss_d`, `motor_boss_h`, `motor_shaft_d` | |
| M5 | Pinion: number of teeth, outer diameter, length, left or right helix; shaft length from the face | 6.5 × 5 mm; 9.5 mm | `pinion_d`, `pinion_l`, `motor_shaft_l` | |
| R1 | SIGMA plate tab: edge, width, 4 holes, thickness, flatness | 59.16 and 50 mm, holes at ±15 and 35.16 / 51.16 mm | `tab_*` | |
| W1, W3 | Mass of the motor with cable; of the hotend; of one nozzle | 110, 65, 12 g (guesses) | `masses` | |

Motor check without power: the ears. If they are threaded, the screws of the cover end in the motor, as Creality's guide suggests, and the two M3 nuts behind the carrier are not needed.

## When the toolhead board arrives (first purchase)

| Code | What | Model value | Key |
|---|---|---|---|
| B1 | Board width, height, thickness | 46.4 × 44.3 × 1.6 mm | `pcb_w`, `pcb_h`, `pcb_t` |
| B2 | Four hole positions and diameter | see figure, 2.2 mm | `pcb_holes`, `pcb_hole_d` |
| B3 | Highest component; cable exit direction of the main plug J4 (14 contacts) | 9 mm | `pcb_conn_h` |
| W4 | Mass | 16 g (guess) | `board` |

## When the extrusion kit and the gauge plate arrive

| Code | What | Model value | Key |
|---|---|---|---|
| E1 | Width and depth of the closed extruder | 40 × 23.5 mm | `extruder_width`, `extruder_depth` |
| E2 | Filament axis to the front face | 9.0 mm | `extruder_front_y` |
| E3 | Height, top to underside | 34 mm | `extruder_top_z`, `extruder_bottom_z` |
| E4 | Drive gears: axis positions, toothed diameter, length | ±7.4 mm, 18 mm below the top reference | `gear_x`, `gear_z`, `gear_hob_l` |
| E5 | Motor axis to filament axis, sideways and in height | 0 and 13 mm (**render says −3.3**) | `motor_axis_x`, `motor_axis_z` |
| E6 | Tube connector: diameter, seat depth | 10 mm | `fitting_d` |
| E7 | Force to pull filament through the tube bent as in A1 (90°, radius 25 mm). Decides between A1 and A2 | none | `ptfe_bend_r` |
| E8 | Reduction: number of gears, teeth, positions | unknown | `reduction_*` |
| — | The three screws that hold the extruder on the original carrier: positions | not in the model | new key |
| G1–G4 | Gauge plate: outline, thickness, height under the extruder, corner holes | 36.8 × 23.3 × 1.5 mm, holes 29.7 × 15.8 mm | `gauge_*` |
| B4 | Hotend adapter board: outline, holes | 14 × 28 mm | `hpcb_w`, `hpcb_h` |
| F1, F2 | Fan hole pitch, cable length | 24 and 20 mm | `fan_hb_hole`, `fan_motor_hole` |
| F3 | Creality model-fan module, only if bought | 66 × 50.4 × 65 mm | `duct_orig_*` |
| F4 | Generic 4010 blower: outline, outlet, holes | 40 × 40 × 10 mm | `blower_*` |
| B5 | Harness diameter and smallest comfortable bend | 5.5 mm, 8.5 mm | `clamp_slot_d` |
| W2 | Mass of the extruder | 55 g (guess) | `extruder` |

![Motor and extruder](../figures/measure_motor_extruder.png)

![Hotend, gauge plate, board](../figures/measure_hotend_plate_board.png)

## After entering values

1. `PY=... scripts/regenerate_all.sh` (about 5 minutes).
2. Read `validation/validation_report.md`. *Interference* and *Screw access* tell whether the design still closes.
3. Look at `figures/section_filament_path.png`: the filament must run straight from the connector to the nozzle.
4. Print the carrier and the bracket in plastic as **fit models** before any machining.
