# WP3: closed-loop motor 4004100081, control assessment

Projet 3A -- S9 · 2026-12-10 · static reading of Creality's published source, the motor firmware image
(`mot2_002_040`, SHA-256 de8ef639c6d7…) and the host modules in firmware package V1.1.3.13. **No motor
was powered.** Firmware images are not redistributed here.

## Answer

**Upstream Klipper can probably drive this motor**, because all evidence says it takes ordinary step,
direction and enable signals and keeps its calibration in its own memory. **It is not proven**: no
public report shows it turning without Creality's software. The cold test at stage 5 decides. It needs
the board, the motor and its cable, and neither the extrusion kit nor a heater.

## 1. Inside the motor

| Item | Finding | Confidence |
|---|---|---|
| Controller | own microcontroller, RISC-V code, probably WCH CH32V30x | instruction set certain, chip name inferred |
| Control | field-oriented control: current, speed and position loops | certain (firmware text and parameters) |
| Encoder | magnetic type, 32,768 counts per turn; calibration stored in memory | resolution certain, type inferred |
| Supply | firmware default "driver board supply" **24.0 V**, with under-voltage protection | firmware value; confirm on the hardware |
| Electrical link | J5: step, direction, enable, fault, serial line, supply | functions certain, contact order unknown |

## 2. Signals

| Signal | Toolhead pin | Behaviour read in the motor firmware |
|---|---|---|
| Step | PB5 | counted by a hardware timer; which edge counts is a stored parameter (value not recovered) |
| Direction | PB4, inverted by Klipper | read on a pin interrupt |
| Enable | PB2, active low | **edge triggered**: high→low enables, low→high disables; refused while an error is locked |
| Fault / stall | PB12 | function selectable (stall detection or emergency output); **idle level and polarity unknown** |
| Serial | PB10/PB11 through the toolhead MCU | frame `F7 addr len status func data crc8`; used for configuration, calibration, diagnostics |

**Practical consequence.** If enable is already low when the motor gets power, the firmware may never
see the falling edge and may stay disabled. Power up with enable high, then enable. Our stage 5
configuration starts with PB2 high (tested offline). Before Klipper configures the board, the level of
PB2 is not under our control: measure it.

## 3. What happens at power-up

1. **Toolhead bootloader.** In the printer, a start-up script talks to it first: handshake, optional
   pass-through to the motor's bootloader, version reads, then "start application". The first
   investigation missed this step. **Unknown:** does the bootloader start the application by itself when
   nobody talks to it? If not, the board stays silent to Klipper. `tools/k2_toolhead_probe.py` contains
   the handshake and the start command, tested only against our own mock.
2. **Motor bootloader.** It also exists. Whether it starts the motor application alone is **unknown**.
3. **Motor application.** It checks its stored parameters, restores the calibration offsets, starts the
   encoder, driver and controller, and enters its main loop. **We found no wait for a host message.**
4. **Creality's host.** On "ready" it sends a few settings (including the stall mode) and blocks printing
   until the motors answer. That gate is in the *host*, not in the motor. The module that would hold
   extra motor parameters (`motor_params_config`) is absent from both the repository and the factory
   image, so production motors appear to run on parameters already stored in them (inferred).

## 4. Calibration

| Question | Answer | Basis |
|---|---|---|
| At every start-up? | **No** | no such call in the start-up path |
| Once? | yes: results are written to the motor's memory | firmware |
| Under specific conditions? | yes: after replacing the motor, or when prints show regular diagonal marks | Creality wiki |
| How? | no filament; `MOTOR_ENCODER_CALIBRATE_OFFICIAL NUM=1 EXTRUDER=True` (about 50 s); power cycle; `MOTOR_ELEC_OFFSET_CALIBRATE NUM=1 EXTRUDER=True` (about 15 s); pass if the deviation is below 15° | Creality wiki |
| With upstream Klipper? | **not available**: the commands are in a closed Creality module | repository |

**Our motor:** it is unknown whether a spare motor is calibrated at the factory, or whether ours was ever
used. If it turns roughly or reports an error, calibration is the first suspect. The easiest remedy is
to calibrate it in a real K2 printer. The alternative is a small serial tool using the recovered frame
format; the function codes are only partly known, so this is not a ready option.

## 5. Closed dependencies

| Part | Open? | Needed for basic motion? |
|---|---|---|
| Toolhead firmware | source published; we rebuilt an equivalent | yes, already on the board |
| Motor firmware | closed | yes, already in the motor |
| `motor_control_wrapper` (host) | closed, ARM only | **believed no**; needed for calibration and error reading |
| Bootloaders | closed; handshake recovered | maybe one start command |

## 6. What the cold test must show

Conditions: motor out of the extruder or without filament, no heater, 24 V with a current limit, gear
marked and filmed. Configuration: `klipper_config/staged/stage5_cold_motor.cfg`, macro `COLD_TURN`.

| Observation | Meaning | Next step |
|---|---|---|
| One tenth of a turn (36°) and back | **B3 cleared** | repeat at higher speed, then buy the kit |
| Turns by another angle | a different step subdivision is stored | correct `microsteps`, repeat |
| Holds torque but does not turn | enabled, steps not accepted | scope PB5 at J5; check pulse edge and width |
| No torque, PB12 unchanged | enable edge not seen, or the motor is in its bootloader | check PB2, power sequence, then the serial line |
| PB12 changes | a protection tripped | note the level; suspect supply or calibration |
| Rough or noisy | calibration missing | stop; calibrate in a K2 |

**Stop rule:** if the motor does not turn after about one week of this list, Plan A needs either access
to a K2 printer or a different motor. Then compare again with Plan B.

> **Superseded on 2026-12-12:** the stop rule above (2026-12-03) is kept for the record. Plan A is maintained: if the motor does not turn, the extrusion kit and stages 6 onwards stay blocked while this list is worked through; access to a K2 printer, a firmware change or another motor controller are then studied under a separate, laboratory-approved procedure, and the test is repeated. See [project history](project_history.md).

## 7. Confirmed and unresolved

**Confirmed by reading files:** step/direction/enable wiring; own closed-loop controller; active-low,
edge-triggered enable; stored calibration; no calibration at start-up; frame format.
**Unresolved:** motion without Creality's host; both bootloaders' automatic start; fault polarity; J5
contact order; stored step subdivision; calibration state of our motor.

Sources: [Creality calibration page](https://wiki.creality.com/en/k2-flagship-series/k2-plus/calibrate-extrusion-servo-motor) ·
[Creality K2 Plus parts list](https://wiki.creality.com/en/k2-flagship-series/k2-plus/parts-list) ·
[K2_Series_Klipper](https://github.com/CrealityOfficial/K2_Series_Klipper) (`auto_addr_wrapper.py`,
`motor_control_wrapper`, `src/gd32/usart_transparent.c`) ·
[motor replacement guide](https://support.dremc.com.au/support/solutions/articles/51000459340-k2-plus-how-to-replace-extruder-stepper-servo-motor).
