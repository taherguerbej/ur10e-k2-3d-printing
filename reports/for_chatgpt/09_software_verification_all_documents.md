<!-- file: final_verification/README.md -->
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


---

<!-- file: final_verification/docs/01_supervisor_architecture.md -->
# 1. Supervisor architecture

> **Not a safety controller.** It is ordinary software on an ordinary PC. People and equipment must be protected by
> the robot's safety system, a hardware supply cut-off and an independent heater limiter.

![Architecture](../figures/architecture.png)

Code: `src/k2_execution/k2_execution/`

| File | Job |
|---|---|
| `gcode_plan.py`, `plan.py` | G-code → one common plan. Refuses unsupported commands and unreachable paths |
| `supervisor.py` | state machine, checks, stop, records. Knows nothing about ROS or Klipper |
| `interfaces.py` | what a robot and an extruder must offer |
| `robot_ur.py`, `extruder_klipper.py` | the real interfaces: the same code serves the simulators and, later, the hardware |
| `simulated.py` | ideal machines in virtual time, for unit tests only |
| `node.py`, `watchdog.py` | ROS 2 node (services, topics); independent watchdog process |

## States

![State machine](../figures/state_machine.png)

Transitions outside this diagram raise an error. `FAULT` is left only by an explicit `reset`, and only when both
machines report that they are healthy.

| State | What happens | Leaves when |
|---|---|---|
| IDLE | a plan can be loaded | `prepare` |
| PREPARING | **first the checks**: MoveIt accepts the print bed, has the plan's head, and finds no collision on the print path. Only then does the arm move to the start pose on a path planned by MoveIt, and Klipper gets its modes and temperature target | both report ready |
| WAITING_FOR_READINESS | lists what is missing: pose, speed scaling 100 %, robot program, temperature ± 3 °C for 2 s, filament, fault line | nothing missing and `start` |
| ARMED | the start time is reserved and both programs are handed over. 0.25 s before motion both must have confirmed **this** run; a confirmation of an earlier, aborted start does not count | start time reached |
| PRINTING | every 10 ms: progress, schedule, states, temperature. After the last move: heater off, whatever the slicer file says | the heater target is zero in Klipper's own status → COMPLETED; or fault or stop |
| ABORTING | extruder stopped first, then the robot. The nozzle is lifted 10 mm only after the arm was **seen** at rest | both were seen stopped, or 5 s have passed |

### What a stop does

| Command or fault in | Robot | Extruder | Ends in |
|---|---|---|---|
| PREPARING, WAITING: `stop` | check, planning or approach cancelled | heater off (after 2 s without confirmation: Klipper's emergency stop) | IDLE; FAULT if not confirmed |
| PREPARING, WAITING: `abort` or fault | same | same | FAULT |
| ARMED, PRINTING: `abort` or fault | trajectory cancelled, also when the controller has not accepted it yet | Klipper's emergency stop | FAULT |
| PRINTING: `stop` | ends at the next planned standstill | ends at the same point; **heater stays on** for a quick restart. Klipper's idle timer (600 s in our configuration) ends this | IDLE |

Each preparation and each trajectory has its own record. An answer that arrives late belongs to the old one: it cannot start the arm, heat the
nozzle or make a new preparation ready.

### What "stopped" means

The record of every stop (`evidence`) holds for each machine: when the stop was requested, when it was acknowledged, when it was **seen**, and how old the
last feedback was.

| Outcome | Robot | Extruder |
|---|---|---|
| `stopped` | at rest for 0.1 s in joint states that are fresh, younger than the request, and live (a position changed, or the robot controller itself answered) | Klipper reports the shutdown and the board still answers; before the start: heater target zero, read after the command was accepted |
| `moving` | fresh data show motion | – |
| `unknown` | no such data: for example the network is cut. The driver then repeats the last values with new time stamps | Klipper or the board does not answer |

A machine that was not seen stays `unknown`, also after the time-out; the event is then called `stop not confirmed`. The 10 mm lift is a new movement with
its own record.

### The check of the print path

MoveIt checks the plan every 0.2 s and at its last point against arm, head and print bed. This is a check of single poses: a contact that begins and ends between two
checked points is not seen (the event `path checked` gives the largest distance between two points). Without MoveIt (`--no-moveit`) nothing is checked, and the record says so.

## Limits and why

| Limit | Value | Reason |
|---|---|---|
| Tool behind or ahead of the plan | 0.60 mm for 30 ms | 1.3 bead widths: visible defect. Normal running stays below 0.25 mm |
| Average time offset | 8 ms | 0.2 mm at 25 mm/s. Finds small constant offsets that the line above misses |
| Speed scaling | below 99 % | Klipper cannot follow, so any reduction ends the run |
| Robot feedback age | 0.10 s | 50 missed samples; 2.5 mm at 25 mm/s |
| Pause of the supervisor itself | over 0.04 s: for 50 ms the age limits grow by the length of the pause; over 0.25 s: stop (`SUPERVISOR_LATE`) | after its own pause the supervisor has not read the queued messages yet; that is not lost data. The allowance never exceeds the pause, so lost data are still found, at most one pause later. A longer pause means nobody was watching |
| Klipper answer age | 0.40 s | Klipper answers every 0.25 s |
| Klipper schedule against plan | 5 ms | seen up to 1 s before the motion |
| Clock difference not yet corrected | 5 ms | same size as above |
| G-code in reserve | 0.30 s | below this Klipper is about to run dry |
| Temperature | −10 / +15 °C | PLA still flows; Klipper's own checks stay active |

## Commands and topics

`ros2 run k2_execution supervisor --klipper <socket> --ros-args -p plan:=<plan folder>`, then services
`/k2_supervisor/prepare`, `start`, `stop`, `abort` and `reset` (table above). Topics: `/k2_supervisor/state`, `/diagnostics`, `/extruder/status` (the
project's existing message type), `/k2_execution/heartbeat`.

## Timing of the supervisor itself

The supervisor is a Python program on an ordinary PC, so it can be paused. In the benchmark, every thread of the process stopped
for 60 to over 100 ms at moments that became rarer as the print went on: Python's full garbage collection over the
recorded samples. The robot data had arrived, but the check saw them as 100 ms old and stopped the cube after 281 s.

Now: one full collection runs while arming, before the start time is fixed; while the machines move only young objects are collected, once a second.
The length of every collection and the longest gap between two cycles are written at the end of each run (`pauses` event).
An error inside the supervisor while armed or printing stops both machines (`SUPERVISOR_ERROR`) instead of leaving them running.
This lowers the risk; it does not make the PC real-time. A low-latency or PREEMPT_RT kernel, which the [UR driver documentation](https://docs.ros.org/en/humble/p/ur_robot_driver/_sources/doc/installation/real_time.rst.txt) strongly recommends for e-Series robots (2 ms cycle), is a condition of stage 11a.

## Watchdog

The robot controller owns the whole trajectory. If the supervisor process dies, **the arm would continue to the end of
the part** while Klipper runs dry. `watchdog.py` is a separate process: without heartbeat it cancels every goal of the robot controller
and stops Klipper. The heartbeat says how long it may stay silent: 0.3 s from arming until the end of a stop (including the lift), 1 s while preparing and waiting, because handing
over a long trajectory blocks the supervisor for about 0.3 s. The watchdog first reports what it requested, then what it saw; without feedback it says `unknown`.
It cannot help if the whole PC fails; see document 10.


---

<!-- file: final_verification/docs/02_robot_interface.md -->
# 2. Robot interface (UR10e)

Official driver `ur_robot_driver` 2.11.0, unmodified. Nothing was forked.

## From G-code to joint motion

1. `plan.py` gives the nozzle position every 10 ms, with the nozzle of mounting A1 pointing down.
2. Inverse kinematics, continuous along the path, gives joint positions. The Jacobian gives joint speeds.
   Checks: pose error, speed, acceleration, distance to joint limits, singularity, branch jumps.
3. MoveIt 2 checks samples of the path against arm, head and print bed, as part of `prepare`, before anything moves or is heated.
4. The whole path becomes **one** `FollowJointTrajectory` goal (18,000 to 44,000 points) with a start time in its header.

| Component | Role here | Not used for |
|---|---|---|
| **MoveIt 2** | plans the approach to the start pose; collision check of the print path | the print path itself: MoveIt would re-time it and lose the match with the extruder. **Execution of the approach**: it could not be stopped (below) |
| **scaled_joint_trajectory_controller** | interpolates the goal at 500 Hz; slows its own clock when the robot slows down; holds position on cancel | — |
| **ur_robot_driver** | passes each set-point to the robot, reads RTDE | — |
| **External Control** (URScript) | program on the robot, sent by the driver in headless mode. It receives set-points on port 50001 and executes `servoj` every 2 ms (gain 2000, look-ahead 0.03 s) | — |
| `movel`, `movep`, direct URScript | not used | no common clock, blending changes the path time |

## Feedback

| Quantity | Source | ROS 2 |
|---|---|---|
| Joint position, speed | RTDE `actual_q`, `actual_qd`, 500 Hz | `/joint_states` |
| Nozzle position | forward kinematics of `/joint_states`; also RTDE `actual_TCP_pose` if the TCP is set on the robot | computed; `/tcp_pose_broadcaster/pose` |
| **Nozzle speed** | derivative of that position, or Jacobian × joint speed. The driver's RTDE recipe has **no** `actual_TCP_speed` | computed |
| Speed scaling | RTDE `speed_scaling` × `target_speed_fraction`; 0 while paused | `/speed_scaling_state_broadcaster/speed_scaling` |
| Robot mode, safety mode | RTDE | `/io_and_status_controller/robot_mode`, `safety_mode` |
| Program running | driver | `/io_and_status_controller/robot_program_running` |
| Goal result | controller | action result |

## Found by testing

- **A move that MoveIt executes cannot be cancelled with the installed version (2.5.9).** Its `execute_trajectory` action answers "cancel accepted", but the controller never gets the
  request: in the test the arm finished its approach, 1.8 s after the operator's stop. The adapter therefore sends the planned approach to the controller itself.
  A stop during the approach now has the same direct effect as a stop during the print (document 7).
- **An action goal can be accepted after it was cancelled.** If the operator aborts while the controller has not answered yet, a cancel request has nothing to act on.
  The adapter remembers it and cancels as soon as the goal is accepted. Answers to older goals never change the state of the newest one.
- **Fault in the installed controller version (2.11.0).** Below 100 % speed its sample time can go backwards when one control cycle is long and
  the next short. If this crosses a trajectory point, the controller believes the trajectory is over and commands its **last point**. The robot program ignores
  steps above 20 rad/s (0.04 rad in 2 ms). During 58 to 92 % of our three parts the last point is nearer than that: a real arm would be told to jump, by up to 34 mm.
  It happened 0.8 s after a reduction to 80 % and 1.1 s after one to 50 %. Known upstream
  ([issue 1749](https://github.com/UniversalRobots/Universal_Robots_ROS2_Driver/issues/1749)), corrected in 2.14.0. **Update before any real motion.**
  The supervisor stops on any slowdown and treats an early "succeeded" as a fault, but that shortens the risk and does not remove it.
  At 100 % the fault cannot occur, so the benchmark results are not affected.
- **When the network is cut, the driver repeats the last joint values with new time stamps.** The interface therefore treats unchanged values during motion as
  old data. It asks the robot controller itself before it accepts a reset and before it calls the stop of a resting arm confirmed.
- **The dashboard's `pause` stops the program in headless mode.** URSim then reports `STOPPED`, and the driver's pause service waits about 20 s for
  `PAUSED`; meanwhile its dashboard client answers nothing else. The question of the previous point goes through that client, so a reset is refused
  during that time (30 s after the fault in the test it was accepted); the message names both a network problem and a busy dashboard. To pause on purpose,
  use the speed slider or the teach pendant (not tested).
- **One unanswered question closes the driver's dashboard connection for good.** After a network cut every later question failed, although the robot was healthy again. `reset` therefore
  opens the connection again (`/dashboard_client/connect`) before it gives up.
- **The controller's clock lags after a slowdown.** It advances by `scaling × dt` and is set to the present time only when
  the controller is activated. After 6 s at 50 % the next timed start was wrong by more than a second. The interface
  therefore re-activates the controller before every print.
- **The arm follows with a constant delay**, 33.6 ms in URSim. The start time is advanced by this amount. The real arm's
  value must be measured (stage 11a).
- **The arm is paced by the PC's system clock**, the extruder by the crystal of its board. See document 5.
  If the PC's time service corrects the system clock during a print, the arm follows. After the PC had been suspended, the first synchronisation corrected
  the clock at up to 3.2 %; the supervisor stopped the towers 0.33 s after the rate passed 0.1 % (`CLOCK`, 11.7 ms). A step of the clock (the time service steps
  instead of correcting gradually when it is far off) would make the arm jump along its path before any check could react. Before a print: clock synchronised,
  no correction running (`timedatectl timesync-status`), no suspend, preferably a wired network. `systemd-timesyncd`, used on this PC, has no setting for its
  correction rate; chrony has one ([`maxslewrate`](https://manpages.ubuntu.com/manpages/jammy/man5/chrony.conf.5.html), default 83 333 ppm). A limit below 0.1 % would keep corrections within what the trim follows. Not tested.
- Handing over 40,000 points takes 0.1 to 0.2 s. It is done 3 s before motion.

## What was tested where

| Function | Mock hardware | URSim 5.21.3 | Needs the real UR10e |
|---|---|---|---|
| Goal transfer, timed start, cancel | ✔ | ✔ | network timing |
| Approach planned by MoveIt, cancel during the approach, checks before motion | ✔ | ✔ | cell geometry |
| Absolute position of the nozzle | nominal geometry | nominal geometry: the driver reports "Calibration checked successfully" only because the simulator has the same nominal arm | **arm calibration, nozzle point, mass, bed (stage 11-0)** |
| Speed scaling, pause, program stop, link loss | scaling only | ✔ | protective stop by contact |
| Following error and delay | ideal echo | UR's software without motor physics: constant delay 33.6 ms; timing known only to ± 1 ms (repeated samples, document 5) | **real servo behaviour, vibration, payload** |
| Safety functions | ✘ | ✘ | all |

URSim is UR's own controller software. It runs the real `servoj` code, but with an arm without dynamics, on a PC that is not real-time.
The recorded timing of the arm scatters by 0.8 to 0.9 ms (standard deviation) at constant speed. **Most of this is the recording, not the arm:** the simulated robot delivers a new sample every 2.07 ms, the driver
publishes every 2.000 ms (stamps regular to 0.03 ms) and repeats the last values in between (document 5). The simulation therefore says little about the timing of a real arm, good or bad. The UR driver documentation
[recommends a low-latency or PREEMPT_RT kernel](https://docs.ros.org/en/humble/p/ur_robot_driver/_sources/doc/installation/real_time.rst.txt) for the 2 ms cycle; we follow it, but our tests neither prove nor disprove its effect.


---

<!-- file: final_verification/docs/03_klipper_interface.md -->
# 3. Extruder interface (Klipper)

Klipper is unmodified (commit `e6c3e65`). Host and supervisor run on the same PC.

## Who talks to whom

| Link | Carries | What comes back |
|---|---|---|
| **ROS application → Klipper host** | Unix socket, JSON: G-code blocks, queries, emergency stop | accepted or refused, schedule, temperature, state |
| **Klipper host → K2 board** | serial, 230,400 baud, RS-232 (B1): steps with exact execution times, heater updates | clock, temperature samples, inputs, shutdown reason |
| **K2 board → motor controller** | step, direction, enable (PB5, PB4, PB2) | **one** fault line, PB12. Meaning not verified (B3) |
| **K2 board → heater, fans, sensors** | PB8 and fan pins | thermistor, filament sensor |

**There is no feedback of the motor position.** Every filament value is what Klipper *scheduled*. If the motor slips
or stalls without raising PB12, nothing in this system knows.

## Which access?

| Option | Verdict |
|---|---|
| **API server (Unix socket)** | **chosen**: documented, one hop, gives the schedule and an emergency stop that works while G-code is blocked |
| Moonraker | forwards the same calls over HTTP; useful for remote access; one more process that can fail |
| Pseudo-terminal `/tmp/printer` | G-code only, no structured state |
| Own Klipper extra or fork | not needed for anything shown here |

## Calls used (all documented in Klipper's `API_Server.md`)

| Purpose | Call | Note |
|---|---|---|
| Send the program | `gcode/script`, blocks of 0.1 s | returns when Klipper has taken the block; it waits while about 1 s is queued |
| State, temperature | `objects/query` | answered on a 0.25 s cycle, however often it is asked |
| Fault line, shutdown message | `gcode/subscribe_output` | arrives at once: 1 ms idle, 101 ms median while printing |
| **Check the schedule before it happens** | `motion_report/dump_trapq` | each move with its exact time, up to 1 s ahead |
| Immediate stop | `emergency_stop`, on its own open connection | discards all pending steps, heater off |
| Link to the board | `objects/query` of `mcu.last_stats` | Klipper renews these numbers every second. No byte received in a whole second = link lost (noticed after 1 to 2.3 s, depending on the moment; Klipper itself gives up after about 5 s) |
| Board clock | `toolhead.estimated_print_time` against the reply time | used to correct the slow drift between the two crystals; jumps faster than 200 ppm are ignored and counted. Klipper's reply time is the PC's raw monotonic clock (`CLOCK_MONOTONIC_RAW` in `klippy/chelper/pyhelper.c`), which the time service never corrects; the robot's trajectory runs on the corrected system clock. The supervisor therefore compares robot and board through the raw clock |
| Recovery | `gcode/firmware_restart`, then wait 2 s after `ready` for the first input reports | only after an explicit `reset`; refused while PB12 is active |

## Two connections are always reserved

The emergency stop has its own connection, opened in advance. A blocked `gcode/script` therefore cannot delay it.

## Stop without waiting

`emergency_stop` is sent without waiting for an answer, then the robot goal is cancelled. A frozen Klipper first delayed the robot's stop by 1 s.

## Heater off, and how it is confirmed

| Moment | What is sent | Confirmed when |
|---|---|---|
| End of the part | the end lines of the slicer file, then **always** `M104 S0` on its own. A refused line of the file cannot keep the heater on | the status shows target 0 in a sample taken after Klipper accepted the command. Only then COMPLETED |
| Cancelled before the start | first the answer to the running temperature request is awaited, then `M104 S0` | same. After 2 s without it: emergency stop |
| Fault while printing | `emergency_stop` | Klipper reports `shutdown` and the board still answers. The reported **target keeps its old value**: Klipper then only forces the power to zero |
| Controlled stop | nothing: the nozzle stays hot for a quick restart | Klipper's idle timer (600 s in our configuration) ends it |

## Limits

- If the Klipper host itself hangs, an emergency stop cannot be processed. The board then runs dry within about 1 s.
- Klipper's estimate of the board clock is the only view of the board's crystal. Klipper dates each clock sample at its send time plus the shortest half round trip
  seen so far and follows the samples with a regression over about 30 samples (`klippy/clocksync.py`). On a loaded PC a new, shorter round trip shifts the estimate
  at once, and the regression then settles for about a minute. In the towers of the first campaign (7 min, PC in use) it jumped twice, by −1.5 and −2.6 ms. The supervisor ignored the
  jumps but followed the settling, which is not a real change of the crystal: measured from the step pulses, the extruder ended 2.2 ms behind the robot
  (it would have been about 5.9 ms without the filter). At 30 mm/s that is 0.07 mm. In the final campaign the estimate was wrong by at most 1.8 ms at the end of a part. Remedy, not written: estimate the crystal's rate robustly over minutes instead
  of following the estimate. A shared hardware signal would remove the question.
- A message during printing can wait up to 0.15 s behind the G-code block in progress.
- `filament_mm` in `/extruder/status` is a command, and says so in its `feedback_source` field.


---

<!-- file: final_verification/docs/04_common_start.md -->
# 4. Common start

## Method

The supervisor's PC coordinates the start. Both machines get a **start time about 3 s ahead**; nothing depends on two messages arriving together.

| Step | When | What |
|---|---|---|
| 1 | −3.0 s | Klipper is told to wait (`G4`). It answers with the board time at which the wait ends. This becomes the common start time **t₀** |
| 2 | −3.0 s | the program after the wait is sent to Klipper |
| 3 | −2.9 s | the robot gets its whole trajectory with the start time t₀ − 33.6 ms (the arm's measured delay) |
| 4 | −0.25 s | **check**: robot goal accepted? Klipper's reported schedule equal to the plan within 5 ms? At least 0.3 s of motion in reserve? If not: abort before anything moves |
| 5 | t₀ | both start |
| 6 | after t₀ | real robot start is measured from the joint angles; the average offset must stay below 8 ms |

Three moments are recorded separately: **command sent**, **acknowledged**, **actually moving**.

## Result, 20 starts each

| Robot minus extruder | Mean | Standard deviation | Range |
|---|---|---|---|
| **Start time given ahead**, URSim | -5.9 ms | 1.0 ms | -7.5 to -4.3 ms |
| the same, all PC cores loaded | -5.8 ms | 1.3 ms | -8.4 to -2.6 ms |
| the same, mock robot | -0.7 ms | 0.6 ms | -1.7 to +0.2 ms |
| Both commands sent at once, URSim | -307.1 ms | 3.3 ms | -314.9 to -301.3 ms |

Acknowledgement: the robot controller accepts the trajectory 53 ms after arming begins (largest 249 ms), long before the start.
Actual start against t₀: robot -5.1 ± 0.9 ms, extruder +0.79 ± 0.54 ms.

![Start offsets](../figures/start.png)

Sending both commands at the same moment fails because the robot starts at once, while Klipper first fills its buffer.

## Does it need a trigger wire?

Not for printing: the limit is 10 ms (0.15 mm at 15 mm/s). A wire would be justified if stage 11b shows more than 10 ms, or a
standard deviation above 3 ms. The software can switch a board output at t₀ (`use_start_pin` in
`extruder_klipper.py`, off by default; tested only with a virtual pin). Which output is free on the real board is unknown; the second
fan output PB1 is a candidate. The robot has fast digital inputs. A wire makes the start *measurable*; it would not stop the two clocks from drifting apart.

## Limits of this result

The numbers describe programs on one PC. They contain no real motor, no robot network and no serial line.
**They do not prove a deterministic start on hardware.** That is the purpose of stage 11b.


---

<!-- file: final_verification/docs/05_synchronization.md -->
# 5. Synchronization along the whole path

## What is compared

| Signal | Source |
|---|---|
| Reference speed, filament, filament speed | common plan, every 10 ms |
| Robot | joint angles recorded from the UR driver at about 500 Hz → nozzle position → nearest point of the plan |
| Extruder | time of every step pulse received by the virtual board, with its sign |

**Placement error** is the main number: how far ahead of or behind its planned spot the material lands, in mm along the path.
It combines both machines. A filament error of 0.01 mm means nothing by itself; a bead shifted by 0.2 mm is visible.

## Limits, set before the results were seen

| Limit | Value | Why |
|---|---|---|
| Placement error | 0.225 mm | half a line width: the bead still touches its planned place |
| Distance from the path while depositing | 0.10 mm | a quarter of the nozzle |
| Local flow, per 1 mm of path | 5 % | line width changes by 5 % = 0.02 mm, about what is visible |
| Cumulative filament | 1 % | below the area tolerance of good filament |
| Final filament | 0.05 mm | 0.1 mm³, a blob of half a millimetre |
| Start | 10 ms | 0.15 mm at 15 mm/s |

## Results

| | Square, 1 layer | Hollow cube | Two towers |
|---|---|---|---|
| Final state | COMPLETED | COMPLETED | COMPLETED |
| Duration, s | 180 | 433 | 420 |
| Filament planned / generated, mm | 118.79 / 118.79 | 374.83 / 374.83 | 235.50 / 235.50 |
| Motor steps | 55,091 | 173,833 | 109,217 |
| Final filament error, mm (limit 0.05) | -0.0009 | 0.0004 | 0.0011 |
| Largest cumulative error, mm | 0.0033 | 0.0621 | 0.0942 |
| Distance from the path, rms / max while depositing, mm (limit 0.10) | 0.004 / 0.030 | 0.008 / 0.056 | 0.010 / 0.036 |
| Robot time error above 5 mm/s, mean / sd / p95, ms | 0.3 / 1.5 / 2.6 | 0.3 / 1.9 / 3.8 | 0.3 / 1.8 / 4.0 |
| **Placement error, rms / p95 / max, mm** (limit 0.225) | 0.019 / 0.033 / 0.081 | 0.039 / 0.064 / 0.118 | 0.019 / 0.036 / 0.075 |
| Local flow, 95 % of 1 mm pieces, % (limit 5) | 2.9 | 4.7 | 3.3 |
| the same for 2 mm / 5 mm pieces, % | 1.4 / 0.6 | 2.5 / 1.2 | 1.5 / 0.7 |
| Flow p95 at constant speed / accelerating / braking / corner, % | 2.9 / 3.0 / 3.0 / 3.0 | 4.5 / 4.4 / 4.7 / 5.4 | 3.3 / 4.4 / 1.6 / 3.0 |
| Retractions / primings | 4 / 3 | 40 / 39 | 101 / 100 |
| Largest retraction / priming amount error, mm | 0.0014 / 0.0017 | 0.0064 / 0.0103 | 0.0069 / 0.0129 |
| Local flow p95 from the robot alone / the extruder alone, % | 2.9 / 0.5 | 4.6 / 2.7 | 3.2 / 1.3 |
| Placement error from the robot alone / the extruder alone, rms, mm | 0.015 / 0.009 | 0.022 / 0.028 | 0.016 / 0.008 |
| Filament moved during travel, away from its ends, planned / executed, mm | 0.000 / 0.001 | 0.002 / 0.046 | 0.000 / 0.038 |
| Start error, robot / extruder, ms (limit 10) | 3.3 / 1.8 | 3.3 / 1.7 | 1.4 / 1.7 |
| Robot drift over the part, ms | -0.2 | 0.1 | -0.0 |
| Klipper schedule error, ms | 0.58 | 0.58 | 0.57 |
| Steps reach the board before execution, min / max, ms | 96 / 698 | 94 / 701 | 94 / 699 |

**Final states:** square COMPLETED, hollow cube COMPLETED, two towers COMPLETED.

**Met for all three parts:** placement error, 95 % of the path, largest placement error, distance from the path while depositing, local flow, 95 % of 1 mm pieces, cumulative filament error, final filament error, start, robot, start, extruder.

**Every limit is met for all three parts.**

The local flow limit is the strictest one. Split into its two causes, the robot as recorded gives 2.9 to 4.6 % and the extruder alone 0.5 to 2.7 %. **The robot's share is mostly a limit of the recording** (next section). Over 2 mm pieces the flow error is 1.4 to 2.5 %, over 5 mm 0.6 to 1.2 %. A 5 % change of a 0.45 mm line is 0.02 mm of width over one millimetre; whether that is visible after the melt has smoothed it is decided at stage 12.

## How much of the arm's error is real?

**The recording cannot resolve the arm's timing better than one control cycle (2 ms).** The UR driver publishes joint states on the PC's clock, every 2.000 ms. The
simulated robot delivered a new sample only every 2.07 ms. When nothing new has arrived, the driver repeats the old values with a new time stamp. In the plots the arm
therefore seems to run 3.7 % fast for about 62 ms and then to jump back by 2 ms: the saw-tooth in the figure below.

| Part | Robot samples that are repeats | Backward jumps of the arm > 1 ms | of them on a repeated sample | Local flow as recorded | Local flow, repeats removed |
|---|---|---|---|---|---|
| square | 3.6 % | 2,672, median -2.02 ms | 99.6 % | 2.9 % | 2.0 to 2.7 % |
| cube | 3.5 % | 5,862, median -2.02 ms | 99.7 % | 4.7 % | 3.5 to 4.0 % |
| towers | 3.5 % | 5,066, median -2.02 ms | 99.7 % | 3.3 % | 2.8 to 3.4 % |
| representative | 3.4 % | 68, median -2.02 ms | 98.5 % | 6.2 % **not met** | 3.3 to 4.6 % |

| Lines at constant speed | 1 mm pieces | One repeated sample is worth | As recorded | Repeats removed |
|---|---|---|---|---|
| square, 15 mm/s | 2,183 | 3.0 % | 2.9 % | 1.9 to 2.5 % |
| cube, 15 mm/s | 939 | 3.0 % | 2.9 % | 2.2 to 2.6 % |
| cube, 20 mm/s | 4,312 | 4.0 % | 4.0 % | 3.1 to 3.5 % |
| cube, 30 mm/s | 1,462 | 6.0 % | 5.5 % | 3.4 to 3.5 % |
| towers, 15 mm/s | 4,052 | 3.0 % | 3.2 % | 2.7 to 3.0 % |

- Practically every jump is a repeated sample, identical to the last bit. It is **not** a movement of the arm.
- "One repeated sample is worth" speed × 2 ms on a piece of 1 mm. The recorded values are almost exactly this number, so they mainly show the limit of the recording.
- Without the repeats the flow error is below the limit of 5 % for all four files. It is a range because the simulator's own cycle is not regular: the
  time of each sample must be estimated, here with five window lengths from 62 ms to 1 s.
- The method has a limit too: for the towers of the first campaign, recorded while the PC's clock was settling after a suspend, it gives 4.2 to 7.2 % and decides nothing.

**What we may say:** the limit is met for the three parts with both methods. For `representative.gcode` it is not met as recorded (6.2 %) and met without the repeats: **open**.
**What we may not say:** that the real arm will be as good, or as bad. A real e-Series controller runs its 2 ms cycle on a crystal, so repeats should be rare. Stage 11a measures it, with the
robot's own time stamps (RTDE field `timestamp`), which the recordings here do not contain. Tool: `benchmark/robot_sampling.py`.

![Detail](../figures/cube_detail.png)

![Whole cube](../figures/cube_whole.png)

![Flow by kind of motion](../figures/flow_by_phase.png)

Short segments: 66 pieces of the towers are only 0.006 mm long and hold less filament than one motor step (0.0022 mm). A percentage has no meaning there; they are not counted.

## Where the remaining error comes from

| Source | Size here | Effect on the part | Real system |
|---|---|---|---|
| **Arm, as recorded** (URSim through the ROS 2 driver) | time error at constant speed: standard deviation 0.8 ms, **mostly repeated samples of the recording** (section above) | local flow per 1 mm, robot alone: 2.9 to 4.6 % (95th percentile), partly a limit of the recording; placement 0.015 to 0.022 mm rms | stage 11a, with the robot's own time stamps |
| Extruder: unmodified Klipper with the virtual board | schedule error 0.57 to 0.58 ms | local flow, extruder alone: 0.5 to 2.7 %; placement 0.008 to 0.028 mm rms | stage 10 (real board, real motor) |
| Common start | robot -5.1 ± 0.9 ms, extruder +0.79 ± 0.54 ms against t₀ (20 starts) | first line shifted by about 0.09 mm at 15 mm/s | stage 11b |
| Two clocks | see below | largest uncorrected difference 0.17 ms | stage 10 (7 min run) |
| Virtual X axis | Klipper's own planner run on the complete programs: 0.000 ms from the plan (`tests/check_program_timing.py`) | none | – |
| Step resolution | 1 step = 0.0022 mm of filament = 0.06 mm of a 0.45 × 0.3 mm line | the analysis interpolates between steps | – |
| Molten plastic | not modelled | pressure in the nozzle delays and smooths every flow change | stage 9 |

## Is the one-dimensional "virtual X axis" good enough?

Klipper only sees the distance travelled (X) and the filament (E), not the corners.

| Constraint | Represented? |
|---|---|
| Speed, acceleration and braking along the path | **yes**: X follows the same time law as the robot |
| Filament per mm, flow changes | **yes** |
| Retraction, priming, waiting at standstill | **yes**, as filament-only moves and pauses |
| Retraction *while* moving (wipe) | yes, after a correction: Klipper lowers its acceleration there. Without it the program slipped 0.3 ms per wipe, 40 ms over a part |
| Lifts (Z) | yes, as path length |
| **Corners** | **not seen by Klipper**, which would run through at full speed. The plan slows down before corners and gives Klipper the slower speeds |
| Joint speed and acceleration limits | not seen; checked in the plan |
| Direction of motion, position in the room | not represented, and not needed for the extruder |

Evidence: for all three parts the complete Klipper program, calculated with Klipper's own planner, stays within **0.000 ms** of
the plan over up to 433 s (`tests/check_program_timing.py`; with the uncorrected planner the same test fails with 40 ms).
**Conclusion: adequate for timing, as long as the common plan does the corners.** It knows nothing about pressure in the nozzle.

## Two clocks

The robot's trajectory runs on the PC's system clock. The extruder runs on the crystal of its board. Ordinary crystals differ by up to about
50 ppm: 22 ms in 433 s, or 0.5 mm at 25 mm/s. The plan alone cannot prevent this. The supervisor therefore measures the
difference through Klipper's own clock synchronisation and corrects the feedrates of commands not yet sent by at most 0.1 %. All benchmark runs used a virtual
board whose crystal is wrong by 30 ppm. Measured over the hollow cube (435 s): the robot-side clock gained +9.4 ms on the PC's raw clock (the PC's clock is adjusted by NTP, +22 ppm), and the virtual board's crystal runs 30 ppm fast: uncorrected, its last step would have come 13.0 ms early. The supervisor followed both: by the end it had corrected -5.2 ms of -5.4 ms; the largest difference not yet corrected was 0.17 ms (limit 5 ms). Klipper's own estimate of the board clock jumped 5 times, by -0.51 ms in total; these jumps were ignored (document 3). Because the crystal error of the virtual board is known, the estimate itself can be checked: over the three parts it stayed within 2.04 ms of the true value (square -0.42 ms at the end, hollow cube -1.75 ms at the end, two towers -1.45 ms at the end). On the real board this check is not possible; stage 10 measures the drift with an oscilloscope instead.


---

<!-- file: final_verification/docs/06_buffering_and_interruption.md -->
# 6. Speed changes, buffers and stops

## What can still be changed?

| Where the motion is | Amount while printing | Can it be changed? |
|---|---|---|
| G-code not yet sent, in the supervisor | rest of the part | **yes**, freely |
| Klipper's look-ahead and motion queue, on the PC | up to about 1 s | no. Klipper offers no call to slow down or shorten moves it has accepted. Only the emergency stop discards them |
| Step commands already on the board | 94 to 701 ms before execution | no. Only a board shutdown discards them |
| Robot trajectory, in the controller on the PC | whole part | yes: it can be cancelled at any moment and slows down by itself |
| Robot set-points, in the robot | about 0.03 s | no |

`M220` (speed factor) also acts only on commands that Klipper has not read yet. So **the robot can change speed at once, the
extruder only after about one second.** This is the central limit of Plan A with unmodified Klipper.

## Three different actions

| | Normal speed change | Controlled stop | Emergency stop |
|---|---|---|---|
| Supervisor command | not offered during a print | `stop` | `abort`, and every fault |
| What happens | – | feeding ends at the next planned standstill; both machines finish together | Klipper `emergency_stop`, robot goal cancelled |
| Time until both stand still | – | next standstill: 1.3 s in the test, up to several seconds in long lines | about 129 ms |
| Filament beyond the stop point | – | -0.012 mm | at most 0.019 mm, if both machines answer |
| Heater | – | stays on | off |
| Klipper afterwards | – | ready | needs `FIRMWARE_RESTART` |
| Part | – | can be inspected, cannot be resumed yet | lost |

"Residual" is commanded filament. **Real plastic keeps oozing** from a hot nozzle under pressure; that can only be measured at stage 9.

If Klipper itself is dead or frozen, nobody can discard the steps already on the board. Then up to 0.52 mm of filament
(769 ms) still comes out while the arm stops.

## Three strategies

The robot's speed falls from 100 % to 80 % (or 50 %) for five seconds and returns.

| Speed for 5 s | Strategy | Largest shift during the slowdown | Shift that remains afterwards | Filament outside ±0.225 mm | Result |
|---|---|---|---|---|---|
| 80 % | S1 open loop | 16.49 mm | +14.08 mm | 6.30 mm | continues |
| 80 % | **S2 stop both** | 0.02 mm | – | 0.00 mm | stopped: part lost, nothing misplaced |
| 80 % | S3 adaptive (experiment) | 3.13 mm | -0.08 mm | 2.34 mm | continues |
| 50 % | S1 open loop | 35.29 mm | +24.56 mm | 6.81 mm | continues |
| 50 % | **S2 stop both** | 0.01 mm | – | 0.00 mm | stopped: part lost, nothing misplaced |
| 50 % | S3 adaptive (experiment) | 16.85 mm | +1.36 mm | 5.05 mm | continues |

![Speed reduction to 80 %](../figures/strategies_80.png)

- **S1, open loop.** Nobody notices. The extruder runs away from the arm and the material stays in the wrong place for the rest of the part.
- **S2, monitored with coordinated stop. Implemented in the supervisor.** The part is lost, but no bad part is produced and no plastic piles up.
- **S3, adaptive.** Tested as an experiment only: feedrates of the commands not yet sent follow the measured robot speed.
  At 80 %: S3 left 0.08 mm of shift after the slowdown (S1: 14.08 mm), but during the change the material was up to 3.13 mm from its place, and 2.34 mm of filament landed more than 0.225 mm away (S1: 6.30 mm). The first slowed command was sent 0.04 s after the slowdown began; Klipper then still held 1.2 s of motion that could not be changed. At 50 %: S3 left 1.36 mm of shift after the slowdown (S1: 24.56 mm), but during the change the material was up to 16.85 mm from its place, and 5.05 mm of filament landed more than 0.225 mm away (S1: 6.81 mm). The first slowed command was sent 0.04 s after the slowdown began; Klipper then still held 1.4 s of motion that could not be changed.

**Decision: S2.** S3 is not offered as a function. With unmodified Klipper its first reaction comes one buffer length too late, so
every slowdown leaves a visible defect. A useful S3 would need either a shorter buffer (then the PC must never be late) or changes inside Klipper's
planner. The project has no demonstrated need for either: a robot that keeps 100 % speed does not need S3.

## Practical rule

Keep the speed slider at 100 % during a print, and choose print speeds at which the arm never reduces its own speed.
Test any slower speed by slicing again, not with the slider.


---

<!-- file: final_verification/docs/07_robustness.md -->
# 7. Fault injection

Part: two towers. The fault comes at 13.1 s, in the middle of a wall line at 15 mm/s, unless stated otherwise. Robot: URSim through the official driver.
Extruder: unmodified Klipper with a virtual board.

> These are **software** faults. They show what the programs do. They do not validate fuses, heaters, brakes, wiring or safety functions.

![Detection and stop](../figures/faults.png)

| Fault | Detected | Stop sent after | Robot still | Last step | Residual, mm | Largest shift, mm | Code | End state | Stop seen: robot / extruder |
|---|---|---|---|---|---|---|---|---|---|
| robot starts 50 ms late | 377 ms | 0.3 ms | 88 ms | -314 ms | +0.000 | – | `SYNC_OFFSET` | FAULT | stopped / stopped |
| robot starts 12 ms late | 375 ms | 0.3 ms | 86 ms | -312 ms | +0.000 | – | `SYNC_OFFSET` | FAULT | stopped / stopped |
| trajectory reaches the robot 3.2 s late | before motion | 0.1 ms | – | – | – | – | `START_NOT_CONFIRMED` | FAULT | stopped / stopped |
| extruder schedule 50 ms late | before motion | 0.2 ms | – | – | – | – | `EXTRUDER_SCHEDULE` | FAULT | stopped / stopped |
| extruder schedule 3 ms late | – | – | 90 ms | -53 ms | -0.012 | 0.15 | none | IDLE | stopped / stopped |
| robot speed 80 % | 31 ms | 0.3 ms | 113 ms | -1 ms | -0.001 | 0.06 | `ROBOT_SPEED_SCALING` | FAULT | stopped / stopped |
| robot speed 50 % | 31 ms | 0.3 ms | 129 ms | -0 ms | +0.001 | 0.08 | `ROBOT_SPEED_SCALING` | FAULT | stopped / stopped |
| unexpected robot pause | 10 ms | 0.2 ms | 110 ms | -2 ms | -0.005 | 0.06 | `ROBOT_SPEED_SCALING` | FAULT | stopped / stopped |
| External Control program stopped on the robot | 10 ms | 0.3 ms | 38 ms | 0 ms | -0.019 | 0.06 | `ROBOT_SPEED_SCALING` | FAULT | stopped / stopped |
| network between driver and robot cut | 81 ms | 0.2 ms | not visible | -1 ms | +0.059 | 1.18 | `SYNC_ROBOT_LATE` | FAULT | **unknown** / stopped |
| robot feedback 50 ms late from here on | – | – | – | – | – | 0.12 | none | COMPLETED | part completed |
| robot feedback 150 ms late from here on | 102 ms | 0.2 ms | 95 ms | -2 ms | -0.003 | 0.07 | `ROBOT_COMMUNICATION` | FAULT | **unknown** / stopped |
| Klipper host process frozen for 250 ms | – | – | – | – | – | 0.09 | none | COMPLETED | part completed |
| Klipper host process frozen for 3 s | 284 ms | 0.2 ms | 95 ms | 769 ms | +0.517 | 0.08 | `EXTRUDER_COMMUNICATION` | FAULT | stopped / stopped |
| Klipper host process killed | 11 ms | 0.3 ms | 95 ms | 282 ms | +0.205 | 0.07 | `EXTRUDER_GCODE` | FAULT | stopped / **unknown** |
| serial link to the K2 board lost | 2.1 s | 0.2 ms | 73 ms | -1.6 s | -0.114 | 18.96 | `EXTRUDER_BOARD_LINK` | FAULT | stopped / **unknown** |
| motor controller raises its fault line (PB12) | 51 ms | 0.2 ms | 95 ms | -2 ms | +0.001 | 0.07 | `EXTRUDER_MOTOR_FAULT` | FAULT | stopped / stopped |
| invented motor that cannot follow more than 0.5 mm/s filament | 54 ms | 0.3 ms | 85 ms | -32 ms | +0.000 | – | `EXTRUDER_MOTOR_FAULT` | FAULT | stopped / stopped |
| filament sensor opens | 142 ms | 0.2 ms | 98 ms | -0 ms | -0.001 | 0.06 | `FILAMENT_RUNOUT` | FAULT | stopped / stopped |
| heater stops working | 5.2 s | 0.3 ms | 95 ms | -1 ms | +0.002 | 0.06 | `TEMPERATURE_LOW` | FAULT | stopped / stopped |
| thermistor wire breaks | 153 ms | 0.3 ms | 96 ms | -0 ms | +0.003 | 0.07 | `TEMPERATURE_LOW` | FAULT | stopped / stopped |
| operator asks for a normal stop | – | – | 92 ms | -54 ms | -0.012 | 0.14 | none | IDLE | stopped / stopped |
| operator abort button (software) | 0 ms | 0.3 ms | 97 ms | -1 ms | +0.003 | 0.07 | `OPERATOR` | FAULT | stopped / stopped |
| no fault for 18 s, then a normal stop | – | – | 90 ms | -52 ms | -0.012 | 0.13 | none | IDLE | stopped / stopped |

How to read it: *Detected* counts from the fault. *Robot still* and *last step* count from the detection. *Residual* is filament beyond the
point where the arm stopped (negative: too little filament came out). *Largest shift* is the largest placement error until the stop. *Stop seen* is what fresh feedback proved
after the request; `unknown` means that the machine could not be seen, not that it went on. Every scenario ended with its expected outcome (`EXPECT` in `tests/run_fault_injection.py`).
One expectation was corrected after the run: with robot data 150 ms old, the arm's stop cannot count as seen. The supervisor was right and the table was wrong; the scenario was repeated.

## Remarks

- **No fault was missed, and no faultless run was stopped.** A 3 ms offset and a 250 ms freeze are inside the limits, so the print goes on, as intended.
- **"Stop seen" is not the same as "stop sent".** Every fault stopped both machines in the recordings. The last column says what the *supervisor* could see at that moment.
  In four scenarios one machine cannot be seen: network cut, robot data 150 ms old, Klipper killed, board link cut. The supervisor then reports `stop not confirmed`.
  The version of the morning had one flag for both machines, and it said `confirmed` in all four.
- **Start faults are caught early.** A late trajectory or a wrong Klipper schedule ends the run *before* anything moves. A trajectory that reaches the controller only after the abort is cancelled
  on arrival: the arm moved 0.0 mm. A robot that starts late is seen after 0.4 s.
- **Serial link to the K2 board lost: the weakest case.** Klipper renews its link statistics once per second, so the loss is noticed after 1 to 2.3 s,
  depending on the moment of the cut: 1.2 s in two runs and 2.2 s in two others. The extruder runs dry after 0.6 s and the arm moves on without filament: 19 mm in this run
  (15 mm/s, from 0.6 s to about 2.2 s, minus the corner). Without our extra check Klipper itself needs about 5 s. Document 10 lists a faster method; the protocol (stage 11c) asks whether the cell accepts this travel.
- **Heater failure** is seen after about 5 s, when the temperature has fallen by 10 °C. PLA still flows at that point.
- **Broken thermistor wire:** Klipper's average falls through our low limit within 0.2 s. Klipper's own check follows.
- **Dead or frozen Klipper:** the stop command cannot be processed; the board finishes what it already has. The amount depends on the moment: 0.2 to 0.5 mm of filament over several runs.
- **Network to the robot cut:** noticed because the last known position falls behind the plan. The arm's real stop is not visible to us. UR's program stops the arm by itself when set-points stay away; check it at stage 11c.
- **50 ms feedback delay** is tolerated: the whole part was completed, as in the morning. The first version of the supervisor stopped such a run after 40 s, when a short pause of its own came on top.
- **Motor saturation** uses an invented motor (follows at most 0.5 mm/s of filament, then raises PB12). It tests the reaction only. Whether the real motor
  reports saturation on PB12 is unknown (B3).
- **Recovery** was tried after seven of the faults, and the supervisor returned to IDLE every time. With PB12 active, the robot program stopped or the robot network cut, `reset` was refused until the cause was removed.
  After a speed reduction `reset` is accepted at once, but the next start waits for 100 % speed. After the dashboard's `pause` it is refused until the controller answers again (30 s in this test).
- **Retreat:** as soon as a healthy arm was seen at rest, it lifts the nozzle by 10 mm, so that it does not melt into the part. This is a separate movement with its own record.

## Modelled stop and real Klipper

The earlier model in the functional validation assumed that Klipper discards its queue at once on an emergency stop, and continues for about 1 s when the
G-code stream simply ends. The runs here use the real Klipper program and confirm both: after an abort the last step comes within 2 ms; when Klipper dies, its board continues for 292 ms; when only the G-code stream ends, for 1.0 s.

## Stop before the print starts

All cases through the operator's ROS services, with the node, URSim and unmodified Klipper (`tests/run_node_test.py`).

| Operator action (ROS service) | Arm at rest after | Heater target in Klipper | Reported after | Ends in |
|---|---|---|---|---|
| stop while the path is checked | did not move | 0 → 0 °C, still 0 after 5 s | 1.65 s | IDLE |
| stop during the approach | 0.20 s | 210 → 0 °C, still 0 after 5 s | 0.33 s | IDLE |
| abort during the approach | 0.20 s | 210 → 0 °C, still 0 after 5 s | 0.32 s | FAULT |
| stop while waiting for the start | did not move | 210 → 0 °C, still 0 after 5 s | 0.33 s | IDLE |
| abort while waiting for the start | did not move | 210 → 0 °C, still 0 after 5 s | 0.33 s | FAULT |

An aborted start does not authorise the next one: after an abort while ARMED, the next run on the same node needed its own confirmation, and printed. A path 5 mm below the bed and a MoveIt that refuses the
print bed were both refused with a reason, without motion and with the heater target at zero. The morning's version accepted that path and heated the nozzle.

## If the supervisor itself dies

The robot controller owns the whole trajectory, so this case needs its own protection. Test: the process is killed in mid-print or during the approach (`tests/run_node_test.py`).

| | Arm | Extruder | Heater |
|---|---|---|---|
| Without watchdog | **still moving after 6 s** | runs dry after 1.0 s | **stays on** |
| With watchdog | still after 0.38 s | last step after 0.28 s | off |
| With watchdog, during the approach | still after 1.18 s | no motion yet | off |

**The watchdog must always run.** It does not help if the whole PC stops. Then the robot program stops by itself when no set-points arrive, and the board's
firmware switches the heater off after a few seconds. Neither has been tested on hardware.


---

<!-- file: final_verification/docs/08_virtual_print.md -->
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


---

<!-- file: final_verification/docs/09_traceability_matrix.md -->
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


---

<!-- file: final_verification/docs/10_limitations_and_risks.md -->
# 10. Remaining limitations and risks

Nothing in this project has touched hardware yet. "Passed" always means: passed in software.

## What the simulation cannot show

| Not modelled | Consequence | Found out at stage |
|---|---|---|
| **Does the K2 motor accept steps without Creality's software?** (B3) | if not, Plan A stops or needs another motor | **5** |
| Motor dynamics, slip, stall | every filament value is a command; a stall without a signal on PB12 stays unseen | 5, 9, 10 |
| Melt: pressure, oozing, die swell, cooling, adhesion | the virtual deposit is geometry with the right volume, **not** a simulation of molten plastic. Real corners and seams will look worse; after an emergency stop the nozzle will ooze | 9, 12 |
| Real arm: vibration, servo error under load, cable forces | URSim's arm has no dynamics, and our recordings resolve its timing only to one cycle of 2 ms (document 5; recorded scatter 0.8 to 0.9 ms). Path error, delay and timing will differ | 11a |
| **Where the real nozzle is.** Arm geometry, nozzle point and bed are nominal CAD values, and URSim uses the same nominal arm | every placement error in these documents compares the simulated arm with our own plan. It says **nothing about absolute accuracy**. With an uncalibrated model the real nozzle can be off by [centimetres](https://docs.ros.org/en/humble/p/ur_robot_driver/_sources/doc/installation/robot_setup.rst.txt) (UR driver documentation) | **11-0** |
| Real robot network and PC | URSim and Klipper shared one ordinary PC, without a real-time kernel | 11b |
| Real serial link to the board | the virtual board has no transmission errors | 3 |
| Bed: flatness, level, adhesion | the first layer assumes a perfect plane | before 12 |
| Electrical and thermal safety | no statement is possible from software | 2, 6, 7, 8 |

## Known limits of the software

| Limit | Effect | Possible remedy |
|---|---|---|
| Klipper cannot change what it has already queued (about 1 s) | a robot slowdown always ends the print | none without changing Klipper; see document 6 |
| **Measured values cannot be entered completely yet** | the robot model accepts the arm's calibration file (`kinematics_params`), but the planner and `robot.launch.py` do not pass it on; the nozzle point lives in a file generated from the CAD; the planner assumes a horizontal bed and has no tilt | small additions, to be written and tested **before stage 11-0**. If only one side gets the new values, the check before the print notices it (MoveIt's nozzle more than 0.05 mm from the plan's) |
| **The recording repeats robot samples**: at 25 mm/s and more, one repeat alone is worth 5 % of flow per 1 mm (document 5) | the flow limit cannot be proven for fast lines from the raw recording: representative file 6.2 % as recorded, 3.3 to 4.6 % without repeats | record the robot's own time stamp (RTDE `timestamp`): not written, needed for stage 11a |
| The supervisor does not resume a part after a stop | the part is lost | restart from a chosen layer: not written |
| The whole trajectory is one message | parts of some 10 minutes work; hours would need splitting at a rest | split at layer changes |
| Reading of the system clock against the raw clock | one reading in 300 s was 0.64 ms off, most likely interrupted by the PC; harmless against the 5 ms limit | take the best of three readings |
| Every sample of a print is kept in memory | about 0.5 GB for a two-hour print | write records to disk in pieces |
| Klipper's estimate of the board clock jumps when the PC is loaded | jumps faster than 200 ppm are ignored, but the slow settling of Klipper's estimate after each jump is followed (pointed out in review). First campaign, towers: the extruder ended 2.2 ms behind the robot, 0.07 mm at 30 mm/s; without the filter about 5.9 ms. Final campaign: at most 1.8 ms at the end of a part. Each such event adds about 1 ms, so it would grow over hours; the 5 ms clock check stops the print first | take the crystal's rate from Klipper's own frequency estimate (`mcu.last_stats.freq`), as a median over about two minutes, instead of following the offset. Weak point: the crystal drifts when the board warms up, and 5 ppm already cost 2 ms in 7 min. Not written; try it first on the recorded runs, then at stage 10 |
| Robot and extruder clocks are read through software | the clock correction has an error below 1 ms here; not measured on hardware | shared trigger signal, stage 11b |
| Loss of the board's serial link is noticed late: **observed** 1.2 s and 2.2 s after the cut, by design 1 to 2.3 s | the extruder runs dry about 0.6 s after the cut and the arm moves on: 19 mm **observed** at 15 mm/s (0.6 to 2.2 s, around a corner). What the cell may accept is a separate decision (stage 11c) | Klipper stamps every temperature sample of the board (one per 0.3 s); `QUERY_ADC` shows this time. Watching its age would give about 0.6 to 1.1 s. Not written: the risk of false stops must first be measured with the real board (stage 4) |
| After a cut of the robot network nobody on the PC can see the arm | the supervisor says `stop not confirmed`, robot `unknown`. The robot's own program is expected to stop without set-points: **look at the arm** | test at stage 11c with the network cable |
| The collision check looks at single poses, 0.2 s apart (largest tool step 16 mm) | a very short contact between two poses is not seen | smaller interval: more checking time before the start |
| Watchdog runs on the same PC | does not cover a PC crash | robot program stops by itself; heater limiter |
| The supervisor is Python on an ordinary PC | its own pauses: up to 0.25 s tolerated, longer ones stop the print. Full garbage collection is postponed while printing | low-latency or PREEMPT_RT kernel, [recommended by the UR driver](https://docs.ros.org/en/humble/p/ur_robot_driver/_sources/doc/installation/real_time.rst.txt) (stage 11a); a supervisor in a compiled language if pauses remain |
| Only one orientation: nozzle vertical | no multi-axis printing | planner extension |
| Pressure advance is 0 | pressure errors at speed changes are not corrected | calibrate at stage 9 |

## Risks, most important first

| Risk | Likelihood | Damage | What we do |
|---|---|---|---|
| **Old UR driver: arm jumps when its speed is below 100 %** (document 2) | high with version 2.11.0 | protective stop, crash | **update to 2.14 or newer before stage 11**; the launch file warns |
| **First approach with nominal geometry: nozzle hits the bed** | high if stage 11-0 is skipped | bent nozzle, protective stop | calibrate first (11-0), first motions 50 mm above the bed |
| B3: motor does not turn | unknown; signs in the firmware are good | Plan A stops | test first, with €12.99 plus cables, before buying anything else |
| Wrong wiring destroys the board | medium, pinout is drawn by us | €13 and two weeks | two people trace it; current limit |
| Heater stays on after a fault | low | **fire** | independent limiter **before** any heating; stage 6 with a dummy load |
| One machine continues after a stop | low in software tests | crash, burnt part | stage 11c, without filament, before printing |
| Arm vibrates with the 0.66 kg head | medium | poor surface | lower acceleration; stage 11a |
| The carrier does not fit the recovered parts | medium, no part is measured | reprint of the carrier | measure first |
| UR speed slider moved by a person | high | print stops | by design; tell the operators |
| PC clock corrected by its time service during a print | after a suspend or a network loss; seen once here (up to 3.2 %, then between −0.28 % and +0.05 % for minutes) | the arm changes speed against the extruder; the supervisor stopped 0.33 s after the rate passed 0.1 %. A clock step would make the arm jump first | synchronise before printing; no suspend; chrony with a limited `maxslewrate` (not tested); a readiness check on the clock rate (not written) |


---

