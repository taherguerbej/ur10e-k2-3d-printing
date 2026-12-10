# K2 CAD and mechanical integration (WP6)

> **Superseded on 2026-12-10 by [`../mechanical_design/`](../mechanical_design/README.md).** The placeholder `k2_native_axial` is replaced by `k2_plus_axial`, `k2_plus_lbracket` and `k2_plus_offset`. Kept for the record. Correction to section 7: the extruder's own screws go into the original housing, which is not sold; our carrier takes its place.

Projet 3A -- S9 · 2026-12-03 · **placeholder geometry only.**

## 1. CAD availability

| Source | Result |
|---|---|
| Creality (store, wiki, GitHub org) | no toolhead or extruder CAD found. The wiki is client-side rendered and was not readable (Q1) |
| Web search "K2 Plus toolhead extruder STEP" (2026-12-03) | only a community STEP of the K2 Plus **body and panels, toolhead excluded** (Printables model 1199432); not downloaded |
| Printables / GrabCAD | not searched further: Printables API access was refused in an earlier session, and GrabCAD needs a login |

**No manufacturer or third-party CAD of the K2 head is available.** In line with the task
("prioritise the board before significant mechanical design"), only a parametric
**placeholder envelope** was made, enough to put the concept into the existing simulation.

## 2. Catalogue entry `k2_native_axial` (branch `feature/k2-integration`)

`src/printhead_catalog/config/heads/k2_native_axial.yaml`, status `placeholder`, every
dimension tagged [P]. Primitives only (boxes and cylinders), on the SIGMA V3 coupling plate mesh
[V], so it reuses the existing xacro and analysis tools unchanged:

| Part | Placeholder envelope (mm) | Position (tool0, +z down from the flange) |
|---|---|---|
| SIGMA coupling plate | from drawing | z 0–6 |
| adapter plate | 60 × 60 × 8 | z 6–14 |
| extruder gearbox | 50 × 45 × 50 | z 14–64, centred on the flange axis |
| round E-motor | Ø36 × 30, axis along x | beside the gearbox (+x) |
| toolhead PCB | 45 × 6 × 50 | behind the gearbox (−y) |
| heatsink + fan | Ø24 × 40, fan 40 × 12 × 40 | z 64–104 |
| ceramic heater block | 18 × 18 × 12 | z 104–116 |
| nozzle | Ø6 × 8 | z 116–124 → **TCP (0, 0, 124) mm** |
| mass | 0.45 kg [P] | CoG (6, 0, 50) mm [P] |

`check_heads.py --head k2_native_axial --ur-type ur10e` passes: URDF valid, TCP on the flange
axis at 124 mm, bounding box 86.5 × 90.6 × 127 mm.

## 3. Axial mounting on the SIGMA interface: design intent

Same concept as Sprite configuration A, so the plate, its dowel orientation and the cell work
are reused:
- **nozzle on the flange axis** (zero lateral offset), so that rotating about the nozzle axis
  costs no robot motion;
- the heavy parts (motor, gearbox) as close to the flange as possible, which keeps the wrist
  moment low;
- the hot end protruding below everything else, with no cover around it, for tilted printing;
  the K2 magnetic hotend cover and the cutter lever are left off;
- filament entering from the top through a PTFE tube routed along the forearm with the
  harness; one harness (24 V, GND, UART pair) instead of the K2 drag-chain loom;
- thermal break: the heatsink is the K2's own; the adapter touches only the gearbox;
- maintenance: the toolhead PCB stays accessible from the side; nozzle swap without tools
  (Unicorn quick-swap).

## 4. What must be measured before any adapter design

Extruder housing envelope and its **mounting features** (screw holes, datum faces) · motor
envelope and position · hot-end length, nozzle tip to housing datum · heatsink fan and blower
positions · PCB connector positions (cable exit) · masses. Checklist T4, M2, M4, T5, M5. **No
adapter is released** before these values replace the placeholders.

## 5. Simulation comparison

The existing `scripts/analyze_heads.py` (unchanged) compares the K2 placeholder with SIGMA V3,
MECA500/Ender-3 and both Sprite Pro configurations on the bed grid. Results:
`results/head_comparison/2026-12-03_k2_bed/` on `feature/k2-integration` (summary in the
technical report, section 6). The envelope is generous for the body (wrist clearance is pessimistic), but **not** for the
hot-end zone, which decides the tilt results (28–36.5° before bed contact; best worst-direction value of the five
heads, only because the placeholder hot end is slim and exposed). Re-run after measurement.

---

# Update 2026-12-10 (Plan A, WP6): preliminary concept and required dimensions

**No adapter is designed or released.** The placeholder head above is still a placeholder.

## 6. What is known about the original mounting

| Item | Value | Source |
|---|---|---|
| Extruder fixing | 3 screws: two on the right, one on the left | Creality guide quoted by DREMC |
| Motor fixing | 2 screws: short upper left, long lower right; motor set diagonally | same |
| Extruder kit envelope | 47 × 40 × 23.5 mm | one seller, unverified |
| Hotend listing | 105 × 43 × 33 mm, 65 g | Creality parts list; may be the pack size |
| Part-fan assembly | 66 × 65 × 50.4 mm | same |
| Toolhead board | four corner holes H1–H4 | product photos; no dimensions |
| Screw positions, threads, datum faces | **unknown** | no drawing or CAD published |

## 7. Concept

```
UR10e flange ─ SIGMA V3 coupling plate (reused) ─ new bracket ─ K2 extruder (its 3 original screws)
                                                     │              └ hotend, nozzle on the flange axis
                                                     ├ toolhead board on 4 stand-offs, cover removed
                                                     └ cable clamp and connector for the arm harness
```

- **Reuse the SIGMA V3 coupling plate.** Its interface is known from the team's drawing: Ø63 × 6 mm disc,
  ISO 9409-1-50-4-M6, Ø6 dowel at tool0 (0, −25), and a tab on +y with four Ø6 holes on 30 × 16 mm. The bracket
  bolts to that tab with 4 × M5, as in the Sprite design. Fit on the recovered plate is still to be checked.
- **Hold the extruder by its three original screws**, so that no force passes through the hotend.
- **Nozzle on the flange axis**, so wrist 3 can turn without moving the nozzle. Keep it if the measured shape
  allows; otherwise calibrate the offset.
- **Leave off** the cutter lever, camera and covers. Keep the hotend cover only if the heatbreak fan needs
  it as an air duct: to check on the parts.
- **Insulate the bracket from heat**: only the cold extruder body touches it.
- **Strain relief before J4.** The original cable moves in a gantry; ours twists with the wrist.

## 8. Dimensions needed before drawing the adapter

Caliper ±0.05 mm for holes and datums, ±0.5 mm for envelopes. Record instrument, person and photo.

| # | Dimension | Needed for | Available now? |
|---|---|---|---|
| D1 | Extruder: position of the 3 screw holes from one datum face (x, y, z) | bracket holes | after the kit arrives |
| D2 | Extruder: thread, depth, and which faces are flat and load-bearing | screws, datum | after the kit arrives |
| D3 | Extruder envelope with the motor fitted | collisions | after the kit arrives |
| D4 | Filament inlet axis and outlet axis from the datum | nozzle on axis | after the kit arrives |
| D5 | Hotend: fixing points, seat face to nozzle tip | TCP | **yes, recovered** |
| D6 | Hotend: widest section in the 40 mm above the tip | tilt clearance | **yes** |
| D7 | Motor: body diameter, length, two hole positions, shaft length, pinion tooth count | fit, envelope | **yes** |
| D8 | Board: outline, H1–H4 positions and diameter, tallest part, plug exits | stand-offs | after the board arrives |
| D9 | Fans: hole spacing, duct position | air flow | after the fans arrive |
| D10 | SIGMA plate: tab holes, dowel, thickness, flatness | checks the drawing | **yes, recovered** |
| D11 | Mass of each part, then centre of gravity of the assembly | UR payload | partly |
| D12 | Wrist to cable clearance through the planned orientations | harness length | on the robot, unpowered |

D5, D6, D7 and D10 can be measured **this week** without buying anything.
