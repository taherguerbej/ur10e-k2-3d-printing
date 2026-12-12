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
