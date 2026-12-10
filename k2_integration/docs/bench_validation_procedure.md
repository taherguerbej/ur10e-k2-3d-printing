# Bench validation procedure: standalone K2 toolhead (WP8)

> **Update 2026-12-10.** **Superseded by `staged_validation_protocol.md`.** Kept for its history; do not follow its adapter or connection steps.

Projet 3A -- S9 · 2026-12-03 · **No step of this procedure is authorised by the K2 task.** Every
powered stage needs verified electrical specifications (the measurement checklist) and the lab's
written approval. Adapted from the Sprite Pro methodology on `feature/printing-pipeline`
(`hardware/electronics/electrical_design.md`).

Each stage has an entry condition, a test, a pass criterion and a stop rule. Do not skip.
Log everything in `results/bench/<date>_stageN/` (photos, klippy.log, measurements). Two people
present for every powered stage. Fire extinguisher (CO₂) and a bench with no flammables for
stages 7 onwards.

| # | Stage | Entry | Test | Pass | Stop if |
|---|---|---|---|---|---|
| 1 | Visual inspection and identification | parts on the bench | checklist I1–I6 | every part identified, photos stored | burnt/damaged part, unexpected IC |
| 2 | Unpowered electrical measurements | stage 1 | checklist E1–E9, T1–T3, M1–M3 | pin map drafted; no short; T1, T2 within the limits | short, T2 < 7 Ω, T1 outside both ranges |
| 3 | Power supply and connector compatibility | stage 2, lab approval | a reviewer checks the pin map against the photos; adapter level chosen from E3; harness made and continuity-checked; lab PSU 24 V, 150 mA limit, fuse | reviewer signs the harness drawing | any pin unidentified |
| 4 | Communication only | stage 3; heater and motor **unplugged** | power the board (P1–P3), connect the USB-UART adapter, start upstream Klipper with `k2_toolhead_standalone.cfg` | `klippy.log`: `Loaded MCU 'mcu' 111 commands (1.1.0.48-293-g493f9a0f…)` (the same line as in the batch test logs), state `ready`; current < 150 mA | no identify response within 10 s: power off, re-check B1 (level, TX/RX swap, baud) |
| 5 | Sensor readings | stage 4; hot end connected **without heater power** (heater lead unplugged) | read `extruder` temperature, `toolhead_mcu` temperature, filament switch, PB12 state | room temperature ± 3 °C; switch toggles; PB12 stable | temperature reads absurd: wrong variant or pull-up |
| 6 | Cold motor test, no filament | stage 5; heater unplugged; motor plugged; current limit raised to the motor's need (start 1 A) | `min_extrude_temp: 0` test override (bench only); `G1 E1 F60`, `G1 E-1 F60`, then 10 mm at 1, 3, 5 mm/s; watch PB12 | smooth rotation in both directions; mark on the shaft/gear shows travel ≈ commanded (rough) | no rotation: **blocker B3** (motor needs initialisation); stall line asserts; noise/vibration |
| 7 | Laboratory thermal protection | stage 6; lab approval | install the independent thermal cut-off on the heater line; check `verify_heater` settings; check fans run when `M106`/heater fan triggers; E-stop cuts the 24 V | cut-off in place; E-stop test passes | — |
| 8 | Controlled heating | stage 7; heater plugged | `M104 S80`, then 150, then 200 °C; supervise; record the curve | reaches each target without overshoot > 10 °C; heatsink fan on above 50 °C | runaway, smell, smoke, reading jumps: power off |
| 9 | Temperature stability | stage 8 | `PID_CALIBRATE HEATER=extruder TARGET=210`; then hold 210 °C 15 min | ±1 °C after settling | oscillation > ±3 °C |
| 10 | Filament extrusion | stage 9; remove the `min_extrude_temp` override | PLA at 210 °C, `G1 E50 F120` | continuous filament, no skipping, no PB12 event | clicking, jamming, stall |
| 11 | Extrusion displacement calibration | stage 10 | mark filament 120 mm above the inlet, extrude 100 mm at 1 mm/s, measure the rest; correct `rotation_distance` (start 6.9) | error < 1 % after correction, repeated 3× | spread > 2 % |
| 12 | Extrusion velocity response | stage 11 | run `tests/run_sync_profile_test.sh`'s case B G-code in the air; log `motion_report` and weigh/measure the extrudate per segment | mass per segment proportional to dE/ds·v within 5 % | — |
| 13 | Communication-loss and fault behaviour | stage 9 | at 150 °C: (a) unplug USB → record the time until the heater current drops (firmware bound: 3 s after the last *scheduled* update, so expect a few seconds), MCU in shutdown; (b) `M112`; (c) kill klippy; (d) simulate PB12 fault if its meaning is known | heater current to 0 within 5 s in all cases (target to agree with the lab); heatsink fan on | heater stays on: **stop the project path until explained** |

After stage 13: mount the head on the robot only in the "first robot extrusion" procedure
(to be written together with the cell checkpoint). The E-stop and the UR safety output must
cut the toolhead's 24 V.
