# 9. Traceability matrix

Complete table with source files, configuration and test procedure: [`09_traceability_matrix.csv`](09_traceability_matrix.csv).
"Passed in simulation" never means validated on hardware.

## Requirements

| ID | Requirement | Solution | Result | Status | Still needed on hardware |
|---|---|---|---|---|---|
| R1 | Use the native K2 head: motor, hotend, board | K2 board 4002010056 with factory firmware, no flashing | configuration matches the factory command list | passed offline | stages 1 to 5 |
| R2 | Standalone Klipper without Creality software | unmodified Klipper, commit e6c3e65 | 30 of 30 and 22 of 22 checks | passed offline | stages 3 and 5 |
| R3 | Slicer G-code to robot and extruder; nothing dropped silently | common plan; every command executed, declared without effect, or refused | default slicer profile refused; 3 benchmark files fully executed | passed in simulation | stage 12 |
| R4 | Execution supervisor with 8 states | state machine with forbidden transitions | 103 unit tests passed; all services work | passed in simulation | stage 11c |
| R5 | Exchangeable robot and extruder interfaces | abstract classes; same code for simulator and hardware | no change between mock and URSim except the measured delay | passed in simulation | stage 11a |
| R6 | UR10e through the official driver and MoveIt 2 | FollowJointTrajectory with start time; MoveIt plans the approach and checks collisions, the controller executes | path error at most 0.056 mm while depositing; 0 invalid states | passed in simulation | stage 11a |
| R7 | Common start | both machines get a start time 3 s ahead; check 0.25 s before | offset -5.9 ms, sd 1.0, range -7.5 to -4.3 ms; PC fully loaded: sd 1.3 ms | passed in simulation | stage 11b |
| R8 | Extrusion follows the tool over the whole path | one time law, compensated feedrates, clock correction | placement error p95 0.064 mm, max 0.118 mm (limit 0.225) | passed in simulation | stages 9 to 12 |
| R9 | Right amount of filament | Klipper step stream decoded at the board | final error at most 0.0011 mm; per 1 mm piece p95 4.7 % (limit 5) | total passed; 1 mm flow limit passed for the three parts; open for the curve file | stage 9 |
| R10 | Detect faults and stop both machines | strategy S2; extruder first, then robot | detected in 10 to 5239 ms; 19 of 19 stopped scenarios ended in FAULT with the expected code; 3 small disturbances tolerated | passed in simulation | stage 11c |
| R11 | Follow a robot speed change (S3) | not offered: Klipper cannot change about 1 s of queued motion | see document 6 | investigated, rejected with reason | - |
| R12 | Survive a crash of the supervisor | separate watchdog process | arm still after 377 ms, last step after 283 ms | passed in simulation | stage 11c, PC off |
| R13 | End-to-end virtual print of three parts | CAD → STL → slicer → plan → robot + Klipper → deposit | 3 of 3 completed; overlap with CAD at least 0.801 | passed in simulation | stage 12 |
| R14 | Mounting on the UR10e flange | mounting A1, axial bridge, 0.66 kg | whole bed reached; no collision | digital prototype | measurement checklist; stage 11a |
| R15 | First purchase complete for identification and motor test | two orders; borrowed instruments listed | €12.99 + about €35–60 | corrected in this audit | ask the lab about supply and oscilloscope |
| R16 | Safety of people and equipment | three hardware functions specified | none | not possible in software | stage 6, 11c; lab approval |
| R17 | Supervisor reacts in time on an ordinary PC | no full garbage collection while printing; its own pauses are recognised | longest garbage collection while printing 0.4 ms; longest gap between two cycles 14 ms | passed in simulation | stage 11a, with a low-latency kernel |
| R18 | Stop and abort before the start; a confirmation belongs to one run | cancellable preparation; answers of an old goal are fenced off | arm at rest 0.20 s after a stop during the approach; heater target 0 in all 5 cases | passed in simulation | stage 11c |
| R19 | A stop is reported only as far as it was seen | evidence per machine: requested, acknowledged, seen, age of the feedback | 4 of 22 stopped runs with one machine not visible, reported unknown | passed in simulation | stage 11c |
| R20 | Print path checked before motion and heat, also for the operator | bed put into the MoveIt scene; head compared; every 20th point and the last | path 5 mm below the bed and a refused bed: no motion, no heat | passed in simulation | stage 11a, with the measured bed |
| R21 | Nozzle at the right place in the room | stage 11-0: arm geometry, nozzle point, mass and bed measured, then planned again | none: the simulator has the same nominal arm | not possible in software | stage 11-0 |

## Open blockers

All seven need hardware. None was settled by this work.

| ID | Question | Prepared | Status | Pass criterion |
|---|---|---|---|---|
| B1 | Host link is RS-232 | chip 3232E seen in photos | open: blocks stage 3 | trace U6 to J4; −5 V idle |
| B2 | Contacts of J3, J4, J5, fans | pin map to draw | open: blocks all power | two independent tracings |
| B3 | **Motor turns without Creality software** | step, direction, enable with falling edge | open: blocks Plan A itself | 36° ± 5° and back |
| B4 | Today's Klipper talks to the 2022 firmware | dictionary compared; protocol tested with virtual board | open: blocks stage 4 | 30 min without growing retransmissions |
| B5 | Temperature reading and heater shutdown | Klipper checks plus independent limiter | open: blocks any heating | heater off within 5 s of link loss |
| B6 | Board and motor leave their bootloaders | identification tool handles the board step | open: blocks stage 3 | answer after power-up |
| B7 | Calibration state of our motor | probably stored in the motor | open | smooth turn, right angle |

## Where to find it

| ID | Source | Test |
|---|---|---|
| R1 | `tools/k2_toolhead_probe.py` | docs/standalone_klipper_preparation.md |
| R2 | `src/k2_execution/k2_execution/extruder_klipper.py` | tests/run_functional_offline.py, run_functional_live.py |
| R3 | `src/k2_execution/k2_execution/gcode_plan.py, plan.py` | test_supervisor.py (rejected commands); plan.json → audit |
| R4 | `src/k2_execution/k2_execution/supervisor.py, node.py` | test_supervisor.py; tests/run_node_test.py |
| R5 | `src/k2_execution/k2_execution/interfaces.py` | used with ideal, mock and URSim robots |
| R6 | `src/k2_execution/k2_execution/robot_ur.py` | benchmark/run_benchmark.py |
| R7 | `src/k2_execution/k2_execution/supervisor.py (_arm, _armed)` | tests/run_start_study.py, 20 starts |
| R8 | `src/k2_execution/k2_execution/plan.py, extruder_klipper.py` | benchmark/analysis.py |
| R9 | `tests/virtual_mcu.py` | benchmark/analysis.py |
| R10 | `src/k2_execution/k2_execution/supervisor.py` | tests/run_fault_injection.py, 24 scenarios |
| R11 | `tests/run_strategy_comparison.py (experiment)` | speed 80 % and 50 % for 5 s |
| R12 | `src/k2_execution/k2_execution/watchdog.py` | tests/run_node_test.py |
| R13 | `benchmark/` | benchmark/run_benchmark.py, report.py |
| R14 | `mechanical_design/cad/` | mechanical_design/docs/mechanical_design_report.md |
| R15 | `procurement/purchasing_list_plan_a.md` | audit against stages 1 to 5 |
| R17 | `src/k2_execution/k2_execution/supervisor.py (_quiet, tick)` | test_supervisor.py; pauses event of every benchmark run |
| R18 | `src/k2_execution/k2_execution/interfaces.py (Attempt), robot_ur.py (Goal), supervisor.py` | test_stop_and_restart.py, test_ros_action_server.py; tests/run_node_test.py |
| R19 | `src/k2_execution/k2_execution/supervisor.py (_observe, _aborting), watchdog.py` | test_end_and_evidence.py; tests/run_fault_injection.py |
| R20 | `src/k2_execution/k2_execution/robot_ur.py (validate)` | test_operator_checks.py; tests/run_node_test.py |
