# Native Creality K2 printing-head integration: technical investigation

> **Decision of 2026-12-12 (current reference).** Plan A is maintained throughout the implementation: a failed test leads to investigation, corrective actions and a repeated validation, not to abandoning Plan A. Plans B and C are documented, not automatic fallbacks. See [project history](project_history.md) and [PLAN_A_STATUS.md](../PLAN_A_STATUS.md). The "CONDITIONAL GO", "active fallback" and "NO-GO" wording of section 0 is the recommendation of 2026-12-03, kept for the record.

> **Update 2026-12-10.** Findings of the second study are in section 11. Where they differ from sections 0–10, section 11 applies.

Projet 3A -- S9 · Phase 2 · 3 December 2026 · Claude Code agent for the student team
(Guerbej Mohamed Taher, Jomaa Mohamed Ali; supervisors A. Babut, C. Bouzgarrou).

**Nothing in this investigation touched hardware.** No board was powered, flashed or heated. No
part was measured. Status words: **Verified** (read in a named source) · **Tested** (executed
here, result file named) · **Inferred** · **Unknown**.

## 0. Decision summary

**Recommendation: CONDITIONAL GO** for the native K2 architecture (UR10e + original K2
extrusion assembly + original K2 toolhead board with its **factory firmware** + **upstream**
Klipper on a standalone Linux host). The Sprite Pro + SKR Mini E3 V3 + Marlin architecture
stays the **active fallback**, unchanged.

Why GO is plausible:
1. The toolhead board is a normal Klipper MCU of its own (GD32F303CBT6, 230400 baud) on its own
   host UART. The K2 main board is not in the software path (Verified, all production configs).
2. The board's firmware is **built from Creality's published source** with the original
   compiler: same 75 commands, 32 responses, pins and constants as the stock image (Tested).
3. **Upstream Klipper** produces only commands that exist, with matching parameters, in the
   **stock** firmware dictionary. The decoded step stream equals the G-code to one step (Tested,
   with negative controls). Live-protocol compatibility is **plausible, not demonstrated** (B4).
4. Planned extrusion synchronisation Ė = dE/ds·v_TCP works in Klipper with ordinary G-code,
   using the robot's path length as a virtual axis (Tested hardware-free).
5. The recovered motor 4004100081 is the original K2 E-motor, so the K2 extruder mechanism
   fits it by design (Verified part number, reseller listings).

Why not unconditional:
- **B1** electrical level of the host link at the board connector (TTL or transceiver): unknown.
- **B2** connector pinout and supply: no schematic or pinout is published.
- **B3** whether the closed-loop E-motor (closed RISC-V firmware) runs on step/dir without
  Creality's binary host module.
- **B4** live protocol behaviour of upstream Klipper with the stock firmware (batch mode skips
  identify, clock sync, restart, real queue size); **B5** validated thermal sensing and
  shutdown timing.
- Standalone operation is **not demonstrated**: no MCU communication has happened.

**Conditions to turn it into GO:** buy **one toolhead PCB 2101020285 (~30 EUR)** now and
complete measurement checklist I + E (unpowered, clears B1/B2 on paper). Then, with lab
approval, bench stages 4 (communication, clears B4), 5 and 6 (cold motor, clears B3) of the
validation procedure. This GO covers the bench phase. Printing on the robot additionally needs
B5 and the measured robot–extruder start/abort timing. If
stage 4 or 6 fails without a fix, the decision becomes NO-GO and the Sprite path continues; the
loss is ≈ 30–70 EUR and about a week. Order the extruder kit and fans only after stage 6
passes.

## 1. Deliverables

| Deliverable | File |
|---|---|
| Technical investigation report | this file |
| Official source inventory (commits, hashes, licences, URLs) | `source_inventory.md`, `../analysis/source_hashes_*.txt` |
| Hardware revision compatibility matrix | `hardware_revision_matrix.md` |
| Printing-head component inventory + architecture comparison A/B/C | `component_inventory.md` |
| Communication architecture diagrams | `diagrams/communication_original.svg`, `diagrams/communication_standalone.svg` |
| Preliminary electrical architecture | `electrical_architecture.md` |
| Standalone Klipper feasibility report | `standalone_klipper_feasibility.md` |
| Minimal host configuration + reproducible set-up | `../klipper_config/`, `../tools/setup_klipper_host.sh`, `../tools/fetch_sources.sh` |
| Extrusion control interface (WP7) | `extrusion_control_interface.md` |
| CAD (placeholder) and simulation comparison | `mechanical_integration.md`, catalogue head `k2_native_axial` on branch `feature/k2-integration` |
| Physical measurement checklist | `measurement_checklist.md` |
| Bench-validation procedure | `bench_validation_procedure.md` |
| Minimum procurement BOM | `../procurement/bom_k2_minimum.md` + `.csv` |
| Technical blockers and open questions | `blockers_and_questions.md` |
| Tests (hardware-free) | `../tests/run_batch_tests.sh` (with `lint_config.py`), `run_negative_controls.sh`, `run_sync_profile_test.sh` |

## 2. WP1: official resources

`CrealityOfficial/K2_Series_Klipper` @ `bc0a5207` (2025-10-22, tag V1.1.3.13): a GPL-3.0 Klipper
fork based on upstream `4af87865` (Dec 2022). It contains model configs, the GD32 MCU port,
defconfigs, stock firmware images for every board, and **binary-only** parts: 8 ARMv7 Cython
modules (including `mymovie`, which the fork's core imports), 3 host C objects and 3 MCU objects
without source. The only release (V1.1.3.13) is two complete printer images named
`t113_i_linux_…`, so the host is an **Allwinner T113-i** (ARMv7), consistent with the binaries'
ABI. The Creality wiki pages could not be read (JavaScript-rendered; Q1). Full list, hashes and
the licence position: `source_inventory.md`.

## 3. WP2: mechanical architecture

K2 head = closed-loop round NEMA14 E-motor (4004100081: 1.8°, 0.8 A, FOC, integrated driver
running RISC-V firmware) driving a dual-gear helical extruder (6.9 mm/rev) → ceramic-heater hot
end with quick-swap Unicorn nozzle → hotend adapter PCB (F008-H_V13) → toolhead PCB (2101020285,
GD32F303CBT6) with heatsink fan, part blower, filament switch, LIS2DW accelerometer. The cutter
and strain gauge serve the CFS and bed probing; a robot does not need them. **Recommendation:
architecture B** (K2 extrusion mechanism + recovered motor + recovered hot end + native board) on
the bench first; architecture C (rearranged for nozzle access) only after the board is proven.
Details: `component_inventory.md`.

## 4. WP3: toolhead board (highest priority)

| Item | Finding | Status |
|---|---|---|
| PCB reference | board string `CR1FN200338C15` (production K2 / K2 Pro / K2 Plus C13); spare part MPN 2101020285. Early K2 Plus: `K1-NOZZLE-M_V12`, wired differently | Verified (configs) / reseller |
| MCU | GD32F303CBT6, Cortex-M4, 120 MHz, 128 KiB flash, app at 0x08003000 behind a 12 KiB Creality bootloader | Verified (defconfig, dictionary, vector table) |
| Host link at the MCU | USART1 PA2/PA3, 230400 8N1, standard Klipper framing and CRC16 | Verified |
| Host link at the connector | TTL or transceiver: **unknown (B1)**. The firmware drives no direction pin for this UART | Unknown |
| Supply | 24 V likely (hot end 24 V) | Inferred (B2) |
| Power consumption | unknown | measure |
| Connectors | no published pinout | Unknown (B2) |
| Original chain | T113-i `/dev/ttyS3` → (route via main board/loom unknown) → toolhead PCB USART1. Diagram: `diagrams/communication_original.svg` | Verified (software) / Unknown (physical) |
| K2 main board required? | **No for the software**: the nozzle MCU is an independent Klipper MCU | Verified |
| Motor driver architecture | no stepper driver for E on the toolhead board (Inferred): step PB5 / dir PB4 / en PB2 go to the closed-loop E-motor's own driver; fault line PB12; motor configuration via a "transparent" USART2 PB10/PB11 at 230400 that the host drives through the commands `config_transparent` / `transparent_send` | Verified (configs, source, firmware) / Inferred (board) |
| Encoder | inside the E-motor unit (firmware strings `encoder_calibrate`, `ERR_NUM_ENCODER_*` in the host module) | Inferred |
| Heater output | PB8 PWM, low at reset, 3 s `max_duration` | Verified / Tested (command stream) |
| Thermistor | PA0 ADC, 4.7 kΩ pull-up assumed; two tables (98.6 kΩ or 260 kΩ @25 °C) by hot-end revision | Verified (configs) / measure |
| Fans | heatsink PB7 (+PB1 on K2 Plus C13), part fan PB15 + enable PB6 | Verified |
| Firmware | source published, rebuilt here; stock version 1.1.0.48-293-g493f9a0f (commit not public). Factory firmware can be **kept**: no reflashing needed | Tested |
| Update procedure | Creality's host-side tool + bootloader protocol, both unpublished. Not needed, not authorised | Verified (absence) |
| Proprietary / binary | E-motor firmware (RISC-V), bootloader, update tool, host Cython modules, 3 MCU objects (prtouch/z_align, linked, unused by us) | Verified |
| Behaviour on communication loss | heater off at most 3 s after the last **scheduled** heater update (firmware `max_duration`; not a link watchdog); MCU shutdown sets the heatsink fan on and the part fan off while powered; E stepper stops when its queue runs empty | parameter Tested (command stream); real delay to measure (B5) |

## 5. WP4: standalone Klipper

**Upstream Klipper + factory nozzle firmware** is the chosen configuration
(`standalone_klipper_feasibility.md`). Creality's fork cannot run on our PC: its core imports a
binary ARMv7/Python 3.9 module (Tested). Minimal config: `klipper_config/k2_toolhead_standalone.cfg`
(`kinematics: none`, only `[extruder]`, hotend fan, part fan, filament switch, E-fault line;
no MCU temperature sensor, which upstream does not support on GD32). It refuses to start until the hot-end thermistor variant is chosen from a
measurement (safety interlock). Reproducible set-up: `tools/setup_klipper_host.sh` (Tested on a
fresh directory).

Evidence ladder: installation **done** · config parsing **done** · command compatibility with
the stock firmware **done (dictionary)** · firmware compilation **done** · MCU communication
**not done** · standalone operation **not demonstrated**.

A code review (Codex, gpt-6-astra, effort high, 2026-12-03) found two errors that batch mode
cannot see. Both are now fixed and covered by `tests/lint_config.py`: an MCU-temperature sensor
that upstream does not support on GD32 (it would have aborted the first real connection), and a
`RESPOND` command without its `[respond]` module.

## 6. WP6: CAD and simulation

No K2 toolhead CAD exists publicly. A tagged placeholder envelope `k2_native_axial` (nozzle on
the flange axis, TCP 124 mm, 0.45 kg) was added to the catalogue on `feature/k2-integration` and
run through the unchanged `analyze_heads.py` against SIGMA V3, MECA500/Ender-3 and both Sprite
configurations (`results/head_comparison/2026-12-03_k2_bed/comparison.md` on that branch):

| Metric | SIGMA V3 | Ender-3 | Sprite A | Sprite B | K2 axial [P] |
|---|---|---|---|---|---|
| TCP along flange axis / lateral offset [mm] | 137.8 / 12.1 | 80.5 / 25.0 | 130.3 / 0.0 | 36.3 / 80.7 | 124.0 / 0.0 |
| Static moment about the flange axis [N·m] | 0.117 | 0.047 | 0.002 | 0.379 | 0.026 |
| Min wrist clearance over q5×q6 [mm] | 6.2 | 8.0 | 6.1 | 0.0 | 12.1 |
| Reachable area, vertical nozzle | 100 % | 100 % | 100 % | 100 % | 100 % |
| Max tilt before the head touches a flat bed, worst / mean / best [°] | 23.0 / 32.8 / 36.0 | 6.0 / 9.9 / 24.5 | 16.5 / 19.6 / 25.5 | 14.5 / 18.5 / 25.5 | 28.0 / 30.7 / 36.5 |
| 30° tilt on the flat bed, all 4 directions | 100 % | 0 % | 0 % | 0 % | 99 % |

**Read with care.** The K2's tilt numbers come entirely from the placeholder hot-end zone
(Ø24 mm heatsink, 18 mm heater block, 8 mm nozzle). That is precisely the unmeasured geometry
that decides tilt. The result says only that an axial K2 head *with a slim exposed hot end*
would match SIGMA V3 for tilted printing and beat both Sprite configurations. It is a design
target for architecture C, not a property of the purchased parts. Reach, singularity and
manipulability margins are the same for every head (100 % of the bed, vertical nozzle).

## 7. WP7: extrusion control

Hardware-free test (`results/sync_profile/2026-12-03/`): `G1 E`-only streaming makes the
extruder stop at **11/11** segment junctions (Klipper gives extrude-only moves zero junction
speed). Feeding the robot path length as a virtual X axis (`G1 X<s> E<e> F<v_TCP>`) tracks
dE/ds·v_TCP at **all** junctions, with ordinary G-code and no Klipper extension. This is
**planned** synchronisation: G-code feedrates are not timestamps (Klipper's accelerations and
lookahead still shape the timing), it needs a common start mechanism (still to design: `M400`
does not arm one) and no robot speed scaling.
Real-time feedback synchronisation would need a dedicated Klipper extension; deferred. A
backend-neutral ROS 2 extruder interface is proposed for agreement with Codex
(`extrusion_control_interface.md`).

## 8. WP8: safety

13-stage bench procedure (`bench_validation_procedure.md`) and an unpowered measurement
checklist (`measurement_checklist.md`). Added to the Sprite methodology: a K2-specific
host-link level check before any adapter is connected, a 150 mA current limit for the first
power-up, the communication-loss test (measure how long the heater stays on after the link is lost), and an independent thermal
cut-off, because Klipper is otherwise the only thermal protection.

## 9. WP9: procurement

`procurement/bom_k2_minimum.md`: the K2-specific mandatory parts cost ≈ 143–390 EUR, against
≈ 171–490 EUR for the equivalent Sprite + SKR lines. The safety and power items are shared.
**Cost is not the discriminator; documentation and integration risk are.** Buy only the toolhead
PCB now (the B1/B2 gate).

## 10. Coordination and repository state

- Sprite/SKR/Marlin work: untouched (`feature/printing-pipeline`, consolidated by Codex in
  `772ee18`; Codex still has uncommitted work there, which was not touched).
- K2 work: research directory `/home/guerbej/Projet_3A/k2_integration_research` (sources and
  builds, not versioned) and branch/worktree `feature/k2-integration` (from `772ee18`) with the
  catalogue head, documentation and tests under `k2_integration/`. **New files only. No shared
  file modified.**
- To agree with Codex: the generic extruder interface (WP7 §5) and the merge of
  `k2_native_axial` into the catalogue after measurement.

## 11. Update of 2026-12-10 (Plan A prioritised)

Still no hardware contact. Status words as above.

| Topic | 2026-12-03 | Now | Status |
|---|---|---|---|
| Host link (B1) | TTL or transceiver, TTL favoured | RS-232: 3232E transceiver beside the main connector | Inferred from photos |
| Board reference | 2101020285, silk C15 | 4002010056 is the retail number; both references show silk C16 | Verified on listings and photos; C15 = C16 pin map Inferred |
| Power-up | not studied | board and motor start in bootloaders; handshake and start command recovered | Inferred from static analysis |
| Motor enable | active low | active low **and edge triggered** | Inferred from firmware |
| Motor calibration | unknown | stored in the motor; needed after replacement or visible defects, not at start-up | Verified (Creality wiki) and firmware |
| Creality host software needed? | unknown | no wait for the host found in the motor application; `motor_params_config` absent from the factory image | Inferred; B3 still open |
| Extrusion kit contents | unknown | 6.25:1, dual gears, filament sensor, no motor | Verified (store); covers unknown |
| Motor cooling fan | missed | 4004110135, 2507, 5 V | Verified part; voltage from resellers |
| Trajectory synchronization | 12-segment example | full three-layer part: 98 ms lag, explained and removable | Tested offline |

The Creality wiki pages that were unreadable on 2026-12-03 (Q1) can be read by a plain download. Q3 is mostly
answered. Details: `hardware_architecture.md`, `board_revision_assessment.md`, `motor_control_assessment.md`,
`standalone_klipper_preparation.md`, `offline_sync_results.md`, `staged_validation_protocol.md`.
