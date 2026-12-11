# Plan A: final software verification

Projet 3A -- S9 · 2026-12-10 to 2026-12-11 · branch `feature/k2-integration`

> **This is a software verification in simulation. It is not a validation of the printer.** No hardware was powered, flashed, heated or moved. "Passed" means passed in software.

## Result in five lines

1. **Supervisor**: 8 states, separate robot and Klipper interfaces, watchdog process. 103 unit tests. `stop` and `abort` work from the first moment, every part ends with the heater confirmed off, and the print path is checked against the bed before any motion or heat. It is **not** a safety controller.
2. **Common start** on URSim, 20 starts: robot minus extruder -5.9 ms, standard deviation 1.0 ms (limit 10 ms). Sending both commands at once instead gives -307 ms.
3. **Three parts printed virtually** (URSim, unmodified Klipper, virtual board): square COMPLETED, hollow cube COMPLETED, two towers COMPLETED. Placement error at most 0.064 mm for 95 % of the path (limit 0.225); local flow per 1 mm (95th percentile) 2.9 to 4.7 % against a limit of 5 %; the extruder alone gives at most 2.7 %. Open: the fourth file (curves, 20 to 30 mm/s) misses the flow limit as recorded (6.2 %) and meets it when repeated robot samples are removed (3.3 to 4.6 %); the recording resolves the arm's timing only to 2 ms.
4. **24 test scenarios with software faults**, every one with its expected outcome: 19 ended in FAULT with the expected code (2 of them before any motion, the others 10 ms to 5.2 s after the fault), 3 small disturbances inside the limits were tolerated as intended, and 2 runs without a fault ended normally. A stop is reported as seen only with fresh feedback: both machines seen at rest in 18 of 22 stopped runs, one machine not visible in 4 (reported `unknown`). Weakest: the serial link to the board (2.1 s).
5. **Before the arm moves under the supervisor**: UR driver 2.14 or newer (2.11.0 reports false success below 100 % speed), a low-latency kernel, a time service that cannot change the clock's rate quickly (the arm follows the PC's clock: a correction after a suspend made it run 3.2 % fast, and the supervisor stopped the print), and a **calibration of the real cell** (arm geometry, nozzle point, mass, bed), because everything here uses nominal CAD values. First of all: the board (€12.99) and the motor test (B3).

## Documents

| | |
|---|---|
| 1 | [Supervisor architecture and state machine](docs/01_supervisor_architecture.md) |
| 2 | [Robot interface: UR10e, ROS 2, External Control, RTDE](docs/02_robot_interface.md) |
| 3 | [Extruder interface: Klipper](docs/03_klipper_interface.md) |
| 4 | [Common start](docs/04_common_start.md) |
| 5 | [Synchronization along the path](docs/05_synchronization.md) |
| 6 | [Buffers, speed changes and stops; strategies S1, S2, S3](docs/06_buffering_and_interruption.md) |
| 7 | [Fault injection](docs/07_robustness.md) |
| 8 | [End-to-end virtual print of three parts, with videos](docs/08_virtual_print.md) |
| 9 | [Traceability matrix](docs/09_traceability_matrix.md), blockers B1 to B7 |
| 10 | [Limitations and risks](docs/10_limitations_and_risks.md) |
| | [Physical validation protocol](../docs/staged_validation_protocol.md) (updated) |
| | [Purchasing decisions](../procurement/purchasing_list_plan_a.md) (updated) |
| | [Work log](WORK_LOG.md) |

## Source code and tests

| What | Where |
|---|---|
| Supervisor, interfaces, watchdog, ROS 2 node | `src/k2_execution/` |
| Unit tests | `src/k2_execution/test/` |
| Integrated tests | `k2_integration/tests/run_*.py`, `check_program_timing.py` |
| Benchmark | [`k2_integration/benchmark/`](../benchmark/README.md); what the recording resolves: `robot_sampling.py` |
| Result files | `results/` here, `benchmark/results/` |

## Reproduce

```bash
source /opt/ros/humble/setup.bash
colcon build --packages-select printing_interfaces printhead_catalog printhead_description printing_bringup k2_execution --symlink-install
source install/setup.bash
python3 -m pytest src/k2_execution/test                        # needs no simulator
K=$B/klipper_upstream; P=$B/klippy-venv/bin/python             # see docs/standalone_klipper_preparation.md
python3 k2_integration/tests/check_program_timing.py $K $P     # Klipper's planner against the plan

ros2 launch k2_execution robot.launch.py hardware:=mock &      # quick version without URSim
python3 k2_integration/tests/run_fault_injection.py $K $P OUT --hardware mock
```

With URSim: [`k2_integration/tools/ursim/README.md`](../tools/ursim/README.md), then the same commands through `ns.sh` and `--hardware ursim`.

## Decisions for the team

1. Order the board now (€12.99)? First ask the lab whether a current-limited 24 V supply and an oscilloscope are available.
2. Accept strategy S2: any slowdown of the robot ends the print.
3. Update the UR driver packages to 2.14 or newer before any real motion (reason in document 2).
4. Prepare the robot PC before stage 11a (needs administrator rights; document 2): a low-latency kernel, as the UR driver documentation recommends,
   and a time service that cannot change the clock's rate quickly. The arm follows the PC's clock; here a correction after a suspend made it run 3.2 % fast.
5. Accept the proposed pass/fail values of the validation protocol.
6. Before any real motion: calibrate arm geometry, nozzle point, mass and bed (new stage 11-0). Three small software additions are needed for it (document 10).
