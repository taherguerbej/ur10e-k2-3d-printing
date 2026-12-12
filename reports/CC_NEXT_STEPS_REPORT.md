# Report on CC_NEXT_STEPS: corrections, campaign, open decisions

Projet 3A -- S9 · 11 December 2026 · branch `feature/k2-integration`, commits `7a889b4` (corrections), `67944f2` (analysis), `0f33606` (documents, results). Local only, no remote.

**In short:** all reported failures were reproduced, corrected and tested. The final campaign ran on the corrected code; every part was completed and every fault had its
expected outcome. This is a **software verification in simulation, not a validation of the printer**: no hardware was powered, heated or moved.

Start reading at [`k2_integration/final_verification/README.md`](../k2-integration-worktree/k2_integration/final_verification/README.md).
"Results" below means `k2_integration_research/results_2026-12-11_fixes/`; "tests" means `src/k2_execution/test/`.

## 1. What was corrected

| Issue | Failure seen on the baseline (`e50e9d5`) | Change | Test that passes now | Evidence |
|---|---|---|---|---|
| **Stop during preparation** | 9 new tests failed. On URSim: after `stop`, IDLE was reported within 5 to 52 ms, but the arm then moved for up to 2.4 s; heater target stayed at 210 °C | a preparation can be cancelled as a whole: check, approach and heater. IDLE only after a fresh standstill and a heater target of zero | `test_stop_and_restart.py`; node test, 5 operator cases: arm at rest after 0.20 s, heater target 0 | `01_baseline_section1.txt`, `node_baseline_code.log`, `campaign/node.log` |
| **Aborted start authorises the next run** | second run printed with 1 confirmation for 2 starts | a confirmation belongs to one run | `test_confirmation_of_an_aborted_start_is_not_reused_*`; node test `restart`: 2 confirmations, the healthy run prints | same files |
| **Abort before the goal is accepted** | the late goal ran on for 1.0 s and ended as `succeeded` | the cancel is remembered and sent on acceptance; old answers cannot change a newer goal | `test_ros_action_server.py`: cancelled after 2 ms; fault `robot_start_message_late`: arm moved 0.0 mm | `04_late_goal_ros_server.txt` |
| **Heater at the end of the file** | tests failed with and without a final `M104 S0` | heater-off is part of every completion; COMPLETED only when Klipper reports target 0 | `test_end_and_evidence.py`; all four files: "0, confirmed" | `02_baseline_section2.txt`, `comparison_with_baseline.md` |
| **Evidence for a stop** | a confirmed stop was reported in four faults where one machine could not be seen | per machine: requested, acknowledged, seen, age of the data. Not seen = `unknown`. The lift is a separate movement. The watchdog covers preparation and lift | `test_end_and_evidence.py`; faults: 18 of 22 stops seen on both machines, 4 reported `unknown` | `campaign/faults/` |
| **Checks missing for the operator** | a path 5 mm below the bed was accepted and the nozzle heated | bed, head and path (every 0.2 s and the last point) are checked before motion or heat. Without MoveIt the record says "not checked" | `test_operator_checks.py`; node test: both bad cases refused with a reason, arm still, heater 0 | `03_baseline_section3.txt`, `campaign/node.log` |

Found on the way and corrected: MoveIt 2.5.9 accepts a cancel but does not stop the arm (we now send the approach ourselves); a lost first answer of MoveIt refused prints;
`reset` failed for good after a network cut; the benchmark could save a faulted print and still exit successfully.

## 2. Final campaign against the baseline

124 tests pass (71 before).

| | Square | Cube | Towers | Curve file |
|---|---|---|---|---|
| Final state | COMPLETED | COMPLETED | COMPLETED | COMPLETED |
| Signed steps, baseline = new | 55,091 | 173,833 | 109,217 | 2,767 |
| Placement error, 95 % of the path (limit 0.225 mm) | 0.033 | 0.064 | 0.036 | 0.048 |
| Local flow per 1 mm, as recorded (limit 5 %) | 2.9 | 4.7 | 3.3 | **6.2, not met** |
| the same without repeated robot samples | 2.0 to 2.7 | 3.5 to 4.0 | 2.8 to 3.4 | 3.3 to 4.6 |

Faults, 24 scenarios: 19 stopped with the expected code, 3 small disturbances tolerated on purpose, 2 runs without a fault ended normally. One expectation was wrong in my
table and was corrected, not the supervisor (robot data 150 ms old cannot prove a stop). Full table: `results_2026-12-11_fixes/comparison_with_baseline.md`.

## 3. One earlier conclusion was wrong

We wrote that the timing of the simulated arm causes most of the flow error. **Most of it is our recording.** The simulated robot sends a new sample every 2.07 ms, the driver publishes every 2.000 ms
and repeats the old values with a new time stamp. Practically every "jump" of the arm is such a repeat (99.6 % in the square, identical to the last bit).

- The simulation says little about the timing of the real arm, good or bad. Stage 11a now asks for the robot's own time stamps.
- The low-latency kernel stays in the plan because UR recommends it, no longer because of our numbers.
- For the curve file the flow limit is **open**: not met as recorded, met without the repeats.

## 4. What the campaign does not show

- **Where the real nozzle is.** Arm geometry, nozzle point and bed are nominal values, and the simulator uses the same nominal arm. New protocol stage **11-0** calibrates them.
  Our software cannot take all measured values yet: three small additions are needed (document 10).
- Motor, heater, plastic, vibration, real network and safety: nothing is proven. The deposit is inferred from commanded motor steps.
- The loss of the board's serial link is the weakest case: seen after 2.1 s, the arm travels 19 mm without filament.

## 5. Decisions for the team

| # | Decision | My recommendation |
|---|---|---|
| 1 | Order the toolhead board, €12.99? | **Yes**, after the lab confirms a current-limited 24 V supply and an oscilloscope |
| 2 | Any slowdown of the robot ends the print (strategy S2)? | Yes: Klipper cannot change about 1 s of motion it has already queued |
| 3 | UR driver 2.14 or newer before ROS moves a real arm? | **Yes, mandatory**: version 2.11.0 can jump to the last point of the path below 100 % speed |
| 4 | Low-latency kernel and a clock service with limited correction rate on the robot PC? | Yes, before stage 11a; needs administrator rights |
| 5 | Is a travel of up to 29 mm without filament acceptable when the board cable fails (limit 2.5 s)? | Decide in the cell assessment; if not, the faster check of document 10 comes first |
| 6 | Pass values of the protocol, including stage 11-0 (nozzle 0.3 mm, bed ± 0.05 mm) | Review with the lab |

## 6. Physical checks still waiting

1. **B3: does the recovered motor turn under standard Klipper?** It decides Plan A. Needs the board (stages 1 to 5).
2. B1, B2: serial level and connector map of the board. B4 to B7: firmware link, temperature and heater shutdown, bootloaders, motor calibration.
3. At no cost, now: measure heatsink depth and height and the motor length. They decide between mountings A1 and A2 ([checklist](../k2-integration-worktree/k2_integration/mechanical_design/docs/measurement_checklist.md)).
