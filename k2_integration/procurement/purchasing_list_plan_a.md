# WP7: purchasing list, Plan A

Projet 3A -- S9 · checked 2026-12-10 · machine-readable: `purchasing_list_plan_a.csv`. Replaces the priorities
of `bom_k2_minimum.md`. Prices include VAT unless stated; shipping is not included. **Nothing was ordered.**

## Buy now: one item, €12.99

| Item | Reference | Price | Where |
|---|---|---|---|
| **Toolhead board** | **4002010056** (same board as 2101020285) | **€12.99**, in stock | [Creality EU store](https://store.creality.com/eu/products/k2-k2-pro-k2-plus-toolhead-board). Alternative: [Botland, Poland](https://botland.store/motherboards-and-electronics-for-3d-printers/27961-toolhead-board-for-creality-k2-plus-k2-k2-pro-3d-printers-6977726810890.html) (check stock and price) |

It answers most open electrical questions without power. Expect the silk `CR1FN200338C16`. One board is enough.
The earlier advice to buy two is withdrawn: the price is low and a second can follow if needed.

**Group the order?** If shipping costs about as much as the board, adding the extrusion kit (€37.99) is
reasonable. It also unlocks the mechanical measurements D1 to D4. The risk is losing €38 if the motor never turns.

## Buy after the unpowered checks

| Item | Price | Condition |
|---|---|---|
| USB to **RS-232** cable with free wires, FTDI USB-RS232-WE-1800-BT_3.3, [RS 730-0158](https://fr.rs-online.com/web/p/convertisseurs-et-adaptateurs-d-interface/7300158) | about €26.40 excl. VAT (search result, page not opened) | RS-232 confirmed on J4. Check 230,400 baud in the datasheet |
| J4 plug and contacts | €5–15 (estimate) | connector identified |
| Hotend adapter PCB 4004010288 | about €6 (CAD 9) | **only if missing** on our hotend |
| 8-wire hotend cable | about €3 (CAD 4) | **only if missing** |
| Motor cable | not checked | **only if missing**; needed for the motor test |

No European seller was found for the last three. Ask Creality support first. Canada ([Spool3D](https://spool3d.ca/))
and Australia ([DREMC](https://store.dremc.com.au/)) sell them.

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

€12.99 now + €55.97 after the motor test = **€68.96**, plus the RS-232 cable, connectors, any missing small part,
shipping and the shared safety equipment.

## French suppliers

No French shop with the board or the kit was found. The Creality EU store and Botland are the European sources.
RS France covers the adapter. 123-3D, Digitec and Galaxus also list fans and cables; their pages refused automatic
reading, so their prices were not checked.
