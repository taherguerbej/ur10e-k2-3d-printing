# UR10e printing cell checkpoint | Codex, mechanical peripherals | 3 December 2026

**Decision record.** The bed, three-point support concept, cell frames and ROS launch infrastructure can carry forward. The strongest cell validation is a planned 220 mm square perimeter with the estimated axial Sprite TCP. Changing the tool requires a new TCP, collision geometry and path check. The local STEP delivers the stationary peripherals. ROS provides the combined robot, head and stationary scene. Procurement, machining and robot commissioning remain open.

**Inventory update supplied by the team.** Recovered hardware includes the previous team's physical SIGMA V3 head, a Creality K2-series hot end, an original K2 extrusion motor **4004100081**, and Unicorn K2P spare nozzles. The complete original K2 extrusion assembly, K2 toolhead board and Creality's official open-source Klipper resources are under consideration. Possession of the complete assembly or board, their revisions and compatibility of the individual recovered parts have yet to be established. The SIGMA simulation model predates the recovery. The team has supplied no measurements of these physical parts for this checkpoint. The report records the decision still ahead. No hardware selection, firmware or implementation changed during the audit.

## 1. Scope and Git state

| Location | Role | Branch |
|---|---|---|
| `/home/guerbej/Projet_3A/robotic_3d_printing_ws` | Main checkout, adjacent head/electronics work and this report | `main` |
| `/home/guerbej/Projet_3A/printing-cell-worktree` | Isolated checkout containing the cell sources, CAD, results and copied project prerequisites | `feature/printing-cell` |

Both pointed to **7553df3ab3bcb6d75a90e9b32d7f03abd016b655**, “ur_slicer_endeffector: keep upstream mount (bore slips over the wrist), correct TCP only”. The cell implementation lives in working files. The branch name or a fresh checkout of this SHA alone cannot reproduce it. Both worktrees contain unstaged and untracked project work. Appendix A identifies the cell files and Appendix B captures Git's view of both worktrees. Build products and third-party originals can also be ignored by Git. The only write during this checkpoint was this document in the main project's existing docs directory.

[Cell design and sourced BOM](../../printing-cell-worktree/docs/printing_cell_design.md) · [Cell CAD directory](../../printing-cell-worktree/hardware/mechanical/printing_cell/) · [Saved cell experiments](../../printing-cell-worktree/results/printing_cell/)

## 2. Delivery ledger and head-dependency assessment

“Direct” means the delivered work is independent of head selection. “Minor” means it can be reused with identified input, placement or interface changes. “Specific” identifies evidence or implementation tied to the named hardware or firmware. “Potentially obsolete” identifies a deliverable whose function could be replaced under K2. Physical qualification is reported separately from design completion.

| Work package | Completed development and evidence | Partial work or outstanding deliverable | Reuse under consideration of K2 |
|---|---|---|---|
| WP1 bed selection | Compared passive plate, yourDroid heater, Ender-3 S1 integrated kit, two large-format alternatives and custom plate. Selected a 235 mm heater + separate plate/PEI for the budget. Supplier PDF archived. | Heater holes, thermistor curve, flatness, temperatures and load still require confirmation. | **Direct** for bed comparison and mechanical selection. **Specific** to SKR for output-stage compatibility discussion. |
| WP2 support | Editable plate stack, three M6 adjuster envelopes, risers, four rails, two dimensioned review views and component exports. Compared support methods. | Hole patterns, retention, actual adjustable load path, stiffness, thermal expansion, fastening and manufacturing drawings remain open. | **Direct** for stack, frame, drawings and parametric source. Verify lab mounting for any architecture. |
| WP3 placement | Scored XY centres at three sizes on the prior Sprite map, exported CSV, ranked JSON and plot. Ran three cell-pose cases in MoveIt. | Candidate remains provisional. Cell-specific clearance margins, manipulability, joint margins, whole-area coverage, access and non-planar paths have yet to be quantified. | **Minor** for the screening method and path tool. **Specific** to Sprite for the input map, feasible locations and saved path results. |
| WP4 supply | CAD includes spool stand, axle, spool volume and a passive guide route. | Spool product, bearings, exit orientation, measured drag and comparison of alternative spool placements remain open. | **Direct** for stationary holder concept. **Minor** for guide endpoint and routing to the new inlet. |
| WP5 harness | Nominal static CAD route and carrier/strain-relief research. | Robot dressing, connector selection, link brackets, twist limits, interference and cycle life remain open. | **Minor** for routing principles. **Specific / potentially obsolete** for the Sprite breakout, connector, wire bundle and route endpoint. |
| WP6 cabinet | Preliminary walls, door and PSU envelope. Imported existing detailed BTT SKR board STEP. | Panel cutouts, fastening, protection/terminal layouts, ventilation and fit remain open. | **Minor** for cabinet shell and power-space planning. **Specific / potentially obsolete** for SKR mounting and board placement. |
| WP7 CAD integration | Combined peripherals STEP/STL and 31 separate STEP files. CAD editable via Python/YAML. | Combined solid CAD with UR10e, coupling, mounted head and robot pose, plus surveyed supporting table, remains outstanding. | **Direct** for stationary component exports. **Minor** for compound excluding or replacing the SKR and tool-specific routes. |
| WP8 simulation | Opt-in cell xacro, static collision primitives, frame chain, two launch files and scripts for scoring and pose checks. Built existing packages and exercised MoveIt services. | Physical calibration, a captured RViz screenshot, independent dynamic dress-pack model and full print-layer validation remain open. | **Direct** for fixed frames and bed collision geometry. **Minor** for launch defaults and hard-coded test head. **Specific** for archived Sprite results. |
| WP9 procurement | Categorized preliminary peripheral BOM with priced heater/sheet, estimates and unresolved interfaces. | Supplier quotes, part numbers for estimated items, purchase-ready BOM and as-built inventory remain open. | **Direct** for bed/support items. **Minor** for cabinet, PSU and harness budget. **Potentially obsolete** for Sprite/SKR-specific parts. |

**Tasks not started in the cell workstream.** No cell parts fabricated or ordered, robot or heater energized, physical print performed, bed probed cold/hot, motion capture acquired or guide pull-force test run. No end-to-end single CAD robot assembly or production drawing set. G-code interpretation and extrusion synchronization were outside this work package. K2 hardware inspection, toolhead-board identification, official Klipper source/revision review, motor/drive matching, adapter CAD, firmware build, bench tests and migration have not begun in this workstream.

## 3. CAD, software packages and visual material

The CadQuery generator creates 32 top-level items including the BTT import and groups them with `cq.Compound.makeCompound`. The two combined exports are geometry for review. Assembly mates, a SolidWorks feature tree and an articulated robot pose would require further CAD work. The separate STEP files retain component identity by filename. The imported SKR part is available in the existing electronics originals and embedded in the combined exports. Its recorded licence status is local reference only.

| Combined artifact | Bytes | SHA-256 |
|---|---:|---|
| printing_cell.step | 150,486,958 | `672892b6c55dba03e270cb1326051540eb6d71e871cc1fb0b95ae82bb5789a7a` |
| printing_cell.stl | 24,859,684 | `bb9b5eb195b14cf5e6aada1f6079ceb5df0a52638d95ab55b99d6f9e44b8f257` |

The four review graphics are the bed top and stack side SVGs, an isometric CAD PNG and a placement PNG. The isometric omits the detailed board and flexible routes for visibility. It shows the peripheral layout relative to the bed datum. The placement figure overlays 220 mm candidate rectangles on the prior vertical reach map. No cell RViz screenshot or photograph was archived. Main also contains existing Sprite body/hot-end envelopes, coupling-plate replica, axial/offset adapter STEP/STLs and two Sprite assembly STEPs. Those are adjacent head-workstream deliverables, **specific** to their respective interfaces. The recovered SIGMA can supply the missing physical reference for its coupling.

[CAD preview](../../printing-cell-worktree/hardware/mechanical/printing_cell/generated/printing_cell_isometric.png) · [Drawings](../../printing-cell-worktree/hardware/mechanical/printing_cell/drawings/) · [Placement plot](../../printing-cell-worktree/results/printing_cell/placement/bed_placement_screen.png) · [Existing head assemblies](../hardware/mechanical/assemblies/)

| ROS 2 package / tool | Cell contribution and implementation status |
|---|---|
| printhead_description | Extended robot xacro and added opt-in fixed cell links. Hierarchy is base_link → printing_cell → bed_base → bed_surface → print_origin. Surface-centred bed datum, print origin at (−110, −110, 0) mm. |
| printing_bringup | Added view_cell and moveit_cell launch files. Head identifier, cell pose, spool and cabinet offsets are configurable. MoveIt consumes collision primitives on fixed links of the robot model. |
| printhead_catalog | Used existing axial Sprite YAML. Package built as a dependency. Zero new ROS packages introduced. |
| Standalone tools | CadQuery exporter with YAML inputs, XY placement scorer and MoveIt service client. The client assumes a six-joint UR arm, nozzle_tcp and default axial Sprite launch. JSON records that head name literally. |

## 4. Builds, tests and quantitative results

Earlier execution in the feature worktree produced the CAD exports, ran the placement analysis, built the three packages with colcon, expanded xacro and parsed the URDF with check_urdf, inspected launch arguments and launched MoveIt for IK, state validity and Cartesian-path requests. The last saved colcon event log records rc=0 for all three packages. During development an argument-quoting error prevented a launch. The corrected client passes each vector as one argument and the three final reports exist. The checkpoint read the source, logs, output sizes and reports and compared checksums. No build or simulation was rerun for this audit.

| Test / saved result | Observation | Interpretation |
|---|---|---|
| Vertical placement map at z=0.05 m | 799 XY centres per size at 50 mm spacing. All included source samples passed at 563 centres for 220 mm, 563 for 235 mm and 477 for 300 mm. At (0, −0.70 m), counts were 25/25, 25/25 and 49/49. | The first two footprints select the same lattice points at this resolution. Prior axial Sprite map, before adding cell obstacles. |
| Final level bed, z=0.05 m | 4/4 valid corners, empty contact lists, Cartesian fraction 1.0, code 1, 23 trajectory points. | 220 mm square, 0.3 mm normal nozzle gap, estimated geometry. |
| Final level bed, z=0.15 m | 4/4 valid, fraction 1.0, code 1, 23 points. | Same centre XY and path. |
| Final rolled bed, z=0.05 m, roll=0.0872665 rad | 4/4 valid, fraction 1.0, code 1, 23 points. | Bed and its child obstacles rotate together. |
| Earlier level cases, moveit_check.json and moveit_check_layer_gap.json | Four valid corners and fraction 1.0 in each, 24 points each, at 3.0 and 0.3 mm clearance respectively. | Older schema stores global corner XY and absolute tip z. Current reports use local corner XY and normal gap. |
| Separate manual probe, reported in design note | 5/6 requests solved, including rejection of central 30° nozzle tilt near the bed. | Narrative record only. Neither early four-corner JSON is the raw six-probe record. |

The path client requests collision avoidance, a 5 mm maximum interpolation step and zero jump threshold. Each perimeter is 880 mm long. The JSON retains service status, fraction and point count only. There are no archived joint samples, time histories or executed trajectories from which to independently check path spacing, velocity, minimum clearance or wrist winding. The simulated 0.3 mm gap has no measured robot/bed accuracy attached. The source map is the older workspace map in the feature checkout. Later v2 cell-centred head maps on main are a different experiment.

[Final level 50 mm](../../printing-cell-worktree/results/printing_cell/placement_pose_z050.json) · [Level 150 mm](../../printing-cell-worktree/results/printing_cell/placement_pose_z150.json) · [Roll 5°](../../printing-cell-worktree/results/printing_cell/placement_pose_roll5deg.json) · [Build events](../../printing-cell-worktree/log/latest_build/events.log)

### Adjacent project evidence on main

* **Head comparison and simulation.** The separate v2 planar study reports 0.800 m² vertical coverage for each of four heads on its own 1.0 × 0.8 m region. At 30° on a flat bed the SIGMA model reports 100% in all four tilt directions, the axial Sprite 0%. Estimated SIGMA TCP in tool0 is (−5, 11, 137.8) mm and estimated assembly mass 0.467 kg. Axial Sprite values are (0, 0, 130.3) mm and 0.540 kg. These are candidate quantities for physical comparison with the recovered head. **Minor** for reusable comparison scripts, **specific** to each head model for results. [Head comparison](../results/head_comparison/2026-12-03_v2_bed/comparison.md)
* **Cross-checks and paths.** The separate MoveIt head report has 6/6 IK cases per head and agreement on 10/10 colliding and 10/10 free samples per head. The v2 trajectory study reports all 8 vertical raster segments feasible for SIGMA and axial Sprite under its ±180° q6 assumption, while the tangent circle fails for both under that window. These are different paths, obstacles and assumptions from the three cell runs. **Minor** for the harness-window method, **specific** for model outputs. [MoveIt summary](../results/moveit_check/2026-12-03/summary.txt) · [Path results](../results/trajectory_feasibility/2026-12-03_v2/summary.md) · [Sprite sensitivity](../results/sensitivity/2026-12-03_bed/sensitivity.md)
* **Electronics and diagnostic software.** Main contains Sprite-to-SKR wiring drawings, pinout and thermistor cross-checks, Marlin build scripts/configs, serial diagnostics, mock device and fault scenarios. The archived mock report records expected outcomes for all 10 scenarios, including open thermistor, runaway and no temperature rise. This exercises the diagnostic code on a pseudo-terminal. **Specific / potentially obsolete** for wiring, board pin maps, Marlin commands and binary artifacts. Fault scenario definitions are reusable after adapting the interface. [Wiring](../hardware/electronics/wiring/) · [Mock results](../results/bench_mock/2026-12-03/summary.md)

### Firmware compilation

The peripherals workstream performed no firmware compilation. Main contains independent successful PlatformIO 6.1.19 builds of Marlin 2.1.3, source commit 1f3bcf23, configuration commit a5862686, environment STM32G0B1RE_btt. Both logs record SUCCESS, both manifests record flashed=false, and both file hashes matched the manifests during this audit. **Specific to Sprite/SKR/Marlin and potentially obsolete for a K2 board running Klipper.**

| Profile | Binary bytes | RAM / flash used (bytes) | SHA-256 |
|---|---:|---:|---|
| sprite_pro_standalone | 146,400 | 13,916 / 146,120 | `ac508869934474166366ac5632d4c23176e2526c9dc8c95bc4403a4620c21bb5` |
| sprite_pro_extruder_only | 128,308 | 13,488 / 128,028 | `7a49ed72992e0c72c39aa7242b83dbdfefb9b29857c15601c50be5876805464e` |

[Build logs, configs and manifests](../hardware/firmware/marlin/dist/) · [Build and mock instructions](../hardware/firmware/marlin/README.md)

## 5. Technical resources, BOM and assumptions

The cell study archived the 5-page, 28,384-byte yourDroid RBS14035 supplier PDF, SHA-256 c1565809b5d28b9d2b4409a0d110d3c281a224f55c9a8a99eb69c6a3b1faef6e. It consulted the seller listing, Creality S1 kit listing, HTA3D and DHM alternatives, 3DJake PEI listing, BTT documentation/schematic and igus triflex R carrier information. The URLs and dated price basis are in WP1/WP5 of the design note. The detailed BTT board STEP, PIN/SCH/SIZE/silkscreen PDFs, manual, sample SKR Klipper config, Sprite documentation and Marlin reference configs came from the existing project source set. The SKR Klipper example is for the BTT board. No K2 firmware resource was retrieved or compiled by this workstream. [Supplier PDF](../../printing-cell-worktree/hardware/mechanical/printing_cell/reference/yourDroid_RBS14035_heater_datasheet.pdf) · [Source ledger](../hardware/SOURCES.md) · [Source lock](../hardware/SOURCES.lock)

| Cell BOM group | Qty and line totals (€), 3 December study | Subtotal |
|---|---|---:|
| Bed, frame and mounting, directly reusable | 1 heater RBS14035 26.95, 1 textured 235 mm PEI/magnet set 19.99, 1 tooling plate 45, 1 frame/support set 80, 3 M6 adjusters/pads as one set 15, 1 insulation set 10 | 196.94 |
| Power/protection, selection pending | 1 nominal ≥350 W 24 V PSU 50, 1 external DC switch/protection/terminal allowance 75 | 125 |
| Filament feed, layout subject to inlet | 1 holder 15, 2 m guide and clips 10 | 25 |
| Moving cables, connector subject to head/board | 1 carrier/conductors/clamps kit 120, 1 removable connector/strain relief 35 | 155 |
| Cabinet/fit-out and custom items | 1 cabinet 45, 1 fans/glands/hardware allowance 25, 1 brackets/tray/anchors allowance 30 | 100 |
| **Preliminary peripherals total** | Only the heater and PEI prices came from listings. Other lines are allowances. No purchases recorded. | **601.94** |

The design baseline is 24 V, 220 W with a seller-specified 100 kΩ NTC 3950. Nominal current is 9.17 A, nominal resistance 2.62 Ω, and the supplier's 190 °C maximum pertains to the heater. Heater switching and overall power allocation remain open. The old BOM labels the robot, coupling and Sprite as available and assigns zero incremental cost to SKR CAD/manuals. Physical Sprite/SKR inventory needs reconciliation with the team's recovery list. Main also has a head/electronics BOM estimating €386–1,310 essential with overlaps in PSU, protection and connectors. Its 150 W head-only PSU cannot supply the 220 W bed. The two budgets should be reconciled line by line before using a project total. [Peripheral BOM](../../printing-cell-worktree/docs/printing_cell_design.md#wp9--mechanical-bom-budgetary) · [Head/electronics BOM](../hardware/procurement/bom.md)

## 6. Integration discrepancies and decision dependencies

| Item | Recorded assumptions and unresolved issue |
|---|---|
| Datums | Candidate bed surface centre (0, −0.70, +0.05) m in base_link. CAD uses a bed-top origin, spool/cabinet YAML candidates in base coordinates. ROS attaches those obstacles to printing_cell with relative offsets. Changing bed pose in ROS also moves the cabinet/spool. Survey their independent table transforms and operator access before interpreting alternate poses. |
| Bed stack | Nominal 235 mm square. Assumed thicknesses in mm are 6 plate, 0.6 magnet, 0.5 PEI, 1.5 heater and 6 insulation. Confirm heater holes, adhesive, NTC curve, fastener clearance, cold/hot flatness and uniformity. |
| Frame | Support plate 330 × 330 × 10 mm, adjusters on 94 mm radius, 360 × 360 frame, 40 mm sections and 220 mm height. Holes, preload, bracket interfaces and table height remain estimates. ROS uses a lumped post envelope and omits the footprint of the bottom rails. CAD and ROS dimensions are maintained separately. |
| Filament | Spool Ø200 × 72 mm and generic holder. Guide BOM calls for 4 mm OD / 2 mm ID while YAML gives 6/4 mm and the solid route is drawn at Ø6 mm. Actual inlet, service loop, spool removal clearance and pull force are unmeasured. The ROS spool visual cylinder is vertical and its collision cylinder horizontal. CAD spool centre also has a different vertical offset from its stand datum. |
| Cabinet and power | Cabinet 320 × 250 × 140 mm, PSU placeholder 215 × 115 × 50, 25 mm ventilation allowance. Board outline input 103.75 × 70.25 × 2 mm. Board import is centred geometrically. Screw alignment, PSU/board interference, door/top, glands, cooling and thermal separation await a selected layout. SKR sustained bed-output current remains unverified. |
| Cable | Nominal service-loop radius 60 mm. Candidate product-family radii do not specify this harness. Link-wise flex/twist, tool connector, collision sweep and hot-surface separation remain unmeasured. |
| Head and robot | Coupling survey, actual TCP, tool envelope, inlet, mass, centre of gravity and harness limits determine which Sprite results need replacement. A K2 motor reference and nozzle family alone establish neither drive geometry nor heater/sensor/board compatibility. The recovered SIGMA is an available measurement baseline. |
| Evidence gap | No recorded physical temperatures, forces, dimensions, printed layers, validated emergency-stop chain or service life. Detailed STEP has local-only source geometry. Clearance and physical manufacture remain unqualified. |

## 7. Reproduce on the existing host

These commands target the populated local working directories. A new clone additionally needs the uncommitted source/configs, third-party resources and ROS Humble dependencies. CAD export regenerates files under generated/. To retain the snapshot exactly, run CAD regeneration from a copy of the populated hardware tree as shown below. The simulation commands target the feature worktree. Run each interactive launch in its own sourced shell.

```bash
CELL=/home/guerbej/Projet_3A/printing-cell-worktree
MAIN=/home/guerbej/Projet_3A/robotic_3d_printing_ws
git -C "$MAIN" worktree list
git -C "$CELL" status --short --untracked-files=all
git -C "$MAIN" status --short --untracked-files=all
git -C "$CELL" diff -- src/printhead_description/urdf/ur_with_printhead.urdf.xacro
cd "$CELL"
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash
colcon list
AUDIT=$(mktemp -d)
xacro src/printhead_description/urdf/ur_with_printhead.urdf.xacro \
  ur_type:=ur10e name:=ur10e head:=sprite_pro_axial include_printing_cell:=true > "$AUDIT/cell.urdf"
check_urdf "$AUDIT/cell.urdf"
ros2 launch printing_bringup moveit_cell.launch.py --show-args
python3 scripts/analyze_cell_placement.py --out "$AUDIT/screen"
python3 scripts/check_cell_poses.py --cell-xyz 0 -0.70 0.05 --out "$AUDIT/z050.json"
python3 scripts/check_cell_poses.py --cell-xyz 0 -0.70 0.15 --out "$AUDIT/z150.json"
python3 scripts/check_cell_poses.py --cell-xyz 0 -0.70 0.05 --cell-rpy 0.0872665 0 0 --out "$AUDIT/roll.json"
```

The client starts its own MoveIt instance on localhost ROS domain 88. Run cases sequentially. Inspect the JSON valid flags, error codes, fraction and point counts. A zero shell exit alone gives insufficient evidence of reachability.

```bash
# With the feature worktree overlay sourced, choose one interactive launch per shell.
ros2 launch printing_bringup view_cell.launch.py ur_type:=ur10e head:=sprite_pro_axial
ros2 launch printing_bringup moveit_cell.launch.py ur_type:=ur10e head:=sprite_pro_axial
# While the viewer is running, a separate shell on the same ROS domain can inspect the datum.
ros2 run tf2_ros tf2_echo base_link print_origin
```

```bash
# From the cell worktree. Use a fresh directory for the regenerated CAD.
CAD_REPLAY=$(mktemp -d)
cp -a hardware "$CAD_REPLAY/hardware"
python3 -m venv "$CAD_REPLAY/venv"
"$CAD_REPLAY/venv/bin/pip" install cadquery==2.7.0 PyYAML==6.0.4 matplotlib==3.10.9
MPLBACKEND=Agg "$CAD_REPLAY/venv/bin/python" "$CAD_REPLAY/hardware/mechanical/printing_cell/build_printing_cell.py"
ls -lh "$CAD_REPLAY/hardware/mechanical/printing_cell/generated"
# Inspect the existing electronics artifacts on main.
cd /home/guerbej/Projet_3A/robotic_3d_printing_ws
sha256sum hardware/firmware/marlin/dist/*/firmware.bin
cat hardware/firmware/marlin/dist/*/build_info.json
cat results/bench_mock/2026-12-03/summary.md
```

For compilation replay, the adjacent workstream documents `./hardware/firmware/marlin/build_marlin.sh` and `./hardware/firmware/marlin/build_marlin.sh sprite_pro_extruder_only`. After a build, its hardware-free mock entry point is `hardware/firmware/marlin/build/venv/bin/python hardware/firmware/marlin/tools/test_with_mock.py`. Use a disposable copy if preserving the existing dist and result files. These commands concern the old architecture.

## Appendix A. Cell workstream file inventory

One existing tracked source changed in this workstream, `src/printhead_description/urdf/ur_with_printhead.urdf.xacro` (+22 lines). The list below covers the 54 new cell files present in the feature worktree, including the generated files and reviewed data. The checkpoint itself is an additional new document on main.

```text
docs/printing_cell_design.md
hardware/mechanical/printing_cell/README.md
hardware/mechanical/printing_cell/build_printing_cell.py
hardware/mechanical/printing_cell/drawings/bed_stack_side_view.svg
hardware/mechanical/printing_cell/drawings/bed_top_view.svg
hardware/mechanical/printing_cell/generated/40x40_cell_rail_1_placeholder.step
hardware/mechanical/printing_cell/generated/40x40_cell_rail_2_placeholder.step
hardware/mechanical/printing_cell/generated/40x40_cell_rail_3_placeholder.step
hardware/mechanical/printing_cell/generated/40x40_cell_rail_4_placeholder.step
hardware/mechanical/printing_cell/generated/M6_adjuster_1_est.step
hardware/mechanical/printing_cell/generated/M6_adjuster_2_est.step
hardware/mechanical/printing_cell/generated/M6_adjuster_3_est.step
hardware/mechanical/printing_cell/generated/PSU_placeholder_envelope.step
hardware/mechanical/printing_cell/generated/PTFE_guide_route_visual_only.step
hardware/mechanical/printing_cell/generated/bed_plate_est_6mm.step
hardware/mechanical/printing_cell/generated/bed_riser_1_placeholder.step
hardware/mechanical/printing_cell/generated/bed_riser_2_placeholder.step
hardware/mechanical/printing_cell/generated/bed_riser_3_placeholder.step
hardware/mechanical/printing_cell/generated/enclosure_bottom_est.step
hardware/mechanical/printing_cell/generated/enclosure_door_est.step
hardware/mechanical/printing_cell/generated/enclosure_left_est.step
hardware/mechanical/printing_cell/generated/enclosure_rear_est.step
hardware/mechanical/printing_cell/generated/enclosure_right_est.step
hardware/mechanical/printing_cell/generated/heater_pad_est.step
hardware/mechanical/printing_cell/generated/magnetic_base_est.step
hardware/mechanical/printing_cell/generated/pei_sheet_est.step
hardware/mechanical/printing_cell/generated/printing_cell.step
hardware/mechanical/printing_cell/generated/printing_cell.stl
hardware/mechanical/printing_cell/generated/printing_cell_isometric.png
hardware/mechanical/printing_cell/generated/robot_harness_nominal_pose_visual_only.step
hardware/mechanical/printing_cell/generated/silicone_mount_1_est.step
hardware/mechanical/printing_cell/generated/silicone_mount_2_est.step
hardware/mechanical/printing_cell/generated/silicone_mount_3_est.step
hardware/mechanical/printing_cell/generated/spool_axle_placeholder.step
hardware/mechanical/printing_cell/generated/spool_holder_base_placeholder.step
hardware/mechanical/printing_cell/generated/spool_holder_mast_placeholder.step
hardware/mechanical/printing_cell/generated/spool_max_envelope_placeholder.step
hardware/mechanical/printing_cell/generated/support_plate_est.step
hardware/mechanical/printing_cell/generated/thermal_insulation_est.step
hardware/mechanical/printing_cell/printing_cell_params.yaml
hardware/mechanical/printing_cell/reference/yourDroid_RBS14035_heater_datasheet.pdf
results/printing_cell/moveit_check.json
results/printing_cell/moveit_check_layer_gap.json
results/printing_cell/placement/bed_placement_screen.png
results/printing_cell/placement/candidate_scores.csv
results/printing_cell/placement/candidate_scores.json
results/printing_cell/placement_pose_roll5deg.json
results/printing_cell/placement_pose_z050.json
results/printing_cell/placement_pose_z150.json
scripts/analyze_cell_placement.py
scripts/check_cell_poses.py
src/printhead_description/urdf/cell/printing_cell.xacro
src/printing_bringup/launch/moveit_cell.launch.py
src/printing_bringup/launch/view_cell.launch.py
```

## Appendix B. Working tree snapshots

These are complete Git porcelain listings of tracked changes and non-ignored untracked files at inspection, including parallel project work. Git status alone does not establish authorship. Local build/install/log outputs and ignored supplier originals are outside this listing.

<details>
<summary>printing-cell-worktree — 168 paths</summary>

```text
 M .gitignore
 M README.md
 M THIRD_PARTY_NOTICES.md
 M scripts/check_heads.py
 M scripts/fetch_third_party_heads.sh
 M scripts/render_heads.py
 M src/printhead_catalog/config/heads/meca500_ender3.yaml
 M src/printhead_catalog/config/heads/sigma_v3.yaml
 M src/printhead_catalog/config/heads/ur_slicer_endeffector.yaml
 M src/printhead_catalog/config/heads/ur_slicer_toolhead2.yaml
 M src/printhead_description/CMakeLists.txt
 M src/printhead_description/package.xml
 M src/printhead_description/urdf/printhead.xacro
 M src/printhead_description/urdf/ur_with_printhead.urdf.xacro
 M src/printing_bringup/launch/view_head.launch.py
 M src/printing_bringup/package.xml
?? Robotic_3D_Printing_Strategy_and_Simulation_Plan-1.pdf
?? docs/printing_cell_design.md
?? docs/sprite_pro_integration.md
?? hardware/README.md
?? hardware/SOURCES.lock
?? hardware/SOURCES.md
?? hardware/electronics/wiring/sprite_pro_to_skr_mini_e3_v3.dot
?? hardware/electronics/wiring/sprite_pro_to_skr_mini_e3_v3.md
?? hardware/electronics/wiring/sprite_pro_to_skr_mini_e3_v3.svg
?? hardware/firmware/marlin/README.md
?? hardware/firmware/marlin/apply_config.py
?? hardware/firmware/marlin/build_marlin.sh
?? hardware/firmware/marlin/config/sprite_pro_extruder_only.yaml
?? hardware/firmware/marlin/config/sprite_pro_standalone.yaml
?? hardware/firmware/marlin/dist/sprite_pro_extruder_only/build.log
?? hardware/firmware/marlin/dist/sprite_pro_extruder_only/overrides_applied.md
?? hardware/firmware/marlin/dist/sprite_pro_standalone/Configuration.h
?? hardware/firmware/marlin/dist/sprite_pro_standalone/Configuration_adv.h
?? hardware/firmware/marlin/dist/sprite_pro_standalone/build.log
?? hardware/firmware/marlin/dist/sprite_pro_standalone/build_info.json
?? hardware/firmware/marlin/dist/sprite_pro_standalone/firmware.bin
?? hardware/firmware/marlin/dist/sprite_pro_standalone/overrides_applied.md
?? hardware/mechanical/README.md
?? hardware/mechanical/adapters/generated/adapter_axial.step
?? hardware/mechanical/adapters/generated/adapter_axial.stl
?? hardware/mechanical/adapters/generated/adapter_offset.step
?? hardware/mechanical/adapters/generated/adapter_offset.stl
?? hardware/mechanical/adapters/generated/coupling_plate_sigma_replica.step
?? hardware/mechanical/adapters/generated/coupling_plate_sigma_replica.stl
?? hardware/mechanical/adapters/sprite_adapters.py
?? hardware/mechanical/assemblies/sprite_pro_axial_assembly.step
?? hardware/mechanical/assemblies/sprite_pro_mass_properties.json
?? hardware/mechanical/assemblies/sprite_pro_offset_assembly.step
?? hardware/mechanical/printing_cell/README.md
?? hardware/mechanical/printing_cell/build_printing_cell.py
?? hardware/mechanical/printing_cell/drawings/bed_stack_side_view.svg
?? hardware/mechanical/printing_cell/drawings/bed_top_view.svg
?? hardware/mechanical/printing_cell/generated/40x40_cell_rail_1_placeholder.step
?? hardware/mechanical/printing_cell/generated/40x40_cell_rail_2_placeholder.step
?? hardware/mechanical/printing_cell/generated/40x40_cell_rail_3_placeholder.step
?? hardware/mechanical/printing_cell/generated/40x40_cell_rail_4_placeholder.step
?? hardware/mechanical/printing_cell/generated/M6_adjuster_1_est.step
?? hardware/mechanical/printing_cell/generated/M6_adjuster_2_est.step
?? hardware/mechanical/printing_cell/generated/M6_adjuster_3_est.step
?? hardware/mechanical/printing_cell/generated/PSU_placeholder_envelope.step
?? hardware/mechanical/printing_cell/generated/PTFE_guide_route_visual_only.step
?? hardware/mechanical/printing_cell/generated/bed_plate_est_6mm.step
?? hardware/mechanical/printing_cell/generated/bed_riser_1_placeholder.step
?? hardware/mechanical/printing_cell/generated/bed_riser_2_placeholder.step
?? hardware/mechanical/printing_cell/generated/bed_riser_3_placeholder.step
?? hardware/mechanical/printing_cell/generated/enclosure_bottom_est.step
?? hardware/mechanical/printing_cell/generated/enclosure_door_est.step
?? hardware/mechanical/printing_cell/generated/enclosure_left_est.step
?? hardware/mechanical/printing_cell/generated/enclosure_rear_est.step
?? hardware/mechanical/printing_cell/generated/enclosure_right_est.step
?? hardware/mechanical/printing_cell/generated/heater_pad_est.step
?? hardware/mechanical/printing_cell/generated/magnetic_base_est.step
?? hardware/mechanical/printing_cell/generated/pei_sheet_est.step
?? hardware/mechanical/printing_cell/generated/printing_cell.step
?? hardware/mechanical/printing_cell/generated/printing_cell.stl
?? hardware/mechanical/printing_cell/generated/printing_cell_isometric.png
?? hardware/mechanical/printing_cell/generated/robot_harness_nominal_pose_visual_only.step
?? hardware/mechanical/printing_cell/generated/silicone_mount_1_est.step
?? hardware/mechanical/printing_cell/generated/silicone_mount_2_est.step
?? hardware/mechanical/printing_cell/generated/silicone_mount_3_est.step
?? hardware/mechanical/printing_cell/generated/spool_axle_placeholder.step
?? hardware/mechanical/printing_cell/generated/spool_holder_base_placeholder.step
?? hardware/mechanical/printing_cell/generated/spool_holder_mast_placeholder.step
?? hardware/mechanical/printing_cell/generated/spool_max_envelope_placeholder.step
?? hardware/mechanical/printing_cell/generated/support_plate_est.step
?? hardware/mechanical/printing_cell/generated/thermal_insulation_est.step
?? hardware/mechanical/printing_cell/printing_cell_params.yaml
?? hardware/mechanical/printing_cell/reference/yourDroid_RBS14035_heater_datasheet.pdf
?? hardware/mechanical/sprite_pro/drawings/adapter_axial_front.svg
?? hardware/mechanical/sprite_pro/drawings/adapter_axial_iso.svg
?? hardware/mechanical/sprite_pro/drawings/adapter_axial_side.svg
?? hardware/mechanical/sprite_pro/drawings/adapter_axial_top.svg
?? hardware/mechanical/sprite_pro/drawings/adapter_offset_front.svg
?? hardware/mechanical/sprite_pro/drawings/adapter_offset_iso.svg
?? hardware/mechanical/sprite_pro/drawings/adapter_offset_side.svg
?? hardware/mechanical/sprite_pro/drawings/adapter_offset_top.svg
?? hardware/mechanical/sprite_pro/processed_cad/sprite_pro_envelope_body.step
?? hardware/mechanical/sprite_pro/processed_cad/sprite_pro_envelope_body.stl
?? hardware/mechanical/sprite_pro/processed_cad/sprite_pro_envelope_hotend.step
?? hardware/mechanical/sprite_pro/processed_cad/sprite_pro_envelope_hotend.stl
?? hardware/mechanical/sprite_pro/sprite_pro_params.yaml
?? results/head_comparison/2026-12-03_bed/comparison.csv
?? results/head_comparison/2026-12-03_bed/comparison.md
?? results/head_comparison/2026-12-03_bed/fig_accessibility.png
?? results/head_comparison/2026-12-03_bed/fig_reachability.png
?? results/head_comparison/2026-12-03_bed/fig_reachable_area.png
?? results/head_comparison/2026-12-03_bed/fig_wrist_clearance.png
?? results/head_comparison/2026-12-03_bed/meca500_ender3.json
?? results/head_comparison/2026-12-03_bed/meta.json
?? results/head_comparison/2026-12-03_bed/run.log
?? results/head_comparison/2026-12-03_bed/sigma_v3.json
?? results/head_comparison/2026-12-03_bed/sprite_pro_axial.json
?? results/head_comparison/2026-12-03_bed/sprite_pro_offset.json
?? results/head_comparison/2026-12-03_workspace/comparison.csv
?? results/head_comparison/2026-12-03_workspace/comparison.md
?? results/head_comparison/2026-12-03_workspace/fig_accessibility.png
?? results/head_comparison/2026-12-03_workspace/fig_reachability.png
?? results/head_comparison/2026-12-03_workspace/fig_reachable_area.png
?? results/head_comparison/2026-12-03_workspace/fig_wrist_clearance.png
?? results/head_comparison/2026-12-03_workspace/meca500_ender3.json
?? results/head_comparison/2026-12-03_workspace/meta.json
?? results/head_comparison/2026-12-03_workspace/run.log
?? results/head_comparison/2026-12-03_workspace/sigma_v3.json
?? results/head_comparison/2026-12-03_workspace/sprite_pro_axial.json
?? results/head_comparison/2026-12-03_workspace/sprite_pro_offset.json
?? results/moveit_check/2026-12-03/meca500_ender3.json
?? results/moveit_check/2026-12-03/sigma_v3.json
?? results/moveit_check/2026-12-03/sprite_pro_axial.json
?? results/moveit_check/2026-12-03/sprite_pro_offset.json
?? results/moveit_check/2026-12-03/states_meca500_ender3.json
?? results/moveit_check/2026-12-03/states_sigma_v3.json
?? results/moveit_check/2026-12-03/states_sprite_pro_axial.json
?? results/moveit_check/2026-12-03/states_sprite_pro_offset.json
?? results/moveit_check/2026-12-03/summary.txt
?? results/printing_cell/moveit_check.json
?? results/printing_cell/moveit_check_layer_gap.json
?? results/printing_cell/placement/bed_placement_screen.png
?? results/printing_cell/placement/candidate_scores.csv
?? results/printing_cell/placement/candidate_scores.json
?? results/printing_cell/placement_pose_roll5deg.json
?? results/printing_cell/placement_pose_z050.json
?? results/printing_cell/placement_pose_z150.json
?? results/tf_tree/sprite_pro_axial_tf_tree.gv
?? results/tf_tree/sprite_pro_axial_tf_tree.pdf
?? scripts/analyze_cell_placement.py
?? scripts/analyze_heads.py
?? scripts/check_cell_poses.py
?? scripts/convert_sigma_cad.py
?? scripts/fetch_hardware_resources.sh
?? scripts/moveit_check.py
?? scripts/render_robot.py
?? scripts/report_head_comparison.py
?? scripts/sample_head_collisions.py
?? src/printhead_catalog/config/heads/sprite_pro_axial.yaml
?? src/printhead_catalog/config/heads/sprite_pro_offset.yaml
?? src/printhead_catalog/config/heads/ur_slicer_endeffector_ur10e.yaml
?? src/printhead_catalog/config/heads/wasp_ldm3.yaml
?? src/printhead_description/meshes/sprite_pro/adapter_axial.stl
?? src/printhead_description/meshes/sprite_pro/adapter_offset.stl
?? src/printhead_description/meshes/sprite_pro/coupling_plate_sigma.stl
?? src/printhead_description/meshes/sprite_pro/sprite_pro_body.stl
?? src/printhead_description/meshes/sprite_pro/sprite_pro_hotend.stl
?? src/printhead_description/srdf/ur_with_printhead.srdf.xacro
?? src/printhead_description/urdf/cell/printing_cell.xacro
?? src/printing_bringup/launch/moveit_cell.launch.py
?? src/printing_bringup/launch/moveit_head.launch.py
?? src/printing_bringup/launch/view_cell.launch.py
```

</details>

<details>
<summary>robotic_3d_printing_ws — 237 paths</summary>

```text
 M .gitignore
 M README.md
 M THIRD_PARTY_NOTICES.md
 M scripts/check_heads.py
 M scripts/fetch_third_party_heads.sh
 M scripts/render_heads.py
 M src/printhead_catalog/config/heads/meca500_ender3.yaml
 M src/printhead_catalog/config/heads/sigma_v3.yaml
 M src/printhead_catalog/config/heads/ur_slicer_endeffector.yaml
 M src/printhead_catalog/config/heads/ur_slicer_toolhead2.yaml
 M src/printhead_description/CMakeLists.txt
 M src/printhead_description/package.xml
 M src/printhead_description/urdf/printhead.xacro
 M src/printing_bringup/launch/view_head.launch.py
 M src/printing_bringup/package.xml
?? Robotic_3D_Printing_Strategy_and_Simulation_Plan-1.pdf
?? docs/2026-12-03_codex_mechanical_peripherals_printing_cell_checkpoint.md
?? docs/checkpoint_claude-code_sprite-pro-integration_2026-12-03.md
?? docs/sprite_pro_integration.md
?? hardware/README.md
?? hardware/SOURCES.lock
?? hardware/SOURCES.md
?? hardware/electronics/analysis/README.md
?? hardware/electronics/analysis/pinout_crosscheck.md
?? hardware/electronics/analysis/pinout_crosscheck.py
?? hardware/electronics/analysis/thermistor_check.md
?? hardware/electronics/analysis/thermistor_check.py
?? hardware/electronics/electrical_design.md
?? hardware/electronics/schematic/draw_schematic.py
?? hardware/electronics/schematic/sprite_pro_power_schematic.png
?? hardware/electronics/schematic/sprite_pro_power_schematic.svg
?? hardware/electronics/wiring/sprite_pro_to_skr_mini_e3_v3.dot
?? hardware/electronics/wiring/sprite_pro_to_skr_mini_e3_v3.md
?? hardware/electronics/wiring/sprite_pro_to_skr_mini_e3_v3.svg
?? hardware/firmware/marlin/README.md
?? hardware/firmware/marlin/apply_config.py
?? hardware/firmware/marlin/build_marlin.sh
?? hardware/firmware/marlin/config/sprite_pro_extruder_only.yaml
?? hardware/firmware/marlin/config/sprite_pro_standalone.yaml
?? hardware/firmware/marlin/dist/sprite_pro_extruder_only/Configuration.h
?? hardware/firmware/marlin/dist/sprite_pro_extruder_only/Configuration_adv.h
?? hardware/firmware/marlin/dist/sprite_pro_extruder_only/build.log
?? hardware/firmware/marlin/dist/sprite_pro_extruder_only/build_info.json
?? hardware/firmware/marlin/dist/sprite_pro_extruder_only/firmware.bin
?? hardware/firmware/marlin/dist/sprite_pro_extruder_only/overrides_applied.md
?? hardware/firmware/marlin/dist/sprite_pro_standalone/Configuration.h
?? hardware/firmware/marlin/dist/sprite_pro_standalone/Configuration_adv.h
?? hardware/firmware/marlin/dist/sprite_pro_standalone/build.log
?? hardware/firmware/marlin/dist/sprite_pro_standalone/build_info.json
?? hardware/firmware/marlin/dist/sprite_pro_standalone/firmware.bin
?? hardware/firmware/marlin/dist/sprite_pro_standalone/overrides_applied.md
?? hardware/firmware/marlin/tools/mock_marlin.py
?? hardware/firmware/marlin/tools/sprite_diag.py
?? hardware/firmware/marlin/tools/test_with_mock.py
?? hardware/mechanical/README.md
?? hardware/mechanical/adapters/generated/adapter_axial.step
?? hardware/mechanical/adapters/generated/adapter_axial.stl
?? hardware/mechanical/adapters/generated/adapter_offset.step
?? hardware/mechanical/adapters/generated/adapter_offset.stl
?? hardware/mechanical/adapters/generated/coupling_plate_sigma_replica.step
?? hardware/mechanical/adapters/generated/coupling_plate_sigma_replica.stl
?? hardware/mechanical/adapters/sprite_adapters.py
?? hardware/mechanical/assemblies/sprite_pro_axial_assembly.step
?? hardware/mechanical/assemblies/sprite_pro_mass_properties.json
?? hardware/mechanical/assemblies/sprite_pro_offset_assembly.step
?? hardware/mechanical/sprite_pro/drawings/adapter_axial_front.svg
?? hardware/mechanical/sprite_pro/drawings/adapter_axial_iso.svg
?? hardware/mechanical/sprite_pro/drawings/adapter_axial_side.svg
?? hardware/mechanical/sprite_pro/drawings/adapter_axial_top.svg
?? hardware/mechanical/sprite_pro/drawings/adapter_offset_front.svg
?? hardware/mechanical/sprite_pro/drawings/adapter_offset_iso.svg
?? hardware/mechanical/sprite_pro/drawings/adapter_offset_side.svg
?? hardware/mechanical/sprite_pro/drawings/adapter_offset_top.svg
?? hardware/mechanical/sprite_pro/processed_cad/sprite_pro_envelope_body.step
?? hardware/mechanical/sprite_pro/processed_cad/sprite_pro_envelope_body.stl
?? hardware/mechanical/sprite_pro/processed_cad/sprite_pro_envelope_hotend.step
?? hardware/mechanical/sprite_pro/processed_cad/sprite_pro_envelope_hotend.stl
?? hardware/mechanical/sprite_pro/sprite_pro_params.yaml
?? hardware/mechanical/tools/step_features.py
?? hardware/procurement/bom.csv
?? hardware/procurement/bom.md
?? hardware/procurement/make_bom.py
?? results/bench_mock/2026-12-03/estop/113958_estop.jsonl
?? results/bench_mock/2026-12-03/estop/113958_estop_result.json
?? results/bench_mock/2026-12-03/extrude_cold/113834_extrude-cold.jsonl
?? results/bench_mock/2026-12-03/extrude_cold/113834_extrude-cold_result.json
?? results/bench_mock/2026-12-03/extrude_cold_refused_without_flag/113832_extrude-cold.jsonl
?? results/bench_mock/2026-12-03/heat_no_rise_detected/113856_heat.jsonl
?? results/bench_mock/2026-12-03/heat_no_rise_detected/113856_heat_result.json
?? results/bench_mock/2026-12-03/heat_ok/113840_heat.jsonl
?? results/bench_mock/2026-12-03/heat_ok/113840_heat_result.json
?? results/bench_mock/2026-12-03/heat_open_thermistor_detected/113853_heat.jsonl
?? results/bench_mock/2026-12-03/heat_open_thermistor_detected/113853_heat_result.json
?? results/bench_mock/2026-12-03/heat_refused_above_cap/113838_heat.jsonl
?? results/bench_mock/2026-12-03/heat_refused_without_approval/113836_heat.jsonl
?? results/bench_mock/2026-12-03/heat_runaway_detected/113849_heat.jsonl
?? results/bench_mock/2026-12-03/heat_runaway_detected/113849_heat_result.json
?? results/bench_mock/2026-12-03/selftest/113825_selftest.jsonl
?? results/bench_mock/2026-12-03/selftest/113825_selftest_result.json
?? results/bench_mock/2026-12-03/summary.md
?? results/head_comparison/2026-12-03_bed/comparison.csv
?? results/head_comparison/2026-12-03_bed/comparison.md
?? results/head_comparison/2026-12-03_bed/fig_accessibility.png
?? results/head_comparison/2026-12-03_bed/fig_reachability.png
?? results/head_comparison/2026-12-03_bed/fig_reachable_area.png
?? results/head_comparison/2026-12-03_bed/fig_wrist_clearance.png
?? results/head_comparison/2026-12-03_bed/meca500_ender3.json
?? results/head_comparison/2026-12-03_bed/meta.json
?? results/head_comparison/2026-12-03_bed/run.log
?? results/head_comparison/2026-12-03_bed/sigma_v3.json
?? results/head_comparison/2026-12-03_bed/sprite_pro_axial.json
?? results/head_comparison/2026-12-03_bed/sprite_pro_offset.json
?? results/head_comparison/2026-12-03_v1_regression/comparison.csv
?? results/head_comparison/2026-12-03_v1_regression/comparison.md
?? results/head_comparison/2026-12-03_v1_regression/fig_accessibility.png
?? results/head_comparison/2026-12-03_v1_regression/fig_reachability.png
?? results/head_comparison/2026-12-03_v1_regression/fig_reachable_area.png
?? results/head_comparison/2026-12-03_v1_regression/fig_wrist_clearance.png
?? results/head_comparison/2026-12-03_v1_regression/meta.json
?? results/head_comparison/2026-12-03_v1_regression/sprite_pro_axial.json
?? results/head_comparison/2026-12-03_v2_bed/comparison.csv
?? results/head_comparison/2026-12-03_v2_bed/comparison.md
?? results/head_comparison/2026-12-03_v2_bed/fig_accessibility.png
?? results/head_comparison/2026-12-03_v2_bed/fig_reachability.png
?? results/head_comparison/2026-12-03_v2_bed/fig_reachable_area.png
?? results/head_comparison/2026-12-03_v2_bed/fig_wrist_clearance.png
?? results/head_comparison/2026-12-03_v2_bed/meca500_ender3.json
?? results/head_comparison/2026-12-03_v2_bed/meta.json
?? results/head_comparison/2026-12-03_v2_bed/sigma_v3.json
?? results/head_comparison/2026-12-03_v2_bed/sprite_pro_axial.json
?? results/head_comparison/2026-12-03_v2_bed/sprite_pro_offset.json
?? results/head_comparison/2026-12-03_v2_workspace/comparison.csv
?? results/head_comparison/2026-12-03_v2_workspace/comparison.md
?? results/head_comparison/2026-12-03_v2_workspace/fig_accessibility.png
?? results/head_comparison/2026-12-03_v2_workspace/fig_reachability.png
?? results/head_comparison/2026-12-03_v2_workspace/fig_reachable_area.png
?? results/head_comparison/2026-12-03_v2_workspace/fig_wrist_clearance.png
?? results/head_comparison/2026-12-03_v2_workspace/meca500_ender3.json
?? results/head_comparison/2026-12-03_v2_workspace/meta.json
?? results/head_comparison/2026-12-03_v2_workspace/sigma_v3.json
?? results/head_comparison/2026-12-03_v2_workspace/sprite_pro_axial.json
?? results/head_comparison/2026-12-03_v2_workspace/sprite_pro_offset.json
?? results/head_comparison/2026-12-03_workspace/comparison.csv
?? results/head_comparison/2026-12-03_workspace/comparison.md
?? results/head_comparison/2026-12-03_workspace/fig_accessibility.png
?? results/head_comparison/2026-12-03_workspace/fig_reachability.png
?? results/head_comparison/2026-12-03_workspace/fig_reachable_area.png
?? results/head_comparison/2026-12-03_workspace/fig_wrist_clearance.png
?? results/head_comparison/2026-12-03_workspace/meca500_ender3.json
?? results/head_comparison/2026-12-03_workspace/meta.json
?? results/head_comparison/2026-12-03_workspace/run.log
?? results/head_comparison/2026-12-03_workspace/sigma_v3.json
?? results/head_comparison/2026-12-03_workspace/sprite_pro_axial.json
?? results/head_comparison/2026-12-03_workspace/sprite_pro_offset.json
?? results/moveit_check/2026-12-03/meca500_ender3.json
?? results/moveit_check/2026-12-03/sigma_v3.json
?? results/moveit_check/2026-12-03/sprite_pro_axial.json
?? results/moveit_check/2026-12-03/sprite_pro_offset.json
?? results/moveit_check/2026-12-03/states_meca500_ender3.json
?? results/moveit_check/2026-12-03/states_sigma_v3.json
?? results/moveit_check/2026-12-03/states_sprite_pro_axial.json
?? results/moveit_check/2026-12-03/states_sprite_pro_offset.json
?? results/moveit_check/2026-12-03/summary.txt
?? results/sensitivity/2026-12-03_bed/comparison.csv
?? results/sensitivity/2026-12-03_bed/comparison.md
?? results/sensitivity/2026-12-03_bed/fig_accessibility.png
?? results/sensitivity/2026-12-03_bed/fig_reachability.png
?? results/sensitivity/2026-12-03_bed/fig_reachable_area.png
?? results/sensitivity/2026-12-03_bed/fig_wrist_clearance.png
?? results/sensitivity/2026-12-03_bed/meta.json
?? results/sensitivity/2026-12-03_bed/sensitivity.csv
?? results/sensitivity/2026-12-03_bed/sensitivity.md
?? results/sensitivity/2026-12-03_bed/sprite_pro_axial__back10.json
?? results/sensitivity/2026-12-03_bed/sprite_pro_axial__back20.json
?? results/sensitivity/2026-12-03_bed/sprite_pro_axial__h59.json
?? results/sensitivity/2026-12-03_bed/sprite_pro_axial__h69.json
?? results/sensitivity/2026-12-03_bed/sprite_pro_axial__latm5.json
?? results/sensitivity/2026-12-03_bed/sprite_pro_axial__latp5.json
?? results/sensitivity/2026-12-03_bed/sprite_pro_axial__m288.json
?? results/sensitivity/2026-12-03_bed/sprite_pro_axial__m397.json
?? results/sensitivity/2026-12-03_bed/sprite_pro_axial__nominal.json
?? results/sensitivity/2026-12-03_bed/sprite_pro_axial__prot09.json
?? results/sensitivity/2026-12-03_bed/sprite_pro_axial__prot19.json
?? results/sensitivity/2026-12-03_bed/sprite_pro_offset__back10.json
?? results/sensitivity/2026-12-03_bed/sprite_pro_offset__back20.json
?? results/sensitivity/2026-12-03_bed/sprite_pro_offset__h69.json
?? results/sensitivity/2026-12-03_bed/sprite_pro_offset__latm5.json
?? results/sensitivity/2026-12-03_bed/sprite_pro_offset__latp5.json
?? results/sensitivity/2026-12-03_bed/sprite_pro_offset__m288.json
?? results/sensitivity/2026-12-03_bed/sprite_pro_offset__m397.json
?? results/sensitivity/2026-12-03_bed/sprite_pro_offset__nominal.json
?? results/sensitivity/2026-12-03_bed/sprite_pro_offset__prot09.json
?? results/sensitivity/2026-12-03_bed/sprite_pro_offset__prot19.json
?? results/sensitivity/2026-12-03_traj/fig_joint_traces.png
?? results/sensitivity/2026-12-03_traj/meta.json
?? results/sensitivity/2026-12-03_traj/sprite_pro_axial__back10.json
?? results/sensitivity/2026-12-03_traj/sprite_pro_axial__back20.json
?? results/sensitivity/2026-12-03_traj/sprite_pro_axial__h59.json
?? results/sensitivity/2026-12-03_traj/sprite_pro_axial__h69.json
?? results/sensitivity/2026-12-03_traj/sprite_pro_axial__latm5.json
?? results/sensitivity/2026-12-03_traj/sprite_pro_axial__latp5.json
?? results/sensitivity/2026-12-03_traj/sprite_pro_axial__m288.json
?? results/sensitivity/2026-12-03_traj/sprite_pro_axial__m397.json
?? results/sensitivity/2026-12-03_traj/sprite_pro_axial__nominal.json
?? results/sensitivity/2026-12-03_traj/sprite_pro_axial__prot09.json
?? results/sensitivity/2026-12-03_traj/sprite_pro_axial__prot19.json
?? results/sensitivity/2026-12-03_traj/summary.md
?? results/tf_tree/sprite_pro_axial_tf_tree.gv
?? results/tf_tree/sprite_pro_axial_tf_tree.pdf
?? results/trajectory_feasibility/2026-12-03_v2/fig_joint_traces.png
?? results/trajectory_feasibility/2026-12-03_v2/meca500_ender3.json
?? results/trajectory_feasibility/2026-12-03_v2/meta.json
?? results/trajectory_feasibility/2026-12-03_v2/sigma_v3.json
?? results/trajectory_feasibility/2026-12-03_v2/sprite_pro_axial.json
?? results/trajectory_feasibility/2026-12-03_v2/sprite_pro_offset.json
?? results/trajectory_feasibility/2026-12-03_v2/summary.md
?? scripts/analyze_heads.py
?? scripts/convert_sigma_cad.py
?? scripts/fetch_hardware_resources.sh
?? scripts/moveit_check.py
?? scripts/render_robot.py
?? scripts/report_head_comparison.py
?? scripts/report_sensitivity.py
?? scripts/run_v2_simulation.sh
?? scripts/sample_head_collisions.py
?? scripts/trajectory_feasibility.py
?? src/printhead_catalog/config/heads/sprite_pro_axial.yaml
?? src/printhead_catalog/config/heads/sprite_pro_offset.yaml
?? src/printhead_catalog/config/heads/ur_slicer_endeffector_ur10e.yaml
?? src/printhead_catalog/config/heads/wasp_ldm3.yaml
?? src/printhead_description/meshes/sprite_pro/adapter_axial.stl
?? src/printhead_description/meshes/sprite_pro/adapter_offset.stl
?? src/printhead_description/meshes/sprite_pro/coupling_plate_sigma.stl
?? src/printhead_description/meshes/sprite_pro/sprite_pro_body.stl
?? src/printhead_description/meshes/sprite_pro/sprite_pro_hotend.stl
?? src/printhead_description/srdf/ur_with_printhead.srdf.xacro
?? src/printing_bringup/launch/moveit_head.launch.py
```

</details>
