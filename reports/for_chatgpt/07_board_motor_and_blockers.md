<!-- file: docs/board_revision_assessment.md -->
# WP2: toolhead board revision assessment

Projet 3A -- S9 · 2026-12-10 · from listings, product photos, Creality configurations and firmware.
No board has been handled.

## Answer

**Buy `4002010056`.** It and `2101020285` very probably name the **same board**: the retail number and
the assembly number. Photos under both references show silk `CR1FN200338C16`, PCB date 20240719 and the
same layout. `CR1FN200338C15` is the previous revision of that board, and the one Creality's
configuration files name.

It is **not proven** that C16 has the same pin map as C15. The indirect evidence is good, and the
checks in section 3 settle it before any power is applied.

## 1. How the four names relate

| Name | What it is | Evidence |
|---|---|---|
| `4002010056` | retail spare-part number | Creality EU store: "Printhead board_CR1FN200338C16_32", K2 / K2 Pro / K2 Plus. Botland: same number, marking CR1FN200338C16 |
| `2101020285` | probably the internal assembly number of the same board | Spool3D's photo under this number also shows CR1FN200338C16 and 20240719 |
| `CR1FN200338C15` | revision in software | every production K2 configuration, in the public repository and in firmware package V1.1.3.13 |
| `CR1FN200338C16` / `_32` | revision on sale now | board silk and store text. The meaning of `_32` is **unknown** |

Naming conflict: PB Tech sells `2101020285` as a "Hotend Adapter Board". The adapter board is
`2101030239` / `4004010288`. Order by photo as well as by number.

## 2. What is the same?

| Question | C16 compared with C15 | Confidence |
|---|---|---|
| Microcontroller | 48-pin chip with 8 MHz crystal, as expected for the GD32F303CBT6 | probable: marking not legible in the photos |
| Firmware | only **one** nozzle image exists for the family (`noz0_130_G30-noz0_021_000.bin`); Creality's updater has no C16 case | strong, indirect |
| Pin assignments | same image and one configuration imply the same pins | strong, indirect |
| Protocol | same image, so Klipper at 230400 baud | strong, indirect |
| Host electrical interface | C16 has an **RS-232 transceiver** beside the main connector. C15 not seen | strong for C16, unknown for C15 |
| Motor, heater, sensor connections | same functions; contact order unknown for both | unknown until measured |

Weak point: if C16 had swapped two pins, Creality would need a second image or configuration. We found
none, but V1.1.3.13 may be older than the board we receive.

## 3. Checks on the received board (unpowered)

1. Photograph both sides. Read the silk and the marking of U4 and U6.
2. Continuity from U6 to U4 pins 12 and 13 (PA2, PA3), then from U6 to J4. This proves the RS-232 path.
3. Continuity of the ten functions: 41 STEP, 40 DIR, 20 EN, 25 FAULT, 21/22 motor UART, 45 heater, 10
   thermistor, 43 heatbreak fan, 32 filament (see `measurement_checklist.md`).
4. J4: ground contacts, then supply contacts, through F1/F2 to the `24V1` pad.

At stage 3 the board itself reports its firmware version. `tools/k2_toolhead_probe.py identify
--expect` compares it with the stock dictionary and stops on any difference.

**Reject the board** if it is marked `K1-NOZZLE-M_V12`, if U4 is not a GD32F303, or if any function in
check 3 reaches another pin.

## 4. Questions for Creality support

> We are using the K2 series printhead board 4002010056 (CR1FN200338C16_32) in a university project.
> 1. Is 2101020285 the same board? 2. What changed between CR1FN200338C15 and C16, and what does "_32"
> mean? 3. Do both use the nozzle firmware noz0_130_G30-noz0_021? 4. Could you share the pinout of the
> 14-pin main connector and of the 8-pin extruder motor connector? 5. Is the link to the main board
> RS-232 level? 6. Which cables and covers come with the extruder kit 4001020083?

## 5. Correction to the 2026-12-03 documents

They treated the host link as "3.3 V TTL or RS-485" and leaned towards TTL. The photos show a 3232-type
**RS-232** transceiver. Its signals swing to about ±5 V, so **a 3.3 V USB-UART adapter is the wrong
tool**. Final confirmation is the idle voltage of the board's transmit contact: about −5 V means
RS-232, +3.3 V means TTL. Connect nothing before that reading.

Sources: [Creality EU board](https://store.creality.com/eu/products/k2-k2-pro-k2-plus-toolhead-board) ·
[Botland](https://botland.store/motherboards-and-electronics-for-3d-printers/27961-toolhead-board-for-creality-k2-plus-k2-k2-pro-3d-printers-6977726810890.html) ·
[Spool3D](https://spool3d.ca/creality-k2-plus-tool-head-pcb/) ·
[PB Tech](https://www.pbtech.com/product/PTRCRL0906/Creality-Spare-Parts-Hotend-Adapter-Board-for-Crea) ·
[Creality firmware releases](https://github.com/CrealityOfficial/K2_Series_Klipper/releases).


---

<!-- file: docs/motor_control_assessment.md -->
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


---

<!-- file: docs/blockers_and_questions.md -->
# K2 integration: technical blockers and open questions

> **Update 2026-12-10.** The board carries an **RS-232** transceiver (3232E), so the host adapter is USB to RS-232, not 3.3 V USB-UART (strongly indicated; confirm at stages 1 and 2). New question B6: do the board and motor leave their bootloaders by themselves? Current list: `../PLAN_A_STATUS.md`.

Projet 3A -- S9 · 2026-12-03. Ordered by what unblocks the native-K2 decision first.

## Blockers (must be cleared before GO)

| ID | Blocker | Why it matters | How to clear | Needs |
|---|---|---|---|---|
| **B1** | Electrical level of the toolhead board's host link at its connector (RS-232 strongly indicated since 2026-12-10; was "3.3 V TTL or a transceiver") | the wrong adapter can damage the MCU, or simply not work | trace MCU PA2/PA3 (LQFP48 pins 12/13) to the connector with the board **unpowered** (checklist E3, I6); confirm with an oscilloscope at stage 4 (P2) | **one toolhead PCB 2101020285** (~30 EUR) |
| **B2** | Connector pinout and supply voltage(s) of the toolhead board | no public pinout or schematic; the 24 V figure comes from one forum post | checklist E1, E2, E8, E9, then a current-limited power-up (stage 4) | same board + lab approval for stage 4 |
| **B3** | Does the closed-loop E-motor run on step/dir alone, without Creality's binary `motor_control_wrapper` initialisation over the transparent UART? | if not, the motor stays still under upstream Klipper | bench stage 6. If it fails: (a) send the `config_transparent`/`transparent_send` primitives from a small open-source Klipper extra, which needs the motor's byte protocol, not published; or (b) drive the extruder with a plain stepper and driver (loses the closed loop) | board + recovered motor + lab approval |

| **B4** | Live protocol compatibility: upstream Klipper (2026) with the stock nozzle firmware (Dec 2024 build of a 2022 base). Batch mode does not exercise identify, ACK/retransmit, clock sync, restart or the real queue size | an incompatibility would force reflashing (closed bootloader) or running the old fork | bench stage 4, plus a restart test (`FIRMWARE_RESTART`, power cycle) | board + lab approval |
| **B5** | Validated thermal sensing and fault/shutdown behaviour (thermistor table, pull-up, heater cut on link loss within the measured delay) | the safety case rests on it | stages 5, 8, 13 | board + hot end + lab approval |

Beyond the GO gate (needed before **printing on the robot**, not before buying): measured
robot-to-extruder start offset, behaviour on robot protective stop, and abort timing (Q7).

## Open questions (do not block GO, block ordering or design)

| ID | Question | Route |
|---|---|---|
| Q1 | Content of the Creality wiki pages (parts lists, firmware flashing, extrusion-assembly replacement): not readable by the fetch tool | open in a browser and save as PDF into `sources/wiki_pdf/` |
| Q2 | Is the E-motor driver inside the motor can, or a separate board behind it ("two ribbon cables behind the extruder motor board")? | photos of the recovered motor (I2) |
| Q3 | What exactly does the "K2 Plus/K2 Pro/K2 Extruder Kit" contain (motor? housing? cutter? filament sensor?) | ask Creality support / reseller before ordering |
| Q4 | Revision of the recovered hot end (100 k or 260 k thermistor; 50 or 70 W heater) | T1, T2 |
| Q5 | Does the E-motor's 1.8° closed-loop unit need the fault line PB12 handled (polarity, meaning)? | stage 6, logic analyser |
| Q6 | Klipper host on the robot cell PC (x86) or on a Pi next to the robot | either works for upstream; PC preferred (one machine for ROS 2 and Klipper, USB to the head) |
| Q7 | Real-time feedback synchronisation needed, or planned synchronisation enough? | bench stage 12, then first robot prints (`extrusion_control_interface.md`) |
| Q8 | Generic extruder interface shared with the Marlin design (Plan C, frozen) | proposal in `extrusion_control_interface.md` §5; to agree with Codex |

## Not blockers anymore (answered by this investigation)

| Question | Answer |
|---|---|
| Is the nozzle MCU firmware open? | yes: built from Creality's published source with the original compiler; same commands, pins and constants as the stock image |
| Do K2, K2 Pro and K2 Plus use the same toolhead board/firmware? | production boards: same board string CR1FN200338C15 and the **same** firmware image in F008 and F012. Early K2 Plus (F008 config) differs |
| Can upstream Klipper drive the stock firmware? | command-compatible: Tested against the stock data dictionary, step stream verified. Live protocol behaviour still open (B4) |
| Does the Creality host stack run on a normal PC? | no: binary ARMv7 Python 3.9 modules in the core |
| Can Klipper do Ė = dE/ds·v_TCP? | planned: yes, with the virtual path-axis method (Tested hardware-free). Plain `G1 E` streaming stops at every segment boundary |
| Safety on host-link loss | partly: heater has a 3 s `max_duration` counted from the last scheduled update (not a link watchdog); heater pin low once the application starts. To measure (B5) |


---

