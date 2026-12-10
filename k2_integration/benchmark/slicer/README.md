# Slicer configuration

PrusaSlicer 2.8.1 (Linux AppImage, SHA-256 `cd5999ee…cffa`), command line. `slice.sh` → `../gcode/*.gcode` (original, never
edited; checksums in `../gcode/SHA256SUMS`). Chosen because it runs without a window, writes plain `G1` moves and stores its full
configuration at the end of every file.

These are **first-print values: slow and simple**, not optimised. No value has been tried on the real hotend.

| Parameter | Value | Reason |
|---|---|---|
| Nozzle, filament | 0.4 mm, 1.75 mm | recovered Unicorn nozzle |
| Layer height | 0.3 mm | 75 % of the nozzle; tolerant of bed-plane errors; same as the earlier demo |
| Line width | 0.45 mm | slicer's usual 1.125 × nozzle. Walls of 0.9 mm are exactly two lines |
| Nozzle temperature | 210 °C | middle of the PLA range; bench cap of our Klipper file is 290 °C |
| Bed | not heated | the robot cell has no heated bed. **Adhesion is a risk**: build plate or tape needed |
| Wall speed, outer / inner | 20 / 30 mm/s | flow at most 3.5 mm³/s, low for this hotend |
| First layer | 15 mm/s, 300 mm/s² | adhesion, gentle start |
| Layer time | at least 8 s | the slicer slows small layers down; gives useful speed changes |
| Travel | 80 mm/s | below the plan's 100 mm/s limit for the arm |
| Vertical | 10 mm/s | gentle for the arm |
| Acceleration | 500 mm/s² | our planning limit for the TCP; joint acceleration stays at 21 % of MoveIt's limit |
| Retraction | 0.8 mm at 20 mm/s, half of it while wiping | direct drive, short path; speed is the limit of our planner |
| Lift | 0.4 mm | clears the part during travel |
| Part fan | off for layer 1, then 50–100 % | usual for PLA |
| Extrusion multiplier | 1.00 | not calibrated: stage 9 |
| Pressure advance | 0 | must be calibrated with hot plastic |
| Arcs, firmware retraction, labels | off | not supported by our interpreter, see below |
| Infill, top | none | hollow parts |
| Start code | heat, units, one move above the bed | no homing (`G28`), no probing: the UR10e knows its position |
| Skirt | one loop, 4 mm away | primes the nozzle |

Per part: one solid layer for the square, three for the cube's floor, none for the towers.

## Commands in the three files

| Command | Treatment |
|---|---|
| `G1`, `G90`, `M83`, `M204`, `M104`, `M109`, `M106`, `M107` | executed |
| `G21` (millimetres) | no effect, and says so |

Nothing had to be rejected. The interpreter **stops with a line number and a reason** on: arcs `G2`/`G3`, firmware retraction
`G10`/`G11`, inches `G20`, homing `G28`, probing `G29`, bed temperature above 0, `M0`/`M1`/`M600`/`M601` (pauses, filament change),
tool changes, jerk `M205`, linear advance `M900`/`M572`, and **any command it does not know**. The unmodified PrusaSlicer
default profile is refused for this reason (it contains `G28` twice).

## Consequence for the geometry

33 layers × 0.3 mm = 9.9 mm. The cube and the towers are 10.0 mm high, so the slicer itself leaves 0.1 mm off the top.
