# Standalone Klipper feasibility report (WP4)

> **Update 2026-12-10.** Bench preparation is now in `standalone_klipper_preparation.md`.

Projet 3A -- S9 · 2026-12-03 · all tests hardware-free.

## 1. Evidence ladder

The task asks to keep five levels apart. Where we stand:

| Level | Result | Evidence |
|---|---|---|
| 1. Software installation | **Done** | `tools/setup_klipper_host.sh` installs upstream Klipper @ `e6c3e65` in a user-space venv. Run from scratch on 2026-12-03 (Python 3.10.12, Ubuntu 22.04) |
| 2. Configuration parsing | **Done** | `klipper_config/k2_toolhead_standalone.cfg` + either hotend variant parses in klippy batch mode |
| 3. Command compatibility with the board's firmware | **Done, against the dictionary** | every MCU command the host generates exists with the same parameters in the **stock** nozzle firmware dictionary (extracted from `noz0_130_G30-noz0_021_000.bin`). The decoded command stream reproduces the G-code exactly: 19.5 mm of E → 9 044 steps (expected 9 043.5). `results/batch_tests/2026-12-03/summary.txt` |
| 4. Firmware compilation | **Done** | nozzle firmware rebuilt from Creality's source with the original compiler (Arm GCC 9-2019-q4): same command set, pins and constants as the stock image (`analysis/firmware_dicts/`) |
| 5. Actual MCU communication | **Not done (no hardware)** | — |

**What level 3 does not cover.** Batch mode replaces the live link. It skips the identify
exchange, ACK/retransmission, uptime and clock synchronisation, position queries, the config
CRC check after a restart, and the real move-queue size (it assumes 500 slots: upstream
`mcu.py`, `_send_get_config` returns `move_count` 500 in file-output mode). It also skips MCU-specific checks: the review
found that `temperature_mcu` cannot calibrate a `gd32f303xb` and would abort at connection. That
sensor was removed, and `tests/lint_config.py` now guards against it and against G-code
commands without their module (batch mode ignores unknown G-code silently). **Protocol
compatibility with the stock firmware is plausible, not demonstrated** until bench stage 4
(blocker B4).
| 6. Standalone operation | **Not demonstrated** | requires stages 4–11 of `bench_validation_procedure.md` |

The tests have teeth (`tests/run_negative_controls.sh`, all three fail as required):
N1 the stock dictionary without `config_stepper` → "Unknown command: config_stepper";
N2 an invalid pin → "not a valid pin name"; N3 Creality's fork on x86 → missing binary module.

## 2. Is the K2 main board required?

**Not by the software.** In every production configuration the nozzle MCU is a separate Klipper
`[mcu nozzle_mcu]` on its own host UART (`/dev/ttyS3`), not a slave of the main board. The
standalone config makes it the only `[mcu]`, with `kinematics: none`. Whether the UART wires
physically pass through the main board (level shifting, transceiver, power switching) is
unknown: the toolhead loom goes from the head to the electronics bay. This is blocker B1/B2.
The answer comes from the toolhead board connector, which we can examine without a printer.

## 3. Creality fork (A) or upstream Klipper (B)?

| Criterion | A. Creality fork @ bc0a5207 | B. Upstream Klipper @ e6c3e65 |
|---|---|---|
| Runs on our x86 PC | **No (Tested)**: `reactor.py`, `clocksync.py` and `toolhead.py` import `mymodule.mymovie`, an ARMv7/Python 3.9 binary without source | **Yes (Tested)** |
| Runs on a Raspberry Pi | Perhaps, untested: needs 32-bit armhf userland with **Python 3.9** and glibc, matching the binaries' ABI (OpenWrt GCC 8.3, VFPv3) | Yes (standard target) |
| Talks to the stock nozzle firmware | Yes, by construction | **Command-compatible (Tested against the dictionary); live protocol behaviour unverified (B4).** The framing and CRC code is unchanged in the fork (`msgproto.py` diff only changes error strings) |
| Closed-loop E-motor management (`MOTOR_*`, encoder calibration, stall mode) | Yes, via binary `motor_control_wrapper` | **No**: those are Creality-only host extras. The firmware primitives (`config_transparent`, `transparent_send`) are present and usable from a small open-source extra if needed |
| Proprietary dependencies | mymovie, motor_control, serial_485, box, prtouch, c_helper objects; `/usr/data/creality/...` paths in `gcode.py` and `toolhead.py` | none |
| Maintenance | frozen fork of Dec 2022, 2 475 changed lines in core files | maintained |

**Choice: B, upstream Klipper**, with the factory nozzle firmware left in place. A remains a
diagnostic fallback, run on the original Creality host if one is ever available, not a basis
for the project.

## 4. Can the factory firmware stay?

**Yes, as far as software can tell.** Arguments:
1. Upstream's generated commands all exist in the stock dictionary (level 3).
2. The firmware's identify/dictionary protocol is standard Klipper, so upstream reads the
   dictionary from the board at connect time and adapts. Klipper has no hard version check: the
   real risk is behaviour differences (Klipper wants host and MCU built from the same version),
   for example the `move_count - 10` Creality change in `basecmd.c`, which is harmless.
3. Reflashing needs Creality's closed bootloader protocol (application at 0x08003000) and an
   unpublished update tool, or SWD access. **Not authorised and not needed.**

If the factory firmware ever has to be replaced, we can rebuild it from source (level 4).
Flashing it would still need the bootloader protocol or an SWD probe, plus lab approval.

## 5. What is removed from the original system

| Function | Treatment |
|---|---|
| XYZ steppers, endstops, homing | none: `kinematics: none`, the UR10e moves the nozzle |
| Bed levelling, strain gauge (prtouch), Z-align | not configured (`.o` objects stay linked in the firmware, unused) |
| Heated bed, chamber heater, chamber fans | not configured (bed development frozen) |
| CFS, RFID, filament rack, cutter macros | not configured |
| Touchscreen, Creality cloud, `/usr/data/creality` services | absent (upstream host) |
| Main board MCU | absent |
| E-motor closed-loop management | **open question B3**: works on step/dir with its stored parameters, or needs `motor_e_init` over the transparent UART |

## 6. Residual risks

- **B4** live-link compatibility of a 2026 upstream host with the Dec-2024 stock firmware
  (identify, clock sync, restart via `restart_method: command`, real queue size).

- **B1** host link electrical level at the board connector (TTL vs transceiver).
- **B2** supply voltage(s) and pinout of the board connector(s).
- **B3** E-motor behaviour without Creality's host-side initialisation; if needed, the
  `motor_control_wrapper` strings give the command names (`MOTOR_BOOT`, `set_e_stall_mode`,
  `MOTOR_SYS_PARAM`) but not their byte format. Capturing the bytes would need an original K2.
- Batch mode drops the tail of its output file at exit in some runs (538–868 bytes for the same
  input). The tests retry until the decoded step total matches the G-code. This is a test-tool
  artefact, not an MCU behaviour.
