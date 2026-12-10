# K2 integration: official and third-party source inventory

Projet 3A -- S9 · K2 integration research · compiled 2026-12-03 by the Claude Code agent.

Status words: **Verified** = read in the source named · **Tested** = executed on this machine ·
**Inferred** = deduced from several sources, not stated by any · **Unknown**.

## 1. Repositories (cloned, hashed)

| Source | URL | Revision used | Licence | Use |
|---|---|---|---|---|
| Creality K2 Klipper fork | https://github.com/CrealityOfficial/K2_Series_Klipper | `bc0a52078ace1e4d82995e396b38457b9f441024` (2025-10-22, tag `V1.1.3.13` + 2) | GPL-3.0 (LICENSE/COPYING), **plus binary-only parts (section 3)** | configs, nozzle MCU source, stock firmware images |
| Upstream Klipper | https://github.com/Klipper3d/klipper | `e6c3e65fd583f2759f60dbec20a559e45d08fbd3` (2026-11-14, `v0.14.0-7`) | GPL-3.0 | host software for the standalone tests |
| Arm GNU toolchain 9-2019-q4-major | https://developer.arm.com/-/media/Files/downloads/gnu-rm/9-2019q4/gcc-arm-none-eabi-9-2019-q4-major-x86_64-linux.tar.bz2 | MD5 `fe0029de4f4ec43cf7008944e34ff8cc` (matches Arm's published value), SHA-256 `bcd840f8…d177a` | GPL (GCC) | same compiler as the stock nozzle firmware's `build_versions` |

The Creality fork forks upstream at `4af87865` (2022-12-15, "stm32: Move dfu reboot logic…"):
this is the last upstream commit by Kevin O'Connor in its history. The fork therefore sits about
4 years behind upstream.

Per-file SHA-256 hashes for every cited file: `analysis/source_hashes_k2_series_klipper.txt`
(58 files: configs, defconfigs, firmware images, binary modules) and
`analysis/source_hashes_klipper_upstream.txt`.

## 2. Official release (not downloaded)

`GET https://api.github.com/repos/CrealityOfficial/K2_Series_Klipper/releases` (2026-12-03):

| Tag | Published | Asset | Size | Digest |
|---|---|---|---|---|
| V1.1.3.13 | 2025-10-20 | `CR0CN240110C10_ota_img_V1.1.3.13.img` | 129 669 632 B | `sha256:3dd5c375…44703` |
| V1.1.3.13 | 2025-10-20 | `t113_i_linux_CR0CN240110C10_uart0_V1.1.3.13.img` | 282 422 272 B | `sha256:e74e75d5…b0357` |

The asset name `t113_i_linux` is the only official evidence of the host SoC: **Allwinner T113-i**
(dual Cortex-A7, ARMv7). This matches the ARMv7/VFPv3 tag of every binary module (section 3).
The images were not downloaded: they are complete printer images and add nothing to a
toolhead-only design. The proprietary nozzle-firmware update tool is presumably inside them
(Inferred).

## 3. Binary-only (proprietary) components in the official repository

| File | Type | What it does (from strings/imports) | Needed for standalone toolhead? |
|---|---|---|---|
| `klippy/mymodule/mymovie.cpython-39.so` | ARMv7 Cython, from `klippy/mymodule/move.pyx` (source absent) | monotonic clock, clock conversion, move-queue bookkeeping, imported by **reactor.py, clocksync.py, toolhead.py** | **Yes, for the Creality host.** Without it the fork's klippy does not start (Tested on x86: `ModuleNotFoundError`). Not needed by upstream Klipper. |
| `klippy/extras/motor_control_wrapper.cpython-39.so` | ARMv7 Cython | closed-loop motor management: `MOTOR_*` G-codes, encoder calibration, stall mode, motor addresses, `transparent_send` to `nozzle_mcu` | Unknown (blocker B3): only if the E-motor needs host-side initialisation |
| `klippy/extras/serial_485_wrapper.cpython-39.so` | ARMv7 Cython | RS-485 bus to the CFS (`/dev/ttyS5`) | No (CFS not used) |
| `klippy/extras/box_wrapper…`, `filament_rack_wrapper…`, `prtouch_v1/v2/v3_wrapper…` | ARMv7 Cython | CFS, filament rack, strain-gauge probing | No |
| `klippy/chelper/c_helper.so` + `filament_change.o`, `msgblock_485.o`, `serial_485_queue.o` | ARMv7 objects without source | RS-485 queue/CRC, filament change | No for upstream Klipper |
| `src/prtouch_v2.o`, `src/prtouch_v3.o`, `src/z_align.o` | ARM objects linked into MCU firmware | probing, Z alignment | Linked into the nozzle firmware build; harmless for us |
| `fw/*/mot*_C30-mot2_002_0xx.bin` | closed-loop motor firmware, **RISC-V** (first words `0x0cb0006f` = `jal`) | FOC motor control: strings `encoder_calibrate`, `rs485_addr`, `control_loop`, `emergency_pin_mode` | Runs inside the E-motor (no source, cannot rebuild) |
| nozzle MCU bootloader (flash 0x08000000–0x08002FFF) | not published | serial firmware update | No if we keep the factory firmware |
| firmware update tool on the host | not published (not in the repo) | flashes `noz0_*.bin` over the UART | No if we keep the factory firmware |

Builds: `GCC: (OpenWrt/CodeSourcery GCC 8.3.0 2021.08)`, linked against `libpython3.9.so.1.0`
and glibc ≥ 2.4 (Verified with `readelf`).

## 4. Firmware images in the repository (Verified, hashed)

| Image | Board | Notes |
|---|---|---|
| `fw/F008/noz0_130_G30-noz0_021_000.bin` (30 872 B, SHA-256 `6915e65b…3208`) | nozzle MCU, HW ver 130, GD32F30x ("G30"), FW 021 | **byte-identical in F008 and F012** → one nozzle firmware for the K2 family |
| `fw/*/mot{0,1,2}_022_C30-mot2_002_040.bin` and `motor/*_027.bin` | closed-loop motors 0/1/2 (= x, y, e per `motor_closed_loop: x,y,e`) | same image for all three motors and both models |
| `fw/F008/mcu0_130/140_G32*`, `fw/F012/mcu0_120_G32*` | main board | not used |
| `fw/*/belt`, `rfid`, `cfs` | belt tensioner, RFID, CFS | not used |

Stock nozzle firmware data dictionary (extracted with `tools/extract_klipper_dict.py`):
`version 1.1.0.48-293-g493f9a0f-dirty-20241220_143931`, MCU `gd32f303xb`, CLOCK_FREQ 120 MHz,
SERIAL_BAUD 230400, `RESERVE_PINS_serial PA2,PA3`, `INITIAL_PINS !PB1,!PB3,!PB8,!PB15`,
75 commands, 32 responses. Commit `493f9a0f` is not in the public repository.

## 5. Web sources (read 2026-12-03)

| URL | Read? | Facts used |
|---|---|---|
| https://wiki.creality.com/en/k2-flagship-series/k2-plus (+ `/parts-list`, `/firmware-flashing`, K2 Pro parts list) | **No content**: client-side rendered, the fetch returned only titles | none. A browser read is still needed (open question Q1) |
| https://sw3defy.github.io/Creality-Helper-Script-Wiki-K2-Plus/others/boards-layout-k2plus/ (community) | yes | board IDs CR4FN200338C15 / CR1FN200338C15, ttyS2 main, ttyS3 nozzle, ttyS5 CFS RS-485. It restates the Creality config and does not give the physical link type of ttyS3 |
| https://forum.creality.com/t/where-to-obtain-the-k2-plus-hotend-connector-pcb-board/42668 (community) | yes | hotend PCB silk `F008-H_V13`, J1 heater 2-pin, J2 NTC 2-pin, J3 8-pin "carrying 24 volts to the hot end"; part numbers 2101030239 (module PCBA), 4004010288 (hot-end adapter plate) |
| https://forum.creality.com/t/circuit-diagrams/53287 | yes | no official wiring diagram exists publicly; loom part 3103110752 (owner report) |
| https://support.dremc.com.au/support/solutions/articles/51000459340 (reseller, quoting Creality wiki) | yes | E-motor "closed-loop servo stepper … FOC", "round extruder motor (0.8A, 1.8° step angle)"; "two ribbon cables behind the extruder motor board"; error FO2837 |
| https://support.dremc.com.au/support/solutions/articles/51000492417 (reseller) | yes | toolhead loom plugs into a breakout board at the top of the head |
| https://spool3d.ca/creality-k2-plus-3d-printer-extruder-motor/ | yes | MPN **4004100081**, "Round NEMA14, Closed Loop, 1.8 degrees, 0.8 A, shaft 3 mm, helical gear 6 mm", fits K2 Pro / K2 Plus, CAD 39.00, stock 28 |
| https://spool3d.ca/creality-k2-plus-tool-head-pcb/ | yes | toolhead PCB MPN **2101020285**, fits K2 / K2 Pro / K2 Plus, CAD 29.00, stock 15; hotend PCB CAD 9.00; hotend PCB cable CAD 4.00 |
| https://botland.store/…/27959-extruder-motor-for-creality-k2-k2-pro-k2-plus… | yes (header only) | "Original step-servo extruder motor … part number 4004100081" |
| https://store.creality.com/products/k2-plus-extruder-kit | yes | "K2 Plus/K2 Pro/K2 Extruder Kit", USD 36.51 (option price 32.86), ships Dec 3–5. **Kit contents not on the page** (Q3) |
| makerlab-electronics toolhead board page | HTTP 429, not read | — |

Community and reseller pages are secondary sources: each fact taken from them is labelled as
such in the report.

## Added 2026-12-10

| Source | Use | Note |
|---|---|---|
| Creality firmware package V1.1.3.13 ([releases](https://github.com/CrealityOfficial/K2_Series_Klipper/releases)) | start-up script, `mcu_util`, configurations, hashes | SHA-256 `3dd5c375d46f7dfa65ab8d32b297f9d7cda0fd6e8c87fdc8b8bf34d7c8d44703`, equal to the published digest. Kept outside the repository; never executed |
| Creality wiki: K2 Plus parts list, extrusion motor calibration | part numbers, calibration | official |
| Creality EU store: board, extrusion kit, gear kit, fan page, hotend | numbers, prices, stock | read 2026-12-10 |
| Botland, Spool3D, PB Tech, DREMC | photos, markings, assembly order | resellers; photos not redistributed |
| [K1 Max toolhead thread](https://klipper.discourse.group/t/k1-max-toolhead-mcu-successful-flash-but-app-start-fails-timeout-on-connect/24938) | a reflashed sibling board no longer started | supports "do not flash" |
