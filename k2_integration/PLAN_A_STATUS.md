# Plan A, native Creality K2 head: status on 2026-12-10

Projet 3A -- S9 · branch `feature/k2-integration` · **start here.** Plan B stays an alternative. Plan C (Sprite Pro)
is frozen. **All work is offline: no part was powered, flashed, heated or measured.**

## Where we are

Plan A remains a **conditional go**. The next step costs **€12.99**: buy the toolhead board `4002010056`. The question
that decides everything is whether the recovered motor turns under standard Klipper. The board, the motor and its
cable are enough to answer it.

## Work packages

| WP | Document | State |
|---|---|---|
| 1 Hardware architecture | [docs/hardware_architecture.md](docs/hardware_architecture.md) | complete on paper; connector pinouts need the board |
| 2 Board revision | [docs/board_revision_assessment.md](docs/board_revision_assessment.md) | answered; C16 = C15 pin map to confirm |
| 3 Motor | [docs/motor_control_assessment.md](docs/motor_control_assessment.md) | analysed; motion unproven |
| 4 Klipper | [docs/standalone_klipper_preparation.md](docs/standalone_klipper_preparation.md) | ready for the bench, tested offline |
| 5 Synchronization | [docs/offline_sync_results.md](docs/offline_sync_results.md) | done offline |
| 5b Functions | [docs/functional_validation_report.md](docs/functional_validation_report.md) | G-code to robot and extruder: prototype, passed offline; robot link and supervisor missing |
| 6 Mechanics | [mechanical_design/](mechanical_design/README.md): CAD, three mountings, SolidWorks macros; [report](mechanical_design/docs/mechanical_design_report.md) | digital prototype complete; no part measured |
| 6b Virtual print | [report, section 6](mechanical_design/docs/mechanical_design_report.md) | K2 head replays the three-layer print with Klipper's steps |
| 7 Purchasing | [procurement/purchasing_list_plan_a.md](procurement/purchasing_list_plan_a.md) | ready |
| Protocol | [docs/staged_validation_protocol.md](docs/staged_validation_protocol.md) | ready for lab review |

## Validated (offline tests)

- The staged configurations match the factory firmware's command list. No heater exists before stage 7.
- The identification tool sends only the read-only request (mock test).
- Klipper schedules the right filament length for the three-layer part: 15,703 steps for 15,702.6.
- The timing lag is explained to 0.01 ms and can be removed: 98 ms becomes 1.3 ms at the end of the part.
- A slicer-style file with retraction, flow and speed changes runs through one shared time law: robot and Klipper end every move together.
- After a stop of the G-code stream Klipper still extrudes for about 1 s; its emergency stop acts at once. It cannot follow a robot slowdown.

## Found in files or photos, not tested

- `4002010056` and `2101020285` appear to be one board, revision C16.
- Its host link is RS-232, **not** 3.3 V serial as we assumed before.
- The motor has its own controller, needs no calibration at start-up, and enables on a falling edge.
- The board and the motor both start in a bootloader.
- Creality asks for the 5 V motor fan only for ABS or a hot chamber. For PLA it is optional; measure the motor temperature.
- The moulded housing that holds motor, extruder and hotend has no spare number, and the extruder kit does not contain it. We designed a replacement (the carrier).
- The strain-gauge plate carries the hotend: it must be bought or replaced by a spacer, even without probing.

## Simulated (conceptual geometry)

- Mounting **A1, axial bridge, is recommended**: nozzle on the flange axis, wrist free at every angle, 0.66 kg. Fallback A2 if the filament does not slide through a 25 mm tube bend.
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

## Needs physical hardware

Everything in the table above, all mechanical dimensions, the start offset and drift between robot and Klipper, and
every safety function. The supervisor (robot data, common start, two-sided stop) is not written yet; it can be developed
without hardware.

## This week, at no cost

1. Photograph the motor, its label and any cable; photograph the hotend and look for a small PCB on it.
2. Measure thermistor and heater resistance.
3. Measure the parts listed under "Do now" in [`mechanical_design/docs/measurement_checklist.md`](mechanical_design/docs/measurement_checklist.md), starting with heatsink depth, heatsink height and motor length. They decide the carrier.
4. Send the questions in `docs/board_revision_assessment.md`, section 4, to Creality support.
