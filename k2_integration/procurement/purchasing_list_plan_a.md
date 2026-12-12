# WP7: purchasing list, Plan A

Projet 3A -- S9 · checked 2026-12-10 · machine-readable: `purchasing_list_plan_a.csv`. Replaces the priorities
of `bom_k2_minimum.md`. Prices include VAT unless stated; shipping is not included. **Nothing was ordered.**

> **2026-12-12:** the purchase stages P0–P6, their conditions and provisional dates (P0 and P1 in December 2026; protection parts only for what the laboratory cannot provide) are in section 7 of the [implementation roadmap](../../reports/plan_A_implementation_roadmap/roadmap.pdf). A failed test delays the purchases that depend on it; it does not change the strategy.

## Audit of the first purchase (updated 2026-12-10, final verification)

**The earlier list did not contain everything for a safe motor test.** The board alone (€12.99) is enough for the
*unpowered identification*. Communication and the cold motor test also need a cable, a plug, a supply with current limit and
instruments. The first purchase is therefore split into two orders.

| Needed for | Item | Have / borrow / buy | Why it cannot be skipped |
|---|---|---|---|
| Stage 1, unpowered | Toolhead board 4002010056 | **buy now, €12.99** | the **connector map** (B2) and the type of serial chip (B1), by inspection and continuity. **Not the electrical levels**: those need stage 2 with power |
| | Multimeter, calipers, magnifier or microscope, ESD strap | borrow (lab) | pin map, connector pitch |
| Stage 2, first power | Bench supply 24 V, **current limit adjustable from 0.10 to 1.5 A** | borrow: **confirm with the lab** | the only protection of a board whose pinout we drew ourselves |
| | Fuse holder in line, 2 A fuse; switch for the supply | borrow or about €5 | second protection; fast power-off |
| | **J4 mating plug and contacts** | **order 2**, €5–15 (estimate) | the 24 V supply enters through J4; clips on a 14-contact connector can slip and short 24 V to the serial line |
| | Oscilloscope, 2 channels | borrow: **confirm** | level on J4 (B1), state of PB8 and PB2 from power-on |
| Stage 3, communication | **USB to RS-232 cable**, free wires | **order 2**, about €26 excl. VAT | a 3.3 V serial adapter would be the wrong level |
| Stage 5, cold motor | **Motor cable(s)**: two ribbon cables behind the motor board | came with the motor? **look first**; otherwise order 2, price not checked | no motor test without it; do not improvise on a ribbon connector |
| | Thermometer or thermocouple for the motor | borrow | stop at 50 °C |
| | Logic analyser, 8 channels | borrow or about €15 (estimate) | shows whether step and enable reach the motor when it does not turn |
| | Wire for common ground, terminal blocks | lab | — |

Not needed for these stages: hotend, heater, fans, extrusion kit, safety relay (no heater is connected before stage 6).

### Order 1, now: €12.99

| Item | Reference | Price | Where |
|---|---|---|---|
| **Toolhead board** | **4002010056** (same board as 2101020285) | **€12.99**, in stock | [Creality EU store](https://store.creality.com/eu/products/k2-k2-pro-k2-plus-toolhead-board). Alternative: [Botland, Poland](https://botland.store/motherboards-and-electronics-for-3d-printers/27961-toolhead-board-for-creality-k2-plus-k2-k2-pro-3d-printers-6977726810890.html) (check stock and price) |

Expect the silk `CR1FN200338C16`. One board is enough.

### Order 2, when stage 1 has identified the connectors and **before stage 2 (first power)**: about €35–60

| Item | Price | Condition |
|---|---|---|
| USB to **RS-232** cable with free wires, FTDI USB-RS232-WE-1800-BT_3.3: [RS 730-0158](https://fr.rs-online.com/web/p/convertisseurs-et-adaptateurs-d-interface/7300158) or [Farnell 1686450](https://export.farnell.com/ftdi/usb-rs232-we-1800-bt/cable-usb-a-rs232-serial-convertor/dp/1686450) | about €26.40 or £22.24, excl. VAT (search results, pages not opened) | RS-232 confirmed on J4 by tracing U6. 230,400 baud: prove it with a loop-back test before connecting the board |
| J4 plug and contacts | €5–15 (estimate) | connector family and pitch measured |
| Motor cable(s) | not checked | **only if missing**. [DREMC](https://support.dremc.com.au/support/solutions/articles/51000459340-k2-plus-how-to-replace-extruder-stepper-servo-motor) describes a control wire and two ribbon cables |
| Hotend adapter PCB 4004010288 | about €6 (CAD 9) | only if missing on our hotend; not needed before stage 4 |
| 8-wire hotend cable | about €3 (CAD 4) | only if missing; not needed before stage 4 |

**Before order 1: confirm with the laboratory** that the current-limited supply, the oscilloscope and a place for powered tests
exist. Without them the board can be identified but not used. Ask Creality support for the two cables; no European seller was found.

**Group the orders?** If shipping costs about as much as the board, adding the extrusion kit (€37.99) is reasonable. It also
unlocks the mechanical measurements D1 to D4. The risk is losing €38 if the motor never turns.

## Buy after the cold motor test succeeds

| Item | Reference | Price | Where |
|---|---|---|---|
| Extrusion kit without motor | 4001020083 | **€37.99**, in stock | [Creality EU](https://store.creality.com/eu/products/k2-plus-extruder-kit) |
| Heatbreak fan, 3010, 24 V | 4004110136 | **€8.99**, in stock | [Creality EU](https://store.creality.com/eu/products/k2-plus-3d-printer-axial-fan), option "Hotend Fans" |
| Motor fan, 2507, 5 V | 4004110135 | **€8.99**, in stock | same page, option "Axial Fans" |
| Independent heater cut-off, fuses, safety relay | S2–S5 in `bom_k2_minimum.csv` | see there | with the lab; shared with the Sprite design |

## Buy after the heating test

Part-cooling fan 4004110137 (€9.99, **out of stock** on 2026-12-10). Bracket and arm harness, once the
dimensions are measured.

## Do not buy

Gear kit 4004120025 (already in the extrusion kit) · a second motor or hotend · the original cable loom · any
programmer · a 3.3 V USB-UART adapter (wrong level).

## K2 parts total

€12.99 now + about €35–60 for communication and cabling + €55.97 after the motor test = **about €105–130**, plus shipping,
any missing small part and the shared safety equipment.

## French suppliers

No French shop with the board or the kit was found. The Creality EU store and Botland are the European sources.
RS France covers the adapter. 123-3D, Digitec and Galaxus also list fans and cables; their pages refused automatic
reading, so their prices were not checked.
