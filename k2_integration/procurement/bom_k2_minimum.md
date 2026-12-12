# Candidate BOM: minimum standalone K2 printing head (WP9)

> **Update 2026-12-10.** Priorities, prices and the adapter type are replaced by `purchasing_list_plan_a.md`. **2026-12-12:** the Sprite Pro column below is the comparison of 2026-12-03; Plan C is frozen and no longer a fallback (see `../docs/project_history.md`).

Projet 3A -- S9 · 2026-12-03 · source: `bom_k2_minimum.csv`. **Not a purchase order.** Prices
are estimates in EUR. Reseller prices were seen on 2026-12-03 in CAD/USD and converted roughly.
Check EU availability, VAT and shipping. Shared lines reuse the Sprite Pro BOM
(`hardware/procurement/bom.csv` on `feature/printing-pipeline`) and are bought once whichever
head is chosen.

## 1. Already available (recovered)

| id | item | note |
|---|---|---|
| K0 | E-motor 4004100081 (closed loop) | condition to check (checklist M3) |
| K0b | K2-series ceramic hot end | revision decided by thermistor measurement T1 |
| K0c | Unicorn K2P nozzles | — |
| K0d | SIGMA V3 coupling plate, fasteners | axial mount reuse |

## 2. Mandatory, K2-specific (≈ 143–390 EUR)

| id | item | reference | qty | EUR | basis | when to order |
|---|---|---|---|---|---|---|
| K1 | Toolhead PCB | Creality **2101020285** | 1 (2 recommended) | 18–40 | Spool3D CAD 29.00 | **now**: needed for the unpowered checks that clear B1/B2 |
| K2 | Extruder kit | "K2 Plus/K2 Pro/K2 Extruder Kit" | 1 | 30–45 | Creality USD 36.51 | after Creality confirms the contents (Q3) |
| K3 | Hotend adapter PCB | 2101030239 / 4004010288 | 1 | 6–20 | Spool3D CAD 9.00 | only if missing on the recovered hot end |
| K4 | Hotend PCB cable | — | 1 | 3–10 | Spool3D CAD 4.00 | with K1 |
| K5 | Heatsink fan | to identify | 1 | 5–15 | estimate | after K2 arrives |
| K6 | Part-cooling blower | to identify | 1 | 5–15 | estimate | after K2 arrives |
| K7 | ~~USB-UART 3.3 V~~ **do not buy: wrong level** | USB to RS-232 cable, see `purchasing_list_plan_a.md` | – | – | – | replaced 2026-12-10 |
| K8 | Board-side connectors + crimps | from photos | 1 set | 5–20 | estimate | after E1 |
| K9 | Head harness 3.5 m, torsion-rated | igus CFROBOT hybrid | 3.5 m | 52–140 | as Sprite E11 | after the pin map |
| S8 | K2 adapter plate | Al 6061 | 1 | 10–60 | estimate | **BLOCKED**: geometry unmeasured |

## 3. Mandatory, shared with the Sprite design (≈ 216–820 EUR)

24 V PSU (S1), safety relay for the UR safety outputs (S2), independent over-temperature limiter
(S3), thermal fuses (S4), fuses (S5), enclosure (S6), PE lead + PTFE (S7). The spread comes from
S2/S3 (certified or non-certified devices, chosen with the lab).

## 4. Optional (≈ 329–770 EUR)

Second toolhead PCB (O1), spare hotend PCB + Molex 2.0 mm headers (O2), logic analyser (O3),
UR10e cable guide (O4).

## 5. Comparison with Sprite Pro + SKR Mini E3 V3 + Marlin

| | Native K2 (this BOM) | Sprite Pro + SKR + Marlin (fallback) |
|---|---|---|
| Head + controller specific cost | ≈ 143–390 EUR (K1–K9, S8) | ≈ 171–490 EUR (H1, E1, E9–E11, E14, E15) |
| Shared safety/power | same | same |
| Parts already owned | motor, hot end, nozzles | none of the head |
| Firmware | factory firmware kept; Klipper host from source | Marlin compiled from source (done) |
| Open-source coverage | host 100 % open (upstream); nozzle firmware source published; **E-motor firmware closed** | 100 % open |
| Documentation | **no official pinout, no schematic, no wiring diagram** | vendor schematics and pinouts published |
| Integration risk | **high until B1–B3 are cleared**, then low | low (only the Sprite mounting holes unverified) |
| Extrusion sync | Klipper virtual-axis method, tested hardware-free | Marlin: to evaluate (same E-only junction issue expected) |
| Weight / compactness | compact closed-loop extruder (to measure) | Sprite Pro ≈ known |

Cost does not decide between the two. Evidence and risk do.
