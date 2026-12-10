# Assembly instructions

Projet 3A -- S9 · 2026-12-10. Written from the CAD and Creality's maintenance guides. **Never carried out: no carrier exists and no screw length is verified.** Rehearse it with plastic fit models. Everything below is done without power.

Keys: hex 2.0 (Creality's guide says H2.0 for the toolhead), 2.5, 4 (M5), 5 (M6). Screws in our parts: M3 in aluminium 0.8 to 1.0 N·m; in printed parts only until they seat. Wear an anti-static strap for the two boards.

## A. Toolhead on the bench

![Toolhead steps](../figures/assembly_steps_toolhead.png)

| Step | Do | Fasteners | Check |
|---|---|---|---|
| 1 | Close the extruder: gears, idler arm with spring, filament sensor, front shell. If the kit arrives assembled, do not open it | in the kit | Filament passes by hand; the lever releases it |
| 2 | Screw the strain-gauge plate on top of the heatsink | 2 × M3 × 7 | Plate flat. **It carries the hotend: do not leave it out**, or replace it with a plain spacer of the same thickness |
| 3 | Put plate and hotend on the carrier: first the four plate screws by hand, from below, then the two front screws, then tighten all. Do it before the fan, the adapter board and the duct: they cover the plate screws | 4 × M3 × 6, 2 × M3 × 25 | The heatsink touches the pad; the nozzle tube is centred in the passage |
| 4 | Motor from behind through the large hole of the carrier; extruder from the front; turn the pinion slightly until the gears engage; screws through the extruder, the ears and the carrier | 2 × M3 × 35, 2 nuts | No force on the gears. Push a 1.75 mm filament from the connector to the nozzle |
| 5 | Heatbreak fan on its tab, hotend adapter board on the right pad | 2 × M3, 2 × M2 | Air blows on the fins; heater and thermistor plugs reachable |
| 6 | Spacers, tray, toolhead board | 4 spacers, 8 × M3, 4 × M2 × 6 | 2 mm or more between motor and tray; no metal under the board |
| 7 | Blower on its bracket, duct; motor fan only for a hot chamber or long runs | 2 × M3, 4 × M3 | Duct 8 mm above the tip |
| 8 | Plug motor (J5), hotend (J3), fans and main cable (J4); close the cover | — | No wire near the sleeve |

## B. Mounting on the robot

![Robot steps](../figures/assembly_steps_robot.png)

| Step | Do | Fasteners |
|---|---|---|
| 9 | SIGMA plate on the flange: dowel in (0, −25), tab on the +y side of `tool0` | 1 pin Ø6, 4 × M6 × 14 |
| 10 | Bracket on the tab. **The four M5 screws come from the robot side, so fit them before step 9** or leave the plate off the robot until step 10 is done | 4 × M5 × 16, nuts |
| 11 | Toolhead in the bracket on the two 3 mm pins, then the screws | A1 and A3: 6 × M3 × 10 from the sides. A2: 4 × M3 from the front |
| 12 | Tube support, PTFE tube, cable support, harness with a cable tie in the support | 2 + 2 × M3 |

Order that depends on the mounting (found by the screw-access check):

- **A2**: the front screws are behind the blower. Mount the toolhead first, the blower after.
- **A3**: the side screws on one side are behind the board. Mount the toolhead first, the tray after.
- **A1**: all screws are free.

Then: TCP calibration on the robot (the model value is only a start), full slow motion of wrists 2 and 3 by hand guiding with the harness in place.

## C. Maintenance

| Task | Access |
|---|---|
| Nozzle change | From the front, sleeve off, cold or with Creality's tool. Nothing else to remove |
| Hotend | Duct, heatbreak fan and adapter board off. Then 2 front screws and the 4 plate screws from below: the hotend comes down with its plate. The extruder stays in place. The 2 vertical screws are reached once the hotend is out |
| Extruder | 2 front screws, hold the motor from behind |
| Toolhead board | Cover, plugs, 4 × M2 |
| Filament jam | Lever on the top right of the extruder |
