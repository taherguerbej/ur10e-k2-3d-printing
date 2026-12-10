# Physical measurement checklist: recovered and purchased K2 parts (WP5)

> **Update 2026-12-10.** The host link is expected to be RS-232: E3 and P2 are corrected below. Also expect silk CR1FN200338C16 and chip U6 `3232E`.

Projet 3A -- S9 · for the student team · 2026-12-03.

**Everything here is unpowered** (multimeter in resistance/continuity mode, calipers, camera)
unless the line says otherwise. ESD wrist strap for the boards. Record every value in
`measurements/k2_measurements.yaml` with date, name, instrument and a photo reference.
Items marked ★ unblock the native-K2 decision.

## I. Identification (photos first)

| ID | Item | How | Record |
|---|---|---|---|
| I1 ★ | Motor label | photograph every label and sticker on the recovered motor | part number (expect 4004100081), date code, revision |
| I2 ★ | Motor driver | is there a PCB on the back of the motor? Photograph both sides, read every IC marking (MCU, MOSFET driver, encoder chip, transceiver) | IC references, connector types, pin counts |
| I3 | Motor cable | connector type and pin count at each end; wire colours | — |
| I4 | Hot end | labels, PCB silk (expect `F008-H_V13`), connector J1/J2/J3 types | silk text, photos |
| I5 | Nozzle kit | Unicorn K2P: nozzle size engraved, thread/clip type | sizes available |
| I6 ★ | Toolhead PCB (once bought) | both sides at high resolution; read every IC (GD32F303CBT6 expected, regulators, MOSFETs, any 8-pin transceiver such as SP3485, MAX3485, SN65HVD…, TJA10xx) and silk text (expect `CR1FN200338C16`) | photos + IC list |

## E. Electrical (unpowered)

| ID | Item | How | Expected / decision |
|---|---|---|---|
| E1 ★ | Toolhead board connectors | count pins of every connector, note silk labels (J1…, "24V", "GND", "TX", "RX", "A", "B"…) | pin map draft |
| E2 ★ | Ground and supply pins | continuity from each connector pin to the large ground pour / to the input of the main regulator | which pins are GND, which are VIN |
| E3 ★ | **Host-link level (blocker B1)** | continuity from MCU pins **PA2 (pin 12 of LQFP48)** and **PA3 (pin 13)** to the connector, directly or through a series resistor (TTL), or to a transceiver IC (RS-485/422) | **expected: through U6 (3232E, RS-232)** ⇒ USB to RS-232 adapter; direct to the MCU ⇒ TTL, stop and review |
| E4 | E-motor link | continuity from PB5 (STEP, pin 41), PB4 (DIR, pin 40), PB2 (EN, pin 20), PB12 (STALL, pin 25), PB10/PB11 (USART2, pins 21/22) to the motor connector | motor connector pin map |
| E5 | Heater switch | trace PB8 (pin 45) to a MOSFET gate; MOSFET drain to the heater pin of the hotend connector | heater output pin |
| E6 | Fan outputs | trace PB7 (pin 43), PB1 (pin 19), PB15 (pin 28), PB6 (pin 42) to MOSFETs and connector pins | fan pin map |
| E7 ★ | Thermistor pull-up | resistance from the PA0 (pin 10) net to the 3.3 V rail, hot end unplugged | 4.7 kΩ expected (config assumes it) |
| E8 | Input protection | fuse, TVS or reverse-polarity diode near the supply input? | design input |
| E9 | Insulation | supply pins to ground: no short (> 10 kΩ), any orientation | go / no-go |

LQFP48 pin numbers are from the GD32F303Cx datasheet pinout (same as the STM32F103Cx). Check
them against the datasheet before probing.

## T. Hot end (unpowered)

| ID | Item | How | Decision |
|---|---|---|---|
| T1 ★ | Thermistor at room temperature | ohmmeter across the NTC pins (J2), note room temperature | ~90–110 kΩ → `variants/hotend_k2_k2pro_100k.cfg`; ~230–290 kΩ → `variants/hotend_k2plus_260k.cfg`; anything else → stop |
| T2 ★ | Heater resistance | ohmmeter across the heater (J1) | P = 24²/R. 8.2 Ω ≈ 70 W, 11.5 Ω ≈ 50 W. Below 7 Ω → stop (more than 80 W) |
| T3 | Heater insulation | heater pins to the metal body > 1 MΩ | go / no-go |
| T4 | Geometry | calipers: overall length, heatsink Ø/width, mounting holes and their spacing, nozzle tip to mounting face | head model (WP6), status "measured" |
| T5 | Mass | scale | head mass budget |

## M. Motor (unpowered)

| ID | Item | How | Decision |
|---|---|---|---|
| M1 | Phase resistance | only if the motor windings are directly accessible (no driver PCB in between) | expected few Ω |
| M2 | Shaft and gear | shaft Ø (3 mm expected), gear OD, tooth count, helical direction | gearbox compatibility |
| M3 | Free rotation | turn the shaft by hand, unplugged: smooth, no grinding | go / no-go |
| M4 | Mounting | screw pattern, pilot diameter, body Ø and length | head model |
| M5 | Mass | scale | — |

## P. Powered checks (only after I, E and T are complete and the lab approves; see bench procedure stage 3)

| ID | Item | Limit |
|---|---|---|
| P1 | Supply current of the toolhead board alone (heater and motor unplugged) | 24 V, 150 mA limit |
| P2 | Idle level on the TX pin of the board's host link (oscilloscope) | about −5 V idle ⇒ RS-232 (expected); +3.3 V ⇒ TTL, stop and review |
| P3 | 3.3 V rail present | multimeter |
