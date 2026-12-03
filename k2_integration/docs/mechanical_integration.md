# K2 CAD and mechanical integration (WP6)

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
