# Checkpoint: Sprite Pro integration workstream (Claude Code agent), 2026-12-03

Projet 3A -- S9 · workspace `robotic_3d_printing_ws` (main worktree) · author: Claude Code agent, working for
the student team.

This is a **consolidation report, written before the next hardware decision**. It changes no code and no
hardware choice. It records:
- what this workstream built and what was actually executed;
- what is only proposed;
- how each piece would survive a move to the **Creality K2 extrusion assembly + K2 toolhead board +
  Creality's open-source Klipper**, which the team is now considering. The migration is not implemented.

Status words used throughout:

| Word | Meaning |
|---|---|
| **Tested** | ran on this machine, output checked; result file named |
| **Built** | produced or compiled, but not run against hardware |
| **Written** | document or design, not executed |
| **Proposed** | described as a next step, nothing implemented |

**Nothing in this workstream has touched physical hardware.** No board was flashed, nothing was
energised, and no part was machined.

---

## 0. Scope and ownership

| Workstream | Location | Covered here |
|---|---|---|
| **Print-head catalogue, Sprite Pro integration, simulation v1/v2, electronics, Marlin, BOM** (this agent) | `/home/guerbej/Projet_3A/robotic_3d_printing_ws`, branch `main` | yes |
| Printing-cell mechanical design (`docs/printing_cell_design.md`, `scripts/analyze_cell_placement.py`, `scripts/check_cell_poses.py`) | separate worktree `/home/guerbej/Projet_3A/printing-cell-worktree`, branch `feature/printing-cell` | **no**: another workstream. Listed only so it is not mistaken for this one. Its `docs/sprite_pro_integration.md` is an older copy (22.7 KB) of this workstream's report (40 KB). |
| `simulation_cube_ur10e_v1_2026-11-19.webm` (workspace root, git-ignored) | main worktree | not produced in this workstream's 2026-12-03 sessions; origin not traced |

---

## 1. Completed tasks

| # | Task | Status | Evidence |
|---|---|---|---|
| C1 | Phase 0 audit: ROS 2 Humble deps present, no docker | Tested (2026-11-19) | project memory; README |
| C2 | Phase 1: head catalogue, generic head xacro, headless checks, viewer | **Committed** `be76ade` (+ `d0bde3b`, `ed51e5a`, `7553df3`) | `src/`, `scripts/check_heads.py` |
| C3 | Catalogue extensions after Phase 1: `ur_slicer_endeffector_ur10e` (spacer for the UR10e wrist), `wasp_ldm3` (clay, mount STL only), SIGMA V3 rebuilt from the previous team's `Prototype_final` STEP | Built, checked by `check_heads.py`; **uncommitted** | `config/heads/*.yaml`, `scripts/convert_sigma_cad.py` |
| C4 | Sprite Pro parametric model: params file with a status tag per value; CadQuery envelope; adapters A (axial) and B (offset) on the SIGMA V3 coupling plate; STEP/STL/SVG; head YAMLs | Built; **adapters NOT released** (placeholder holes) | `hardware/mechanical/` |
| C5 | URDF/SRDF integration: xacro `frames:` list, `nozzle_tcp` `parent:`, SRDF that reuses UR's own and adds the head, `moveit_head.launch.py` | Tested | `results/moveit_check/2026-12-03/summary.txt` |
| C6 | MoveIt cross-check (TF, FK, IK on `nozzle_tcp` with `ur_manipulator`, FCL vs MoveIt collision agreement) for 4 heads | Tested | same |
| C7 | Head comparison v1 (bed + workspace): reach, tilt accessibility, wrist clearance, mass/CoG/moment | Tested; **kept unchanged** | `results/head_comparison/2026-12-03_bed`, `_workspace` |
| C8 | Simulation v2 corrections: cell-centred area + boundary uncertainty; numerical vs physical accuracy; continuous-trajectory checker; sensitivity to uncertain Sprite geometry; q6 cable window | Tested | `_v2_bed`, `_v2_workspace`, `_v1_regression`, `results/trajectory_feasibility/`, `results/sensitivity/` |
| C9 | Search for Sprite CAD and back-plate geometry | Done as far as possible. Only top-face Ø2.6 × 2 holes 48.0/48.3 mm apart were cross-checked (two third-party models). The back face is still unknown. | `hardware/mechanical/README.md` §Search, `hardware/SOURCES.md` |
| C10 | STEP feature extractor (bbox, cylinders by diameter and axis, hole pairs) | Tested on the SEFC third-party STEP | `hardware/mechanical/tools/step_features.py` |
| C11 | Three-source pinout cross-check of the 24-pin head cable | Tested: 24/24 pins agree (community image, 7Up KiCad PCB, Snolte Eagle sch) | `hardware/electronics/analysis/pinout_crosscheck.md` |
| C12 | Thermistor-table check (B3950 vs Marlin type 1) | Tested (computation on Marlin tables) | `analysis/thermistor_check.md` |
| C13 | Electrical design: ratings (confirmed vs assumed), power budget, PSU, fuses, connectors, robot harness, safety architecture L0–L3 | Written | `hardware/electronics/electrical_design.md` |
| C14 | Preliminary power/safety schematic and wiring diagram | Built (generated SVG/PNG) | `schematic/`, `wiring/` |
| C15 | Marlin 2.1.3 reproducible build: pinned sources, YAML overrides with reasons, assertions on 10 thermal-safety defaults | Built, bit-reproducible, **not flashed** | `hardware/firmware/marlin/` |
| C16 | Extrusion without XYZ/endstops/homing: source analysis + Y/Z-less variant | Built (both configs compile); decision: keep the standard config | `hardware/firmware/marlin/README.md` |
| C17 | Bench diagnostic tool + Marlin mock + scenario test | Tested **against the mock only** | `tools/sprite_diag.py`, `results/bench_mock/2026-12-03/summary.md` |
| C18 | BOM: references, quantities, price estimates, compatibility, uncertainty; essential vs optional | Written (generated) | `hardware/procurement/bom.md` |
| C19 | Integration report + overview web page | Written; page published privately: https://claude.ai/artifact/KCoLv9FHXHGE7f8xwjxuiT | `docs/sprite_pro_integration.md`, `renders/overview_page/` |

## 2. Partially completed tasks

| # | Task | Done | Missing |
|---|---|---|---|
| P1 | Sprite adapter (config A) | parametric CAD, STEP, drawings, sensitivity to every uncertain dimension | real back-face hole pattern, nozzle protrusion/position, body height, mass. **Release blocked by design.** |
| P2 | Pinout of the *Pro* cable | three sources agree, but all describe the **Ender-3 S1** cable | ohmmeter check on the actual Pro kit |
| P3 | Thermistor type | conflict found and quantified (≈ 24 °C under-read at 260 °C if B3950 is read as type 1); targets capped at 250 °C | two-point measurement on hardware |
| P4 | Safety architecture | layers L0–L3 specified, schematic drawn | relay model and temperature limiter not chosen with the lab; no wiring built; no lab approval |
| P5 | Robot harness | conductor list, cable class (igus CFROBOT), arm guide (triflex R) | supplier quote, torsion data, real routing → actual q6 window |
| P6 | Trajectory feasibility | own analytic checker (continuity, limits, singularities, q6 window, speed, collisions) | cross-check with MoveIt `compute_cartesian_path` / Pilz LIN; travel moves between lines |
| P7 | Sprite CAD retrieval | all public routes tried; GrabCAD needs a login; Printables API denied by the tool permission system (not retried) | manual download by a team member, or measurement of the part |

## 3. Tasks not started (proposed only)

- **Phase 2:** `printing_moveit_config` package, bed in the planning scene, Pilz LIN for print moves, q6
  window as a joint constraint.
- **Phase 3:** mock extruder node, 3-layer test square, extrusion-synchronisation test (Ė = dE/ds · v_TCP).
- **Phase 4:** G-code-driven printing (from MECA500 `msr_gcode`, Apache-2.0).
- **Phase 5:** URSim.
- **Hardware:**
  - flashing the SKR;
  - cold bench (`selftest`, `extrude-cold`);
  - hot tests;
  - PID autotune;
  - weighing the head;
  - UR payload / TCP calibration;
  - bed probing in the robot frame.
- **Manufacturing:** final adapter CAD in SolidWorks or MecAgent (kept as the intended tools; not used yet).
- **Anything K2/Klipper:**
  - no K2 resource has been retrieved or read yet;
  - no K2 model, configuration or measurement exists in this workstream.

---

## 4. New and modified files (this workstream, uncommitted)

The repository has 36 entries in `git status`: 15 tracked files modified (+342 / −168 lines) and 21
untracked entries. Directories are counted once each.

**Modified tracked files**
- `.gitignore`:
  - previous-team material;
  - fetched third-party `original/` folders;
  - Marlin build tree;
  - sensitivity CAD variants.
- `README.md`, `THIRD_PARTY_NOTICES.md`.
- `scripts/check_heads.py`, `scripts/fetch_third_party_heads.sh`, `scripts/render_heads.py`.
- Head YAMLs: `meca500_ender3`, `sigma_v3` (rebuilt from the previous team's STEP), `ur_slicer_endeffector`,
  `ur_slicer_toolhead2`.
- `src/printhead_description/{CMakeLists.txt, package.xml, urdf/printhead.xacro}`: `frames:`, `parent:`
  and SRDF install.
- `src/printing_bringup/{package.xml, launch/view_head.launch.py}`.

**New (untracked)**

| Area | Files |
|---|---|
| Docs | `docs/sprite_pro_integration.md`, **this file** |
| Head catalogue | `config/heads/{sprite_pro_axial, sprite_pro_offset, ur_slicer_endeffector_ur10e, wasp_ldm3}.yaml` |
| Description | `src/printhead_description/meshes/sprite_pro/`, `srdf/ur_with_printhead.srdf.xacro` |
| Bringup | `launch/moveit_head.launch.py` |
| Scripts | `analyze_heads.py`, `report_head_comparison.py`, `trajectory_feasibility.py`, `report_sensitivity.py`, `run_v2_simulation.sh`, `moveit_check.py`, `sample_head_collisions.py`, `render_robot.py`, `convert_sigma_cad.py`, `fetch_hardware_resources.sh` |
| Hardware | the whole `hardware/` tree (mechanical, electronics, firmware, procurement, `SOURCES.md`, `SOURCES.lock`) |
| Results | the whole `results/` tree (35 MB tracked-to-be; CAD variants ignored) |
| Other | `Robotic_3D_Printing_Strategy_and_Simulation_Plan-1.pdf` (user-supplied, 2026-11-19; decide whether to commit) |

**Git-ignored, reproducible or not for redistribution**
- `hardware/**/original/`: fetched third-party files, sha256 in `SOURCES.lock`.
- `hardware/firmware/marlin/build/`: 1.5 GB (venv, Marlin checkout, .pio).
- `results/sensitivity/variants/`.
- `renders/`.
- `third_party/`.
- `General/`, `tete/`: the previous SIGMA team's material, never to be committed.

## 5. CAD models and STEP assemblies generated

All are generated by `hardware/mechanical/adapters/sprite_adapters.py` from `sprite_pro_params.yaml`,
except SIGMA (from `scripts/convert_sigma_cad.py`).

| File | Content | Status |
|---|---|---|
| `mechanical/sprite_pro/processed_cad/sprite_pro_envelope_{body,hotend}.{step,stl}` | Sprite Pro **envelope** (box body + block/hex/cone hot end) | estimated geometry, not manufacturer CAD |
| `mechanical/adapters/generated/adapter_{axial,offset}.{step,stl}` | L-brackets A / B on the SIGMA plate tab (4 × M5) | **not released**: placeholder Sprite holes |
| `mechanical/adapters/generated/coupling_plate_sigma_replica.{step,stl}` | replica of the SIGMA V3 coupling plate interface (no SIGMA CAD redistributed) | derived from the previous team's STEP |
| `mechanical/assemblies/sprite_pro_{axial,offset}_assembly.step` | plate + adapter + Sprite envelope | estimated |
| `mechanical/assemblies/sprite_pro_mass_properties.json` | masses, CoG | estimated densities and masses |
| `mechanical/sprite_pro/drawings/adapter_{axial,offset}_{front,side,top,iso}.svg` | hidden-line views | not dimensioned drawings |
| `src/printhead_description/meshes/sprite_pro/*` | collision/visual meshes for the URDF | generated |
| `results/sensitivity/variants/` (ignored) | 11 A variants + 10 B variants (B invalid at h59) | regenerated by `run_v2_simulation.sh` |
| `third_party/sigma_v3_cad/` (ignored) | SIGMA V3 head + plate meshes from `Prototype_final` | internal, not redistributed |

## 6. Software packages implemented

- **ROS 2 packages** (`colcon`):
  - `printhead_catalog`: YAML per head;
  - `printhead_description`: generic xacro macro, UR + head URDF, SRDF;
  - `printing_bringup`: `view_head.launch.py`, `moveit_head.launch.py`.
- **Not yet created:** `printing_moveit_config`, `printing_interfaces`, `mock_extruder`, `printing_demos`
  (Phases 2–3).
- **Analysis tools** (Python, outside colcon): `analyze_heads.py` (v2, `--grid cells|nodes`,
  `--head-yaml`), `trajectory_feasibility.py`, `report_*`, `moveit_check.py`, `sample_head_collisions.py`,
  `render_robot.py`, `step_features.py`, `pinout_crosscheck.py`, `thermistor_check.py`,
  `draw_schematic.py`, `make_bom.py`.
- **Firmware tooling:** `build_marlin.sh` + `apply_config.py` (YAML → `Configuration*.h`, with `expect`
  assertions), `sprite_diag.py` (pyserial bench CLI), `mock_marlin.py` (pty Marlin look-alike with a
  thermal model and fault injection), `test_with_mock.py`.

## 7. Builds and tests actually executed

| What | When | Result |
|---|---|---|
| `colcon build` of the 3 packages | 2026-11-19 and 2026-12-03 | OK |
| `check_heads.py`: xacro → URDF for every head × {UR3e, UR10e} | 2026-12-03 | 18/18 pass |
| `moveit_check.py` (move_group launched headless, 4 heads) | 2026-12-03 | TF OK; FK at home error 0.0000 mm; IK on `nozzle_tcp` 6/6 per head (max position error ≤ 0.010 mm, IK tolerance); FCL vs MoveIt agreement 10/10 colliding + 10/10 free per head |
| `analyze_heads.py` v1 (bed, workspace) | 2026-12-03 | results §8.1 |
| `analyze_heads.py --grid nodes` regression | 2026-12-03 | reproduces all v1 grids and 0.8925 m² exactly |
| `analyze_heads.py` v2 (bed, workspace) | 2026-12-03 | §8.2 |
| `trajectory_feasibility.py` (4 heads × 7 paths × q6 window 180/360) | 2026-12-03 | §8.3 |
| Sensitivity: 11 + 10 variants through `analyze_heads.py`; 11 A variants through `trajectory_feasibility.py` | 2026-12-03 (rerun after the cone fix) | §8.4 |
| Nominal regression after the CAD cone fix | 2026-12-03 | YAMLs + STLs byte-identical to the catalogue |
| `build_marlin.sh` standalone + extruder_only, twice clean | 2026-12-03 | SUCCESS; identical sha256 on both builds (§10) |
| `test_with_mock.py` (sprite_diag vs mock with fault injection) | 2026-12-03 | 10/10 scenarios gave the expected exit code |
| `pinout_crosscheck.py` | 2026-12-03 | 24/24 pins agree |
| `step_features.py` on the SEFC STEP | 2026-12-03 | Ø2.6 hole pair, 48.0 mm |
| `make_bom.py`, `draw_schematic.py`, graphviz wiring | 2026-12-03 | generated without error |
| pyflakes on the new Python | 2026-12-03 | clean after one fix |
| **Not executed** | | any hardware test; flashing; URSim; MoveIt Cartesian path cross-check; `colcon test` (no unit tests exist yet) |

## 8. Quantitative results (simulation only, UR10e, estimated head geometry)

Bed: 1.0 × 0.8 m in front of the robot (y −0.3…−1.1 m). Workspace strip: x ±1.3 m, y −1.3…−0.2 m.
Grid 50 mm.

### 8.1 Head properties (v1 = v2)

| | SIGMA V3 | Ender-3 (MECA500) | Sprite A | Sprite B |
|---|---|---|---|---|
| Assembly mass [kg] (estimate) | 0.467 | 0.235 | 0.540 | 0.499 |
| TCP in tool0 [mm] | (−5, 11, 137.8) | (0, 25, 80.5) | (0, 0, 130.3) | (0, 80.7, 36.3) |
| Static moment about the flange axis [N·m] | 0.117 | 0.047 | 0.002 | 0.379 |
| Min wrist clearance over q5 × q6 [mm] | 6.2 | 8.0 | 6.1 | 0.0 |
| q5 × q6 grid in collision | 0 % | 0 % | 0 % | 8.1 % |
| Max tilt on a flat bed, worst–best orientation [°] | 23–36 | 6–24.5 | 16.5–25.5 | 14.5–25.5 |

### 8.2 Reach: v1 (kept) vs v2 (corrected)

| Metric | SIGMA | Ender-3 | Sprite A | Sprite B |
|---|---|---|---|---|
| Bed area counted | v1 0.8925 m² → **v2 0.800 m²** | same | same | same |
| Bed, vertical | 100 % | 100 % | 100 % | 100 % |
| Bed, 45° kinematic, all 4 directions | 89.1 → **93.8 ± 3.1 %** | 96.9 → **98.1** | 88.0 → **93.1 ± 3.1** | 100 → **100** |
| Bed, 60° kinematic, all directions | 80.1 → **83.1** | 89.1 → **92.5** | 79.6 → **83.1** | 98.6 → **100** |
| Workspace, vertical | 74.4 → **77.4 % (2.215 ± 0.063 m²)** | 76.4 → **78.8** | 72.7 → **75.2** | 82.4 → **83.9** |
| Workspace, 45° kinematic, all directions | 49.9 → **51.4 ± 3.0** | 55.6 → **57.7** | 48.6 → **51.2** | 64.4 → **67.1** |

The ranking of the heads is unchanged.

### 8.3 Continuous print paths (5 mm steps, 50 mm/s, q6 window ±180°)

| Path | SIGMA | Ender-3 | A | B |
|---|---|---|---|---|
| Bed raster (8 × 0.96 m), perimeter, fixed-orientation circle r 0.3 m, cross line x ±1 m | OK | OK | OK | OK |
| Circle with the head following the travel direction | FAIL: q6 window (OK at ±360°) | FAIL | FAIL | FAIL |
| Raster tilted 30° | FAIL 1/8 lines | OK | FAIL 1/8 (start corner out of reach) | OK |
| Radial line 0.25 → 1.25 m | FAIL | FAIL | FAIL | FAIL |

On every path, 99.5–100 % of the points are feasible as independent poses.

Other figures:
- **Joint speed:** ≥ 616 mm/s still feasible at constant TCP speed.
- **Path deviation:** midpoint deviation ≤ 0.018 mm.
- **Numerical IK residual:** ≤ 4 × 10⁻¹⁵ m / 1.5 × 10⁻¹⁴ rad. This is **not** physical accuracy: UR10e
  repeatability is ± 0.05 mm (ISO 9283), and its absolute accuracy is unspecified.

### 8.4 Sensitivity (Sprite A)

- **Nozzle protrusion** is the only parameter that changes a conclusion. For 9 / 14 / 19 mm, the
  flat-bed tilt limit is:
  - worst orientation 10.0 / 16.5 / 22.0°;
  - mean 14.2 / 19.6 / 29.3°.

  30° flat-bed printing becomes possible only at 19 mm.
- **TCP z** spans 125.3–135.3 mm across the protrusion and body-height variants.
- **Kinematic 45° coverage:** 91.9–93.8 %.
- **Continuous-path verdicts:** identical in all 11 variants.
- **Config B** becomes geometrically invalid at body height 59.3 mm.

### 8.5 Electrical figures (computed, not measured)

- **Power budget:** 51 W nominal / 70 W worst case → 24 V PSU ≥ 150 W; head fuse 4 A T.
- **Thermistor:** a B3950 sensor read as Marlin type 1 gives 236.3 °C displayed at a real 260 °C.

## 9. Figures, plots and screenshots

| Set | Files |
|---|---|
| Head comparison (v1, v2, regression, sensitivity) | `results/{head_comparison/*, sensitivity/2026-12-03_bed}/fig_{reachability, reachable_area, accessibility, wrist_clearance}.png` |
| Trajectories | `results/trajectory_feasibility/2026-12-03_v2/fig_joint_traces.png`, `results/sensitivity/2026-12-03_traj/fig_joint_traces.png` |
| TF tree | `results/tf_tree/sprite_pro_axial_tf_tree.{gv,pdf}` |
| Head renders | `renders/*.png` (9 heads), `renders/robot/ur{3e,10e}_*.png` + overviews |
| Adapter views | `hardware/mechanical/sprite_pro/drawings/*.svg` |
| Electrical | `hardware/electronics/schematic/sprite_pro_power_schematic.{svg,png}`, `wiring/sprite_pro_to_skr_mini_e3_v3.svg` |
| Overview page | `renders/overview_page/` (published privately) |

All are headless renders or plots. No GUI screenshots were taken.

## 10. Firmware compilation results

Common to both configurations:
- Marlin 2.1.3, commit `1f3bcf23`; Configurations repo `a5862686`.
- PlatformIO 6.1.19, environment `STM32G0B1RE_btt`.
- `SOURCE_DATE_EPOCH` fixed, so builds are bit-reproducible.

| Config | Flash | RAM | sha256 of `firmware.bin` | Notes |
|---|---|---|---|---|
| `sprite_pro_standalone` (46 overrides) | 146 120 B (28.3 %) | 13 916 B (9.4 %) | `ac508869…c21bb5` (rechecked today) | recommended; remaining warning: DIAG jumpers |
| `sprite_pro_extruder_only` (+12 overrides, no Y/Z) | 128 028 B (24.8 %) | 13 488 B (9.1 %) | `7a49ed72…805464e` | needed `X_CURRENT_HOME` disabled (a Marlin `Y_AXIS` reference) |

Compile errors fixed along the way:
- `SDCARD_SORT_ALPHA`, `ADVANCED_PAUSE_FEATURE`, `LCD_BED_LEVELING` and `HOST_START_MENU_ITEM` need an
  LCD;
- per-axis array sizes;
- `Y_AXIS` undeclared;
- `__DATE__` made builds non-reproducible.

**Both binaries were built only.** `build_info.json` says `"flashed": false`.

## 11. Technical resources retrieved

- `hardware/SOURCES.md` holds 40+ source ids.
- `hardware/SOURCES.lock` pins every fetched file by sha256 and commit URL.

Main resources:
- **Sprite:** Creality Sprite Extruder Pro kit manual; third-party STEP/SCAD models (SEFC, rewolff,
  x86-39); retail listings for heater, thermistor and motor.
- **Pinout:** community pinout image; 7Up Extruder PCB (KiCad); Snolte S1 toolhead breakout (Eagle).
- **SKR Mini E3 V3.0:** BTT pin, schematic and size PDFs, STEP, manual, Klipper cfg.
- **Marlin:** 2.1.3 pins file; official example configs (Ender-3 + SKR Mini E3 3.0, Ender-3 S1 Pro);
  community configs (BearDooks, theSt33v); Creality S1 firmware.
- **Robot and cell safety:** UR10e datasheet; UR safety I/O; igus CFROBOT and triflex R UR; Duet and
  RepRap heater-safety notes; Mean Well LRS.
- **Previous SIGMA team:** reports, Arduino code, `Prototype_final` STEP (internal, ignored by git).
- **Not obtained:**
  - official Sprite Pro CAD (GrabCAD login; Printables access denied by tool permissions, not worked
    around);
  - **any K2 resource**.

## 12. Hardware components selected and BOM

Selection made on 2026-12-03 and now under review: **Sprite Extruder Pro + BTT SKR Mini E3 V3.0 + Marlin,
configuration A**. SIGMA V3 is the fallback.

`hardware/procurement/bom.md` (prices are estimates):
- **Essential:** 16 lines, ≈ 386–1 310 EUR. The spread comes mostly from the temperature limiter and the
  regional kit price.
- **Optional:** 9 lines, ≈ 398–925 EUR.
- **E15 adapter plate is BLOCKED** pending verified geometry.

Nothing has been ordered.

## 13. Unverified specifications, assumptions, placeholders

| Item | Value used | Status |
|---|---|---|
| Sprite back-face hole pattern | 4 × M3, guessed positions | **placeholder** |
| Nozzle protrusion | 14 mm | estimate ± 5 mm (**critical**) |
| Nozzle position from back face / lateral | 15 / 0 mm | estimate ± 5 mm |
| Body height | 64.3 mm | retail listing |
| Sprite mass | 334 g (288–397 g listings) | estimate |
| Top-face holes | 2 × Ø2.6 in mating parts, 48.0 / 48.3 mm apart | two third-party models; threads in the Sprite not proven |
| Thermistor | Marlin type 1 (Creality) vs "100k 3950" (retail) | conflict, to measure |
| Heater | 24 V 40 W (sized for 50 W) | retail listings |
| Motor and fan currents | unknown; E0 at 650 mA | read the labels |
| Pro cable pinout | equal to the Ender-3 S1 cable | ohmmeter check needed |
| SIGMA V3, Ender-3 head masses | from mesh volume × density | estimate (**the physical SIGMA V3 head can now be weighed**) |
| q6 cable window | ± 180° about q6 = 0 | assumption until the dress pack exists |
| UR10e kinematics | nominal URDF | factory calibration not applied |
| Prices | 2026 listings or engineering estimates | quotes needed |

## 14. Outstanding technical problems

1. No verified Sprite mounting geometry, so no adapter can be released.
2. Physical accuracy: the TCP (± 5 mm) and the bed plane must be measured on the robot. The simulation
   cannot supply them.
3. Head orientation along curved paths: a tangent-following head breaks the ± 180° q6 window. Print moves
   need a fixed orientation or q6 unwinding.
4. Radial moves near the base or near full extension are infeasible as continuous trajectories. Bed
   placement must avoid them (the current bed does).
5. Extrusion synchronisation with the robot: the current extrusion is standalone, with no Ė = f(v_TCP)
   link.
6. Safety: no independent cutoff, relay or lab approval yet. Hot tests are forbidden until these exist.
7. The thermistor type is ambiguous (Marlin type 1 vs a "3950" label).
8. The other worktree (`feature/printing-cell`) diverges from `main` on shared files (`README.md`,
   `.gitignore`, xacro, head YAMLs). Merging will need care.

---

## 15. Git state

- **Branch:** `main` at `7553df3` ("ur_slicer_endeffector: keep upstream mount …"). Earlier commits:
  `ed51e5a`, `d0bde3b`, `be76ade` (Phase 1).
- **Other worktree:** `/home/guerbej/Projet_3A/printing-cell-worktree` on `feature/printing-cell`, also
  at `7553df3`, with its own uncommitted work.
- **No stash.**
- **Uncommitted:** everything in §4: 15 modified tracked files and 21 untracked entries. No commit was made
  in this workstream after Phase 1; committing is left to the team.
- **Before committing, decide on:**
  - the user-supplied PDF at the root;
  - the size of `results/` (35 MB);
  - whether `firmware.bin` files belong in git: they are reproducible, and the build hashes are recorded.

## 16. Reproducible commands

```bash
cd ~/Projet_3A/robotic_3d_printing_ws
source /opt/ros/humble/setup.bash
git status && git diff --stat                         # inspect
colcon build && source install/setup.bash             # build the ROS packages
python3 scripts/check_heads.py                        # URDF checks, all heads x arms
ros2 launch printing_bringup view_head.launch.py head:=sprite_pro_axial ur_type:=ur10e   # RViz (GUI)
python3 scripts/moveit_check.py --out results/moveit_check/$(date +%F)

# CAD + simulation v2 (needs a venv with cadquery, python-fcl, matplotlib; PY= points to it):
PY=<venv>/bin/python scripts/run_v2_simulation.sh     # variants, v1 regression, v2, trajectories, sensitivity
<venv>/bin/python hardware/mechanical/adapters/sprite_adapters.py                # nominal CAD
<venv>/bin/python hardware/mechanical/tools/step_features.py <file.step> --yaml  # inspect a STEP

# firmware (never flashes)
./hardware/firmware/marlin/build_marlin.sh
sha256sum hardware/firmware/marlin/dist/*/firmware.bin   # compare with build_info.json
hardware/firmware/marlin/build/venv/bin/python hardware/firmware/marlin/tools/test_with_mock.py

# electronics + BOM
python3 hardware/electronics/analysis/pinout_crosscheck.py --out hardware/electronics/analysis/pinout_crosscheck.md
python3 hardware/electronics/analysis/thermistor_check.py hardware/firmware/marlin/build/Marlin-sprite_pro_standalone/Marlin/src/module/thermistor --out hardware/electronics/analysis/thermistor_check.md
python3 hardware/procurement/make_bom.py
```

The venv used in this session lived in a temporary scratchpad and must be recreated:
`python3 -m venv ~/cadvenv && ~/cadvenv/bin/pip install cadquery python-fcl matplotlib schemdraw pyyaml numpy`.

---

## 17. Reusability under the proposed K2 architecture

**Basis.** This section relies on what the team reported:
- a recovered physical **SIGMA V3 head**;
- a **Creality K2-series hot end**;
- an original **K2 extrusion motor (ref. 4004100081)**;
- **Unicorn K2P nozzles**;
- the option of using the **K2 extrusion assembly + K2 toolhead board with Creality's open-source Klipper**.

**No K2 document has been read in this workstream.** Every K2-specific statement below is therefore an
assumption to check against Creality's sources. In particular:
- how the toolhead board talks to its host (a field bus to a K2 mainboard, or a host computer running
  Klipper);
- its supply voltage;
- its connectors;
- the thermistor type;
- the heater power;
- the extruder gearing (rotation_distance);
- whether the toolhead board can run without the rest of a K2.

| Code | Meaning |
|---|---|
| **R** | independent of the head; reusable directly |
| **M** | reusable after minor changes |
| **S** | specific to Sprite Pro / SKR / Marlin |
| **O** | potentially obsolete under K2 + Klipper |

| Development | Class | Why / what changes for K2 |
|---|---|---|
| ROS 2 packages (catalogue, generic head xacro with `frames:`/`parent:`, UR+head URDF, SRDF, view/MoveIt launches) | **R** | a K2 head is one new YAML + meshes |
| `check_heads.py`, `moveit_check.py`, `sample_head_collisions.py`, `render_heads.py`, `render_robot.py` | **R** | head-agnostic |
| `analyze_heads.py` v2 (cell areas, uncertainty, tilt accessibility, wrist clearance), `report_head_comparison.py` | **R** | head-agnostic; rerun with a K2 head YAML |
| `trajectory_feasibility.py` (continuity, q6 window, singularities, speed, collisions) | **R** | head-agnostic; the q6 window must be re-set for the K2 harness |
| `report_sensitivity.py`, `run_v2_simulation.sh` | **M** | variant names and parameters are Sprite ones; the mechanism is generic |
| Simulation findings that hold for all 4 heads: v1 over-count, pose ≠ trajectory, q6 window, radial line / bed placement, numerical ≠ physical accuracy, TCP calibration and bed probing needed | **R** | conclusions about the robot and method, not the head |
| Sprite-specific numbers (TCP 130.3 mm, tilt limits, B invalidity, sensitivity table) | **O** | the K2 head will need its own run |
| SIGMA V3 model (`sigma_v3.yaml`, `convert_sigma_cad.py`) and its results | **R** | the physical head is now available: weigh it, measure the TCP, update `status: measured` |
| Params-with-status pattern + CadQuery generator + `--variant` sensitivity (`sprite_adapters.py`) | **M** | structure reusable for a K2 adapter; geometry code is Sprite-specific |
| SIGMA coupling-plate replica (flange interface, 4 × M5 tab) | **R** | K2 can mount on the same plate, if the team keeps it |
| Sprite envelope, adapters A/B, assemblies, drawings, `sprite_pro_params.yaml` | **S / O** | |
| `step_features.py` | **R** | directly useful on any K2 STEP |
| `electrical_design.md`: safety layers L0–L3, UR System Stop → safety relay, independent over-temperature cutoff, PE bonding, power-budget method, fuse sizing, robot harness, arm guide, USB/ground notes | **M** | the layers and robot-side wiring stay. The cutoff location (HEAT− at the toolhead board?), the voltages and the conductor count depend on the K2 board. A bus-based toolhead would need far fewer conductors (power + bus), which helps the q6 window. |
| Confirmed-vs-assumed method, ratings table | **M** | refill with K2 values |
| 24-pin IDC pinout cross-check, wiring diagram, `.dot` | **S / O** | the K2 toolhead uses its own board and connectors |
| `pinout_crosscheck.py` (net extraction from KiCad/Eagle) | **M** | reusable only if K2 board design files are published |
| `thermistor_check.py` | **M** | method reusable; the K2 sensor type is unknown |
| Power/safety schematic generator | **M** | topology (PSU → F1 → safety relay → head fuse → board) holds; the head side must be redrawn |
| Marlin build system, configs, binaries | **S / O** | the K2 path uses Klipper |
| The *practice* of a pinned, reproducible, asserted config build | **M** | apply to Creality's Klipper fork + `printer.cfg` |
| `sprite_diag.py` | **M** (larger) | test flow and safety gating (no heat without approval, cap, abort on no rise / runaway / open sensor, always M104 S0, E-stop) are reusable. The transport (Moonraker API or Klipper's pseudo-tty) and several Marlin-only commands (M503, M122, M115 fields) must change. |
| `mock_marlin.py`, `test_with_mock.py` | **O** / **M** | the mock speaks Marlin; the test harness pattern is reusable |
| BOM: H1 Sprite kit, E1 SKR, E9 IDC breakout, E10 JST-XH, E15 Sprite adapter, O3–O6 Sprite spares | **O** | |
| BOM: E2 PSU (if the K2 board is 24 V, to check), E3 safety relay, E4/E5 thermal cutoffs, E6/E7 fuses, E8 enclosure, E11 robot cable (conductor count to revise), E12 PE, E13 PTFE, E14 USB, O1 arm guide, O2 connector, O7–O9 | **R / M** | |
| Integration report §10 (methodology), overview page structure | **M** | |

### Proposed comparison inputs (not started)

These are the inputs a K2 decision would need. Collecting them is a proposal, not work done.

- **From Creality's K2 Klipper sources:**
  - toolhead-board MCU and link (UART/RS-485/CAN?);
  - firmware flashing path;
  - pin map;
  - thermistor/heater definitions;
  - extruder `rotation_distance` / gear ratio;
  - fan control.
- **On the recovered parts:**
  - K2 hot end and motor masses;
  - motor label (current, step angle);
  - Unicorn nozzle length and protrusion;
  - extrusion assembly mounting holes.

  These can be measured now, before any purchase.
- **On the SIGMA V3 head:** mass, TCP, and cable and filament routing. The analysis then moves its
  numbers from *estimated* to *measured*.
- **Re-run of the simulation pipeline** with a K2 head YAML (and SIGMA measured). This needs no new code
  (§17, class R).
