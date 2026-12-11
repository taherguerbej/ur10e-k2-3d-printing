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
