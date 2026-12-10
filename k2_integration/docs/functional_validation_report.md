# Functional validation of Plan A: from G-code to robot and extruder

Projet 3A -- S9 · 2026-12-10 · branch `feature/k2-integration`

**Offline only.** Nothing was powered, flashed, heated or connected. Klipper is the unmodified upstream version
`e6c3e65` with the **stock** K2 board dictionary. No robot controller was used, not even URSim.

## 1. Result

- **The print path works offline.** A slicer-style file with feed changes, flow changes, retraction, travel, re-priming
  and a stop becomes one UR10e trajectory and one Klipper program. Both end every move at the same time, and every
  operation gets the right number of motor steps.
- **The project had no G-code reader.** The earlier demo used a path written in Python, one fixed flow and no
  retraction. This study adds a prototype reader and planner.
- **The extruder cannot follow an unexpected robot slowdown.** Klipper keeps about 1.05 s of motion that it can no
  longer change. The only safe reaction is to stop both machines.
- **A working link between the two machines does not exist yet:** no RTDE reader, no robot I/O, no supervisor. This is
  now the main software gap.

## 2. Status

"Supported" = Klipper or the UR driver offers it, shown in source. "Implemented" = code in our repository.

| # | Function | Supported | Implemented before | Implemented now | Offline test | On hardware |
|---|---|---|---|---|---|---|
| 1 | G-code → UR10e trajectory + Klipper program | parts only | second half only | **prototype** | passed | untested |
| 2 | Absolute / relative E, feed rate, G92 | yes | no | prototype | passed | untested |
| 3 | Variable speed and flow | yes | speed only | prototype | passed | untested |
| 4 | Retraction and re-prime with travel | yes | **no** | prototype | passed | untested |
| 5 | Pressure advance with virtual X | yes | one timing case | option | passed | value untested |
| 6 | Common start | Klipper side yes | no | Klipper side | passed, Klipper side only | untested |
| 7 | Reaction to robot slowdown | detection yes, following **no** | no | detection rule | synthetic data only | untested |
| 8 | Buffer, late changes, abort | partly | no | measured, no supervisor | passed | untested |
| 9 | Temperature and heater protection | yes | configuration | configuration | passed with an invented hotend | untested |
| 9 | Robot I/O | yes | **no** | test pin only | pin edge only | untested |

## 3. Test program

`tests/data/representative.gcode`: 32 timed operations in 8.81 s. It prints at 10 to 40 mm/s and at 80, 100, 110
and 130 % flow, includes an arc of 10 chords, two G92 resets during the print, a wipe, retraction, travel, re-prime, a
0.3 s stop and a final retraction.

![Timeline](../results/functional_validation/2026-12-10/functional_timeline.png)

Two kinds of test were used. **Batch** Klipper gives exact step times but has no clock and skips the heater checks
(`extras/heaters.py:37`, `extras/verify_heater.py:35`). **Live** Klipper runs in real time against a virtual K2 board
(`tests/virtual_mcu.py`). Both give the same 4,251 steps, within 50 µs.

## 4. Answers

### Q1. Processing chain

```
slicer file → read → one time law → TCP samples (10 ms) ─┬→ inverse kinematics → UR10e joint trajectory
                                                         └→ G1 X(path) E F lines → Klipper → motor steps
```

- Klipper ends all 31 moves on the robot's time, to better than 0.001 ms. Filament follows the plan within 0.7 step.
- This needs a small correction of each feed rate for Klipper's own ramps. Without it, Klipper is 35.8 ms late after
  8.8 s. It replaces the earlier method of shortening the rests.
- The UR10e path has 895 points: no collision, no singularity, at most 0.075 rad/s and 1.0 rad/s² (limit 5).
- The existing K2 demo replays this file from start to finish. It draws the 2 mm wipe as deposited material, because it
  ignores the step direction.
- Arcs (G2/G3), tool change, pause, inches, homing and firmware retraction are **refused with an error**.
- Corners are exact stops. Real slicer files with many corners will need blending, which is not done.

### Q2. Extrusion modes, feed rate, resets

Klipper handles these in `extras/gcode_move.py:143-206`. We do not rely on that: our reader resolves everything first and
sends Klipper relative E only. As a check, Klipper read the same raw files. The X and E distance of every move was
identical, including G91, M82 under G91, G92 without arguments, M220 and M221. Y and Z were not compared this way.

### Q3. Variable speed and flow

- Filament speed follows 20, 40 and 10 mm/s; measured flow is 100, 130, 80 and 110 %.
- A flow change does not slow the robot in this file.
- Klipper does limit the speed where the flow ratio jumps (`kinematics/extruder.py:236`). From no flow to 100 %
  without a stop, the limit is 27 mm/s for this bead. The planner corrects for it.

### Q4. Retraction and re-prime

- The robot waits exactly as long as Klipper needs for the retraction, computed with Klipper's own limits (20 mm/s,
  798 mm/s²). All steps fall inside the standstill.
- Travel, lift and dwell contain no step. Re-priming returns exactly the 0.8 mm retracted.
- Retracting while moving (wipe) also works: 92 steps backwards over 2 mm.
- The best length and speed for the K2 hotend are unknown.

### Q5. Pressure advance

**Compatible, and only with the virtual X.** Klipper applies it when a move has X or Y motion and positive E
(`kinematics/extruder.py:247`). Plain `G1 E` streaming gets none, which the negative control confirms.

- At 0.038 s the steps match the formula within 0.7 step. Net filament and timing do not change.
- The peak filament speed while printing rises from 1.50 to 1.91 mm/s. The motor must follow this.
- Steps can spill up to 20 ms into a travel or stop.
- 0.038 s is Creality's value for its own printer. Ours must be calibrated.

### Q6. Common start

**Let Klipper give the start signal.** A `SET_PIN` in the program switches a board output at an exact point of
Klipper's time (`extras/output_pin.py:65`), and the motion follows exactly 1 s later. Over five live starts the delay
varied by 3 µs. The opposite direction, robot signals Klipper, would pass through the PC and its buffer.

- **Trap found:** motion must reach Klipper within about 0.6 s of arming. If the first block comes 0.9 s after arming,
  the extruder starts 155 ms late; at 1.5 s, 755 ms late. Klipper reports no error. The supervisor must confirm that
  motion is queued, or abort before the robot moves.
- Not tested: how fast the UR10e reacts to the signal, and the drift between the two clocks.

### Q7. Robot slowdown

- The UR driver slows its trajectory when the speed slider or a safety limit acts
  (`scaled_joint_trajectory_controller`, `speed_scaling_interface_name`). Klipper is not informed.
- The RTDE data needed is already in the driver's list: `speed_scaling`, `target_speed_fraction`, `runtime_state`,
  `safety_mode`, `actual_TCP_pose`.
- Slowing Klipper with M220 takes effect after 1.06 s. At 30 mm/s the plan covers 32 mm in that time.
- `tools/robot_guard.py` therefore only detects and asks for a stop. On synthetic data it had no false alarm.

| Event | Detected after | Extra filament, emergency stop | Extra filament, stream stopped only |
|---|---|---|---|
| Speed slider to 50 % | 2 ms | 0.004 mm | 0.88 mm |
| Slowdown to 90 %, not reported by the robot | 544 ms | 0.041 mm | 0.28 mm |
| Protective stop | first sample | 0.005 mm | 0.64 mm |
| Robot data lost, robot still moving | 8 ms | 0.000 mm | 0.87 mm |

The table assumes 4 ms to pass the stop from the PC to Klipper. A real robot always trails its command slightly. This lag must be measured and entered as `nominal_lag`.

### Q8. Buffer and abort

| Action at 30 mm/s | Extruder stops after | Filament still fed | Afterwards |
|---|---|---|---|
| Stop sending G-code | 1.05 s | 1.18 mm | heater on, can continue |
| `M112` as G-code | 22 ms | 0.03 mm | heater off, restart needed |
| `emergency_stop` request | 0.4 ms | 0 | heater off, restart needed |
| PC program dies | 0.34 s | 0.39 mm | heater off within 3 s (calculated from the firmware limit) |

- These times come from the virtual board. The real serial line adds a little delay, to be measured.
- Moves already sent **cannot be changed**. M220 and M221 act only on later lines.
- **Sending less in advance does not help.** With 0.8 s or less, Klipper runs dry, stops, and stays 0.5 to 1.1 s late.
  About 1 s is the minimum (`toolhead.py:195`, `extras/motion_queuing.py:11`).
- **A late G-code stream is silent too.** A 2 s interruption stopped extrusion for 1.16 s and delayed the rest by the same
  amount, with no error.
- The motor fault line PB12 only prints a message. Extrusion continued to the end.
- No Klipper command stops the extruder at once and keeps the heater on.

### Q9. Temperature, protection, robot I/O

| Situation | Klipper's reaction |
|---|---|
| Extrusion below 180 °C | refused when the line is read |
| `M104` | returns at once. In a running program it acts 1.1 s before the motion in front of it is done |
| `M109` | waits until stable, and **blocks all other G-code**, even from a second connection. `emergency_stop` still works |
| Heater fails while printing | new moves are refused below 180 °C, the buffer runs out about 2 s later, full shutdown after 20 s |
| Thermistor open or shorted | range limits are sent to the board; stop after 1 s (executed by the virtual board) |
| Board stops answering | noticed after 5.5 s |

Times for the failing heater depend on the invented hotend. Between 210 and 180 °C Klipper keeps printing, so the
supervisor must watch the temperature itself. None of this replaces the independent heater cut-off of the staged protocol.

**Signals needed. None exists today.**

| Signal | From → to | Purpose | Open point |
|---|---|---|---|
| Start | Klipper output → UR digital input | common start | which board contact is free; 3.3 V to 24 V interface |
| Supply permit | UR safety output → 24 V contactor | emergency stop, works without the PC | electrical design |
| Robot state | RTDE → PC | guard of Q7 | not implemented |
| Stop | PC → Klipper `emergency_stop` and → robot | coordinated abort | not implemented |
| Motor fault | PB12 → PC | stop instead of a message | polarity unknown (B3) |

## 5. Rules for the future supervisor

1. Heat and wait **before** arming. Never put M109 in a running program.
2. Arm, send at least 1 s of motion, confirm it is queued, then let the start signal pass.
3. Keep more than 1 s of G-code ahead. Treat an empty buffer as a fault: compare Klipper's `print_time` with the plan.
4. On speed scaling below 100 %, a protective stop, missing robot data, temperature out of band, a G-code error or
   PB12: stop the robot **and** send `emergency_stop`. Do not try to resynchronize.
5. For a planned pause, end the program at a retraction. The heater then stays on.

## 6. Next steps

1. Write the supervisor: RTDE input, start, guard, two-sided stop. Test it against URSim and the virtual board.
2. Add corner blending to the planner, then test a real slicer file.
3. On the bench (stages 5, 10 and 11 of the protocol): motor response, start delay of the robot, clock drift.

## 7. Limits of this study

- Steps are *scheduled*, not made. Motor, filament, pressure and melt are not modelled.
- The virtual board is our own test double. Real serial delays and firmware behaviour may differ.
- The start output uses pin PA8 for the test only. It is not a wiring proposal.
- The robot acceleration of 500 mm/s² is our choice. Between samples no check was made.

## 8. Reproduce

```bash
source /opt/ros/humble/setup.bash && source ../install/setup.bash          # KL = Klipper clone, KPY = its Python, PY = Python with python-fcl
OUT=results/functional_validation/2026-12-10
$PY tests/run_functional_offline.py $KL $KPY $OUT                          # 30 checks, 1 minute
PYTHONPATH= python3 tests/run_functional_live.py $KL $KPY $OUT             # 22 checks, 6 minutes
ros2 launch printing_pipeline k2_virtual_print.launch.py data:=$PWD/$OUT   # view it in RViz
```

Details: `offline_checks.json` (every operation and check), `live_checks.json`, `run.gcode`, `trajectory_k2_plus_axial.npz`.
