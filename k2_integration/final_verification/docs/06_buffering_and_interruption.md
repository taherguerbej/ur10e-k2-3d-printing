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
