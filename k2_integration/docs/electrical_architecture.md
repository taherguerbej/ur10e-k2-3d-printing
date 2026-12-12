# Preliminary electrical architecture: standalone K2 toolhead (WP3/WP8)

> **Update 2026-12-10.** The board carries an **RS-232** transceiver (3232E), so the host adapter is USB to RS-232, not 3.3 V USB-UART. See `board_revision_assessment.md`.

Projet 3A -- S9 · 2026-12-03 · **PRELIMINARY. Not for wiring.** No connector pinout is known.
Nothing here may be wired or powered before checklist sections E and P are complete and the lab
has approved the bench set-up.

## 1. Block diagram

See `diagrams/communication_standalone.svg` (proposed) and `diagrams/communication_original.svg`
(original K2 chain).

```
 230 V ─► [lab 24 V PSU, current limit] ─► [fuse] ─► [E-stop contactor / UR safety output] ─► 24 V ─┐
                                                                                                    │
 PC (Klipper) ─USB─► [USB to RS-232, per B1] ─TX/RX/GND─────────────────────────────────►  K2 toolhead board 2101020285
                                                                                                    │  GD32F303CBT6
                                         [independent thermal cut-off on the heater line] ◄─ PB8 ───┤  heater MOSFET
                                                                         hot end NTC  ─────── PA0 ──┤
                                                         E-motor 4004100081 (closed loop) ◄─ PB5/PB4/PB2, PB12, USART2
                                                                 fans ◄─ PB7 (heatsink), PB15+PB6 (part)
```

## 2. What is known and what is not

| Quantity | Value | Status |
|---|---|---|
| Hot end supply | 24 V ("J3 … carrying 24 volts to the hot end") | R (one forum post). **Measure the PSU of a K2, or the heater resistance** |
| Heater power | 70 W (alternative 50 W) | config comments only (F021). Measure R_heater: P = 24²/R → 70 W ⇔ 8.2 Ω, 50 W ⇔ 11.5 Ω |
| Toolhead board supply | 24 V | **Inferred** (heater switched on-board at 24 V). On-board regulator to 3.3 V assumed |
| Board consumption without heater/motor | ? | measure at stage 4 with a 100 mA current limit |
| E-motor | 0.8 A rated, 1.8° | R. Supply voltage of the closed-loop driver: ? (likely 24 V) |
| Host link at the MCU | USART1 PA2 (TX) / PA3 (RX), 230400 8N1, Klipper protocol | **V** (firmware dictionary, defconfig) |
| Host link at the board connector | **RS-232** through U6 `3232E` (read on photos, 2026-12-10); the text at right is the earlier reasoning | **? — blocker B1.** Evidence for TTL: the firmware drives no direction (DE) pin for this UART (a half-duplex RS-485 link would normally need one, unless the transceiver switches direction automatically). Evidence for a transceiver: about 1 m drag-chain cable. Settle it by tracing PA2/PA3 on the PCB (checklist E3) |
| Thermistor pull-up | 4.7 kΩ assumed (Klipper default, no override in Creality configs) | measure (E7). Wrong pull-up = wrong temperature |
| Fan voltages | ? | read the fan labels (F1/F2) |

## 3. Power-up limits for the first powered stage (stage 4 of the bench procedure)

- Lab supply 24.0 V, **current limit 150 mA**, heater **unplugged**, E-motor **unplugged**,
  fans plugged or not, per lab rule.
- Adapter: **USB to RS-232, TX/RX/GND only**. Never connect the adapter's supply wire. Connect it only
  after the idle voltage of the board's transmit contact has been measured: about −5 V means RS-232,
  +3.3 V means TTL (then do not connect an RS-232 adapter: it can destroy the MCU).
- Common ground between the PSU 0 V and the adapter GND.

## 4. Safety chain (to be approved by the lab)

| Layer | Mechanism | Status |
|---|---|---|
| Firmware | heater pin PB8 driven low by the application at start-up (`INITIAL_PINS !PB8`). **Not guaranteed during reset or while the Creality bootloader runs** (the pin floats unless the board has a pull-down: check E5) | V (firmware dictionary) |
| Firmware | heater PWM has `max_duration` = 3 s (upstream `MAX_HEAT_TIME`): the heater goes off at most 3 s after the last update the host **had scheduled**. Not a communication watchdog | parameter Tested in the command stream (`config_digital_out oid=7 pin=PB8 … max_duration=360000000`, 3 s at 120 MHz); real delay to measure (stage 13) |
| Firmware | on MCU shutdown the heatsink fan goes to its `default_value=1` (on) and the part fan off, while the board stays powered | Tested in the command stream (`oid=1 pin=PB7 default_value=1`) |
| Host | `verify_heater` (max_error 120, check_gain_time 20 s), min/max_temp 0/290 °C | config |
| Hardware | **independent thermal cut-off** in series with the heater (bimetal or thermal fuse ≈ 300 °C rated, mounted on the heater block) | Proposed: Klipper is otherwise the only protection |
| Hardware | 24 V switched by the cell's E-stop / UR safety output | Proposed (same principle as the Sprite design, `hardware/electronics/electrical_design.md` on `feature/printing-pipeline`) |
| Hardware | fuse on the 24 V line sized for the heater + motor (≈ 5 A slow-blow; finalise after the measurements) | Proposed |

## 5. Reuse of the Sprite Pro electrical design

The Sprite Pro + SKR design on `feature/printing-pipeline` (`hardware/electronics/`) is frozen since
2026-12-10 (Plan C, documented, not an automatic fallback since 2026-12-12) and is untouched. Its PSU, fusing, E-stop interruption and PE methodology apply
unchanged. Only the head-side wiring differs: one harness of power + UART to the K2 board
instead of the SKR's separate motor, heater, thermistor and fan wires.
