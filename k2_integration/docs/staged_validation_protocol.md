# Staged experimental validation protocol, Plan A

Projet 3A -- S9 · 2026-12-10 · **replaces `bench_validation_procedure.md`.** Details of each measurement:
`measurement_checklist.md`.

> **No stage from 2 onwards is authorised by this document.** Each needs verified electrical compatibility and
> written laboratory approval. No firmware flashing at any stage.

General rules: two people for every powered stage. Change connections only with power off. Log photos, currents
and `klippy.log` in `results/bench/<date>_stageN/`. A failed stage blocks the next one.

| Stage | Power | Entry | Test | Pass | Stop if |
|---|---|---|---|---|---|
| **0. Recovered parts** | none | now | Photograph motor, hotend, cables, SIGMA plate. Measure thermistor, heater, insulation, D5–D7, D10 | 90–110 or 230–290 kΩ; 8–12 Ω; insulation > 1 MΩ; shaft turns freely | any value outside, or damage |
| **1. Board, unpowered** | none | board received | Checks of `board_revision_assessment.md` §3. Draw the J3, J4, J5 and fan pin maps; a second person repeats them | every needed contact identified twice; no short between supply and ground | unknown contact, unexpected chip, short |
| **2. Board alone, power** | 24 V, **150 mA limit** | stage 1, lab approval | Nothing connected but supply. Measure rails, idle voltage of the J4 transmit contact, and the levels of **PB8** and **PB2** | rails correct; transmit contact near −5 V (RS-232); PB8 in its off state | limit reached, heating, transmit contact at +3.3 V (not RS-232) |
| **3. Communication** | same | stage 2 | `listen`, `identify --expect`, then `stage3_communication.cfg` for 30 min; power cycle; `FIRMWARE_RESTART` | dictionary identical; no retransmission growth; reconnects each time | different firmware; no answer after the bootloader step |
| **4. Sensors** | same | stage 3; hotend connected, **heater wires off** | `stage4_sensors.cfg`: temperature, filament, PB12, PB9 | within 3 °C of a thermometer; inputs change as expected | absurd temperature |
| **5. Cold motor** | 24 V, limit raised in steps from 0.5 A to at most 1.5 A | stage 4; motor free, no filament, heater wires off | Power up with EN high. `COLD_TURN`, marked and filmed. Then 1, 2 and 5 turns, slow to fast | 36° ± 5° and back; no PB12 event; motor below 50 °C | see decision table in `motor_control_assessment.md` §6 |
| **6. Protection, dry** | 24 V | stage 5; heater replaced by a resistor or lamp | Trip the independent cut-off, the E-stop and the robot safety output. Pull the serial cable and stop Klipper while the dummy heater is on | every action removes heater power; the cut-off works with **no** software running | any path leaves power on |
| **7. First heating, 60 °C** | full fuse | stage 6 signed; heatbreak fan running | Enable the heater file; 60 °C for 10 min with a second thermometer | agrees within 5 °C; stable | disagreement, smell, overshoot > 10 °C |
| **8. Heating to 210 °C** | same | stage 7 | 100, 150, 210 °C; PID tuning; 15 min hold. Repeat the link-loss test at 150 °C | ± 2 °C; heater off within 5 s of link loss (target to agree) | heater stays on: **stop the project path** |
| **9. Extrusion, bench** | same | stage 8; kit fitted | 100 mm of PLA at 1 mm/s, five times; calibrate `rotation_distance`; find the maximum flow | error < 1 %, spread < 2 % | slipping, jamming, PB12 event |
| **10. Timing, bench** | same | stage 9 | Run `rests_compensated_xe.gcode` in air. Record step pulses and motor motion on one clock | compare with `offline_sync_results.md` | — |
| **11. Robot, no material** | robot + board, cold | stage 10, bracket approved | Robot and dry extruder start together. Measure start offset and drift. Test one-sided stops | offset known and repeatable; each stop halts both | one side continues |
| **12. First print** | full | stage 11, cell approved | one stroke, one layer, then three | — | — |

At stage 4, unplugging the thermistor makes Klipper shut down on purpose. That is correct behaviour.

## Three safety functions needed before printing

**1. Independent heater protection.** Klipper must not be the only barrier. A separate limiter with its own sensor
on the heater block cuts the heater supply. It must latch, and work with the PC off. At stage 2 we also learn
whether the heater output stays off while the bootloader runs. If not, an external pull resistor or an
interlocked supply is needed.

**2. Loss of communication.** The firmware switches the heater off at most 3 s after the last update the host had
*scheduled*. This is a timeout, **not** a link monitor, so the real delay can be longer and must be measured. Motion
already queued continues: Klipper normally keeps about 1 s of moves in advance, so the extruder may feed for about
a second after the link is lost. A supervisor has to stop the robot as well.

**3. Coordinated stop.**

| Event | Robot | Extruder | Mechanism |
|---|---|---|---|
| Emergency stop | stops (its own safety) | 24 V removed | hardware: robot safety output drives the supply contactor |
| Robot protective stop | stopped | must stop feeding at once, heater to a safe hold | ROS 2 supervisor; hardware cut if it does not react |
| Extruder fault (PB12, temperature, lost link) | stop on path, then retract | off | ROS 2 supervisor |
| PC crash | must stop by itself: robot-side watchdog | heater timeout, then the independent limiter | none may depend on the PC |

Removing 24 V also stops the heatbreak fan, so filament may soften and jam. That is accepted for an emergency and
is a reason not to use it for ordinary pauses. None of these functions exists in hardware today.
