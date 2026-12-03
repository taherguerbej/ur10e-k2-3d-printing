# Sprite Extruder Pro → BTT SKR Mini E3 V3.0: wiring and compatibility (proposal)

> **Status: paper design. Nothing has been wired, energised or measured.**
> Every line marked ⚠ must be checked by a **continuity / resistance test with the supply disconnected**
> before the first power-on. Hot testing needs three things first:
> - an **independent heater cutoff**;
> - **appropriate electrical protection** (fuse, E-stop on the 24 V);
> - **laboratory safety approval**.
>
> See the safety section below.

Sources are listed in [`hardware/SOURCES.md`](../../SOURCES.md):
- **[thest33v]** is the only per-pin map of the Sprite kit cable (a community image);
- **[marlin-pins]** and **[btt-repo]** cover the board;
- **[7up-pcb]** and **[snolte]** cover the shared 24 V net;
- **[beardooks]** is the firmware for this exact pair.

Diagram: [`sprite_pro_to_skr_mini_e3_v3.svg`](sprite_pro_to_skr_mini_e3_v3.svg), generated from the `.dot` file next to it.

## 1. Compatibility

| Item | Sprite Pro kit | SKR Mini E3 V3.0 | Compatible? | Status |
|---|---|---|---|---|
| Supply voltage | 24 V parts: heater, fans. Its 24 V fans are mandatory because they share + with the heater [snolte] | 12–24 V DC input. Fans and heaters are switched low-side, + = VIN [btt-repo SCH] | yes, **at 24 V only** | cross-checked: snolte, 7up-pcb, BTT SCH |
| Heater | cartridge, power **unknown** | E0: MOSFET WSF3085 (HE0 = PC8). F1 20 A is the board's main fuse, not a heater fuse | yes | ⚠ measure R cold (P = 24²/R); expected tens of watts |
| Thermistor | 100k NTC. Marlin type 1 per [marlin-cfg-s1pro] and [beardooks]; [thest33v] "300C" uses 13 | TH0 (PA0), 4.7 kΩ pull-up | yes | ⚠ type 1 vs 13: check R at room temperature (≈ 100 kΩ at 25 °C) and the hot-end datasheet if found |
| Extruder motor | NEMA 17 class (42 mm), rated current **unknown**; E-steps 424.9 [creality-manual] | EM: TMC2209 UART (E0 address 3, Rsense 0.11 Ω) | yes | ⚠ coil pairs by ohmmeter; start at 650 mA RMS [beardooks] and check motor temperature |
| Hotend (heatsink) fan | 24 V, 2-wire | FAN1 (PC7), PL4009, + = VIN | yes | community |
| Part-cooling fan (K-FAN) | 24 V blower, 2-wire | FAN0 (PC6) | yes | community |
| Probe (CR-Touch lines in the cable) | 5 wires, A6 B6 A7 + GND B5 B7 | PROBE header (PC14 / PA1 / 5 V / GND) | yes, but **not used**: the robot gives Z | — |
| Head connector | **24-pin 2.0 mm IDC** on the Sprite's adapter board, plus a 1.3 m flat cable [creality-manual] | separate JST-XH / 2-pin screw terminals | **no**: needs a breakout (§3) | — |
| Communication | — | USB-C/Micro-USB CDC serial (SERIAL_PORT_2 −1), 115200 | yes, to the ROS 2 PC | official Marlin example |

## 2. Pin map (cable → SKR), cross-checked against three sources

**Three independent sources, one result.** Pin numbering: IDC pin *n* (1–24) sits in row **A** if *n* is
odd and in row **B** if *n* is even, column ⌈n/2⌉. With this rule, every pin agrees across:
- **[thest33v]**, the community pinout image (A/B rows);
- **[7up-pcb]**, `SpritePCB.kicad_pcb` (MIT): the net on each of the 24 pads of J1, extracted by script;
- **[snolte]**, `ToolHeadAdapter2.sch` (Eagle): the net on each header pin, extracted by script.

The two open designs fill in the five pins that [thest33v] marks "NC?" (column *status*).

All three sources describe the **Ender-3 S1 (Sprite)** head cable. The **Sprite Pro** kit uses the same
24-pin 2.0 mm IDC and adapter-board layout [creality-manual], but no source shows the Pro's own board.
**Ohmmeter check before power-on stays mandatory (§4).**

| IDC pins | A/B | 7Up net | Snolte net | Function | SKR header | MCU pin / Marlin | Status |
|---|---|---|---|---|---|---|---|
| 1, 2 | A1, B1 | MNT_HOLE | PE | **head chassis / protective earth** (not NC) | — → PE bus | — | cross-checked 2 of 3 (thest33v: "NC?") |
| 3, 4 | A2, B2 | MOTOR_3, MOTOR_4 | E-1B, E-1A | extruder coil 1 | EM (one coil pair) | E0 (TMC2209 UART addr 3) | cross-checked 3 of 3 |
| 5, 6 | A3, B3 | MOTOR_1, MOTOR_2 | E-2A, E-2B | extruder coil 2 | EM (other pair) | E0 | cross-checked 3 of 3 |
| 7, 10, 14 | A4, B5, B7 | MNT_HOLE_F | GND | signal GND (CR-Touch GND) | (PROBE GND) | — | cross-checked 2 of 3 (A4 "NC?" in thest33v) |
| 8, 9 | B4, A5 | THERM_2, THERM_1 | TEMP1, TEMP2 | hot-end thermistor | TH0 | PA0 / TEMP_SENSOR_0 | cross-checked 3 of 3 |
| 11, 12, 13 | A6, B6, A7 | CRTOUCH_2, _5, _3 | +5V, PROBE, SERVOS | CR-Touch (not used) | (PROBE) | PC14 / PA1 | cross-checked 3 of 3 |
| 15 | A8 | FAN2_1 | FAN2 | part fan (K-FAN) − | FAN0 − | PC6 / M106 P0 | cross-checked 3 of 3 |
| 16 | B8 | FAN1_1 | FAN1 | heatsink fan − | FAN1 − | PC7 / E0_AUTO_FAN_PIN | cross-checked 3 of 3 |
| 17–20 | A9, B9, **A10, B10** | HEATER_2 (×4) | HEATER_GND (×4) | **heater return (HEAT−)**, 4 contacts in parallel | E0 left terminal (switched), **through the thermal cutoff** | PC8 / HEATER_0 | cross-checked 2 of 3 for A10/B10 (thest33v: "NC?") |
| 21–24 | A11, B11, A12, B12 | HEATER_FAN_COM (×4) | +24V (×4) | **+24 V common: heater + and both fans +**, 4 contacts in parallel | E0 right terminal (VIN) + FAN0 + / FAN1 + | — (VIN) | cross-checked 3 of 3 |

What the cross-check changes compared with the first version of this table:
- **Heater current uses 4 + 4 contacts**, not 2 + 2. A10 and B10 are heater return, A12 and B12 are the
  +24 V common. Connect **all four of each group** together on the breakout. At 40–50 W the heater draws
  1.7–2.1 A (§5); spread over four 2.0 mm IDC contacts and 28 AWG ribbon conductors, that is ≈ 0.5 A each.
  Through only two, it would be about 1 A each, near the usual limit of a ribbon conductor.
- **A4 is GND** and **A1/B1 are the chassis (PE) of the head**. Snolte routes A1/B1 to a PE terminal and a
  mounting hole. On the robot, bond them to the **robot-flange / cell PE**, through the adapter plate and a
  green-yellow lead, as one more measure against a heater-to-block insulation fault.
- **Coil pairs**: {A2, B2} and {A3, B3}. Both open designs agree; check with an ohmmeter (a few Ω per coil).

Notes:
- The source image also shows two individual breakout leads (a FAN+ and a HEAT lead) crossed out in
  red. It does not say why. This is one more reason to build the harness from measurements.
- [beardooks] uses FAN0 = part fan, FAN1 = controller fan and **FAN2** = Sprite heatsink fan.
  [thest33v] and the Marlin example use FAN1 for the heatsink fan, through `E0_AUTO_FAN_PIN`. We use
  FAN1 for the heatsink fan and keep FAN2 for a board/enclosure fan.
- Extraction is reproducible: the commands are in [`../analysis/README.md`](../analysis/README.md).

## 3. Adaptations needed

1. **Breakout from the 24-pin IDC to discrete leads.** Options, in order of preference:
   - (a) A 2 × 12 IDC socket with a short ribbon, terminated on a small screw-terminal board with the
     wires crimped to JST-XH. The breakout stays on the robot side, near the controller box.
   - (b) An open breakout PCB such as [snolte] (no licence: reproduce only the idea) or [7up-pcb]
     (MIT, a head-side replacement board).
   - (c) Cutting the kit cable. Avoid this: it destroys the only spare.
2. **Cable length and routing on the robot.** The kit cable is 1.3 m [creality-manual]. That is
   enough to reach a controller box on the forearm or on wrist 1. It is **not** enough to reach a box
   on the base or in the cell, which needs about 2.5–3 m on the UR10e.
   - For longer runs, use the breakout plus a **flexible, robot-rated cable**: heater pair ≥ 0.5 mm²,
     motor pairs twisted, thermistor shielded or twisted.
   - Add strain relief at the head and at every wrist crossing.
   - The flat ribbon itself is not rated for continuous flexing.
3. **Heater polarity / shared net.** On the head, heater + and both fans + are the same net
   ([7up-pcb] net HEATER_FAN_COM; [snolte]). The SKR switches the low side with + at VIN, so heater +
   and the fans' + must all go to VIN, which is the right terminal of E0. The Creality manual tells
   users to "swap the heater connector if the printer resets": this shows the wrong polarity is a
   real failure mode. **Verify by continuity before power-on.**
4. **Independent heater cutoff in HEAT−** (diagram): a thermal fuse or normally-closed bimetal switch
   on the heater block, in series with the heater return only.
   - Putting it in HEAT+ would also cut the heatsink fan. Heat would then creep up into the cold end
     while the block is still hot.
   - Rating: ≥ 2 × the heater current; cut-off temperature above the maximum print temperature, below
     the hot end's damage limit. Both are to be chosen once the heater power is measured.
5. **Protection on the 24 V.**
   - An inline fuse sized from the measured heater current plus fans and motor.
   - The **cell E-stop / safety relay must cut the 24 V of the head**: the UR's own E-stop stops the
     arm but does not switch off an external heater.
   - Use a current-limited lab supply for the first power-on.

## 4. First power-on procedure (when, and only when, approved)

Every step is **cold**: no heater power until steps 1–5 pass.

1. With nothing connected: check every cable pin against §2 with an ohmmeter. Record:
   - R_heater
   - R_thermistor
   - both coil resistances
   - which fan pin is on the HEAT+ net
2. Connect the SKR alone to USB, without 24 V, and flash Marlin (see `firmware/marlin/README.md`).
   - `M115` answers.
   - `M105` reads room temperature on T0. Unplugged, it reads a MINTEMP error, as expected.
3. Apply 24 V from the current-limited supply (limit ≈ 1 A), with **the heater lead disconnected**.
   - `M106 P0 S128`: the part fan spins.
   - Check that the heatsink fan stays off below 50 °C.
4. Extruder cold, **no filament loaded**:
   - `M302 S0` (allows cold extrusion), then `M83` and `G1 E10 F120`.
   - Check the direction and that the TMC2209 answers (`M122`).
   - Remove the filament path from any hot part.
5. Fault reactions, heater still disconnected:
   - unplug the thermistor → MINTEMP error;
   - check that thermal-runaway protection is enabled (`M503`).
6. **Only with the lab safety approval**, the independent cutoff fitted, the E-stop wired and a
   person present:
   - connect the heater;
   - set a low target (`M104 S100`);
   - watch for runaway;
   - then run `M303 E0 S220 C8` (PID autotune).

There is **no real-time synchronisation** between the UR and the extruder at this stage. The SKR
receives G-code over USB from the ROS 2 PC; that coupling is the subject of a later phase.
