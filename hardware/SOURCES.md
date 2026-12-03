# Hardware sources: Sprite Pro + SKR Mini E3 V3.0 integration

Every external resource used, or looked for, in the Sprite Pro integration. The ids in brackets are
the ones cited in `mechanical/sprite_pro/sprite_pro_params.yaml` and in the docs.

Run `./scripts/fetch_hardware_resources.sh` to download the files marked *fetched*. Each lands in an
`original/` or `original_cad/` folder, and both are gitignored: these files belong to their authors and
are **not redistributed** with this repository. The script pins every file to a commit or URL. Their
sha256 go into `hardware/SOURCES.lock` (committed), so a later download can be compared.
Retrieved on 2026-12-03.

**Verification status**
- **official**: published by the manufacturer.
- **community**: a third party's work, consistent with other sources but not checked on our parts.
- **cross-checked**: two or more independent sources agree.
- **unverified**: one source only.
- **not retrieved**: we could not get the file (reason given).

None of these was checked against the physical parts: **we have not measured or tested any hardware.**

## Creality Sprite Extruder Pro (direct drive, 300 °C)

| id | resource | URL / version | licence | status | used for |
|---|---|---|---|---|---|
| creality-manual | *Sprite Extruder Pro Kit User Manual* V1.0 (PDF) | `https://cdn.creality.com/ow/official/3b0ebb15-f9d3-4d9a-8bc3-7b1877c608a4.pdf` (fetched; sha256 in SOURCES.lock) | © Creality, not redistributable | official | kit contents (adapter board, backplate kit, 5 × M3×6, 0.4 mm nozzle, 1.3 m flat cable), mounting with 4 × M3×6, E-steps 424.9, retraction < 3 mm, heater-connector polarity note |
| creality-product | Store page "Sprite Extruder Pro (300 °C)" | `https://store.creality.com/products/sprite-extruder-pro-300-printing` | © Creality | official, partial: the page's parameter table is rendered by JavaScript and never loaded for us | 300 °C max, all-metal, direct drive |
| x86-39 | `x86-39/3d_printer_configs_ender3`: `creality_sprite_pro_40mm_fan_duct.scad`, `creality_sprite_pro_bltouch_raiser.scad` | GitHub @ `93d64af2` (fetched) | Unlicense (public domain) | community | body footprint 54 × 50.5 mm (duct base plate modelled on a real Sprite Pro) |
| all3dp-sprite | All3DP, "Creality Sprite extruder: deep dive" | `https://all3dp.com/4/creality-sprite-extruder-ender-3-s1-deep-dive/` | © All3DP | unverified: HTTP 403 for automated access, figure taken from the search-result excerpt | mass 334 g (retailers quote 288–397 g) |
| marlin-cfg-s1pro | Marlin `Configurations` 2.1.3, `Creality/Ender-3 S1 Pro/Configuration.h` (the printer the Sprite Pro ships with) | GitHub `MarlinFirmware/Configurations` @ `a5862686` (fetched) | GPL-3.0 | official Marlin example | TEMP_SENSOR_0 = 1, HEATER_0_MAXTEMP 300, E 424.9 steps/mm, probe offset (−31.8, −40.5) used to sanity-check the nozzle position |
| grabcad-sprite | GrabCAD "Creality Sprite Extruder (work in progress)" (STEP) | `https://grabcad.com/library/creality-sprite-extruder-work-in-progress-1` | GrabCAD terms (download needs an account) | **not retrieved**: needs a login | would give the back-face hole pattern and nozzle position. **Download by hand** into `mechanical/sprite_pro/original_cad/` and compare with the params file |
| printables-mounts | Printables Sprite / S1 parts (fan ducts, ADXL mount, filter…), e.g. models 285288, 313949, 388629 | `https://printables.com/model/...` | various | **not retrieved**: 403 for automated access; the API call was refused | possible second source for the hole pattern |
| manuals-plus | manuals.plus copies of the Sprite manuals | `https://manuals.plus/...` | — | **not retrieved** (403) | duplicate of creality-manual |

**Not found anywhere public:**
- a manufacturer STEP or dimensioned drawing of the Sprite Pro;
- the back-face mounting-hole pattern;
- the nozzle position relative to the body;
- the mass/CoG datasheet value;
- heater wattage or thermistor type from Creality.

The firmware references use TEMP_SENSOR_0 = 1 (EPCOS 100k) for the Sprite Pro. One community config
(theSt33v, "300C") uses type 13 instead. No source gives the heater power: measure the cartridge
resistance cold, then P = 24²/R.

## BIGTREETECH SKR Mini E3 V3.0

| id | resource | URL / version | licence | status | used for |
|---|---|---|---|---|---|
| btt-repo | `bigtreetech/BIGTREETECH-SKR-mini-E3`, folder `hardware/BTT SKR MINI E3 V3.0/`: PIN, SCH, SIZE, silkscreen PDFs, user manual, **STEP (17.7 MB)**; `firmware/V3.0/Klipper/SKR-mini-E3-V3.0-klipper.cfg` | GitHub @ `d7fd8220` (fetched) | **no licence file**: local reference only | official | board 103.75 × 70.25 mm, 4 mounting holes, STM32G0B1RET6, 12/24 V, TMC2209 UART, fuses (F1 20 A main, F2 1.1 A), heater/fan MOSFETs, 2 × 100k NTC inputs with 4.7 k pull-ups |
| marlin-pins | Marlin 2.1.3 `src/pins/stm32g0/pins_BTT_SKR_MINI_E3_V3_0.h` | GitHub `MarlinFirmware/Marlin` @ `1f3bcf23` (fetched) | GPL-3.0 | official Marlin | pin map: TH0 PA0, HE0 PC8, FAN0 PC6, FAN1 PC7, FAN2 PB15, E0 STEP PB3 / DIR PB4 / EN PD1, TMC UART address E0 = 3, PROBE PC14, SERVO PA1 |
| marlin-cfg-skr | Marlin `Configurations` 2.1.3, `Creality/Ender-3/BigTreeTech SKR Mini E3 3.0/Configuration(_adv).h` | GitHub @ `a5862686` (fetched) | GPL-3.0 | official Marlin example | base configuration (SERIAL_PORT 2 = TFT, SERIAL_PORT_2 −1 = USB, 115200, E0 650 mA, thermal protection 40 s / 4 °C) |

## Sprite ↔ SKR integration examples

| id | resource | URL / version | licence | status | used for |
|---|---|---|---|---|---|
| thest33v | `theSt33v/Ender-3-S1-Skr-Mini-E3V3-Edition`: README, `Firmware/LICENSE`, `Ender 3 S1 300C/Configuration.h`, two README images (Sprite cable pinout, SKR header table) | GitHub @ `c0c0993c` (fetched) | GPL-3.0 (the images are part of the repository) | community | **24-pin cable to SKR header map**, the only per-pin source we have |
| beardooks | `BearDooks/Ender3Pro_Firmware` (Ender-3 Pro + SKR Mini E3 V3 + **Sprite Pro**) | GitHub @ `00087eb7` (fetched) | GPL-3.0 | community | Marlin values for exactly our combination: TEMP_SENSOR_0 1, MAXTEMP 275, E 424.9, INVERT_E0_DIR true, fans FAN0 = part, FAN2 = Sprite heatsink |
| 7up-pcb | `kvanderlaag/7Up-Extruder-PCB` (open replacement for the Sprite's adapter board, KiCad) | GitHub @ `7b9dedf7` (fetched) | MIT | community | net names: heater and fans share the +24 V return (HEATER_FAN_COM) |
| snolte | `Snolte1001/Ender-3-S1-Toolhead-Breakout-Mainboard-side-` | GitHub @ `9df5e5bf` (fetched) | **no licence**: local reference only | community | breakout board on the mainboard side; note that the fans must be 24 V |
| creality-forum-cable | Creality forum "Pro extruder upgrade cable locations" | `https://forum.creality.com/t/pro-extruder-upgrade-cable-locations/14598` | — | lead only, not used | — |
| meca500 | MECA500 / Ender-3 head (already in this workspace, `meca500_ender3`) | see `THIRD_PARTY_NOTICES.md` | Apache-2.0 | — | comparison baseline |

## Added 2026-12-03 (next phase: CAD search, electrical design, firmware build, procurement)

| id | resource | URL / version | licence | status | used for |
|---|---|---|---|---|---|
| sefc | `marcelolcosta/SEFC`, Sprite filament cutter (STEP) | `https://github.com/marcelolcosta/SEFC` @ `369dd497` (read in a scratch dir, not committed) | GPL-3.0 | third-party model of a part that fits the real Sprite | top-face holes: 2 × Ø2.6, 48.0 mm apart (`tools/step_features.py`) |
| rewolff | `rewolff/pcb_and_touch_mount` (OpenSCAD) | `https://github.com/rewolff/pcb_and_touch_mount` (main) | **no licence**: read only | as above | top-face holes: 2 × Ø2.6, 48.3 mm apart (cross-check of [sefc]) |
| creality-s1-fw | `CrealityOfficial/Ender-3S1` | `https://github.com/CrealityOfficial/Ender-3S1` | GPL-3.0 | manufacturer, firmware only | confirms no CAD is published by Creality |
| 7up-pcb (again) | `SpritePCB.kicad_pcb`: per-pad nets of the 24-pin J1 | already fetched (see above) | MIT | open design (S1 Sprite) | three-source pinout cross-check (`electronics/analysis/pinout_crosscheck.py`) |
| snolte (again) | `ToolHeadAdapter2.sch`: per-pin nets | already fetched | no licence: read locally | community (S1) | same cross-check |
| retail-heater | heater cartridge listings for the Ender-3 S1 / Sprite: 24 V 40 W, Ø6 × ~73 mm, XH2.54 | `https://store.dremc.com.au/products/ender-3-s1-heater-cartridge`, `https://ca.robotshop.com/products/3d-printing-canada-usa-creality-ender-3-s1-hotend-heater-cartridge-40w-24v`; one seller lists 50 W: `https://www.3idea.in/spare-parts-1792/demo1.html` | — | retail, unverified | heater power 40 W (50 W worst case) |
| retail-thermistor | Sprite Pro thermistor / heater kit listings: "NTC 100K 3950", "300 C, 260 C long-term" | `https://www.desertcart.co.za/products/462715403-sprite-extruder-pro-kit-300-cartridge-heater-24v-40w-thermistor`, `https://tilga.com/prod/5516941` | — | retail, unverified | thermistor type question (`electronics/analysis/thermistor_check.md`) |
| retail-motor | Creality 42-40 stepper listing | `https://ca.robotshop.com/products/3d-printing-canada-usa-creality-official-42-40-stepper-motor` | — | retail | motor current range (0.8-1.0 A), to read on the label |
| retail-breakout | Sprite extruder breakout board (spare) | `https://store.dremc.com.au/products/sprite-extruder-breakout-board` | — | retail | BOM O5 |
| ur10e-datasheet | UR10e datasheet: repeatability ±0.05 mm (ISO 9283), joint speeds 120/180 °/s, payload 12.5 kg | `https://www.universal-robots.com/manuals/latest/en/datasheets/ur10e/` | — | manufacturer | simulation: joint-speed limits, accuracy section |
| ur-safety-io | UR manuals, control-box Safety I/O (System Stop output, OSSD, I/O 24 V 2 A) | `https://www.universal-robots.com/manuals/EN/HTML/SW5_26/Content/prod-CB5/cb_safety_i_o.htm` | — | manufacturer (check against the cell's software version) | safety relay K1 |
| igus-cfrobot | igus chainflex CFROBOT: CFROBOT3 datasheet (±180°/m torsion), CFROBOT4.001 hybrid listing | `https://www.mouser.com/datasheet/3/6018/1/EU_Data_sheet_chainflex_CFROBOT3.pdf`, `https://www.tme.eu/gb/details/cfrobot4.001/cables-for-power-chains-shielded/igus/` | — | manufacturer / distributor | robot harness candidates |
| igus-triflex-ur | igus triflex R for UR10/UR10e (kit, fibre-rod module) | `https://www.igus.ca/info/n20-newspage-ur-fibre-rod`, `https://www.igus.co.uk/contentData/wpck/pdf/global/Universal-Robots-UR10-UR10-EN.pdf` | — | manufacturer | BOM O1 |
| duet-fire | Duet3D fire-safety guidance; thermal-fuse discussions (98 °C fuse on a hot-end heatsink) | `https://docs.duet3d.com/User_manual/Overview/Fire_safety`, `https://forum.duet3d.com/post/95360` | — | community / vendor | independent cutoff options L2a/L2b |
| reprap-safety | RepRap wiki "Safety" (hot ends can exceed 600 °C in a fault) | `https://www.reprap.org/wiki/Safety` | CC BY-SA | community | hazard statement |
| meanwell-lrs | Mean Well LRS-150-24 (24 V 6.5 A) distributor listings | `https://uk.rs-online.com/web/p/switching-power-supplies/0424827`, `https://www.jameco.com/z/LRS-150-24-Mean-Well-156W-24V-6-5A-Single-Output-Switchable-Power-Supply_2257740.html` | — | distributor | BOM E2 price |
| prices-2026 | retail prices of the Sprite Pro kit and the SKR Mini E3 V3.0 (Creality store, PB Tech, PriceRunner, BIQU, Newegg) | e.g. `https://store.creality.com/au/products/sprite-extruder-pro-kit-300-printing`, `https://www.pbtech.co.nz/product/PTRCRL0206/Creality-Accessories-Sprite-Extruder-Pro-Kit-300-H`, `https://biqu.equipment/collections/all?page=15` | — | retail, region-dependent | BOM H1, E1 estimates |
| marlin-2.1.3 | Marlin firmware tag 2.1.3 | `https://github.com/MarlinFirmware/Marlin` @ `1f3bcf23` (cloned by `firmware/marlin/build_marlin.sh`, gitignored) | GPL-3.0 | upstream | compiled firmware, thermistor tables, homing guard |

## What we produced from these (our own files, committed)

| file | what it is | status |
|---|---|---|
| `mechanical/sprite_pro/sprite_pro_params.yaml` | every dimension, each tagged with its status and source | — |
| `mechanical/sprite_pro/processed_cad/sprite_pro_envelope_*.step/.stl` | **estimated envelope** of the Sprite Pro (box + hotend), built from the params | estimate, NOT manufacturer geometry |
| `mechanical/adapters/generated/*.step/.stl`, `mechanical/sprite_pro/drawings/*.svg` | SIGMA plate replica + adapters A/B | design; **not released for manufacture** |
| `electronics/wiring/sprite_pro_to_skr_mini_e3_v3.md` | wiring/compatibility table and diagram | built from the community pinout; to be verified by continuity test |
| `firmware/marlin/config/*.yaml`, `build_marlin.sh`, `apply_config.py`, `dist/` | Marlin configuration as verified overrides, reproducible build, compiled `firmware.bin` | **compiled** (bit-reproducible), not flashed |
| `firmware/marlin/tools/` | bench diagnostic CLI, Marlin mock, mock test suite | tested against the mock only |
| `electronics/electrical_design.md`, `electronics/schematic/`, `electronics/analysis/` | confirmed vs assumed specs, power budget, connectors, harness, safety architecture, schematic | preliminary paper design |
| `procurement/bom.csv`, `bom.md` | bill of materials with estimated prices | estimates, not ordered |
| `mechanical/tools/step_features.py` | STEP hole-feature extraction for integrating real geometry | tool |
