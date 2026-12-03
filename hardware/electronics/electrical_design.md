# Sprite Pro + SKR Mini E3 V3.0 on the UR10e: preliminary electrical design

> **Status: preliminary paper design (Projet 3A -- S9). Nothing has been wired, energised or measured.**
> Before the first power-on, the open measurements of §7 must be made. Before any hot test, three
> conditions must also be met:
> - the safety chain of §5 is built;
> - the laboratory safety approval is given;
> - the independent over-temperature cutoff is fitted.

Companion files:
- [`wiring/sprite_pro_to_skr_mini_e3_v3.md`](wiring/sprite_pro_to_skr_mini_e3_v3.md): pin map
  (three-source cross-check), adaptations, first power-on procedure;
- [`schematic/sprite_pro_power_schematic.svg`](schematic/sprite_pro_power_schematic.svg): power and
  safety schematic, drawn from `schematic/draw_schematic.py`;
- [`analysis/`](analysis/README.md): reproducible checks (pinout extraction, thermistor table comparison);
- [`../procurement/bom.md`](../procurement/bom.md): bill of materials.

## 1. Confirmed specifications vs assumptions

Status words as in `hardware/README.md`. **Nothing here is `measured` yet.**

| Quantity | Value used | Status | Source | How it gets confirmed |
|---|---|---|---|---|
| Head supply voltage | 24 V DC (fans + share the heater + net) | cross-checked | [snolte], [7up-pcb] net HEATER_FAN_COM, [creality-manual] | — (design constraint) |
| 24-pin IDC pinout | table §2 of the wiring doc | cross-checked, 3 sources, **S1 Sprite** cable | [thest33v], [7up-pcb], [snolte] | ohmmeter on the Pro's own cable |
| Heater power | **40 W** at 24 V → R ≈ 14.4 Ω, I ≈ 1.67 A | retail listings (S1/Sprite cartridges); one seller says 50 W | [retail-heater] | measure R cold: P = 24² / R |
| Heater power, worst case for sizing | 50 W → R ≈ 11.5 Ω, I ≈ 2.08 A | assumption (upper listing) | [retail-heater] | as above |
| Heater cartridge | Ø6 mm × ≈ 73 mm, JST-XH 2-pin lead | retail listings | [retail-heater] | caliper |
| Thermistor | NTC 100 kΩ "3950" | retail listings | [retail-thermistor] | R at room temperature (≈ 100 kΩ at 25 °C); two-point check against a thermocouple |
| Marlin thermistor type | **1** (Creality's own S1 Pro config) | official config, **sensor not confirmed** | [marlin-cfg-s1pro] | see §1.1 |
| Max hot-end temperature | 300 °C kit rating; 260 °C long-term per a seller; Marlin HEATER_0_MAXTEMP 275 | manufacturer (kit) / retail | [creality-product], [retail-thermistor] | — |
| Extruder motor | 42-40 class, rated current **unknown** (Creality 42-40 parts listed at 0.8–1.0 A) | estimate | [retail-motor] | read the motor label; coil R and L |
| Motor current setting | 650 mA RMS (E0_CURRENT) | design, from [beardooks] / Marlin example | [beardooks] | motor temperature after 10 min at speed (< 70 °C on the case) |
| E-steps | 424.9 steps/mm | manufacturer | [creality-manual] | 100 mm extrusion test (cold, no filament: E count only) |
| Fans | 24 V, 2-wire, current **unknown** (assumed ≤ 0.15 A each) | assumption | — | label / measure with the bench supply |
| SKR heater MOSFET | WSF3085, HE0 = PC8, low-side; board fuse 20 A | manufacturer | [btt-repo] SCH | — |
| SKR thermistor input | TH0 = PA0, 4.7 kΩ pull-up to 3.3 V | manufacturer | [btt-repo] SCH, [marlin-pins] | — |
| UR safety output | configurable safety output "System Stop", dual channel, goes low on E-stop or safety fault; I/O 24 V supply 2 A internal | manufacturer (PolyScope 5 / X manuals) | [ur-safety-io] | on the cell: read the installation's safety I/O screen |
| UR10e repeatability | ± 0.05 mm (ISO 9283) | manufacturer | [ur10e-datasheet] | — (absolute accuracy is NOT specified, see the simulation report) |

### 1.1 Thermistor type: what a wrong choice costs

`analysis/thermistor_check.py` compares the Marlin 2.1.3 tables with beta-model sensors. Full table:
[`analysis/thermistor_check.md`](analysis/thermistor_check.md).

| real °C | sensor B 3950, Marlin type 1 shows | type 11 shows | type 13 shows |
|---|---|---|---|
| 200 | 186 | 199.5 | 184 |
| 240 | 220 | 240 | 216 |
| 260 | 236 | 260 | 230.5 |

If the sensor really is a B 3950 part, type 1 reads **about 24 °C low at 260 °C**. The hot end is then
hotter than displayed, and HEATER_0_MAXTEMP (275 °C shown) would only trip **above 300 °C real**, beyond
the kit rating (the table ends at 300 °C real = 268 °C shown). Type 11 is the matching table for a "3950" sensor.

Decision: **keep type 1 for now**, because it is Creality's own choice for this hot end and the "3950" label
comes only from resellers. Settle the type on the bench by a cold check (R at room temperature) and a
two-point comparison with a reference thermocouple at ≈ 100 °C and ≈ 200 °C (after the safety approval).
Until then, **cap print targets at 250 °C shown**: in the worst case of the table that is ≈ 278 °C real, still below
the 300 °C kit rating.

## 2. Power budget (24 V)

| Load | Nominal | Worst case used for sizing | Status |
|---|---|---|---|
| Heater cartridge | 40 W (1.67 A) | 50 W (2.08 A) | retail / assumption |
| Heatsink fan (FAN1) | ≈ 2 W | 3.6 W (0.15 A) | assumption |
| Part fan (FAN0) | ≈ 2 W | 3.6 W (0.15 A) | assumption |
| Extruder motor via TMC2209 at 650 mA RMS | ≈ 5 W from the 24 V rail | 10 W | estimate |
| SKR logic, LED, USB | ≈ 2 W | 3 W | estimate |
| **Total** | **≈ 51 W (2.1 A)** | **≈ 70 W (2.9 A)** | |

Design choices:
- **PSU: 24 V, ≥ 150 W** (e.g. Mean Well LRS-150-24, 6.5 A). That is more than 2× the worst case:
  heater inrush is not an issue (resistive), but margin keeps the supply cool in a closed cabinet and
  leaves room for a board fan or a second head.
- **F2, head fuse: 4 A time-lag (T)**, in the +24 V to the SKR after the safety relay. That is ≈ 1.4 × the
  worst-case current. It protects the cable (0.5 mm² conductors, §4), not the board, which has its own 20 A
  fuse. Re-check once R_heater is measured.
- **F1: a 10 A fuse or MCB** on the PSU output (or the PSU's own input protection on the mains side,
  as specified by the lab).
- **The UR tool-flange supply is not used.** A 40–50 W heater plus fans needs a dedicated supply, and
  the head must be switched off independently of the robot's tool I/O.

## 3. Connectors and adapters

| Interface | Head / cable side | Board / cabinet side | Part (to order) | Status |
|---|---|---|---|---|
| Head cable | 2 × 12 IDC, 2.0 mm pitch, on the Sprite adapter board; flat cable 1.3 m (kit) | breakout to discrete leads | 2 × 12 2.0 mm IDC socket (e.g. a box header for the breakout PCB, or a second IDC socket + ribbon) | pitch from [creality-manual], to check with a caliper |
| Breakout | — | screw terminals or JST-XH | either a small perfboard + terminal blocks (our design), or the Sprite breakout sold as a spare [retail-breakout] | design |
| Heater | 4 + 4 IDC contacts (§2 of the wiring doc) | SKR E0 screw terminal (2-pin) | ferrules 0.5 mm² | design |
| Thermistor | 2 IDC contacts | SKR TH0, JST-XH 2-pin | JST XHP-2 + SXH crimps | manufacturer (BTT pinout) |
| Motor | 4 IDC contacts | SKR EM, JST-XH 4-pin | XHP-4 + crimps | manufacturer (BTT pinout) |
| Fans | 2 switched returns (A8, B8) + common + | SKR FAN0 / FAN1, JST-XH 2-pin | XHP-2 + crimps | manufacturer |
| PE | 2 IDC contacts (A1, B1) | PE terminal (DIN) and adapter plate bolt | green-yellow 1 mm², ring lug | cross-checked 2 of 3 |
| Robot harness ends | M8/M12 or a multipole circular connector at the forearm, to allow head changes | same at the cabinet | e.g. a 12-pole M16 / M23 pair (choice open) | design option |
| PC link | — | USB-C/Micro-USB on the SKR | USB cable with ferrite, ≤ 3 m; an active or isolated USB extender if longer | design |

## 4. Robot harness (head to cabinet)

Constraints from the simulation (`docs/sprite_pro_integration.md`):
- the cable crosses wrist 3, wrist 2 and wrist 1;
- the trajectory planner limits **q6 to ± 180° around the routing zero** (the cable/filament window of
  the simulation), not the joint's ± 360°.

Conductors needed (11, + spares):

| Group | Conductors | Cross-section | Note |
|---|---|---|---|
| +24 V common, heater return | 2 | ≥ 0.5 mm² | 2.1 A worst case; keep the pair together |
| fan returns | 2 | ≥ 0.14 mm² | |
| motor coils | 2 twisted pairs | ≥ 0.25 mm² (0.14 mm² is enough for 0.65 A over 3 m, but drops ≈ 0.3 V) | shielded, shield to SKR GND at one end |
| thermistor | 1 twisted pair | ≥ 0.14 mm² | shielded or in its own pair, away from the motor pairs |
| PE | 1 | ≥ 0.5 mm² (green-yellow) | or bond the head through the adapter plate to the flange |

Candidates. Datasheets and torsion ratings still need checking with the supplier:
- **igus chainflex CFROBOT family**, torsion-rated robot cables, e.g. CFROBOT3, which is rated ± 180°/m
  torsion per its datasheet [igus-cfrobot].
  - A hybrid CFROBOT4.001 layout listed at a distributor is **2 × 0.5 mm² + 3 × 2 × 0.14 mm² +
    4 × 0.14 mm²**, PUR, shielded. That fits the table almost exactly: 0.5 mm² for heater and common,
    3 pairs for 2 coils and the thermistor, 4 singles for the fan returns and spares.
  - Whether that variant is still made, and its bend and torsion data: **to verify**.
  - With it, PE goes through the adapter plate and flange, plus a separate green-yellow lead.
- **Two-cable option**: a 12 × 0.5 mm² continuous-flex control cable (e.g. chainflex CF77.UL.D,
  CF5 or CF6 at RS). These are torsion-limited, so they need a cable guide on the arm.
- **Cable guide on the arm**: igus triflex R **UR10/UR10e** kit, or the fibre-rod module for UR10e
  [igus-triflex-ur]. Either one keeps the bundle (head cable + PTFE filament tube) on a defined path and
  limits torsion at wrist 3.
- **The kit's flat ribbon is NOT a robot harness**: use it only between the head and a breakout fixed
  on the adapter plate or the forearm.

Filament path: a PTFE tube (4 mm OD / 2 mm ID for 1.75 mm filament) from a spool holder on the base or
upper arm, in the same guide. Its minimum bend radius (≈ 50 mm or more, a design assumption) also limits
wrist motion; the simulation's q6 window covers it.

## 5. Protection and safety architecture

Principle: **the robot stopping must also stop the heat**, and **the heat must be stopped by a path
that does not depend on Marlin**. Three independent layers, plus the cell's own protection:

| Layer | What | Trips on | Removes | Independence |
|---|---|---|---|---|
| L0 firmware | Marlin THERMAL_PROTECTION_HOTEND (runaway), MIN/MAXTEMP, HOTEND_IDLE_TIMEOUT, watchdog | sensor fault, no heating response, over-temperature, idle | heater PWM (MOSFET) | none: same MCU, same sensor, same MOSFET |
| L1 host | `sprite_diag.py` / ROS node supervision: aborts on anomalies (tested against the mock: runaway, open thermistor, no rise) | plausibility, operator Ctrl-C | M104 S0, then M112 | different computer, same sensor |
| L2 over-temperature cutoff | **independent sensor + independent switch in HEAT−**, latching, manual reset | over-temperature of the block (or heat-sink zone, see below) | heater only (fans keep cooling) | own sensor, own switching element |
| L3 safety relay K1 | dual-channel safety relay module (force-guided contacts, monitored) cutting **+24 V of the head**, driven by the UR **System Stop** safety output in series with the cell E-stop | robot E-stop, protective stop chain, safety fault, cell E-stop | everything on the head: heater, fans, motor | UR safety controller + separate relay |
| Cell | F1 / F2 fuses, PE bonding, current-limited supply for first tests, fire-safe surface, operator present for hot tests | short, earth fault | — | — |

Notes on L2, the "independent heater cutoff" required by the task:
- Thermal fuses for a hot end are hard to source. A fuse on the **heater block** must survive normal
  printing (up to 250–260 °C), and few parts are rated that high: 240 °C appears as a typical upper
  catalogue value. Below that, it would blow in service [duet-fire], [reprap-safety].
- **Option L2a (preferred): an electronic over-temperature limiter**, a DIN-rail unit with its own type-K
  thermocouple clamped on the heater block. It is set ≈ 20 °C above the maximum print temperature, its
  output contact sits in HEAT−, and it latches with manual reset. A certified safety-temperature-limiter
  class device is preferred if the lab requires it.
- **Option L2b: a thermal fuse on the heat-sink side.** The heat-sink normally stays far colder, and a
  commercial hot end is reported with a 98 °C fuse there [duet-fire]. It detects "heatsink fan failed or
  runaway that heats the cold end", not every runaway of the block. It is cheap: fit it in addition, not
  instead.
- The wiring doc and the schematic keep the cutoff **in HEAT− only**. Putting it in the +24 V common
  would also stop the heatsink fan, and the cold end would then overheat.

Notes on L3:
- The UR's own E-stop stops the arm; **it does not cut an external heater**. K1 is what does.
- Use a **safety relay module** that accepts the UR's dual-channel, OSSD-pulsed output (configure the
  output in Installation → Safety → I/O, PolyScope 5, or the PolyScope X equivalent [ur-safety-io]). A
  plain relay would not be monitored.
- Wire K1's feedback contact into a UR safety input only if the lab's risk assessment asks for it.
  Restart after a trip: re-arm K1, then Marlin needs `M999` or a reset, because the board loses power.
- The required performance level comes from the lab's risk assessment, not from this document.

Remaining risks to document in the lab's risk assessment:
- hot surfaces, at the nozzle and the block (up to 300 °C);
- molten plastic;
- hot-end contact during hand-guiding (freedrive);
- fumes (ventilation);
- the cable pulled out of the head during a wrist singularity flip. The trajectory checker rejects such
  flips, but a mechanical strain relief is still required.

## 6. What the firmware already enforces (built, not flashed)

From `hardware/firmware/marlin/config/sprite_pro_standalone.yaml`:
- thermal protection on the hot end;
- EMERGENCY_PARSER, so M112 acts immediately even if the queue is full;
- HEATER_0_MAXTEMP 275;
- HOTEND_IDLE_TIMEOUT;
- the bed heater disabled entirely (TEMP_SENSOR_BED 0);
- TMC driver monitoring.

## 7. Open measurements (all cold, supply disconnected unless stated)

1. R between the +24 V common and HEAT− at room temperature → heater power. Then confirm F2 and the cable.
2. R of the thermistor at room temperature (≈ 100 kΩ expected).
3. Coil resistances: {A2,B2} and {A3,B3} a few Ω each; no continuity between the coils.
4. Fan currents, with the bench supply limited to 0.3 A, the heater lead disconnected.
5. Motor label (rated current) → adjust E0_CURRENT.
6. Insulation, heater to block: > 1 MΩ at 500 V if a megohmmeter is available. Continuity, chassis
   (A1/B1) to block.
7. The Sprite Pro's own cable: confirm the S1 pinout pin by pin (§2 of the wiring doc).
