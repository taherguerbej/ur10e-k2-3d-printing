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
