# Bill of materials: Sprite Pro + SKR Mini E3 V3.0 on the UR10e (preliminary)

> Generated from `bom.csv` by `make_bom.py`. **Prices are estimates** (EUR, rounded, from 2026 retail listings where `price_basis` says so; otherwise engineering estimates). Not a purchase order: check stock, region, VAT and shipping. Items marked BLOCKED wait for verified geometry.

## Essential (16 lines, ≈ 386–1310 EUR)

| id | item | reference / example | qty | unit EUR (est.) | price basis | compatibility | uncertainty |
|---|---|---|---|---|---|---|---|
| H1 | Sprite Extruder Pro kit 300 C (direct drive + hot end + 24-pin adapter board + 1.3 m flat cable) | Creality Sprite Extruder Pro kit (Ender-3 S1 type) | 1 | 40–165 | retail listings 2026: Creality store sale USD 39.99 (list 81), AU$99-165, NZ$239, UK from GBP 141 | 24 V only; same 24-pin IDC as Ender-3 S1 (pinout cross-checked on S1 sources) | large regional price spread; check the kit ships the adapter board and flat cable; Pro pinout to confirm by ohmmeter |
| E1 | 32-bit controller board | BIGTREETECH SKR Mini E3 V3.0 (STM32G0B1RE) | 1 | 45–75 | retail 2026: BIQU USD 59.99, UK GBP 48.89, Newegg USD 80 | Marlin 2.1.3 env STM32G0B1RE_btt builds (this repo); TMC2209 UART on E | none for compatibility; price varies |
| E2 | 24 V DC power supply >= 150 W | Mean Well LRS-150-24 (24 V 6.5 A) | 1 | 15–25 | retail: RS GBP 13.57, Rapid GBP 13.16 ex VAT, Jameco USD 18.80 | 2.4x the 70 W worst-case budget | enclosure / mains wiring by the lab's electrician |
| E3 | Dual-channel safety relay module accepting UR OSSD safety outputs (force-guided contacts) | e.g. Pilz PNOZ s-series, Phoenix Contact PSR, Schmersal SRB (to select with the lab) | 1 | 100–250 | estimate (no listing checked) | driven by UR configurable safety output System Stop + cell E-stop; cuts head +24 V | the lab may already have one; model depends on the required performance level |
| E4 | Independent over-temperature limiter with own type-K thermocouple and manual reset (L2a) | DIN-rail temperature limiter + type-K probe for a 6 mm block | 1 | 40–400 | estimate: non-certified controller with alarm relay at the low end, certified safety temperature limiter at the high end | contact in HEAT- only; set ~20 C above the max print temperature | choice depends on the lab's safety requirement; probe mounting on the Sprite block to design |
| E5 | Thermal fuse on the heat-sink side (L2b) | axial thermal fuse ~100-120 C, >= 2 A at 24 V DC (e.g. Aupo / Sefuse range) | 5 | 1–3 | estimate | in HEAT- in series with L2a contact | rating and mounting point to choose after measuring heat-sink temperature in normal operation |
| E6 | Head fuse F2 4 A time-lag + inline/DIN fuse holder | 5x20 mm T4A + holder | 1 | 5–12 | estimate | 1.4x worst-case head current | re-check after measuring R_heater |
| E7 | Supply protection F1 10 A (MCB or fuse) on the PSU output | DIN MCB C10 DC-rated or fuse holder | 1 | 10–25 | estimate |  | mains-side protection per the lab |
| E8 | Small DIN-rail enclosure for PSU / relay / SKR / breakout | IP54 box + DIN rail + glands | 1 | 30–70 | estimate |  |  |
| E9 | IDC breakout: 2x12 2.0 mm box header + perfboard + PCB terminal blocks | 2x12 2.0 mm shrouded header + 5.08 mm terminals | 1 | 8–20 | estimate | pitch 2.0 mm per Creality manual | check pitch with a caliper before ordering |
| E10 | JST-XH housings (2/4-pin) + crimps + ferrules 0.5 mm2 | JST XHP-2 / XHP-4 + SXH-001T-P0.6 + ferrules | 1 | 10–20 | estimate | SKR TH0 / EM / FAN headers are JST-XH | crimp tool assumed available in the lab |
| E11 | Torsion-rated robot cable, head breakout to cabinet, ~3.5 m | igus chainflex CFROBOT hybrid (listed CFROBOT4.001: 2x0.5 + 3x2x0.14 + 4x0.14 mm2) or 12x0.5 mm2 CF77.UL.D | 3.5 | 15–40 | estimate per metre, quote needed | see electrical_design.md section 4 | variant availability, torsion and bend data to confirm with igus |
| E12 | PE lead green-yellow 1 mm2 + ring lugs |  | 1 | 3–8 | estimate | head chassis IDC A1/B1 + adapter plate to flange PE |  |
| E13 | PTFE tube 4/2 mm (1.75 mm filament) 3 m + push-fit couplers |  | 1 | 8–15 | estimate | Sprite Pro inlet accepts a 4 mm PTFE coupler (to confirm on the part) | min bend radius limits wrist motion |
| E14 | USB cable for the SKR (connector type to check on the board) | shielded with ferrite <= 3 m | 1 | 5–10 | estimate |  | longer runs: active / isolated USB |
| E15 | Adapter plate (configuration A) + screws: BLOCKED until the Sprite back-face geometry is verified | Al 6061 plate, school workshop; M3 / M4 / M6 ISO 4762 set | 1 | 10–60 | estimate | reuses the SIGMA V3 coupling plate on the UR flange | placeholder hole pattern: NOT released for manufacture |

## Optional (9 lines, ≈ 398–925 EUR)

| id | item | reference / example | qty | unit EUR (est.) | price basis | compatibility | uncertainty |
|---|---|---|---|---|---|---|---|
| O1 | Arm cable guide for UR10/UR10e | igus triflex R UR10/UR10e kit or UR10e fibre-rod module | 1 | 300–700 | estimate, quote needed | defined cable + PTFE path, limits torsion at wrist 3 | kit contents differ between documents |
| O2 | Circular connector pair at the forearm (quick head change) | 12-pole M16 or M23 pair | 1 | 30–80 | estimate |  |  |
| O3 | Spare heater cartridge 24 V 40 W (S1 / Sprite type) |  | 1 | 8–15 | retail listings | 6 mm x ~73 mm | 40 vs 50 W listings |
| O4 | Spare NTC 100k thermistor (Sprite type) |  | 1 | 5–10 | retail listings |  |  |
| O5 | Spare Sprite adapter (breakout) board |  | 1 | 10–20 | retail listings |  |  |
| O6 | Spare 24 V fans (4010 heatsink / blower) |  | 2 | 5–10 | estimate | 24 V mandatory (shared + net) |  |
| O7 | USB isolator (galvanic) | ADuM4160-based module | 1 | 15–40 | estimate | breaks ground loops between robot cabinet and PC | full-speed USB only (enough for 115200 baud CDC) |
| O8 | Reference type-K thermometer for the thermistor two-point check |  | 1 | 20–40 | estimate |  | lab may have one |
| O9 | Megohmmeter access (heater insulation check) | lab equipment | 1 | 0–0 | lab |  |  |

The spread of the essential total comes mostly from E4 (non-certified vs certified temperature limiter) and H1 (regional price of the Sprite kit).
