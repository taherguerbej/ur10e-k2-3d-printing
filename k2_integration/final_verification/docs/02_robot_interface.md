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
