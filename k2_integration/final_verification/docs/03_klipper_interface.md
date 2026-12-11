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
