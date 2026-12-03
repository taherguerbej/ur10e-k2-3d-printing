# UR10e robotic printing cell — preliminary mechanical design

Status: concept for simulation and review, **not released for procurement or manufacture**. Laboratory
measurements, the actual heater/PSU choice, and physical cable trials remain open. Research and retail
prices below were checked 2026-12-03; prices, stock and technical details can change.

## Decision summary

Use a 235 × 235 mm commercial 24 V bed heater as the first prototype interface, with a separate 6 mm
machined aluminium plate, a removable magnetic PEI spring-steel sheet, thermal insulation, cable support,
and a three-point adjustable support. Keep the 220 × 220 mm usable region as a design target. Put the bed
in front of the UR10e, with its centre configurable; `base_link: (0, -0.70, +0.05) m` is only a starting
simulation pose inherited from the Sprite study. The robot base/table and actual bed top must be surveyed
before it can be treated as a calibrated transform.

The recommended heater is the [yourDroid / roboter-bausatz 235 mm, 24 V, 220 W pad](https://www.roboter-bausatz.de/p/yourdroid-heizmatte-heizbett-24v-220w-235x235mm-fuer-ender-3): 26.95 € incl. VAT, listed immediately available, four holes, NTC 3950 100 kΩ, and a seller-stated 190 °C maximum. The initial bed current is `220 W / 24 V = 9.17 A` (resistance about 2.62 Ω at rating). The seller does not publish hole-centre dimensions, flatness, thickness tolerance or a STEP model. Treat those interfaces as **unverified**.

The BTT SKR Mini E3 V3.0 accepts 12/24 V and has an HB output and a 100 kΩ bed thermistor input, but BTT's product documentation does **not** give a verified continuous current rating for the assembled board's bed path. The power MOSFET part number alone does not establish a safe board, connector, trace, cooling or wire rating. Do not feed this 9.17 A bed directly through the board unless BTT supplies a complete rating for the board and connectors and it is independently checked. The design reserves a separately fused, appropriately rated external DC heater switch stage; the SKR bed output is its control input. The final stage, PSU, conductor size and protection require electrical review against measured heater resistance and current.

## WP1 — bed options and decision matrix

`I = P/V` values are arithmetic at the advertised nominal voltage. Effective area is seller/manufacturer
data where available; otherwise it is a target, not a measured heated-zone size. Flatness, maximum
temperature and hole geometry are unknown unless specifically stated.

| Candidate | Surface / usable area | Heater / supply / current | Sensor / max temperature | Mounting, support and CAD | Price / status | Assessment |
|---|---|---|---|---|---|---|
| Passive custom platform | 235 × 235 mm plate; target 220 × 220 | None | None | 6 mm cast tooling plate; custom three-point mounts; CAD fully parametric | Plate and machining estimate 45–100 €; local shop quote needed | Cheapest electronics path; PLA may print at room temperature but adhesion and corner lift vary. Useful as an unheated baseline, not preferred for repeatable prints. |
| Ender-3 compatible silicone heater | 235 × 235 mm heater; nominal plate outline; target 220 × 220 | 24 V, 220 W, 9.17 A | NTC3950 100 kΩ, seller says 190 °C | Four holes; hole centres, thickness, flatness not given; drawing/CAD not found | 26.95 € incl. VAT; stock listed at check | **Recommended heater** for the initial prototype; pair with a separate rigid plate and removable PEI. |
| Creality Ender-3 S1 hotbed kit | 235 × 235 × 3 mm; usable region not stated on product page | 24 V, 270 W, 11.25 A | Not stated on product page | Integrated hotbed kit; hole geometry/drawing and CAD not found | Creality product page listed sold out; $25.33 displayed | Compatible size, but higher load and unavailable at check. No reason to prefer it for PLA. |
| Large-format MK3-ALU heated bed | 329 × 329 × 3 mm; seller says 300 × 300 effective | 24 V; power/current not stated by HTA3D product page | Not stated | 320 mm square mounting pattern; four corner holes plus front centre; no CAD/drawing found | 29.99 € excl. VAT; 12 stock listed at HTA3D | Low-cost large option, but electrical load/sensor and flatness need confirmation. Its width and expanded collision envelope need a new placement analysis. |
| Large-format 300 × 300 commercial heater | 300 × 300 mm named heater/area | DHM lists 24 V, 350 W, 14.58 A | Not stated in listing | Product sheet requires login; CAD/dimensions not published in the listing | 61.49 € incl. VAT, shipping extra; availability shown | More power and footprint than this PLA-first prototype needs; external switching essential. |
| Custom aluminium platform + heater | 235 × 235 or 300 × 300; exact heated area designed to suit | Specify heater independently, e.g. 24 V | Sensor pocket/adhesive probe can be specified | Best control of flatness, datum and hole pattern; requires supplier drawing and custom machining | Estimate 80–250 € before heater; quote required | Best later upgrade if measured plate flatness or uniformity is inadequate; not the first build. |

Sources: [yourDroid 235 mm heater listing](https://www.roboter-bausatz.de/p/yourdroid-heizmatte-heizbett-24v-220w-235x235mm-fuer-ender-3),
[Creality Ender-3 S1 hotbed kit](https://mvip.creality.com/en/goods/goodsDetail/1347),
[HTA3D 329 mm bed](https://www.hta3d.com/en/mk3-alu-329-329-3mm-heated-bed,-24v,-300-300mm-active-area),
[DHM 300 mm heaters](https://www.dhm-online.com/en/98-print-bed-3d-print),
[BTT SKR Mini E3 V3.0 documentation](https://github.com/bigtreetech/docs/blob/master/docs/SKR%20MINI%20E3.md),
[BTT SKR V3.0 schematic source](https://github.com/bigtreetech/BIGTREETECH-SKR-mini-E3/tree/master/hardware/BTT%20SKR%20MINI%20E3%20V3.0/Hardware),
[235 mm magnetic PEI sheet, 3DJake](https://www.3djake.fr/3djake/plaque-dimpresssion-textured-pei-dual-sided?sai=29980).
The supplier's 5-page product/safety PDF is archived as
[`yourDroid_RBS14035_heater_datasheet.pdf`](../hardware/mechanical/printing_cell/reference/yourDroid_RBS14035_heater_datasheet.pdf).

The 235 mm PEI variant was listed at 19.99 € incl. VAT and is explicitly listed for Ender-3 family
printers. A 235 mm bed is the preferred initial size because the previous head study sampled a larger
1.0 × 0.8 m plane centred at y = −0.70 m and found all of that *representative plane* reachable with a
vertical nozzle for Sprite Pro axial. That result supports a compact candidate location, but it does not
validate the assembled cell, print trajectories, harness or laboratory layout.

### Electrical compatibility gate

At nominal rating, the 235 mm heater is 9.17 A; the 270 W and 350 W alternatives are 11.25 A and 14.58 A.
BTT documents a 12/24 V input, heater output and temperature input, but no complete maximum continuous
bed-output rating. Therefore the design uses:

`24 V PSU → fuse and safety contact → external DC heater switch → heater`, with the SKR controlling the
switch stage and reading the bed thermistor. Preserve the existing Sprite integration's independent
heater cutoff/safety provisions. Select the supply and switch stage only after measuring the heater cold
resistance, verifying the switching device's DC rating and thermal installation, and confirming sensor
type/curve in firmware. This is a mechanical integration recommendation, not an electrical approval.

## WP2 — modular bed and support

The parametric assembly is in `hardware/mechanical/printing_cell/`:

* 235 × 235 × 6 mm aluminium bed plate (initial estimate), magnetic base and removable PEI sheet;
* 235 mm heater pad and 6 mm insulation envelopes;
* 330 mm square lower plate and three adjustable mounting points at 94 mm radius;
* open 40 × 40 profile support frame with configurable height;
* strain-relief/cable envelope, spool holder, spool envelope, guide tube and enclosure;
* official BTT SKR STEP inserted into the enclosure model when rebuilding; PSU remains a placeholder.

Spring levelling is easy to adjust, but it can relax under heat/vibration and invite frequent changes.
Silicone spacers resist creep better and damp vibration, but are less repeatably adjustable. The chosen
prototype uses three M6 adjusters and replaceable silicone pads: adjustment is set once, then locked. A
rigid shimmed mount is the preferred later configuration if initial setup is calibrated with a probe and
the plate remains stable. The three-point scheme is kinematically determinate: three non-collinear
supports define one plane, avoid rocking from a fourth support on an uneven frame, and make tilt adjustment
direct. A four-point bed can spread load but is statically indeterminate unless compliance or careful
shimming is added. Bed levelling here sets orientation; it does not imply a robot-mounted moving bed.

Thermal growth is allowed by a fixed datum at one support and clearance at the other two. Do not clamp a
heated aluminium plate hard at all four corners. Put the cable exit near a support, loop the heater lead
below the plate, clamp it to the stationary frame, and add a second strain relief before the controller.
Keep the silicone heater and wiring clear of the print-removal edge. The 235 mm PEI sheet is removable;
leave operator finger access at its front edge. The support-frame and all fastener interfaces remain
placeholders until the laboratory table is measured.

All dimensions are editable in `printing_cell_params.yaml`. The generated STEP/STL are envelopes suitable
for review and SolidWorks continuation, not manufacturing drawings. No heater vendor CAD or dimensioned
mounting drawing was found. The BTT board STEP already in the project is imported into the enclosure CAD;
PSU, connectors and protection devices are configurable placeholder volumes.

## WP3 — bed placement and printing workspace

The candidate places the bed centre at `(x, y, z) = (0, −0.70, +0.05) m` in `base_link`, bed normal +z,
and uses a 220 × 220 mm target area. This is a configurable compact test layout derived from the prior
analysis, not a fixed laboratory dimension. Keep the bed's front edge accessible from the operator side;
place spool and enclosure outside the printing area and outside the arm's normal sweep. The current
simulation study has 50 mm sampling on the larger representative bed. The new 220 mm footprint is below
that sampling interval; do not infer every point from the coarse map.

To compare layouts, vary `printing_cell_xyz` in `view_cell.launch.py` and `moveit_cell.launch.py`, then
re-run the reachability analysis with the bed-region bounds matching the proposed 220 mm rectangle. Test
several x/y offsets and z heights; record reachable points, IK branches, joint margins, manipulability,
head/bed and arm/bed collisions. MoveIt has now loaded the cell collision geometry and checked the
perimeter at the candidate placement. The checks below apply only to the sampled configurations and
reported paths; diagonals, alternate offsets and a denser workspace boundary still need evaluation.

`scripts/analyze_cell_placement.py` samples candidate 220 mm square centres on the prior 50 mm reach
map and writes `results/printing_cell/placement/bed_placement_screen.png` and a CSV. It compares only
vertical nozzle points from that prior analysis. If a candidate point lacks a map sample it cannot be
used to claim finer coverage. The plot is a coarse placement screen, not proof of the assembled cell's
reachable boundary.

At the candidate centre `(0, −0.70 m)`, that map gives 25/25 reachable samples for 220 mm, 25/25 for
235 mm and 49/49 for 300 mm. These counts describe the map lattice points that fall inside each square;
they do not check every point in the printable area. `MoveIt` also checked a 220 mm perimeter at bed
heights `z=0.05 m` and `z=0.15 m`, with all four corners valid and the Cartesian path fraction 1.0 at
both heights. A 5° roll at `z=0.05 m` also gave four valid corners and fraction 1.0. The proposed default
remains level at `z=0.05 m` because it matches the previous head study; height and small orientation
changes are configurable in the cell launch. These few checks do not constitute a full height/angle
optimization.

No bed rotation is recommended for the first build. Keeping its top normal aligned to base_link +z makes
calibration and planar deposition simpler. A small roll/pitch adjustment is provided mechanically, then
locked. Non-planar-print work will need its own surface model and path validation.

## WP4 — stationary spool and passive filament guide

The spool remains stationary on a low-friction horizontal axle with flanges and a replaceable spool
adapter. The CAD spool is a 200 mm diameter × 72 mm wide clearance envelope, not a selected product.
Locate it high enough for a broad, smooth approach; leave room to lift a spool off the axle without moving
the robot. Use a PTFE 4 mm OD / 2 mm ID tube only as an upstream guide; it does not drive extrusion and is
not a Bowden system. Avoid sharp fixed turns: route from the spool to a broad slack loop and then into the
Sprite's inlet. Verify feed drag with the actual filament and spool at all robot orientations. The exact
inlet position remains uncertain because the Sprite Pro interface dimensions are still under measurement.

The axial head's inlet is under the adapter plate, so a side approach may be tight; preserve the existing
40 mm CAD gap as a placeholder and check an actual part before choosing the guide exit. The offset head
has a more direct route but worsens robot-side cable/filament routing and wrist collision constraints; the
axial Sprite remains the recommended configuration in the existing head study.

## WP5 — robot cable routing

Retire the supplied flat Sprite ribbon from repeated robot flex duty. Put a short serviceable breakout at
the tool, then use a suitably rated round flexible harness in an articulated robot cable carrier/sleeve,
with clamps at the base, elbow transition, wrist and detachable tool connector. Protect all wires from
hot-end surfaces and sharp aluminium edges. Keep power/heater conductors separate from thermistor and
communications conductors, and use keyed connectors with strain relief. Keep the SKR and PSU stationary.

An industrial 3D carrier is a better starting point than a loose corrugated tube: igus lists its triflex R
family for multi-axis robot movement and specifies defined bend radii; for example, published TRC product
variants include 58 mm and 87 mm radii. Select an actual size from cable fill, UR10e installation method,
connector dimensions and axis motion using the supplier configurator. These figures are product-series
data, not the minimum radius of our selected cable. See [igus triflex R](https://www.igus.eu/energy-chain/robot-cable-management)
and [published TRC bend radii](https://www.igus.eu/energy-chain/products/esd).

Keep q6/wrist rotations bounded in the printing path planner until a physical harness layout is evaluated.
The CAD service loop is only a static nominal-pose sketch. It does not account for all robot poses, prove
clearance, or claim a cable lifetime. Measure cable bend radii from the selected manufacturer's datasheets
and perform slow full-workspace motion tests with the actual robot before enabling printing.

## WP6 — electronics enclosure

The enclosure outer envelope is 320 × 250 × 140 mm, a space-planning estimate. It is fixed to a stationary
support, with a removable front panel, bottom cable entry and ventilation opening area to be sized after
the PSU and switching stage are selected. Reserve separated routing lanes for bed/heater power, motor/
extruder, thermistor and USB/signal cables. Mount the official SKR board using its STEP geometry. The PSU,
fuse, safety relay, external heater switch, terminal blocks and connectors are placeholders; do not cut
the enclosure until those components and required clearances are confirmed. Ensure the board has airflow
and removable access for SD, USB and terminals.

## WP7 — preliminary cell and ROS frames

The CAD assembly is a set of named STEP components plus a combined STEP and STL. On the robot side, the
cell xacro is opt-in. It models the bed, support, spool and cabinet as fixed links with collision geometry
so MoveIt sees the stationary volumes as robot-description geometry. Frames are:

```text
base_link
└── printing_cell                  configurable pose in base_link
    ├── bed_base                   origin at bed-top centre datum
    │   └── bed_surface
    │       └── print_origin       target usable-area lower corner (−110, −110, 0) mm
    ├── filament_spool_holder
    └── electronics_enclosure
```

The bed frame is an engineering datum, not a measured table transform. Static envelopes simplify the bed,
spool and enclosure; the guide and harness do not appear as planning collisions. The cell xacro and
launches must be rebuilt and checked on the current ROS installation before use.

The peripheral STEP assembly contains the placed BTT board geometry but does not contain an UR10e arm or
a robot pose. No manufacturer robot STEP or surveyed laboratory layout is present in the workspace. The
complete robot, Sprite head and cell are integrated in the ROS model; merge a preferred UR CAD model in
SolidWorks once supplied and position it from the cell survey.

### Current software checks

On this worktree, `colcon build --symlink-install` completed for all three ROS packages. The URDF with
`include_printing_cell:=true` parsed with `check_urdf`, and its tree contained the requested bed datum,
print origin, support, spool and cabinet frames. MoveIt loaded the cell geometry and exposed its planning
services. `scripts/check_cell_poses.py --cell-xyz 0 -0.70 0.05 --clearance 0.0003` checked the four
corners of the 220 mm usable square with the nozzle tip 0.3 mm above the bed: all four IK solutions were
valid, and the Cartesian perimeter path completed with fraction 1.0 and 23 trajectory points. The same
check passed at bed z=0.15 m and with a 5° roll at z=0.05 m. Reports are saved as
`results/printing_cell/placement_pose_*.json`. These checks verify sampled paths against estimated models;
they do not verify physical acceleration/velocity limits, cable/filament clearance or the real TCP.

A separate probe set at bed centre and two external positions solved 5/6 requests: vertical targets
passed, while the central 30° nozzle pose at 0.3 mm clearance was rejected with no IK solution. That is
consistent with the existing estimated Sprite model's flat-bed tilt limit (under 30°), not a statement
about non-planar printing. The MoveIt planning launch also emits its expected planning-only warnings for
no configured execution controllers and no 3D sensor; it does not command a robot.

## WP8 — build and simulation commands

From the workspace root, after sourcing ROS 2 Humble:

```bash
colcon build --symlink-install
source install/setup.bash
/tmp/printing-cell-cad-venv/bin/python hardware/mechanical/printing_cell/build_printing_cell.py
ros2 launch printing_bringup view_cell.launch.py ur_type:=ur10e head:=sprite_pro_axial
ros2 launch printing_bringup moveit_cell.launch.py ur_type:=ur10e head:=sprite_pro_axial
python3 scripts/check_cell_poses.py --cell-xyz 0 -0.70 0.05 --clearance 0.0003
```

Change the bed transform without editing files, for example:

```bash
ros2 launch printing_bringup moveit_cell.launch.py printing_cell_xyz:="0.10 -0.70 0.10" \
  printing_cell_rpy:="0 0 0.0872665"
```

Create the CAD virtual environment first using the commands in
[`hardware/mechanical/printing_cell/README.md`](../hardware/mechanical/printing_cell/README.md).

The supplied prior analysis script can compare bed-sized regions with analytic UR IK, head and arm
collisions, and singularity filters. Its placement screen uses the existing 50 mm map and compares
220, 235 and 300 mm squares. For a new 20 mm grid analysis of a 220 mm square centred at x=0, y=−0.70 m:

```bash
python3 scripts/analyze_heads.py --head sprite_pro_axial --region=-0.11,0.11,-0.81,-0.59 --step 0.02 \
  --out results/printing_cell/bed_220mm
```

These are sampled poses, not validated continuous trajectories. MoveIt Cartesian-path checks over edges,
diagonals and representative print layers remain required after the selected bed pose and actual head TCP
are confirmed.

## WP9 — mechanical BOM (budgetary)

Prices include VAT where directly listed; estimates and quotes are explicitly separated. No items are
ordered. Availability was checked on 2026-12-03.

| Class | Qty | Item / reference | Unit price | Extended | Verification / notes |
|---|---:|---|---:|---:|---|
| Essential | 1 | yourDroid 235 × 235 mm, 24 V, 220 W heater, RBS14035 | 26.95 € | 26.95 € | Seller specs and listed stock; hole geometry and flatness pending. |
| Essential | 1 | 3DJake textured double-sided PEI, 235 × 235 mm | 19.99 € | 19.99 € | Listed compatible; includes magnetic base per product description. |
| Essential | 1 | 235 × 235 × 6 mm cast aluminium/tooling plate | 45 € estimate | 45 € | Custom-source quote; surface flatness and thickness certificate to request. |
| Essential | 1 | 330 mm square support plate, 40 × 40 profile frame, brackets | 80 € estimate | 80 € | Custom cut profiles and plates; dimensions from lab survey. |
| Essential | 3 | M6 adjustable supports + silicone pads + lock nuts | 15 € estimate | 15 € | Three-point design; choose temperature-rated pads. |
| Essential | 1 | 6 mm high-temperature insulation + edge fasteners | 10 € estimate | 10 € | Verify operating temperature and fire behaviour. |
| Essential | 1 | 24 V PSU, nominal ≥350 W placeholder | 50 € estimate | 50 € | Final sizing depends on heater and Sprite simultaneous load. |
| Essential | 1 | External DC bed switch, fuse, safety contact, terminals | 75 € estimate | 75 € | Select from verified DC ratings and electrical review; SKR current capacity not verified. |
| Recommended | 1 | Stationary spool axle/holder with bearings and spool adapters | 15 € estimate | 15 € | Spool size to measure; access for replacement. |
| Recommended | 2 m | PTFE guide tube, 4/2 mm, clips and inlet guide | 10 € estimate | 10 € | Passive guide only; verify feed drag and bend path. |
| Recommended | 1 kit | Robot-rated multi-axis cable carrier, flexible conductors, sleeve, clamps | 120 € estimate | 120 € | Igus triflex R is a candidate family; request robot-specific routing quotation. |
| Recommended | 1 | Detachable tool connector/breakout and keyed strain relief | 35 € estimate | 35 € | Coordinate pinout with Sprite electronics work. |
| Recommended | 1 | Ventilated enclosure, 320 × 250 × 140 mm concept | 45 € estimate | 45 € | Final panel and cutouts after PSU/protection selection. |
| Recommended | 1 | Fans, guards, cable glands and mounting hardware | 25 € estimate | 25 € | Sized after thermal/electrical review. |
| Already available | 1 | BTT SKR Mini E3 V3.0 official STEP, manual and schematic | 0 € incremental | 0 € | Already in `hardware/electronics/skr_mini_e3_v3/original/`; not repurchased. |
| Already available | 1 | UR10e + SIGMA V3 coupling plate + Sprite Pro | 0 € incremental | 0 € | Existing project equipment; physical interface still to survey. |
| Custom | 1 | Bed-frame brackets, board tray, cable anchors | 30 € estimate | 30 € | Manufacture only after interfaces are measured. |
|  |  | **Preliminary total excluding robot and printer head** |  | **601.94 €** | Budgetary estimate; heater/sheet are the only sourced fixed prices. |

## Unresolved interfaces and measurements

1. Measure the table, UR base mounting plane, available operator access and intended robot orientation;
   transform the proposed bed from base_link into the real cell survey.
2. Measure the Sprite inlet, actual nozzle tip, shroud envelope, mounting holes, mass and CoG; update the
   existing head model before path planning.
3. Before ordering the bed, obtain seller confirmation of heater hole-centre dimensions, heater thickness,
   pad adhesive and thermistor curve. Confirm that the proposed magnetic sheet fits the chosen plate.
4. Obtain plate flatness/parallelism and material from the supplier; map the installed cold/hot surface.
5. Select and verify the PSU, external heater switch, DC fuse, safety contactor, conductor, connector and
   enclosure ventilation after measuring heater resistance and simultaneous head loads.
6. Measure the actual spool and test filament pull force over the robot's reachable orientation range.
7. Select cable and carrier from official bending/torsion data; verify full robot motion physically and
   set planner restrictions from that trial.
8. Select the support-frame height and mount layout from the laboratory table. Check access to remove
   prints and to clean the PEI without reaching through the robot's swept volume.
9. Run and archive MoveIt validity checks and continuous Cartesian plans with the final bed transform.

Only the existing BTT STEP is imported. No third-party bed CAD has been downloaded or redistributed; its
licence therefore does not enter the CAD package. The project already records the BTT source and license
status in `hardware/SOURCES.md` and `THIRD_PARTY_NOTICES.md`.
