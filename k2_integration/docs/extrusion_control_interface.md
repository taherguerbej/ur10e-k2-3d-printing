# Extrusion control interface: ROS 2 → Klipper → K2 toolhead (WP7)

Projet 3A -- S9 · 2026-12-03.

Goal: Ė(t) = (dE/ds) · v_TCP(t).

## 1. Two kinds of synchronisation

| | Planned (open loop) | Real-time feedback |
|---|---|---|
| Ė computed from | the planned TCP trajectory (MoveIt/Pilz, time-parametrised) | the measured TCP speed (UR RTDE at 500 Hz) |
| Time base | Klipper's print-time clock, started once with the robot | continuous measurement |
| Errors not corrected | robot speed scaling, controller deviations, clock drift between the UR controller and the MCU, start latency | only the loop latency |
| What Klipper offers | **natively** (section 3) | **nothing ready-made**: G-code goes through a ≥ 100 ms lookahead/buffer, so it cannot track a 500 Hz feedback signal |

## 2. Host interfaces

| Interface | Use | Comment |
|---|---|---|
| G-code over Moonraker JSON-RPC (`printer.gcode.script`, websocket) | standard, robust | adds Moonraker; each call returns when the G-code is queued |
| klippy API socket (`-a …/klippy.sock`, JSON `gcode/script`, `objects/subscribe`) | no extra service | same semantics, fewer moving parts. **Recommended for the ROS 2 bridge** |
| `objects/subscribe` on `extruder`, `toolhead`, `motion_report` | state feedback: temperatures, live extruder velocity, queue | good for monitoring and logging |
| `M112` / `emergency_stop` endpoint | stop path | immediate MCU shutdown: heater off, steppers disabled |
| `SET_PRESSURE_ADVANCE` | dynamic | applies to kinematic moves (case B below) |

Klipper buffers moves: a lookahead queue flushed after `LOOKAHEAD_FLUSH_TIME` = 0.15 s, a
start buffer `BUFFER_TIME_START` = 0.25 s and up to `BUFFER_TIME_HIGH` = 1.0 s of steps queued in
the MCU (upstream `toolhead.py`). A command sent now moves the motor a few hundred ms later:
latency is **not deterministic per command**, but **timing between queued moves is**: the MCU executes steps at scheduled clock times.

## 3. Hardware-free test of the two G-code styles

`tests/run_sync_profile_test.sh` → `results/sync_profile/2026-12-03/`. One planned profile:
120 mm of path in 12 segments of 10 mm, v_TCP = 20→60→20 mm/s, dE/ds = 0.4500 × 0.20 /
(π·1.75²/4) = 0.037418. The extruder step times come from the decoded MCU command stream
(120 MHz clock of the stock firmware) and are compared with the ideal.

| Case | G-code | Duration (ideal 3.700 s) | Per-step filament velocity at the 11 junctions |
|---|---|---|---|
| A extrude-only | `G1 E<de> F<60·v_e>` | 3.716 s | **drops to ≈ 0.65 mm/s at every junction, whatever the segment speed (11/11 below 90 % of ideal)**: Klipper plans extrude-only moves with zero junction speed (`toolhead.py` `calc_junction` returns early for non-kinematic moves), so the extruder stops and restarts between segments. The dips are short only because the default extrude-only acceleration is ≈ 800 mm/s² (`max_accel` 3000 × 4·0.4²/2.405) |
| B virtual path axis | `G1 X<s> E<de> F<60·v_TCP>` (X = robot path length; `kinematics: none` drives no motor for X) | 3.699 s | **matches dE/ds·v_TCP at every junction (0/11 below 90 %)**: Klipper's lookahead blends the collinear X moves and the extruder follows X proportionally |

Plot: `results/sync_profile/2026-12-03/sync_profile.png`.

**Conclusion.** Plain extrude-only streaming (A) is not acceptable for continuous deposition. The
virtual path axis (B) gives planned synchronisation with ordinary G-code and no Klipper
extension. Caveats from the code review (2026-12-03):
- G-code feedrates are not timestamps. Klipper's own trapezoids, lookahead and
  `minimum_cruise_ratio` still reshape the timing; this test only shows that the profile is
  reproduced when the segments are long and the limits generous.
- Positive X+E moves are kinematic: they obey `max_extrude_cross_section`, not the extrude-only
  velocity/acceleration limits. A change of dE/ds between segments adds an extruder junction
  limit (`instant_corner_velocity`), so steps in dE/ds are smoothed.
- `square_corner_velocity` cannot reproduce robot corners: s is a 1-D length, and corners
  exist only in the robot's own timing.
- Pressure advance intentionally makes the motor velocity differ from dE/ds·v.

Conditions:
1. Klipper's `max_velocity`, `max_accel` and `square_corner_velocity` must follow the robot
   profile and not reshape it: send segments sampled from the time-parametrised trajectory
   (e.g. every 5–20 ms), with Klipper's limits set above the robot's.
2. The program must be queued ahead and **started by a common trigger** (robot motion start).
   Remaining errors: start offset (to measure), clock drift (ppm-level, small over minutes),
   and any UR speed scaling (must be disabled or monitored; abort if it activates).
3. Retractions/primes at path ends are ordinary `G1 E` moves (stop-and-go is acceptable there).

## 4. Real-time option (later, if planned sync is insufficient)

A small open-source Klipper extra that sets the extruder velocity from RTDE data cannot work
through the move queue. It would need a velocity-mode stepper path (e.g. a periodic
short-horizon `trapq` append at 50–100 Hz, the way `manual_stepper` and `force_move` handle
moves). That is a research item, not a weekend job. Recommendation: evaluate the planned sync
on the bench and in prints first. Measure the residual error by logging RTDE v_TCP against
Klipper `motion_report` extruder velocity.

## 5. Generic extruder interface (to coordinate with Codex)

Proposed ROS 2 abstraction, independent of Marlin (Sprite/SKR, Plan C, frozen) and Klipper (K2):

| Element | Type | Klipper backend | Marlin backend |
|---|---|---|---|
| `extruder/prepare_path` (action) | path samples (t, s, dE/ds), retract/prime | stream `G1 X(s) E F` lines into the klippy socket | `G1 E F` segments (Marlin has the same E-only junction behaviour, to be checked) |
| `extruder/start` (service) | trigger | **to design**: `M400` only drains the queue, it does not arm or hold a program. Candidates: (a) stream from the robot-start event and compensate a measured offset; (b) UR digital output → Klipper input that releases a paused program | same question |
| `extruder/stop` (service) | completion / cancel / emergency, kept separate | finish queue / cancel (flush + `M84`) / `M112` | `M400` / `M410` / `M112` |
| `extruder/set_temperature` (**action**, waits) | °C, tolerance | `M104` + `TEMPERATURE_WAIT` | `M109` |
| `extruder/state` (topic) | temp, target, **commanded** E position/velocity, fault, queue fill, path id + progress | `objects/subscribe` extruder + motion_report | `M105` / `M114` polling |

Review additions (Codex, 2026-12-03), adopted for the next draft: prepare must stage without
executing; every path carries an id, explicit units and a clock domain; buffer/progress
feedback; host and link watchdogs with defined fault recovery; commanded E telemetry is
labelled as such, since no sensor measures filament motion. Marlin behaviour is validated
separately. This is a proposal for the shared design. Nothing on the shared branch was
modified.

## 6. Stop and fault behaviour (from the firmware and config)

| Event | Behaviour | Status |
|---|---|---|
| Host process dies / USB unplugged | heater off at most `max_duration` (3 s) after the **last heater update the host had scheduled** (updates are queued ahead, so the real delay can be longer than 3 s after the loss). This is a heater-specific limit, not a link watchdog. Fan defaults apply on MCU shutdown only while the board stays powered | firmware feature (`src/gpiocmds.c`), parameter Tested in command stream; timing to measure at stage 13 |
| `M112` | immediate shutdown | standard Klipper |
| Thermal runaway | `verify_heater` → shutdown | config |
| E-motor fault | line PB12 → `gcode_button` reports an error (polarity unverified, B3) | config; **should become a shutdown after bench verification** |
| Robot stops (protective stop) while extrusion is queued | **Klipper continues**: the robot program must call `extruder/stop`. A hardware link (UR safety output → 24 V cut) covers the heater and motor | design rule |
