# K2 / K2 Pro / K2 Plus hardware revision compatibility matrix

> **Update 2026-12-10.** The board on sale is silk CR1FN200338C16, retail 4002010056. See `board_revision_assessment.md`. Firmware package V1.1.3.13 adds folders with suffix `CR0CN240319C13`; they still name nozzle board C15, and there the F012 heatsink fan uses PB7 and PB1.

Source: `config/*/printer.cfg` and `printer_params.cfg` in CrealityOfficial/K2_Series_Klipper
@ `bc0a5207`, plus the firmware images (hashes in `analysis/`). All headers start with "# F008"
and many say "350*350*350" because they were copied. **The header is not a model identifier.**
The model comes from the stepper travel (`position_max`) and `printer_params.cfg`.

## 1. Configuration folders → model

| Folder | Travel X / Y / Z max (mm) | Model (Inferred from travel) | Header version | Nozzle MCU revision string | Main MCU revision |
|---|---|---|---|---|---|
| `F008` | 359 / 400 / 360 | K2 Plus, **early** | v1.0.15 | `K1-NOZZLE-M_V12` | CR4CU220812S12 |
| `F008_CR0CN240319C13` | 352.5 / 400 / 360 | K2 Plus, **production (C13)** | v1.0.49 | `CR1FN200338C15` | CR4FN200338C15 |
| `F012_CR0CN200400C10` | 302 / 332 / 303 | **K2 Pro** | v1.0.13 | `CR1FN200338C15` | CR4FN200338C15 |
| `F021_CR0CN200400C10` | 262 / 296.5 / 270 | **K2** | v1.0.16 | `CR1FN200338C15` | CR4FN200338C15 |

## 2. Toolhead-relevant differences

| Item | F008 (K2 Plus early) | F008_C13 (K2 Plus) | F012 (K2 Pro) | F021 (K2) |
|---|---|---|---|---|
| Nozzle MCU chip | GD32F303CBT6 | GD32F303CBT6 | GD32F303CBT6 | GD32F303CBT6 |
| Host port / baud | `/dev/ttyS1` / 230400 | `/dev/ttyS3` / 230400 | `/dev/ttyS3` / 230400 | `/dev/ttyS3` / 230400 |
| Extruder step/dir/en | PB5 / !PB4 / !PB2 | same | same | same |
| rotation_distance, microsteps | 6.9, 16 | 6.9, 16 | 6.9, 16 | 6.9, 16 |
| Heater / thermistor pin | PB8 / PA0 | PB8 / PA0 | PB8 / PA0 | PB8 / PA0 |
| Hotend thermistor table @25 °C | ~260 kΩ | ~260 kΩ | **98.6 kΩ** | **98.6 kΩ** (260 kΩ table present but commented out) |
| `max_temp` extruder | 370 | 390 | 390 | 390 |
| Product nozzle temperature (`printer_params`) | 350 °C | 350 °C | **300 °C** | **300 °C** |
| Heater PID set comment | — | — | — | "#70w" active, "# 50W" alternative commented |
| Heatsink fan pins (`heater_fans`) | PB7 + **PB2** | PB7 + PB1 | PB7 | PB7 |
| Part fan | !PB15, enable PB6 | same | same | same |
| Filament sensor | !PA11 (no pull-up) | ^!PA11 | ^!PA11 | ^!PA11 |
| `motor_closed_loop` | section absent | x,y,z,z1,**e** | x,y,**e** | x,y,**e** |
| E-motor stall/fault line | — | nozzle_mcu:PB12 | nozzle_mcu:PB12 | nozzle_mcu:PB12 |
| Strain gauge / accelerometer | prtouch, lis2dw | prtouch_v3, lis2dw | lis2dw | lis2dw |

Note on F008 early: its heatsink fan multi_pin uses **PB2**, which the other revisions use as
the extruder **enable** pin. The early board is wired differently, so do not mix configurations
between revisions.

## 3. Firmware compatibility

| Item | Evidence | Conclusion |
|---|---|---|
| One nozzle firmware for the family | `fw/F008/noz0_130_G30-noz0_021_000.bin` ≡ `fw/F012/…` (SHA-256 `6915e65b…`) | the production nozzle board (HW 130) runs one image on K2 Plus and K2 Pro (Verified). No K2 (F021) image in the repo; same board string → same firmware (Inferred) |
| One motor firmware for x, y, e | `mot0/1/2_022_C30-mot2_002_040.bin` identical | the E-motor is the same closed-loop unit family as X/Y (Inferred) |
| Our rebuild from source | `src/configs/F008_noz0_130_G30_defconfig` + Arm GCC 9-2019-q4 → 30 816 B, same 75 commands / 32 responses / pins / constants as the stock 30 872 B image (Tested). The stock image has 3 more static strings (z_align/finetuning objects differ) | **the toolhead firmware is reproducible from published source** (protocol-equivalent, not byte-identical) |

## 4. Which configuration matches the purchasable board and the recovered motor?

| Part | Evidence | Matching configuration |
|---|---|---|
| Replacement toolhead PCB, MPN **2101020285**, sold as fitting K2 / K2 Pro / K2 Plus (Spool3D) | all production configs name the same nozzle board string `CR1FN200338C15` | **F012 / F021 / F008_C13** (production). The early `K1-NOZZLE-M_V12` board is not what is sold today (Inferred) |
| Recovered motor **4004100081**, "closed loop, 1.8°, 0.8 A", fits K2 Pro / K2 Plus (Spool3D) or K2 / K2 Pro / K2 Plus (Botland) | `motor_closed_loop … e` exists only in the production configs | production configs; the early F008 config has no closed-loop E-motor (Inferred) |
| Recovered hotend | **revision unknown**: the thermistor at 25 °C is the discriminator (~100 kΩ → K2 / K2 Pro table, ~260 kΩ → K2 Plus table) | measure (checklist T1) before choosing `klipper_config/variants/*` |

**Reference configuration for this project: F012 (K2 Pro) pins + the thermistor variant selected
by measurement.** `klipper_config/k2_toolhead_standalone.cfg` uses it.
