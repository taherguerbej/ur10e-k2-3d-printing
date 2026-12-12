# Project history: why Plan A, when Plan B, why Plan C is frozen

Projet 3A -- S9 · written 2026-12-11 · **read this first if you find an older report that says something else.**

**In one sentence:** we integrate the original Creality K2 head with its own board (Plan A), because the parts are already here and one test for about
€13 plus cables shows whether it can work.

## The three plans today

| Plan | What | State | Changes when |
|---|---|---|---|
| **A, native K2** | recovered K2 motor, ceramic hotend and nozzles, Creality's toolhead board `4002010056`, unmodified Klipper on a Linux PC | **priority**. Complete in software and CAD; nothing powered yet | the motor test (blocker B3, stage 5) passes or fails |
| **B, SIGMA V3.1 hybrid** | the previous team's bracket and coupling; its installed motor with an independent driver and matched gears (variant "B2" of the December report) | alternative, not developed. Gears and motor are not identified | see the trigger below |
| **C, Sprite Pro** | commercial Sprite Extruder Pro, SKR Mini E3 V3.0, Marlin | **frozen since 2026-12-10**, kept complete | A fails **and** B is not possible |

## Why Plan A

1. The motor, the hotend and the nozzles are recovered parts. Only the board and small parts are missing for the first test.
2. The board's firmware speaks the standard Klipper protocol: rebuilt from Creality's sources and compared with the factory file, all 75 commands and 32 responses match. This was read from
   files; no board has answered yet.
3. One short cable set to the wrist instead of separate motor, heater and sensor wires.
4. It answers its own risk cheaply: board first, motor test second, everything else only afterwards.

## What would trigger Plan B

Any **one** of these, after the stage has really been tried:

| Observation | Stage | Limit |
|---|---|---|
| **The motor does not turn under standard Klipper (B3)** | 5 | about one week of the fault list in [motor_control_assessment.md](motor_control_assessment.md), section 6 |
| The board's serial link or supply cannot be established safely (B1, B2) | 1, 2 | no clear pin map |
| Today's Klipper cannot hold a connection with the factory firmware (B4) | 3 | only Creality's closed tool would help |
| The heater does not go off reliably when the link is lost (B5) | 6, 8 | – |

Before starting Plan B: identify the installed SIGMA motor and its gears. If Plan A fails because of **B3**, Plan B must **not** use the K2 motor: it needs the same board and the same control.
If gears from stock do not fit with a simple plate, Plan B also ends, and Plan C is taken up again.

> **Two things are called B3.** In this folder B1 to B7 are the *blockers* of Plan A ([list](blockers_and_questions.md)). In the report of 3 December, "B1, B2, B3" are also *variants of Plan B*.

## Why Plan C is frozen

Decision of 2026-12-10: the work goes into Plan A. Plan C reuses none of the recovered K2 parts and needs its own head, board and wiring (estimated €171 to 490) before its first test.
It is not rejected: the CAD, two reproducible Marlin builds, the wiring and a diagnostic tool are finished on paper and tested with mock hardware. Taking it up again starts at
[docs/sprite_pro_integration.md](../../docs/sprite_pro_integration.md). The catalogue entry `sprite_pro_axial` still works with every ROS tool here.

## Dates

| Date | Decision or result | Where |
|---|---|---|
| 2026-11-19 | Head catalogue: one robot description for any head | [README](../../README.md), *Head catalogue* |
| 2026-12-03 | Four heads compared on the UR10e; Sprite Pro designed | [phase 2 consolidation](../../docs/phase2_consolidation.md), [Sprite report](../../docs/sprite_pro_integration.md) |
| 2026-12-03 | K2 investigated: conditional go | [k2_technical_investigation.md](k2_technical_investigation.md), [HARDWARE_HANDOVER.md](HARDWARE_HANDOVER.md) |
| 2026-12-03 | Progress report with the three strategies: "Preferred next step: bench-test the native K2 controller. Keep two fallback paths open." | `reports/hardware_strategies_progress/report.pdf` on the project PC (outside this repository) |
| 2026-12-10 | **Plan A is the priority, B the alternative, C frozen.** CAD of the head, staged Klipper files, purchasing list | [PLAN_A_STATUS.md](../PLAN_A_STATUS.md) |
| 2026-12-10 | Host link of the board is RS-232, not 3.3 V serial as written before | [board_revision_assessment.md](board_revision_assessment.md) |
| 2026-12-10 | Robot and extruder stop together on any robot slowdown (strategy S2, to be accepted by the team) | [document 6](../final_verification/docs/06_buffering_and_interruption.md) |
| 2026-12-11 | Supervisor, virtual prints and fault tests; then the corrections of stops, restart and path checks | [final_verification](../final_verification/README.md) |

## Older statements that no longer hold

| Older text | Today |
|---|---|
| "3.3 V USB serial adapter" for the toolhead board (2026-12-03) | RS-232 adapter; see the purchasing list |
| Board `2101020285` as the part to buy | order number `4002010056`; by the files it is the same board, revision C16. To confirm on the part |
| `bom_k2_minimum.md` as the shopping list | [purchasing_list_plan_a.md](../procurement/purchasing_list_plan_a.md) |
| "Abandon Plan A → Sprite Pro" in HARDWARE_HANDOVER.md, section 6 | first Plan B, then Plan C |
