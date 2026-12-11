# 8. End-to-end virtual print

Three parts, each through the complete chain: CAD → STL → PrusaSlicer → G-code → common plan → supervisor → MoveIt 2, UR driver and URSim, plus unmodified
Klipper with a virtual board → virtual deposit. How to run it: [`../../benchmark/README.md`](../../benchmark/README.md).

**Videos:** [square](../media/square.webm) · [cube](../media/cube.webm) · [two towers](../media/towers.webm). They replay the *recorded* joint angles and step pulses.

| | |
|---|---|
| ![Cube](../media/cube.png) | ![Towers](../media/towers.png) |

## Comparison of the three parts

| | Square, 1 layer | Hollow cube | Two towers |
|---|---|---|---|
| Final state | COMPLETED | COMPLETED | COMPLETED |
| Duration, s | 180 | 433 | 420 |
| Filament planned / generated, mm | 118.79 / 118.79 | 374.83 / 374.83 | 235.50 / 235.50 |
| Motor steps | 55,091 | 173,833 | 109,217 |
| Part volume: CAD / planned / deposited, mm³ | 270.0 / 270.7 / 270.7 | 985.7 / 891.2 / 891.2 | 655.2 / 554.9 / 554.9 |
| Height: CAD / deposited, mm | 0.3 / 0.3 | 10.0 / 9.9 | 10.0 / 9.9 |
| Overlap with the CAD section, planned / deposited | 0.989 / 0.989 | 0.795 / 0.815 | 0.775 / 0.801 |
| Outline against CAD, mean / p95 / max, mm | -0.071 / 0.075 / 0.225 | -0.070 / 0.075 / 0.275 | -0.070 / 0.075 / 0.275 |
| Material moved by execution errors, % | 3.0 | 4.4 | 4.2 |
| Outline shift by execution errors, mm | 0.004 | 0.006 | 0.006 |

| Check | Limit | Square | Hollow cube | Two towers |
|---|---|---|---|---|
| Placement error, 95 % of the path | 0.225 mm | 0.033 ok | 0.064 ok | 0.036 ok |
| Largest placement error | 0.225 mm | 0.081 ok | 0.118 ok | 0.075 ok |
| Distance from the path while depositing | 0.1 mm | 0.030 ok | 0.056 ok | 0.036 ok |
| Local flow, 95 % of 1 mm pieces | 5 % | 2.9 ok | 4.7 ok | 3.3 ok |
| Cumulative filament error at the end | 1 % | 0.003 ok | 0.016 ok | 0.039 ok |
| Final filament error | 0.05 mm | 0.0009 ok | 0.0004 ok | 0.0011 ok |
| Start, robot | 10 ms | 3.3 ok | 3.3 ok | 1.4 ok |
| Start, extruder | 10 ms | 1.8 ok | 1.7 ok | 1.7 ok |

## What the virtual deposit shows

![Cube, layer 6](../figures/cube_deposit.png)

**Inferred, not measured:** the deposit is calculated from the motor steps that Klipper commanded. It assumes that the gear never slips and that all filament leaves the nozzle at once. Real flow and adhesion need stages 9 and 12.

For each part two deposits are built with the same rules: one from the recorded joint angles and step pulses, one from the plan itself. Their difference is the effect of the execution alone.

- **Execution:** it moved 3.0 to 4.4 % of the material to a neighbouring cell of the grid, and shifted the outline by 0.004 to 0.006 mm. Overlap with the CAD section: planned 0.775 to 0.989, deposited 0.801 to 0.989.

- **Slicer, not execution:** the hollow cube holds 891 mm³ instead of the CAD's 986 mm³. PrusaSlicer treats a line as a rectangle with rounded sides, so two 0.45 mm wall lines hold about 14 % less than a 0.9 mm CAD wall. Solid areas match: the square holds 270.7 of 270.0 mm³. The height is 9.9 mm instead of 10.0 mm because the slicer prints whole layers of 0.3 mm.

- The outline is measured on a 0.05 mm grid, so its values are multiples of half a cell. The 95th percentile is 0.075 mm, the maximum 0.225 to 0.275 mm (0.175 mm without execution errors). The maximum is at the corners, where a round bead cannot fill a sharp CAD corner.

**The deposit is geometry, not physics.** Every bead has the volume of the filament that Klipper really commanded, at the place where the simulated nozzle really was.
Melting, pressure, sagging, cooling and adhesion are not modelled.

## Checks before motion

| Check before motion | Square | Hollow cube | Two towers |
|---|---|---|---|
| Joint states checked for collisions by MoveIt (arm, A1 head, bed) | 907, 0 in collision | 2,191, 0 in collision | 2,130, 0 in collision |
| Interval between checked points / largest tool step between them | 0.2 s / 15.9 mm | 0.2 s / 15.7 mm | 0.2 s / 15.6 mm |
| Reach: largest TCP / tilt error of the inverse kinematics | 6e-13 mm / 6e-16 rad | 6e-13 mm / 7e-16 rad | 7e-13 mm / 8e-16 rad |
| Smallest distance to a joint limit | 0.98 rad | 0.99 rad | 1.00 rad |
| Largest joint speed (share of the UR10e limit) | 0.155 rad/s (5.5 %) | 0.155 rad/s (5.5 %) | 0.115 rad/s (5.5 %) |
| Largest joint acceleration | 1.00 rad/s² | 1.05 rad/s² | 0.98 rad/s² |
| Distance from a singularity (smallest singular value of the Jacobian) | 0.335 | 0.336 | 0.337 |
| Largest joint step between two 10 ms samples | 0.0015 rad | 0.0015 rad | 0.0012 rad |
| Duration planned / from start to end state | 179.9 s / 180.2 s, COMPLETED | 433.0 s / 433.3 s, COMPLETED | 420.2 s / 420.5 s, COMPLETED |

## G-code commands

Every command is executed, declared to have no effect, or refused; nothing is dropped silently. The three files contain only executed commands and `G21`.
List of refused commands: [`slicer/README.md`](../../benchmark/slicer/README.md). The part fan really follows `M106`/`M107`: its pin was recorded (`fan_pin.json`).

## Robustness with the most demanding part

The two towers (a travel and a priming twice per layer) were used for all fault tests: [document 7](07_robustness.md).

## Before a physical print

These results come from software. Before plastic is printed by the arm:

- **Calibration of the cell** (stage 11-0): arm geometry, nozzle point, mass, bed. All are nominal here.
- **Timing of the arm** (stage 11a). The simulation cannot show it: the recording resolves only 2 ms (document 5). Measure it on the real UR10e with the robot's own time stamps, with the final PC and a low-latency kernel.
- **UR driver 2.14 or newer** (document 2). With the installed 2.11.0, a speed reduction can make the arm jump.
- **Real extrusion** (stages 5 and 9). Does the motor turn without Creality's software (B3)? Pressure in the nozzle, oozing, the real fault line.
- **Board clock** (stage 10). The real crystal, and Klipper's estimate of it, over a 7 min program.
- **Bed.** Level and adhesion for the first layer.
- **Safety** (stages 2, 6, 7 and 8). Independent heater limiter and supply cut-off, tested before any heating.

Order and pass criteria: [staged validation protocol](../../docs/staged_validation_protocol.md), stages 9 to 12.
