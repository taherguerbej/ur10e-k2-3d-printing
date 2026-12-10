# WP2: toolhead board revision assessment

Projet 3A -- S9 · 2026-12-10 · from listings, product photos, Creality configurations and firmware.
No board has been handled.

## Answer

**Buy `4002010056`.** It and `2101020285` very probably name the **same board**: the retail number and
the assembly number. Photos under both references show silk `CR1FN200338C16`, PCB date 20240719 and the
same layout. `CR1FN200338C15` is the previous revision of that board, and the one Creality's
configuration files name.

It is **not proven** that C16 has the same pin map as C15. The indirect evidence is good, and the
checks in section 3 settle it before any power is applied.

## 1. How the four names relate

| Name | What it is | Evidence |
|---|---|---|
| `4002010056` | retail spare-part number | Creality EU store: "Printhead board_CR1FN200338C16_32", K2 / K2 Pro / K2 Plus. Botland: same number, marking CR1FN200338C16 |
| `2101020285` | probably the internal assembly number of the same board | Spool3D's photo under this number also shows CR1FN200338C16 and 20240719 |
| `CR1FN200338C15` | revision in software | every production K2 configuration, in the public repository and in firmware package V1.1.3.13 |
| `CR1FN200338C16` / `_32` | revision on sale now | board silk and store text. The meaning of `_32` is **unknown** |

Naming conflict: PB Tech sells `2101020285` as a "Hotend Adapter Board". The adapter board is
`2101030239` / `4004010288`. Order by photo as well as by number.

## 2. What is the same?

| Question | C16 compared with C15 | Confidence |
|---|---|---|
| Microcontroller | 48-pin chip with 8 MHz crystal, as expected for the GD32F303CBT6 | probable: marking not legible in the photos |
| Firmware | only **one** nozzle image exists for the family (`noz0_130_G30-noz0_021_000.bin`); Creality's updater has no C16 case | strong, indirect |
| Pin assignments | same image and one configuration imply the same pins | strong, indirect |
| Protocol | same image, so Klipper at 230400 baud | strong, indirect |
| Host electrical interface | C16 has an **RS-232 transceiver** beside the main connector. C15 not seen | strong for C16, unknown for C15 |
| Motor, heater, sensor connections | same functions; contact order unknown for both | unknown until measured |

Weak point: if C16 had swapped two pins, Creality would need a second image or configuration. We found
none, but V1.1.3.13 may be older than the board we receive.

## 3. Checks on the received board (unpowered)

1. Photograph both sides. Read the silk and the marking of U4 and U6.
2. Continuity from U6 to U4 pins 12 and 13 (PA2, PA3), then from U6 to J4. This proves the RS-232 path.
3. Continuity of the ten functions: 41 STEP, 40 DIR, 20 EN, 25 FAULT, 21/22 motor UART, 45 heater, 10
   thermistor, 43 heatbreak fan, 32 filament (see `measurement_checklist.md`).
4. J4: ground contacts, then supply contacts, through F1/F2 to the `24V1` pad.

At stage 3 the board itself reports its firmware version. `tools/k2_toolhead_probe.py identify
--expect` compares it with the stock dictionary and stops on any difference.

**Reject the board** if it is marked `K1-NOZZLE-M_V12`, if U4 is not a GD32F303, or if any function in
check 3 reaches another pin.

## 4. Questions for Creality support

> We are using the K2 series printhead board 4002010056 (CR1FN200338C16_32) in a university project.
> 1. Is 2101020285 the same board? 2. What changed between CR1FN200338C15 and C16, and what does "_32"
> mean? 3. Do both use the nozzle firmware noz0_130_G30-noz0_021? 4. Could you share the pinout of the
> 14-pin main connector and of the 8-pin extruder motor connector? 5. Is the link to the main board
> RS-232 level? 6. Which cables and covers come with the extruder kit 4001020083?

## 5. Correction to the 2026-12-03 documents

They treated the host link as "3.3 V TTL or RS-485" and leaned towards TTL. The photos show a 3232-type
**RS-232** transceiver. Its signals swing to about ±5 V, so **a 3.3 V USB-UART adapter is the wrong
tool**. Final confirmation is the idle voltage of the board's transmit contact: about −5 V means
RS-232, +3.3 V means TTL. Connect nothing before that reading.

Sources: [Creality EU board](https://store.creality.com/eu/products/k2-k2-pro-k2-plus-toolhead-board) ·
[Botland](https://botland.store/motherboards-and-electronics-for-3d-printers/27961-toolhead-board-for-creality-k2-plus-k2-k2-pro-3d-printers-6977726810890.html) ·
[Spool3D](https://spool3d.ca/creality-k2-plus-tool-head-pcb/) ·
[PB Tech](https://www.pbtech.com/product/PTRCRL0906/Creality-Spare-Parts-Hotend-Adapter-Board-for-Crea) ·
[Creality firmware releases](https://github.com/CrealityOfficial/K2_Series_Klipper/releases).
