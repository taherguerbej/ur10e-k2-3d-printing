# K2 hardware handover (Plan A: native K2 · Plan B: SIGMA V3.1 hybrid K2)

> **Decision of 2026-12-12 (current reference).** Plan A is maintained throughout the implementation: a failed test leads to investigation, corrective actions and a repeated validation, not to abandoning Plan A. Plans B and C are documented, not automatic fallbacks. See [project history](project_history.md) and [PLAN_A_STATUS.md](../PLAN_A_STATUS.md).

> **Update 2026-12-10.** Start with `../PLAN_A_STATUS.md`. The board carries an **RS-232** transceiver (3232E), so the host adapter is USB to RS-232, not 3.3 V USB-UART. The retail board number is 4002010056 (€12.99 in the EU); buy one. Expected silk is CR1FN200338C16. The bench order is now `staged_validation_protocol.md`, and first contact uses `tools/k2_toolhead_probe.py` instead of `console.py`.

Projet 3A -- S9 · 2026-12-03 · branch `feature/k2-integration` · for the next engineer or agent.
**Nothing has been powered, flashed or heated. No part has been measured.** Full reasoning:
`k2_technical_investigation.md` (do not repeat it; extend it).

Labels: **V** verified in a named source · **R** reseller/community statement · **S** search snippet
only (page not opened) · **?** unknown.

---

## 1. Purchasing references

| Item | Reference | Where (checked 2026-12-03) | Price seen | Notes |
|---|---|---|---|---|
| **K2 toolhead board** | Creality MPN **2101020285**; board string `CR1FN200338C15`, MCU GD32F303CBT6 | [Spool3D](https://spool3d.ca/creality-k2-plus-tool-head-pcb/) (R, page read) · [Makerlab](https://www.makerlab-electronics.com/products/creality-toolhead-board-for-k2-series) (not readable, HTTP 429) · [Digitec CH "Werkzeugkopf-Platine"](https://www.digitec.ch/en/s1/product/creality-werkzeugkopf-platine-replacement-parts-3d-printer-accessories-62450621) (S) | CAD 29.00, stock 15 (Spool3D) | "fits K2 / K2 Pro / K2 Plus" (R). **Buy 2** if possible: the first may suffer during identification. Reject a board marked `K1-NOZZLE-M_V12` (early K2 Plus, wired differently) |
| **K2 Plus extruder front shell kit** | Creality **4001020081** (S: [Makerlab listing name](https://www.makerlab-electronics.com/products/creality-k2-plus-extruded-front-shell-kit-4001020081)) | [Creality store "K2 Plus/K2 Pro/K2 Extruder Front Cover"](https://store.creality.com/products/k2-plus-extruder-front-cover) (S, USD ≈ 14.99) · [Spool3D](https://spool3d.ca/creality-k2-plus-extruder-front-shell-kit/) (S, ≈ 15.00: "front shell, idler gear and screws") · [Galaxus CH](https://www.galaxus.ch/en/s1/product/creality-k2-plus-extruder-front-kit-3d-printer-accessories-61165218) (S) | ≈ 15 USD/CAD | **Contents differ by seller**: the Creality listing may be the cover alone, Spool3D's kit adds the idler gear and screws. Ask for the content list or a photo before ordering |
| Full K2 extruder kit (if the front kit is not enough) | "K2 Plus/K2 Pro/K2 Extruder Kit" | [Creality US](https://store.creality.com/products/k2-plus-extruder-kit) (page read, contents not listed) · [Creality EU](https://store.creality.com/eu/products/k2-plus-extruder-kit) | USD 36.51 | whether it includes the motor is unknown (Q3) |
| Hotend adapter PCB (if missing on our hot end) | 2101030239, service part 4004010288, silk `F008-H_V13` | Spool3D "K2 PLUS Hotend PCB" (R) | CAD 9.00 | its 2-pin NTC header breaks easily; Molex 0353620250 fits (R) |
| Hotend PCB ↔ toolhead cable | — | Spool3D "K2 PLUS Hotend PCB Cable" (R) | CAD 4.00 | |
| E-motor (spare only; we have one) | **4004100081** | [Spool3D](https://spool3d.ca/creality-k2-plus-3d-printer-extruder-motor/) (R) | CAD 39.00 | closed loop, 1.8°, 0.8 A, Ø3 mm shaft, helical pinion (R) |

Full candidate BOM with shared safety items: `../procurement/bom_k2_minimum.md` / `.csv`.

## 2. Minimum components for standalone K2 bench testing

| Stage | Needed | Status |
|---|---|---|
| Unpowered identification (B1, B2) | toolhead board 2101020285, multimeter, magnifier/camera, ESD strap, GD32F303CBT6 datasheet (LQFP48 pinout) | **board to buy**, rest in the lab |
| Communication test (stage 4) | + lab 24 V supply **with current limit**, inline fuse, USB-UART adapter **matching B1** (3.3 V TTL, e.g. FT232RL/CP2102N, or USB-RS485), mating connector + crimps (type from E1), PC with `tools/setup_klipper_host.sh` installed | adapter and connector **after** E1/E3 |
| Sensors (stage 5) | + recovered K2 hot end (heater lead unplugged) + hotend PCB + cable | hot end recovered; PCB/cable ? |
| Cold motor (stage 6) | + recovered E-motor 4004100081 and its cable | motor recovered; cable ? |
| Heating (stages 7–9) | + independent thermal cut-off, heatsink fan, lab approval | to buy / approve |
| Extrusion (10–12) | + extruder mechanism (front shell kit + gears, or full kit), part fan, PLA 1.75 | to buy after stage 6 passes |

## 3. Compatibility of the recovered components

| Recovered part | Assessment | Confidence | To confirm |
|---|---|---|---|
| E-motor 4004100081 | the original K2/K2 Pro/K2 Plus extruder motor: fits the K2 extruder gearing by design. **Electrically tied to the K2 toolhead board** (step PB5 / dir PB4 / en PB2, fault PB12, config UART via the board). Cannot simply be wired to the SKR or an Arduino: it has its own closed-loop driver running closed RISC-V firmware | high (mechanical), medium (electrical) | photos I1/I2, B3 at stage 6 |
| K2-series ceramic hot end | matches the K2 toolhead board (heater PB8, NTC PA0). **Thermistor revision unknown**: ~100 kΩ @25 °C → K2/K2 Pro table, ~260 kΩ → K2 Plus table (two config variants are prepared). Heater 24 V, 50 or 70 W (R / config comments) | medium | T1, T2 |
| Unicorn K2P nozzles | made for the K2-series quick-swap hot end | high | nozzle sizes (I5) |
| SIGMA V3 head + coupling plate | coupling plate reusable for any axial head (same Ø63 UR flange interface); its NEMA 14 + PT100/MAX31865 + Arduino electronics are **not** compatible with the K2 motor or the K2 NTC hot end | high | — |

## 4. Unpowered PCB inspection checklist (clears B1 and B2 on paper)

Board unpowered, ESD strap, photos of both sides first. Record values in
`measurements/k2_measurements.yaml` (date, person, instrument, photo id). LQFP48 pin numbers below
follow the GD32F303Cx/STM32F103Cx pinout: **confirm against the datasheet before probing.**

| # | Check | Method | Result decides |
|---|---|---|---|
| 1 | Board identity | read silk (`CR1FN200338C15` expected) and MCU marking (GD32F303CBT6) | right revision |
| 2 | IC list | read every 8-pin IC near the connectors (transceiver candidates: SP3485, MAX3485, SN65HVD7x, TJA10xx, ADM24xx) and the regulators | **B1** |
| 3 | Connector map | count pins of every connector, note silk labels, photograph the mating side | **B2** |
| 4 | Ground pins | continuity from each connector pin to the large GND pour | **B2** |
| 5 | Supply input | continuity from connector pins to the input of the main regulator; note any fuse/TVS/diode; read regulator part number and its max input voltage | **B2** (expected 24 V, R) |
| 6 | **Host link** | continuity from MCU **pin 12 (PA2, TX)** and **pin 13 (PA3, RX)** to a connector pin, directly or through a series resistor → **3.3 V TTL**; or to a transceiver IC → RS-485/422 (then find A/B pins and any termination resistor) | **B1** |
| 7 | Motor connector | continuity from pins 41 (PB5 STEP), 40 (PB4 DIR), 20 (PB2 EN), 25 (PB12 FAULT), 21/22 (PB10/PB11 motor UART) to the motor connector; supply pins of that connector | B3 prep |
| 8 | Heater | pin 45 (PB8) → MOSFET gate; MOSFET drain → hotend connector pin; gate pull-down present? (heater state during reset/bootloader) | safety |
| 9 | Thermistor pull-up | resistance between the PA0 (pin 10) net and 3.3 V, hot end unplugged; expect 4.7 kΩ | sensing |
| 10 | Fans | pins 43 (PB7), 19 (PB1), 28 (PB15), 42 (PB6) → MOSFETs → connector pins | wiring |
| 11 | Shorts | supply pins ↔ GND > 10 kΩ, both polarities | go / no-go for power |

**B1 is closed** when item 6 gives a definite path. **B2 is closed** when items 3–5 give a pin map
that a second person has reviewed against the photos. Only then buy the adapter and connectors.
Full list (hot end, motor, powered checks P1–P3): `measurement_checklist.md`.

## 5. Prepared commands for the Klipper communication tests

Hardware-free regression (any PC, from `k2_integration/`):
```bash
tools/fetch_sources.sh                 # clones Creality + upstream Klipper (pinned), Arm GCC 9-2019-q4,
                                       # venv, rebuilds the nozzle firmware, extracts dictionaries (~400 MB)
tests/run_batch_tests.sh               # expect 4 x PASS, 9044 steps each
tests/run_negative_controls.sh         # expect 3 x "OK (failed as expected)"
tests/run_sync_profile_test.sh         # expect junctions_below_90pct: 11 (A) and 0 (B)
```

Host installation for the bench PC (user space, no sudo, nothing started):
```bash
tools/setup_klipper_host.sh ~/k2_klipper      # upstream Klipper e6c3e65 + venv + config copy
sudo usermod -aG dialout $USER                # by an administrator, then log out/in
ls -l /dev/serial/by-id/                      # note the adapter path
```

**Stage 4a, first contact: only after B1/B2, lab approval, heater and motor unplugged, 24 V at
150 mA limit.** Klipper's low-level console identifies the MCU and lets you send single commands
**without configuring any pin**:
```bash
~/k2_klipper/klippy-env/bin/python ~/k2_klipper/klipper/klippy/console.py \
    -b 230400 /dev/serial/by-id/<ADAPTER>
#   expect the identify data: MCU=gd32f303xb, CLOCK_FREQ=120000000, version 1.1.0.48-293-g493f9a0f...
#   then type:  get_uptime      get_config      (read-only; do NOT send config_*/set_* commands)
```
Pass = identify succeeds and the MCU answers. No answer: power off, check TX/RX swap, level, baud,
GND.

**Stage 4b, full Klipper start (still heater and motor unplugged):**
```bash
cd ~/k2_klipper/printer_data/config
cp variants/hotend_k2_k2pro_100k.cfg hotend_variant.cfg   # OR hotend_k2plus_260k.cfg, from measurement T1
sed -i 's#^serial: .*#serial: /dev/serial/by-id/<ADAPTER>#' k2_toolhead_standalone.cfg
~/k2_klipper/klippy-env/bin/python ~/k2_klipper/klipper/klippy/klippy.py printer.cfg \
    -l ~/k2_klipper/printer_data/logs/klippy.log -a ~/k2_klipper/printer_data/comms/klippy.sock
# second terminal: query the running host through its API socket
~/k2_klipper/klippy-env/bin/python ~/k2_klipper/klipper/scripts/whconsole.py \
    ~/k2_klipper/printer_data/comms/klippy.sock
#   {"id": 1, "method": "info"}
#   {"id": 2, "method": "objects/query", "params": {"objects": {"extruder": null, "filament_switch_sensor toolhead_filament": null}}}
```
Pass: `klippy.log` shows `Loaded MCU 'mcu' 111 commands (1.1.0.48-293-g493f9a0f…)` and state `ready`
(this clears most of **B4**); then `FIRMWARE_RESTART` and a power cycle must reconnect.
Then follow `bench_validation_procedure.md` stages 5 onwards. `static lint`: `python3 -I
tests/lint_config.py printer.cfg` after any config edit.

## 6. Remaining blockers and decision criteria for Plan A

> **Superseded on 2026-12-12.** The "Abandon Plan A if" column and the "Abandon … switch to the Sprite Pro fallback" rule below are the criteria of 2026-12-03, kept for the record. Today each of these results **blocks the affected operations** and starts corrective actions, then the stage is repeated: see [project history](project_history.md), *What happens when a test fails*.

| Blocker | Cleared by | Abandon Plan A if |
|---|---|---|
| B1 host-link level | checklist item 6 | link only reachable through the K2 main board, or through an unidentifiable/undocumented interface |
| B2 connector pinout / supply | checklist items 3–5 | supply needs a rail we cannot provide safely, or the pin map cannot be established with confidence |
| B4 live protocol | stage 4a/4b | upstream cannot hold a connection with the stock firmware, and reflashing would need Creality's closed bootloader tool |
| B3 E-motor on step/dir | stage 6 (cold, no filament) | motor will not move without Creality's binary initialisation **and** no workaround within ~1 week (replacing the motor with a plain stepper means a different gear pinion: effectively Plan B or the Sprite fallback) |
| B5 thermal sensing / shutdown | stages 5, 8, 13 | temperature reading cannot be validated, or the heater is not reliably cut on link loss |

**Continue** while each gate passes. **Abandon** (switch to the Sprite Pro + SKR + Marlin fallback on
`feature/printing-pipeline`) at the first "abandon" condition. Maximum sunk cost at the B1/B2 gate:
≈ 30–70 EUR (board(s)) and about one week.

## 7. Plan B: SIGMA V3.1 hybrid K2 (replace only the front extrusion assembly). Preliminary

Idea: keep the SIGMA V3 structure (coupling plate, stainless bracket, already on the robot model,
TCP (−5, 11, 137.8) mm) and replace only its problematic front extrusion assembly (extruder body,
lever, 2 × 14T gears, spring) with K2 extrusion parts (front shell kit 4001020081 + K2 gearing).

| Aspect | Assessment | Status |
|---|---|---|
| Drive gear ↔ motor | the K2 idler/drive gears are driven by the **K2 motor's helical pinion** (Ø3 mm shaft, R). SIGMA's NEMA 14 has its own shaft and gear (diameter to measure). **A K2 front shell alone will most likely not mesh with the SIGMA motor.** The K2 rear housing/gear set and the K2 motor come with it | likely incompatible: measure shaft Ø, gear tooth count/helix of both |
| If the recovered K2 motor is used | mechanically consistent with the K2 front shell, but it brings the **same electronics dependency as Plan A** (K2 toolhead board, B1–B4) | Plan B then = Plan A electronics in the SIGMA frame |
| Mounting to the SIGMA bracket | the K2 front shell mounts to the K2 extruder rear housing/motor face, not to the SIGMA bracket: a new adapter is needed. No K2 CAD exists; measure first | blocked on measurement |
| Hot end | SIGMA hot end uses PT100 + MAX31865 with Arduino control; the K2 ceramic hot end uses an NTC and mounts to the K2 housing via its adapter plate. Mixing needs a matched controller (K2 board, or SKR with a 100k/260k table) | design choice |
| Filament path | K2 front shell guides filament straight into the K2 hot end; alignment to the SIGMA hot end throat is unverified | measure |
| Benefit vs Plan A | keeps a known, already-modelled structure and TCP; tilt access of SIGMA V3 was the best of the heads (23–36°) | — |

**Preliminary verdict: not a shortcut.** "Front assembly only" probably fails at the gear/motor
interface. A working hybrid needs the K2 motor (hence the K2 board and Plan A's blockers) or a
SIGMA-compatible drive gear. Decide after (a) photos and calipers of SIGMA's extruder, motor shaft
and gears and of the K2 front shell kit once received, and (b) the Plan A B1–B3 results. The front
shell kit is cheap (≈ 15 USD), so buying one for measurement alongside the toolhead board is
reasonable.

## 8. Where everything is

| What | Location |
|---|---|
| Versioned K2 work (this file, reports, config, tests, tools, BOM, results) | `/home/guerbej/Projet_3A/k2-integration-worktree/k2_integration/` on branch **`feature/k2-integration`** (local, not pushed) |
| Main report / blockers / bench procedure / checklist | `k2_integration/docs/k2_technical_investigation.md`, `blockers_and_questions.md`, `bench_validation_procedure.md`, `measurement_checklist.md` |
| Standalone Klipper config + thermistor variants | `k2_integration/klipper_config/` |
| Tests | `k2_integration/tests/` (`run_batch_tests.sh`, `run_negative_controls.sh`, `run_sync_profile_test.sh`, `lint_config.py`, `check_step_total.py`) |
| Tools | `k2_integration/tools/` (`fetch_sources.sh`, `setup_klipper_host.sh`, `extract_klipper_dict.py`, `make_sync_gcode.py`, `step_velocity_profile.py`) |
| Firmware dictionaries (stock + rebuilt), SHA-256 inventories | `k2_integration/analysis/` |
| Results (batch, negative controls, sync profile) | `k2_integration/results/` |
| K2 placeholder head + simulation comparison | `src/printhead_catalog/config/heads/k2_native_axial.yaml`, `results/head_comparison/2026-12-03_k2_bed/` |
| Unversioned research copy with sources/builds | `/home/guerbej/Projet_3A/k2_integration_research/` (`sources/upstream/K2_Series_Klipper` @ bc0a5207, `klipper_upstream` @ e6c3e65, `build/` toolchain + venv + rebuilt firmware, `analysis/binary_strings/`). Recreate anywhere with `tools/fetch_sources.sh` |
| Sprite Pro + SKR + Marlin fallback | branch `feature/printing-pipeline` (`/home/guerbej/Projet_3A/printing-pipeline-worktree`, consolidation commit `772ee18`), maintained by Codex |
| Pre-consolidation archives | `/home/guerbej/Projet_3A/phase2-local-snapshots/` (bundle + tar.zst + SHA256SUMS) |
| SIGMA V3 original documents/CAD (internal, never commit) | `/home/guerbej/Projet_3A/robotic_3d_printing_ws/General/`, `tete/`; converted meshes `third_party/sigma_v3_cad/` |
