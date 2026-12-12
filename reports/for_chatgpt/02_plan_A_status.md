# Plan A, native Creality K2 head: status on 2026-12-11, decisions updated 2026-12-12

Projet 3A -- S9 · branch `feature/k2-integration` · **start here.** **All work is offline: no part was powered, flashed, heated or measured.**

> **Current reference: team decision of 12 December 2026.** Plan A is **maintained throughout the implementation phase**. A failed test leads to investigation, corrective actions and a repeated validation, never to an automatic change of plan. Plans B (SIGMA V3.1 hybrid) and C (Sprite Pro, frozen since 2026-12-10) stay documented but are **not automatic fallbacks**. Unresolved electrical or safety issues block the affected operations until corrected. No firmware is flashed during the initial characterisation; a firmware change or another controller may be studied later under a separate, laboratory-approved procedure. Commit `0f33606` is the reference software of the simulation campaign. Earlier rules, with their dates: [project history](docs/project_history.md).

## Goal, calendar and organisation (2026-12-12)

- **Goal:** a **functional** robotic 3D printing system, not an optimised one, delivered as a technical foundation that future SIGMA student groups can understand, reproduce, operate, modify and improve. Priorities: functional integration, safe operation, modularity, clear documentation. Performance limitations are acceptable when they are measured and documented.
- **Calendar (provisional):** December 2026, preparation continues (inventory, laboratory confirmation, first purchase, software tasks); **W1–W7, 4 January – 19 February 2027**, scheduled implementation, target an operational integrated system before the holiday; **22–26 February**, holiday, nothing scheduled; **W8, 1–5 March**, final prints, evaluation, corrections, handover documentation, demonstration; **final project validation on Friday 5 March 2027**. Delays extend the schedule; they never shorten a validation or safety gate.
- **Organisation:** Person 1 leads WP1 (mechanics); Person 2 leads WP2 (electrics, control and the software tasks); both persons carry out WP3 (integration), WP4 (printing) and every powered or robot session.
- **Plan and handover:** [implementation roadmap](../reports/plan_A_implementation_roadmap/roadmap.pdf) (work packages, Gantt chart, purchases, gates G1–G9, responsibilities, section 9 *Project handover and future improvements*); technical reference: [feasibility report](../reports/plan_A_feasibility/report.pdf), revision of 12 December 2026.

## Where we are

Plan A is the **selected strategy, maintained through the implementation** (on 2026-12-11 it was written as a "conditional go"). The software chain is now complete in simulation, from CAD to two coordinated machines
that stop together. **The next step needs hardware:** buy the toolhead board `4002010056` (€12.99), then a cable and a plug (about €35–60).
The most uncertain point is still open: does the recovered motor turn under standard Klipper (B3)? It is the decisive **early** test, after B1, B2, B6 and B4.
All results are a **software verification in simulation**, not a validation of the printer. Before the arm moves under the supervisor:

- software of the robot PC: UR driver packages 2.14 or newer, a low-latency kernel, and a time service that cannot change the clock's rate quickly (the arm follows the PC's clock; a correction after a suspend made it run 3.2 % fast);
- **calibration of the real cell** (protocol, stage 11-0): arm geometry, nozzle point, mass and bed are nominal CAD values today. Three small software additions are needed to enter the measured ones.

**Review this first: [final_verification/README.md](final_verification/README.md).**

## Work packages

| WP | Document | State |
|---|---|---|
| 1 Hardware architecture | [docs/hardware_architecture.md](docs/hardware_architecture.md) | complete on paper; connector pinouts need the board |
| 2 Board revision | [docs/board_revision_assessment.md](docs/board_revision_assessment.md) | answered; C16 = C15 pin map to confirm |
| 3 Motor | [docs/motor_control_assessment.md](docs/motor_control_assessment.md) | analysed; motion unproven |
| 4 Klipper | [docs/standalone_klipper_preparation.md](docs/standalone_klipper_preparation.md) | ready for the bench, tested offline |
| 5 Synchronization | [docs/offline_sync_results.md](docs/offline_sync_results.md) | done offline |
| 5b Functions | [docs/functional_validation_report.md](docs/functional_validation_report.md) | G-code to robot and extruder: passed offline; now part of the supervisor |
| **5c Supervisor and integrated test** | **[final_verification/](final_verification/README.md)**, [benchmark/](benchmark/README.md) | **done in simulation**: UR driver with URSim, unmodified Klipper, three sliced parts, fault injection |
| 6 Mechanics | [mechanical_design/](mechanical_design/README.md): CAD, three mountings, SolidWorks macros; [report](mechanical_design/docs/mechanical_design_report.md) | digital prototype complete, 173 CAD consistency checks (they compare our own files with each other, not with real parts); **no part measured** |
| 6b Virtual print | [report, section 6](mechanical_design/docs/mechanical_design_report.md) | K2 head replays the three-layer print with Klipper's steps |
| 7 Purchasing | [procurement/purchasing_list_plan_a.md](procurement/purchasing_list_plan_a.md) | ready; first purchase split into two orders after an audit |
| Protocol | [docs/staged_validation_protocol.md](docs/staged_validation_protocol.md) | ready for lab review; limits justified, stages 10 to 12 rewritten, calibration of the cell added (11-0) |

## Passed offline

- The staged configurations match the factory firmware's command list. No heater exists before stage 7.
- The identification tool sends only the read-only request (mock test).
- Klipper schedules the right filament length for the three-layer part: 15,703 steps for 15,702.6.
- The timing lag is explained to 0.01 ms and can be removed: 98 ms becomes 1.3 ms at the end of the part.
- A slicer-style file with retraction, flow and speed changes runs through one shared time law: robot and Klipper end every move together.
- After a stop of the G-code stream Klipper still extrudes for about 1 s; its emergency stop acts at once. It cannot follow a robot slowdown.

## Passed in simulation (2026-12-11)

- Supervisor with 8 states, robot and Klipper interfaces, watchdog: 103 unit tests; stop, restart, refused paths and watchdog through the ROS 2 services, on the mock robot and on URSim.
- Common start on URSim: -5.9 ± 1.0 ms over 20 starts (limit 10 ms).
- Three sliced parts from CAD to virtual deposit: square COMPLETED, hollow cube COMPLETED, two towers COMPLETED. Placement error p95 at most 0.064 mm; final filament error at most 0.0011 mm. Open: the fourth file (curves, 20 to 30 mm/s) misses the flow limit as recorded (6.2 %) and meets it when repeated robot samples are removed (3.3 to 4.6 %); the recording resolves the arm's timing only to 2 ms.
- 24 fault scenarios, every one with its expected outcome: 19 ended in FAULT with the expected code (2 of them before any motion, the others 10 ms to 5.2 s after the fault), 3 small disturbances inside the limits were tolerated as intended, and 2 runs without a fault ended normally. In 4 of the 24 scenarios one machine cannot be seen, and the supervisor says so (`stop not confirmed`).
- Operator path: a print path through the bed, a refused bed and a wrong head are refused before motion and heat. A stop during the approach brings the arm to rest within about 0.2 s.
- Strategy S2 implemented. S3 investigated and not offered: Klipper cannot change about 1 s of queued motion.
- Klipper's own planner reproduces the plan of each part to 0.000 ms.
- Supervisor timing: longest garbage collection while printing 0.4 ms, longest gap between two cycles 14 ms.
- Found and corrected during these tests: jumps of Klipper's clock estimate, pauses of the supervisor by garbage collection, frozen robot data after a network cut, an approach reported as done without a running robot program, a slow stop when Klipper hangs, a start confirmation that survived an abort, an approach that could not be cancelled, stops reported without proof. See [the work log](final_verification/WORK_LOG.md).
- Found and not corrected in code (documents 2, 3 and 10): the arm follows the PC's clock, so a fast correction by the time service changes its speed (seen once, 3.2 %; the supervisor stopped both machines after 0.33 s); after a jump, Klipper's clock estimate settles slowly and the extruder followed that (2.2 ms behind the robot after 7 min in the first campaign, at most 1.8 ms in the final one; 0.07 mm at 30 mm/s).

## Found in files or photos, not tested

- `4002010056` and `2101020285` appear to be one board, revision C16.
- Its host link is RS-232, **not** 3.3 V serial as we assumed before. This is read from files; the level on the pins is not measured.
- The motor has its own controller, needs no calibration at start-up, and enables on a falling edge.
- The board and the motor both start in a bootloader.
- Creality asks for the 5 V motor fan only for ABS or a hot chamber. For PLA it is optional; measure the motor temperature.
- The moulded housing that holds motor, extruder and hotend has no spare number, and the extruder kit does not contain it. We designed a replacement (the carrier).
- The strain-gauge plate carries the hotend: it must be bought or replaced by a spacer, even without probing.

## Simulated (conceptual geometry)

- Mounting **A1, axial bridge, is recommended**: nozzle on the flange axis, wrist free at every angle, 0.66 kg. Alternative mounting A2 if the filament does not slide through a 25 mm tube bend.
- The head reaches the whole bed and tilts 22.5° in the worst direction. Creality's own fan module would allow 0.5°.
- SolidWorks macros were tested against a mock only, never in SOLIDWORKS.

## Uncertain

| ID | Question | Settled by |
|---|---|---|
| B1 | RS-232 at J4 | stages 1 and 2 |
| B2 | Contacts of J3, J4, J5, fans | stage 1 |
| **B3** | **Motor turns without Creality's host software** | **stage 5** |
| B4 | Today's Klipper talks to the 2022-based firmware | stage 3 |
| B5 | Temperature reading and heater shutdown | stages 4, 6, 8 |
| B6 | Board and motor leave their bootloaders by themselves | stages 3 and 5 |
| B7 | Calibration state of our motor | stage 5 |

**Two different kinds of proof for B1 and B2:**

| | Found how | Stage | What it does not tell |
|---|---|---|---|
| Connector map: which contact goes to which pin, which serial chip is fitted | board **unpowered**: eyes, continuity tester | 1 | voltage, level, polarity under power |
| Electrical levels: supply rails, idle level of the serial line, state of heater and motor-enable pins at power-on | board **powered**, current-limited, oscilloscope | 2 | whether the board answers (stage 3) |

**B3 is the decisive early test of Plan A.** Its prerequisites are the electrical identification (B1), a verified pinout (B2), a board out of its bootloader (B6) and an established communication (B4). If the motor does not turn under standard Klipper, the purchase of the extrusion kit and stages 6 onwards are blocked while the fault is investigated and corrected (wiring, enable signal, configuration, calibration B7; later, if needed, a separate laboratory-approved procedure); then the test is repeated. Plan A is not abandoned (decision of 2026-12-12; table in the [project history](docs/project_history.md)).

*Superseded wording of 2026-12-11, kept for the record: "B3 is the decision for Plan A. Everything else can be solved with money or time; if the motor does not turn under standard Klipper, Plan A ends."*

## Needs physical hardware

Everything in the table above, all mechanical dimensions, the calibration of arm, nozzle point, mass and bed, the start offset and drift between robot and
Klipper, and every safety function. The supervisor is written and tested in simulation; on hardware it needs the measured delay of the real
arm and the tests of stage 11. It is **not** a safety controller.

## This week, at no cost

1. Photograph the motor, its label and any cable; photograph the hotend and look for a small PCB on it.
2. Measure thermistor and heater resistance.
3. Measure the parts listed under "Do now" in [`mechanical_design/docs/measurement_checklist.md`](mechanical_design/docs/measurement_checklist.md), starting with heatsink depth, heatsink height and motor length. They decide the carrier.
4. Send the questions in `docs/board_revision_assessment.md`, section 4, to Creality support.
