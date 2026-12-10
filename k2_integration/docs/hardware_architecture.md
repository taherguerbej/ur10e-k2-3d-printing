# WP1: complete K2 toolhead hardware architecture and inventory

Projet 3A -- S9 · 2026-12-10 · extends `component_inventory.md` (2026-12-03). **No part has been
opened, measured or powered by us.** Evidence labels: **V** = Creality file, firmware or official
page · **P** = read on a product photo · **R** = reseller or community statement · **I** = our
inference · **?** = unknown.

## 1. Diagram

![Full hardware architecture](diagrams/hardware_architecture_full.png)

Source: `diagrams/hardware_architecture_full.dot`. Solid lines have a named source. Dashed lines are
inferred or have an unmeasured pinout. Green = recovered, orange = extrusion kit, yellow = small parts
that are easy to forget.

## 2. How the original head works

1. The K2 main board sends 24 V and a serial link down one cable to **J4** of the toolhead board (I).
2. The toolhead board has its own microcontroller running Klipper firmware. It switches the heater,
   reads the thermistor and sensors, drives the fans, and sends step/direction/enable to the motor (V).
3. The extruder motor is **not** a plain stepper. It contains its own controller, driver and encoder,
   and closes the position loop itself (V, firmware image). It reports faults on one line (PB12).
4. The motor's helical pinion drives the kit's 6.25:1 reduction and dual gears (R). Cross-check:
   Creality's `rotation_distance` of 6.9 mm per motor turn × 6.25 gives 43.1 mm per drive-gear turn,
   an effective diameter of 13.7 mm. This is plausible for a drive gear, so both numbers fit (I).
5. The hotend does not plug into the toolhead board directly. A small **adapter PCB** collects heater
   and thermistor, and an 8-wire cable goes from it to **J3** (R; the 8-pin J3 is confirmed by P).
6. Three fans: heatbreak, motor and part cooling. The **motor has its own fan**, which our first
   inventory missed (V, Creality parts list).

## 3. Inventory

| # | Component | Reference | What is known | Status | Needed on the robot |
|---|---|---|---|---|---|
| 1 | Closed-loop motor | 4004100081 | 1.8°, about 0.8 A, Ø3 mm shaft (R); own RISC-V controller, encoder of 32,768 counts/turn, 24.0 V default supply (V, firmware) | **recovered**, condition ? | yes |
| 2 | Motor cable(s) | none found | two ribbon cables behind the motor board (R, quoting Creality); sold separately by DREMC | ? check what came with the motor | yes |
| 3 | Extrusion kit without motor | 4001020083 | 6.25:1, dual gears, built-in filament break sensor; K2, K2 Pro, K2 Plus (V, store). 47 × 40 × 23.5 mm (R) | to buy | yes |
| 4 | Gear kit | 4004120025 | gears only | **do not buy**: duplicates #3 | no |
| 5 | Filament sensor | inside #3 | read on PA11 through J1 (V pin, P connector) | with kit | useful |
| 6 | Cutter and cutter sensor | J16 | PB9 (V). No cutter in the kit according to one seller (R) | not needed | no |
| 7 | Front cover | 4001020081 | €12.99 spare | ask whether #3 includes it | ? |
| 8 | Ceramic hotend | 4001030145 (K2 Plus) | heater + NTC + heatsink, 105 × 43 × 33 mm, 65 g listed (V) | **recovered**, variant ? | yes |
| 9 | Heater | in #8 | 24 V (R), 50 or 70 W (V, config comments) | measure: 11.5 or 8.2 Ω | yes |
| 10 | Thermistor | in #8 | about 99 or 260 kΩ at 25 °C (V, configs) | measure | yes |
| 11 | Nozzle | Unicorn, 4008030074 (0.4) | quick swap | **recovered** | yes |
| 12 | Hotend adapter PCB | 2101030239 / 4004010288, silk F008-H_V13 | heater 2-pin, NTC 2-pin, 8-pin to the board (R) | ? may be on the recovered hotend | yes |
| 13 | Hotend PCB cable | none found | 8 wires (R) | ? | yes |
| 14 | Heatbreak fan | 4004110136 | 3010, 24 V, 12,000 rpm (V size/speed, R voltage) | to buy | **yes, safety relevant** |
| 15 | Motor cooling fan | 4004110135 | 2507, 10,000 rpm (V); **5 V** (R) | to buy | optional for PLA (Creality asks for it for ABS or a hot chamber) |
| 16 | Part-cooling fan | 4004110137 | PB15 + enable PB6 (V) | to buy, later | replaced by our blower and duct: it ends about 1.4 mm above the tip |
| 17 | Toolhead board | **4002010056** = 2101020285 | see `board_revision_assessment.md` | to buy **first** | yes |
| 18 | Original loom | 3103110752 (R) | replaced by our own harness | not needed | no |
| 19 | J4 mating connector | ? | 14 contacts, 2 × 7 (P); family and pitch to measure | buy after measuring | yes |
| 20 | Strain gauge, camera, accelerometer | J15, J13, on board | not used | no | no |

## 4. Toolhead board, read from photos of the C16 revision (P)

| Silk | Function | Contacts | Pins in firmware (V) | Pinout |
|---|---|---|---|---|
| J4 | main: power and host link | 14 | PA2/PA3 through U6 (I) | **measure (B2)** |
| J3 | hotend | 8 | PB8, PA0 | measure |
| J5 "E" | motor | 8 | PB5, PB4, PB2, PB12, PB10, PB11 | measure |
| J8 FAN1, J9 FAN2 | fans | 4 each | among PB7, PB1, PB15, PB6 | measure |
| J14 FAN3 | fan | about 6 | same | measure |
| J1 FILAMENT, J16 CUT | sensors | 3 each | PA11, PB9 | measure |
| J15 SG, J13 CAMERA | strain gauge, camera | 4, about 6 | not used | leave open |

Other markings: U6 `3PEAK 3232E` (RS-232 transceiver), U4 48-pin controller with an 8 MHz crystal, Q11
`NCEP40P80K` P-channel MOSFET beside J3 (probably the heater switch, I), input capacitor 100 µF / 35 V,
test pad `24V1`, rails `8V1`, `5V1`, `5V2`, fuses F1 and F2, SWD pads, four corner holes. A 35 V input
capacitor and a `24V1` pad fit a 24 V supply. They do not say which J4 contact carries it.

## 5. Original assembly order (R, DREMC quoting Creality's guide)

Extruder fixed by three screws (two right, one left). Motor fixed by two screws (short upper left, long
lower right), set diagonally, cable to the left. Two ribbon cables plug behind the motor board, the
thicker on top. The extruder's wire plugs above the motor. PTFE tube in a push-in fitting. Magnetic
hotend cover.

## 6. Compatible or assumed?

| Pairing | Status |
|---|---|
| Motor 4004100081 ↔ kit 4001020083 | **confirmed on paper**: both listed by Creality for the K2 series; not test-fitted |
| Board ↔ motor (signals) | **confirmed in configuration files**; connector and cable not seen together |
| Board ↔ hotend | confirmed in configuration files; our hotend's variant unknown |
| Board C16 ↔ stock firmware and C15 pins | **assumption**, strong (see board assessment) |
| Motor turns without Creality's host software | **unknown**, the main risk (see motor assessment) |
| Kit includes front cover, all screws and sensor cable | unknown, ask the seller |
