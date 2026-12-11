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
