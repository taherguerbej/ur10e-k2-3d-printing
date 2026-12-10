# K2 printing-head component inventory (WP2)

> **Update 2026-12-10.** Extended and partly corrected by `hardware_architecture.md` (motor fan, kit contents, connectors, retail numbers).

Projet 3A -- S9 · 2026-12-03. **No K2 head has been disassembled or measured by the team yet.**
The structure below comes from Creality's configuration files (pin functions), reseller
replacement guides (which quote Creality's wiki) and part listings. Labels:
**V** verified in a named source · **R** reseller/community statement · **I** inferred · **?** unknown.

## 1. Component table

| # | Component | Manufacturer reference | Key data (label) | Team status | Needed for robotic printing? |
|---|---|---|---|---|---|
| 1 | Extrusion motor | **4004100081** "round extruder motor" | round NEMA14, closed-loop "step-servo"/FOC, 1.8°, 0.8 A, Ø3 mm shaft, 6 mm helical drive gear on the shaft (R: Spool3D, Botland, DREMC) | **Recovered (1 unit)**, condition unknown | Yes |
| 2 | Motor driver | inside the motor unit or on a small board behind it ("two ribbon cables behind the extruder motor board", R: DREMC) running firmware `mot2_002_0xx` on a RISC-V MCU (V: image header) | step/dir from the nozzle MCU, fault line to PB12, configuration UART through the nozzle MCU's transparent USART2 (V) | Presumably recovered with the motor (?) | Yes (no alternative driver for this motor) |
| 3 | Reduction / feeding gears | part of the "K2 Plus/K2 Pro/K2 Extruder Kit" (Creality store) and the "K2 Plus extrusion gear kit" (EU store) | dual-gear helical reduction (I from the "helical drive gear" on the motor); `rotation_distance 6.9` mm per motor revolution (V) | Not available | Yes |
| 4 | Extruder housing | part of the extruder kit (?) | kit contents not published on the store page (Q3) | Not available | Yes |
| 5 | Filament detection | switch on nozzle_mcu PA11 (V) | location in the head (?) | Not available | Optional (useful runout check) |
| 6 | Cutter | lever actuated by the head moving against a frame stop (I from `MOTOR_CHECK_CUT_POS`, `cut_pos_offset`, CFS switch on PB9) | — | Not available | **No** (no CFS; can stay passive or be removed) |
| 7 | Hot end | "Creality K2-series ceramic hot end" | 24 V heater (R: forum, "J3 carrying 24 volts"); heater power 70 W (50 W variant) from Creality PID comments (V, config comments only); max product temperature 350 °C K2 Plus / 300 °C K2, K2 Pro (V: printer_params) | **Recovered**, revision unknown | Yes |
| 8 | Heatsink | integral to hot end (I) | — | with hot end | Yes |
| 9 | Thermistor | NTC; ~260 kΩ @25 °C (K2 Plus table) or 98.6 kΩ @25 °C (K2 / K2 Pro table) (V: configs) | which one is ours: measure (T1) | with hot end | Yes |
| 10 | Ceramic heater | in hot end; plugs into hotend PCB J1 (R) | resistance → power at 24 V: measure (T2) | with hot end | Yes |
| 11 | Nozzle | Creality "Unicorn" K2P quick-swap nozzle | — | **Recovered kit** | Yes |
| 12 | Hotend PCB (adapter) | **2101030239** module PCBA, silk `F008-H_V13`; replacement "Hot End Adapter Plate" **4004010288** (R: forum, Creality support answer) | J1 heater 2-pin, J2 NTC 2-pin (Molex 2.0 mm 0353620250 fits), J3 8-pin to the toolhead board (R) | Not available (?) | Yes, unless we wire heater/NTC directly |
| 13 | Hotend PCB cable | Spool3D "K2 PLUS Hotend PCB Cable" (no MPN shown) | between hotend PCB and toolhead PCB (R) | Not available | Yes |
| 14 | Heatsink ("throat") fan | on nozzle_mcu PB7 (+PB1 on K2 Plus C13) (V) | voltage (?) | Not available | Yes |
| 15 | Part-cooling fan | nozzle_mcu PB15 (PWM, inverted) + enable PB6 (V) | blower type/voltage (?) | Not available | Yes for PLA |
| 16 | Toolhead PCB | **2101020285** "K2 PLUS Tool Head PCB", fits K2/K2 Pro/K2 Plus (R: Spool3D); board ID `CR1FN200338C15`, GD32F303CBT6 (V) | supply (?), host-link electrical level (?), connector pinout (?) | **Not available: to buy** | Yes (keystone of the native option) |
| 17 | Accelerometer | LIS2DW on the toolhead board, SPI PA4–PA7 (V) | — | on PCB | No (could later measure head vibration) |
| 18 | Strain gauge / probe | prtouch_v3 on K2 Plus C13 (V) | — | — | No |
| 19 | Toolhead cable loom | K2 Plus loom 3103110752 (R: owner report) | wire count and pinout (?) | Not available | **No**: we will make our own harness once the board connector is identified |
| 20 | Head structure, covers | magnetic hotend cover, screwed top cover (R: DREMC guides) | — | — | Partly (replaced by our adapter) |
| 21 | Structural interface | the head slides on the K2 gantry (I) | **no published drawing** | — | Replaced by a SIGMA-coupling adapter (WP6) |

## 2. Is the extrusion mechanism without its motor enough?

**Mechanically, probably yes. Not yet proven.** The recovered motor is the original K2 E-motor
(same part number as the replacement part), so it fits the K2 extruder gearbox by design. The
store page does not list the kit's contents (with or without motor, housing, cutter, sensor).
Before ordering, a request to Creality support or a photo of the box is needed (Q3).

**Electrically, the motor alone is not enough.** The closed-loop E-motor expects step/dir/enable
from the toolhead board's GD32, reports faults on PB12, and may need a configuration exchange on
the transparent UART (blocker B3). The toolhead board is therefore needed in options B and C as
well.

## 3. Architecture comparison

| | A. Complete original K2 head | B. K2 extrusion mechanism + recovered motor + recovered hot end | C. K2 parts + native board, rearranged for robot nozzle access |
|---|---|---|---|
| Parts to buy | full head assembly (not sold as one listing that we found) or every sub-part | extruder kit, toolhead PCB, hotend PCB + cable, 2 fans, own harness | as B + our housing/adapter |
| Mechanical risk | lowest (factory alignment) | low (motor and hot end are the original parts) | medium (new housing, new fan ducts) |
| Electrical risk | same as B (same board) | board link level and supply unverified (B1, B2) | same as B |
| Nozzle accessibility for tilted printing | poor: K2 head is a box around the hot end, built for a gantry | poor to medium | **best**, but costs design time |
| Mass / wrist load | highest (covers, cutter, gauge) | medium | lowest |
| Effort before first extrusion | lowest | low | highest |

**Recommendation: B first, then C if tilted printing needs it.** Build B on the bench (no robot)
to clear blockers B1–B3 with the least design effort. Only design C's housing once the board is
proven to run standalone. A is not worth chasing: it adds parts (covers, cutter) that a robot
does not need and that worsen nozzle access.
