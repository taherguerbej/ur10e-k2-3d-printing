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
