# Project brief: 3D printing with a UR10e and a Creality K2 print head

State: 11 December 2026. This text is self-contained. You cannot see the repository, so ask me for a file when you need details, and do not guess its content.

> **Update 12 December 2026 (current reference; the rest of this brief is the state of 11 December).** Plan A is **maintained throughout the implementation**: a failed test leads to investigation, corrective actions and a repeated validation, never to an automatic switch to Plan B or C, which stay documented but are not fallbacks. Unresolved electrical or safety issues block the affected operations until corrected. No firmware flashing during the initial characterisation; a firmware change or another controller only later, under a separate lab-approved procedure. Goal: a **functional** system (not an optimised one) by the **final project validation on Friday 5 March 2027**, as a foundation for future student groups. Calendar: December 2026 preparation; W1–W7 4 January – 19 February 2027; holiday 22–26 February; W8 1–5 March. Two persons: Person 1 = mechanics (WP1), Person 2 = electrics, control and software (WP2), both = integration, printing and every powered or robot session.

## The project

A student project (semester 9, two people): print PLA parts with a **UR10e** robot arm that carries an FDM print head.

| Plan | What | State |
|---|---|---|
| **A** | the original **Creality K2** extruder, hotend and toolhead board, driven by unmodified **Klipper** on a Linux PC | **selected, maintained through the implementation** |
| B | print head of an earlier student team, with a conventional motor and matched gears | documented study, not an automatic fallback (was "alternative, only if A fails" until 11 December) |
| C | Creality Sprite Pro, SKR Mini E3 V3, Marlin | frozen |

Recovered parts we own: K2 extruder motor, K2 ceramic hotend, nozzles, the older print head. Not bought yet: the toolhead board and the extrusion kit.

## What is done: software and CAD only

**No hardware was powered, flashed, heated, moved or measured.** Call this "software verification in simulation", never "validation of the printer".

1. **CAD of the K2 head** on the UR10e flange. Recommended mounting: A1, axial bridge, about 0.66 kg (estimate). 173 checks pass, but they only compare our CAD files with each other.
2. **Planner:** slicer G-code becomes one common plan for the robot (joint trajectory) and the extruder (Klipper program).
3. **Supervisor** (ROS 2 Humble, Python): starts, monitors and stops both machines together. 8 states, plus a separate watchdog process. It is not a safety controller.
4. **Integrated simulation:** UR's own simulator (URSim) with the official driver and MoveIt 2, and unmodified Klipper with a virtual K2 board.
5. **Documents:** 10 verification documents, a staged test protocol for the real hardware, purchasing list, project history.

## Results in simulation

| | Square | Hollow cube | Two towers | Curve file |
|---|---|---|---|---|
| Final state | completed | completed | completed | completed |
| Placement error, 95 % of the path (limit 0.225 mm) | 0.033 | 0.064 | 0.036 | 0.048 |
| Flow error per 1 mm, as recorded (limit 5 %) | 2.9 | 4.7 | 3.3 | 6.2, not met |
| the same without repeated robot samples | 2.0 to 2.7 | 3.5 to 4.0 | 2.8 to 3.4 | 3.3 to 4.6 |

- Common start, 20 trials: robot and extruder 5.9 ms apart on average, standard deviation 1.0 ms (limit 10 ms).
- 24 fault scenarios, all with the expected outcome. Weakest case: loss of the serial link to the board is noticed after 2.1 s, and the arm travels 19 mm without filament.
- 124 unit tests pass.

## Facts that are easy to get wrong

- The toolhead board is `4002010056` (same as `2101020285`). Its link to the PC appears to be **RS-232, not 3.3 V serial** (chip seen in photos, level not measured). Never suggest a 3.3 V USB-UART adapter.
- Klipper cannot change about 1 s of motion it has already queued. So **any slowdown of the robot stops both machines** (our strategy, still to be accepted by the team).
- The installed UR driver (`ur_controllers` 2.11.0) can jump to the last point of a trajectory when the robot runs below 100 % speed. Version 2.14 or newer is required before ROS moves a real arm.
- The simulation does **not** show the real arm's timing: the driver repeats old joint values with new time stamps. On the real robot, use the robot's own time stamps (RTDE `timestamp`).
- The arm follows the PC's system clock, so that clock must not be corrected quickly during a print.
- The extruded material in our simulation is calculated from commanded motor steps. Melting, pressure, cooling and adhesion are not modelled.

## Still unknown: needs real hardware

1. **Does the recovered K2 motor turn under standard Klipper, without Creality's software?** This decides Plan A.
2. Serial level and connector pin map of the board; whether today's Klipper talks to its factory firmware.
3. Temperature reading and reliable heater shutdown. An independent heater limiter is required before any heating.
4. Real dimensions of the recovered parts. They decide between mountings A1 and A2.
5. **Calibration: arm geometry, nozzle point, mass and bed. Decided: this and the related checks are done on the real hardware.** The software still needs three small additions to accept the measured values.

## Decisions open in the team

1. Order the board (€12.99), once the lab confirms a current-limited 24 V supply and an oscilloscope?
2. Accept "any robot slowdown ends the print"?
3. Update the UR driver (mandatory before ROS moves a real arm).
4. Low-latency kernel and a quiet clock service on the robot PC?
5. Is up to 29 mm of travel without filament acceptable if the board cable fails?
6. Accept the pass values of the test protocol?

## Next steps

Measure the recovered parts (free, possible now), order the board, inspect it unpowered, then test the cold motor. No heating and no robot motion before the matching stages of the protocol are passed and approved by the lab.

## How to help me

Use short, simple English. Separate what is proven, what is simulated and what is assumed. Point out mistakes and risks directly. First, summarise this project in five lines, so that I can check that you understood it.
