# Project history: why Plan A, and how decisions changed

Projet 3A -- S9 · written 2026-12-11, updated 2026-12-12 · **read this first if you find an older report that says something else.**

> **Current reference: team decision of 12 December 2026.**
> - **Plan A (native K2) is maintained throughout the implementation phase.** A failed test leads to technical investigation, corrective actions and a repeated validation; it never leads automatically to abandoning Plan A or switching to Plan B or C.
> - Plans B and C stay documented, but they are **not automatic fallbacks**. Changing strategy would need an explicit decision of the team and the supervisors.
> - **Unresolved electrical compatibility or safety issues block the affected operations** (power, heating, robot motion, printing) until they are corrected.
> - **No firmware is flashed during the initial hardware characterisation.** Modifying the firmware or replacing the electronic controller may be studied later, under a separate procedure approved by the laboratory.
> - Commit `0f33606` is the reference software of the finished simulation campaign; hardware adaptations and updates on top of it are allowed.
> - **Goal and calendar:** a *functional* robotic printing system, not an optimised one, by the **final project validation on Friday 5 March 2027**. Scheduled implementation W1–W7 from 4 January to 19 February 2027, holiday week 22–26 February (nothing scheduled), W8 from 1 to 5 March. December 2026 continues the preparation.
> - **Organisation:** two persons. Person 1 leads WP1 (mechanics), Person 2 leads WP2 (electrics, control and software); both carry out WP3 (integration) and WP4 (printing) and every powered or robot session.
> - **Handover:** the system is a technical foundation for future SIGMA student groups. Priority goes to functional integration, safe operation, modularity and clear documentation; measured limitations are documented, not hidden.
>
> Details: [implementation roadmap](../../reports/plan_A_implementation_roadmap/roadmap.pdf) and [feasibility report](../../reports/plan_A_feasibility/report.pdf) (revision of 12 December 2026). The sections below keep the earlier decisions with their dates; where they differ, this box applies.

**In one sentence:** we integrate the original Creality K2 head with its own board (Plan A), because the parts are already here and one test for about
€13 plus cables shows whether it can work.

## The three plans today

| Plan | What | State (since 2026-12-12) |
|---|---|---|
| **A, native K2** | recovered K2 motor, ceramic hotend and nozzles, Creality's toolhead board `4002010056`, unmodified Klipper on a Linux PC | **selected and maintained through the implementation.** Complete in software and CAD; nothing powered yet. Failed tests are corrected and repeated |
| **B, SIGMA V3.1 hybrid** | the previous team's bracket and coupling; its installed motor with an independent driver and matched gears (variant "B2" of the December report) | documented study, not developed, **not an automatic fallback** |
| **C, Sprite Pro** | commercial Sprite Extruder Pro, SKR Mini E3 V3.0, Marlin | **frozen since 2026-12-10**, kept complete, **not an automatic fallback** |

## Why Plan A

1. The motor, the hotend and the nozzles are recovered parts. Only the board and small parts are missing for the first test.
2. The board's firmware speaks the standard Klipper protocol: rebuilt from Creality's sources and compared with the factory file, all 75 commands and 32 responses match. This was read from
   files; no board has answered yet.
3. One short cable set to the wrist instead of separate motor, heater and sensor wires.
4. It answers its own risk cheaply: board first, motor test second, everything else only afterwards.

## What happens when a test fails (rule of 12 December 2026)

| | Unfavourable result | Operations blocked | Corrective actions, then repeat the stage |
|---|---|---|---|
| B1, B2 | electrical incompatibility, uncertain pinout | **any power-up** of the board | independent readings, level adapter or suitable cable, laboratory advice |
| B3 | the motor does not turn under standard Klipper | extrusion kit purchase, stage 6 onwards | wiring, enable signal, configuration, calibration (B7); then the separate procedure |
| B4 | no reliable communication between standard Klipper and the factory firmware | stage 4 onwards | link levels and baud rate, compatible Klipper version, cable; then the separate procedure |
| B5 | heater cut-off unreliable or wrong temperature | **all heating** | limiter, wiring, thresholds; repeat stages 6 to 8 |
| B6 | board or motor stuck in its bootloader | following stages | power-up sequence, identification tool; then the separate procedure |

"Separate procedure": firmware modification or replacement of the control electronics, approved by the laboratory, after the initial protocol. For B3, the fault list of [motor_control_assessment.md](motor_control_assessment.md), section 6, is the first step.

Source: table 16.4 of the [feasibility report](../../reports/plan_A_feasibility/report.pdf); gates G1–G9 in section 8 of the [roadmap](../../reports/plan_A_implementation_roadmap/roadmap.pdf).

## Superseded: triggers for Plan B (rule of 11 December 2026)

*Kept for the record. Replaced on 12 December 2026 by the rule above: these observations now start corrective actions, not a change of plan.*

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

## Why Plan C is frozen (decision of 10 December 2026, still valid)

Decision of 2026-12-10: the work goes into Plan A. Plan C reuses none of the recovered K2 parts and needs its own head, board and wiring (estimated €171 to 490) before its first test.
It is not rejected: the CAD, two reproducible Marlin builds, the wiring and a diagnostic tool are finished on paper and tested with mock hardware. Taking it up again starts at
[docs/sprite_pro_integration.md](../../docs/sprite_pro_integration.md). The catalogue entry `sprite_pro_axial` still works with every ROS tool here.

## Dates

| Date | Decision or result | Where |
|---|---|---|
| 2026-11-19 | Head catalogue: one robot description for any head | [workspace reference](../../docs/workspace_reference.md), *Head catalogue* |
| 2026-12-03 | Four heads compared on the UR10e; Sprite Pro designed | [phase 2 consolidation](../../docs/phase2_consolidation.md), [Sprite report](../../docs/sprite_pro_integration.md) |
| 2026-12-03 | K2 investigated: conditional go | [k2_technical_investigation.md](k2_technical_investigation.md), [HARDWARE_HANDOVER.md](HARDWARE_HANDOVER.md) |
| 2026-12-03 | Progress report with the three strategies: "Preferred next step: bench-test the native K2 controller. Keep two fallback paths open." | [`reports/hardware_strategies_progress/`](../../reports/hardware_strategies_progress/report.pdf) |
| 2026-12-10 | **Plan A is the priority, B the alternative, C frozen** (B's role changed on 2026-12-12). CAD of the head, staged Klipper files, purchasing list | [PLAN_A_STATUS.md](../PLAN_A_STATUS.md) |
| 2026-12-10 | Host link of the board is RS-232, not 3.3 V serial as written before | [board_revision_assessment.md](board_revision_assessment.md) |
| 2026-12-10 | Robot and extruder stop together on any robot slowdown (strategy S2, to be accepted by the team) | [document 6](../final_verification/docs/06_buffering_and_interruption.md) |
| 2026-12-11 | Supervisor, virtual prints and fault tests; then the corrections of stops, restart and path checks | [final_verification](../final_verification/README.md) |
| 2026-12-12 | **Current reference.** Plan A maintained through the implementation; failures lead to correction and repeated validation; Plans B and C are not automatic fallbacks; no flashing during the initial characterisation; `0f33606` = reference of the simulation campaign | [feasibility report, revision of 12 December](../../reports/plan_A_feasibility/CHANGELOG.md) |
| 2026-12-12 | Calendar to the final validation of 5 March 2027; two-person organisation; functional system as a foundation for future student groups | [implementation roadmap](../../reports/plan_A_implementation_roadmap/roadmap.pdf) |

## Older statements that no longer hold

| Older text | Today |
|---|---|
| "3.3 V USB serial adapter" for the toolhead board (2026-12-03) | RS-232 adapter; see the purchasing list |
| Board `2101020285` as the part to buy | order number `4002010056`; by the files it is the same board, revision C16. To confirm on the part |
| `bom_k2_minimum.md` as the shopping list | [purchasing_list_plan_a.md](../procurement/purchasing_list_plan_a.md) |
| "Abandon Plan A → Sprite Pro" in HARDWARE_HANDOVER.md, section 6 (2026-12-03) | Plan A is maintained; corrective actions and repeated validation (2026-12-12) |
| "First Plan B, then Plan C" in this file (2026-12-11) | same: no automatic change of plan (2026-12-12) |
| "CONDITIONAL GO … the decision becomes NO-GO and the Sprite path continues" in k2_technical_investigation.md (2026-12-03) | same (2026-12-12) |
| "B3 is the decision for Plan A … Plan A ends" in PLAN_A_STATUS.md (2026-12-11) | B3 is the decisive early test; a failure is investigated and corrected (2026-12-12) |
| "Stop rule … compare again with Plan B" in motor_control_assessment.md (2026-12-03) | same (2026-12-12) |
