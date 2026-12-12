# Creality Sprite Extruder Pro on the UR10e: integration report

> **Status on 2026-12-12.** This Sprite Pro design is **Plan C, frozen since 2026-12-10**, kept complete and documented; it is not an automatic fallback. The selected strategy is Plan A, the native K2 head: see [`k2_integration/PLAN_A_STATUS.md`](../k2_integration/PLAN_A_STATUS.md). The text below is the state of 2026-12-03.

Projet 3A -- S9, robotic FDM printing on a UR10e (ROS 2 Humble, MoveIt 2). Date: 2026-12-03.

**Scope:**
- **Covered:** hardware research, mechanical integration, CAD, URDF and simulation of the selected
  head, plus the electronics and firmware on paper.
- **Not covered:** anything physical. Nothing was measured, wired, energised or manufactured.

Selected hardware:
- UR10e;
- Creality Sprite Extruder Pro upgrade kit (direct drive, 300 °C);
- BTT SKR Mini E3 V3.0;
- Marlin, over USB serial.

The SIGMA V3 head stays as the fallback.

**Value labels** used throughout this report:
- **manufacturer**: stated by Creality or BTT;
- **drawing**: from the SIGMA team drawing;
- **third-party**: another person's work;
- **estimate**: ours, to be measured;
- **design**: our free choice;
- **placeholder**: unknown;
- **simulation**: computed here.

## 1. Architecture

```
UR10e flange (tool0)
 └─ SIGMA V3 coupling plate (kept on the robot; Ø63, dowel at tool0 −y, tab along +y with 4 × Ø6)
     └─ adapter (aluminium L-bracket, 4 × M5 to the tab)          ← one per configuration (A / B)
         └─ Sprite Extruder Pro (4 × M3 on its back face)
             └─ nozzle tip = nozzle_tcp (+z out of the nozzle)

URDF frames: tool0 = printhead_mount → printhead_base → coupling_plate → sprite_adapter → sprite_pro_link → nozzle_tcp

Electronics: 24 V PSU → E-stop relay → fuse → SKR Mini E3 V3.0 ── 24-pin cable/breakout ── Sprite Pro
                                                     └── USB (Marlin serial) ── ROS 2 PC (no real-time sync yet)
```

What was added to the workspace. Existing heads, launch files and scripts are unchanged in behaviour:

| Where | What |
|---|---|
| `hardware/` | params, CAD, wiring, firmware, sources ([README](../hardware/README.md), [SOURCES](../hardware/SOURCES.md)) |
| `src/printhead_catalog/config/heads/sprite_pro_{axial,offset}.yaml` | the two heads, **generated** by `hardware/mechanical/adapters/sprite_adapters.py` |
| `src/printhead_description/urdf/printhead.xacro` | optional `frames:` list and `nozzle_tcp.parent`, which give the named chain above (old YAMLs give the same URDF as before) |
| `src/printhead_description/meshes/sprite_pro/` | our generated meshes (envelope, plate replica, adapters) |
| `src/printhead_description/srdf/ur_with_printhead.srdf.xacro` | UR's own SRDF (group `ur_manipulator`) + head/wrist 3 adjacency |
| `src/printing_bringup/launch/moveit_head.launch.py` | move_group for any head, planning only, reusing `ur_moveit_config` unchanged |
| `scripts/analyze_heads.py`, `report_head_comparison.py` | head comparison: reach, tilt, wrist clearance, singularities → `results/head_comparison/` |
| `scripts/moveit_check.py`, `sample_head_collisions.py` | TF, MoveIt IK/FK/validity and FCL-vs-MoveIt cross-check → `results/moveit_check/` |
| `scripts/fetch_hardware_resources.sh` | pinned download of every third-party resource into gitignored `original/` folders |

## 2. Sources and what could not be found

Details are in [`hardware/SOURCES.md`](../hardware/SOURCES.md).

**What we have:**
- the official Creality user manual (mounting with 4 × M3×6, E-steps 424.9, retraction < 3 mm, kit
  contents);
- the full BTT board package (pinout, schematic, size drawing, STEP);
- the Marlin pin map and example configurations;
- two community builds of exactly this pair, Sprite + SKR Mini E3 V3, which give the only per-pin
  cable map;
- an open replacement for the Sprite's adapter board (MIT), which shows the shared +24 V net of the
  heater and fans;
- a public-domain fan duct modelled on a real Sprite Pro, which gives the body footprint 54 × 50.5 mm.

**What we do not have:**
- any manufacturer CAD or dimensioned drawing of the Sprite Pro;
- its back-face hole pattern;
- its nozzle position;
- its heater power.

The only STEP found is on GrabCAD, which needs a login. Printables and manuals.plus refuse automated
access. So the Sprite is modelled as an **estimated envelope**, every Sprite dimension is labelled, and
the adapters are **not released**.

## 3. Mechanical design

Details are in [`hardware/mechanical/README.md`](../hardware/mechanical/README.md). The SIGMA plate is
reused as is. Each configuration is one aluminium L-bracket on its tab (four M5 bolts), so the head
swap does not touch the flange.

| | A: axial | B: offset |
|---|---|---|
| Sprite position | under the plate, on the flange axis | beside wrist 3, top 42 mm behind the flange face |
| TCP in tool0 [mm] (simulation, from estimated geometry) | (0, 0, 130.3) | (0, 80.7, 36.3) |
| Nozzle direction | tool0 +z | tool0 +z |
| Head mass [g] (estimate) | 540 | 500 |
| CoG in tool0 [mm] (estimate) | (0, 0.4, 62.5) | (0, 77.3, −10.0) |
| Filament entry | sideways, in a 40 mm gap under the plate | straight, parallel to the wrist |
| Adapter | 118 g, top plate + web + gussets | 78 g, foot + wall + gussets |
| CAD interference between parts | 0 mm³ | 0 mm³ |

**TCP definition.** `nozzle_tcp` is at the nozzle tip, with +z out of the nozzle (into the bed when
printing). Its parent is `sprite_pro_link`, the filament inlet on the Sprite's top face. The TCP moves
with the estimated nozzle protrusion (14 ± 5 mm) and the estimated nozzle position (±5 mm). On the
real robot, the TCP must be calibrated (UR 4-point method), whatever the CAD says.

## 4. Simulation method

> **v1 method.** §10 corrects it, and the v1 results below are kept unchanged for comparison. The v1
> problems:
> - the reach grid over-counted boundary cells;
> - pose feasibility was presented as printability;
> - there was no sensitivity to the uncertain Sprite geometry;
> - there was no cable window.

All checks are headless and reproducible (commands in §8). The robot is the UR10e from
`ur_description` 2.9.0, with its collision meshes and joint limits.

1. **URDF/xacro.**
   - `check_heads.py`: xacro, `check_urdf`, chain, TCP, wrist-hull fit, on UR3e and UR10e.
   - `moveit_check.py`, live TF: every head frame on `/tf_static`, compared with the URDF.
   - `view_frames` tree: `results/tf_tree/`.
2. **MoveIt compatibility** (`moveit_head.launch.py` + `moveit_check.py`).
   - Configuration: UR's `ur_manipulator` group with KDL, unchanged.
   - `/compute_fk` on `nozzle_tcp` in the home pose, compared with the URDF.
   - `/compute_ik` with `ik_link_name = nozzle_tcp` for vertical and 30°-tilted nozzles at three bed
     points, collisions on, then FK of each solution.
   - `/check_state_validity` on folded-wrist poses.
   - 10 colliding + 10 free states per head, sampled with FCL, checked by MoveIt: both collision
     models must agree.
3. **Kinematics** (`analyze_heads.py`).
   - Analytic UR inverse kinematics: 8 branches, DH of the UR10e mapped onto the URDF; self-test FK
     error 5 × 10⁻¹⁵ m.
   - Collisions with python-fcl:
     - head (without the plate bolted to the flange) vs every arm link;
     - arm self-collision;
     - arm vs bed;
     - head vs bed, except the nozzle.
4. **Wrist clearance.** Minimum distance from the head to wrist 1/2/3 and the forearm over a q5 × q6
   grid (10° × 15°), arm in a printing posture.
5. **Reachability over a planar bed.**
   - Grid step 50 mm.
   - Nozzle tip 0.3 mm above a bed whose top is at z = 0.05 m in `base_link`.
   - Two regions:
     - `_bed`: a representative 1.0 × 0.8 m bed in front of the robot, x ±0.5 m, y −1.1…−0.3 m;
     - `_workspace`: the whole floor strip x ±1.3 m, y −1.3…−0.2 m.
   - A grid point is feasible when some IK branch, for some rotation about the nozzle axis (12 samples),
     meets all of:
     - within the joint limits;
     - collision-free;
     - not near a singularity: |sin q5| and |sin q3| > sin 10°, wrist centre > 0.1 m from the base axis.
6. **Tilted printing (15/30/45/60°), towards four directions (±x, ±y).** Two variants:
   - **Flat bed:** head/bed contact counts. For tilted poses the contact test is the accessibility
     profile (item 7), so both use the same geometry and margin; the rotation about the nozzle is
     sampled every 5°.
   - **Kinematic only:** head/bed contact ignored, as for a non-planar or raised surface the head can
     clear.
7. **Nozzle accessibility.** For each tilt direction in the nozzle frame (every 5°), the largest tilt
   before any head point outside the nozzle zone (r 4.5 mm, 8 mm) comes within 1 mm of the plane
   through the tip.
8. **Joint-limit margin, |sin q5| and manipulability** on every vertical solution.

## 5. Results (v1, kept for comparison: see §10 for the corrected values)

### 5.1 Validation

`results/moveit_check/2026-12-03/summary.txt` and `results/tf_tree/`:

| Head | TF frames vs URDF | FK at home vs URDF | IK on nozzle_tcp (vertical + 30°, 3 bed points) | FCL vs MoveIt (10 colliding / 10 free states) |
|---|---|---|---|---|
| sigma_v3 | 3 frames OK | 0.0000 mm | 6/6, max error 0.006 mm | 10/10 and 10/10 agree |
| meca500_ender3 | 3 frames OK | 0.0000 mm | 6/6, 0.010 mm | 10/10 and 10/10 |
| sprite_pro_axial | 6 frames OK | 0.0000 mm | 6/6, 0.008 mm | 10/10 and 10/10 |
| sprite_pro_offset | 6 frames OK | 0.0000 mm | 6/6, 0.0004 mm | 10/10 and 10/10 |

Every colliding state reported a contact involving `printhead_base`, so MoveIt does see the head's
collision geometry. `tf2_echo tool0 nozzle_tcp` for the axial head: translation (0, 0, 0.130) m,
rotation 180° about z, as designed.

### 5.2 Comparison

**Representative bed** (1.0 × 0.8 m in front of the robot, `results/head_comparison/2026-12-03_bed/`). Every value comes from simulation, using estimated geometry and masses:

| Metric | SIGMA V3 | Ender-3 (MECA500) | Sprite Pro A (axial) | Sprite Pro B (offset) |
|---|---|---|---|---|
| Assembly mass [kg] (estimate) | 0.467 | 0.235 | 0.540 | 0.499 |
| TCP X / Y / Z in tool0 [mm] | -5.0 / 11.0 / 137.8 | -0.0 / 25.0 / 80.5 | 0.0 / 0.0 / 130.3 | 0.0 / 80.7 / 36.3 |
| Flange-to-nozzle distance (along the flange axis) [mm] | 137.8 | 80.5 | 130.3 | 36.3 |
| Lateral nozzle offset [mm] | 12.1 | 25.0 | 0.0 | 80.7 |
| Static moment of the head about the flange axis [N·m] | 0.117 | 0.047 | 0.002 | 0.379 |
| Wrist clearance: head ↔ wrist 3 (fixed) [mm] | 6.2 | 8.1 | 6.1 | 6.2 |
| Wrist clearance: min over q5 × q6 grid, wrists + forearm [mm] | 6.2 | 8.0 | 6.1 | 0.0 |
| q5 × q6 grid in head/arm collision [%] | 0.0 | 0.0 | 0.0 | 8.1 |
| Reachable printing area, vertical nozzle [m² (% of bed)] | 0.893 (100 %) | 0.893 (100 %) | 0.893 (100 %) | 0.893 (100 %) |
| Tilted 15° on the flat bed (head/bed contact checked): area reachable, any / all 4 tilt directions [%] | 100 / 100 | 100 / 100 | 100 / 100 | 100 / 100 |
| Tilted 30° on the flat bed (head/bed contact checked): area reachable, any / all 4 tilt directions [%] | 100 / 98 | 0 / 0 | 0 / 0 | 0 / 0 |
| Tilted 45° on the flat bed (head/bed contact checked): area reachable, any / all 4 tilt directions [%] | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Tilted 60° on the flat bed (head/bed contact checked): area reachable, any / all 4 tilt directions [%] | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Tilted 15° kinematic only (head/bed contact ignored): any / all 4 directions [%] | 100 / 100 | 100 / 100 | 100 / 100 | 100 / 100 |
| Tilted 30° kinematic only (head/bed contact ignored): any / all 4 directions [%] | 100 / 98 | 100 / 100 | 100 / 97 | 100 / 100 |
| Tilted 45° kinematic only (head/bed contact ignored): any / all 4 directions [%] | 100 / 89 | 100 / 97 | 100 / 88 | 100 / 100 |
| Tilted 60° kinematic only (head/bed contact ignored): any / all 4 directions [%] | 100 / 80 | 100 / 89 | 100 / 80 | 100 / 99 |
| Max nozzle tilt before the head touches a flat bed: worst / mean / best head orientation [°] | 23.0 / 32.8 / 36.0 | 6.0 / 9.9 / 24.5 | 16.5 / 19.6 / 25.5 | 14.5 / 18.5 / 25.5 |
| Part that limits the tilt (worst direction), position in nozzle_tcp [mm] | (-0, -9, -5) | (20, 30, -5) | (26, 35, -14) | (-8, -111, -30) |
| Lowest non-nozzle part above the tip [mm] | 4.8 | 5.0 | 5.5 | 5.5 |
| Vertical poses: min |sin q5| / min joint-limit margin [°] | 1.00 / 38 | 1.00 / 36 | 1.00 / 37 | 1.00 / 36 |
| Vertical poses: manipulability at nozzle_tcp, median / min | 0.234 / 0.054 | 0.232 / 0.051 | 0.235 / 0.052 | 0.234 / 0.050 |
| Mechanical integration complexity (assessment, not computed) | low (existing, built and bolted) | medium (Ender-3 parts on a new Ø63 adapter plate; Bowden-type cold end) | medium (1 machined L-bracket, 4 tab bolts; filament enters sideways under the plate) | medium-high (L-bracket beside wrist 3; filament and cable routed along the wrist; larger eccentric load) |

**Whole reachable floor strip** (x ±1.3 m, y −1.3…−0.2 m, `2026-12-03_workspace/`). Percentages are of the 2.6 × 1.1 m region, part of which no head can reach:

| Metric | SIGMA V3 | Ender-3 (MECA500) | Sprite Pro A (axial) | Sprite Pro B (offset) |
|---|---|---|---|---|
| Reachable printing area, vertical nozzle [m² (% of bed)] | 2.268 (74 %) | 2.328 (76 %) | 2.215 (73 %) | 2.513 (82 %) |
| Tilted 15° on the flat bed (head/bed contact checked): area reachable, any / all 4 tilt directions [%] | 80 / 66 | 81 / 64 | 79 / 65 | 85 / 79 |
| Tilted 30° on the flat bed (head/bed contact checked): area reachable, any / all 4 tilt directions [%] | 84 / 58 | 0 / 0 | 0 / 0 | 0 / 0 |
| Tilted 45° on the flat bed (head/bed contact checked): area reachable, any / all 4 tilt directions [%] | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Tilted 60° on the flat bed (head/bed contact checked): area reachable, any / all 4 tilt directions [%] | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Tilted 15° kinematic only (head/bed contact ignored): any / all 4 directions [%] | 80 / 66 | 81 / 70 | 79 / 65 | 84 / 79 |
| Tilted 30° kinematic only (head/bed contact ignored): any / all 4 directions [%] | 84 / 58 | 83 / 63 | 83 / 57 | 84 / 72 |
| Tilted 45° kinematic only (head/bed contact ignored): any / all 4 directions [%] | 86 / 50 | 84 / 56 | 86 / 49 | 84 / 64 |
| Tilted 60° kinematic only (head/bed contact ignored): any / all 4 directions [%] | 82 / 43 | 77 / 49 | 78 / 43 | 80 / 58 |
| Vertical poses: min |sin q5| / min joint-limit margin [°] | 1.00 / 26 | 1.00 / 26 | 1.00 / 28 | 1.00 / 26 |
| Vertical poses: manipulability at nozzle_tcp, median / min | 0.251 / 0.019 | 0.252 / 0.021 | 0.255 / 0.023 | 0.245 / 0.023 |

Figures for each region:
- `fig_reachability.png`: maps, vertical plus kinematic tilts;
- `fig_reachable_area.png`: flat bed vs kinematic;
- `fig_accessibility.png`: max tilt per direction;
- `fig_wrist_clearance.png`: q5 × q6 maps.

Sampling note: on the flat bed, tilted poses are sampled at 72 rotations about the nozzle, against 12 for the kinematic rows. A flat-bed figure can therefore exceed its kinematic counterpart by about 1 point (Sprite B, 15°).

### 5.3 Reading the results

**Every head reaches the whole representative bed with a vertical nozzle.** Everywhere on it:
- there is at least 36° of margin to the joint limits;
- q5 stays at ±90° (|sin q5| = 1);
- manipulability is similar for all heads (median ≈ 0.23).

The bed is therefore not a discriminator; the differences lie elsewhere.

1. **Flat-bed tilt is limited by the head, not by the robot.** Kinematically, the UR10e reaches
   30–60° tilts over 80–100 % of the bed for every head. On a flat bed, the head body must stay above
   the plane through the tip.
   - **SIGMA V3** (long, slim hot end): 23–36° depending on the direction, so 30° works over 98 % of
     the bed, 45° nowhere.
   - **Sprite A:** 16.5–25.5°; the shroud corner is about 14 mm above the tip.
   - **Sprite B:** 14.5–25.5°; in its worst direction, the plate and bracket 111 mm off-axis touch first.
   - For both, 15° works everywhere and 30° nowhere.
   - **MECA500/Ender-3:** 6–24.5°.

   The Sprite's limit depends on the **estimated** nozzle protrusion, about 12–23° for 9–19 mm. This is
   the first number to measure if tilted printing on flat parts matters. Non-planar printing on curved
   or raised surfaces is governed by the kinematic rows.
2. **A vs B.**
   - **B is more compact and reaches more.** Its nozzle is only 36 mm in front of the flange against
     130 mm, so it reaches **more of the floor strip**: 82 % vs 73 % vertical, 64 % vs 49 % at 45° in
     all four directions. It also loses fewer poses to singularities.
   - **But B collides with the arm in 8 % of the q5 × q6 grid** (wrist 1 and forearm). The planner
     must exclude those wrist configurations.
   - **B puts an 81 mm lever between the flange axis and the nozzle.** Re-orienting the nozzle about
     its own axis needs large arm motion, and the static moment about the flange is 0.38 N·m against
     0.002 N·m for A.
   - **B's routing is harder:** filament and cable run along wrist 2/3.
   - **A is on the flange axis** (q6 just spins the nozzle), symmetric, collision-free over the whole
     wrist grid (≥ 6 mm), and easier to build and to route. On a bed placed in front of the robot it
     loses nothing in reach.

   **Recommendation: configuration A (axial)**, with B kept as the option if the print area must
   extend towards the edge of the UR10e's reach.
3. **A vs SIGMA V3.** A has:
   - a 7.5 mm shorter flange-to-nozzle distance and no lateral offset (12 mm for SIGMA);
   - the same wrist clearance (6 mm, set by the plate geometry);
   - 70 g more mass (estimate);
   - less flat-bed tilt.

   Reach is the same within 1–2 %.
4. **Validation:**
   - the TF chain and MoveIt agree with the URDF to < 0.01 mm;
   - IK on `nozzle_tcp` works with UR's unchanged `ur_manipulator` group;
   - MoveIt's collision checking matches our FCL model on 80/80 sampled states.

   So the head can be planned for directly, without a new planning group.

## 6. Electronics and firmware

> v1 of this section (paper design, firmware not compiled) is superseded by the work of 2026-12-03 below.
> Still nothing is wired, flashed or energised.

Documents:
- [`hardware/electronics/electrical_design.md`](../hardware/electronics/electrical_design.md): confirmed vs
  assumed specifications, power budget, connectors, robot harness, protection and safety architecture,
  open measurements;
- [wiring and pin map](../hardware/electronics/wiring/sprite_pro_to_skr_mini_e3_v3.md) and its
  [diagram](../hardware/electronics/wiring/sprite_pro_to_skr_mini_e3_v3.svg);
- [preliminary schematic](../hardware/electronics/schematic/sprite_pro_power_schematic.svg);
- [Marlin build and bench tools](../hardware/firmware/marlin/README.md);
- [bill of materials](../hardware/procurement/bom.md).

**Pinout: three sources now agree on all 24 pins.** Nets were extracted by script from the 7Up KiCad PCB
(MIT) and the Snolte Eagle schematic, then compared with the community image (`pinout_crosscheck.py`).
Five pins that the image marked "NC?" turned out to be used:
- A10/B10 are **heater return**, so the heater current runs through 4 + 4 contacts;
- A4 is GND;
- A1/B1 are the **head chassis / PE**, to be bonded to the flange or cell earth.

All three sources describe the Ender-3 S1 cable, so the Pro's own cable still needs an ohmmeter check.

**Ratings, confirmed vs assumed:**
- Heater: 24 V 40 W (retail listings) → 1.67 A; 50 W is used as the worst case.
- Thermistor sold as "100k 3950". Marlin's Creality config uses type 1. If the sensor really is B 3950,
  type 1 reads **≈ 24 °C low at 260 °C** (computed from Marlin's own tables). Targets are capped at
  250 °C until a two-point check settles it.
- Motor current and fan currents are unknown: read the labels or measure.
- Budget: 51 W nominal / 70 W worst case → **24 V ≥ 150 W PSU**, head fuse 4 A T.

**Safety architecture**, in independent layers:

| Layer | Removes | Notes |
|---|---|---|
| L0 Marlin thermal protection (runaway, min/max temp, idle timeout) | heater PWM | already in the firmware |
| L1 host supervision (`sprite_diag.py`) | M104 S0, then M112 | tested on a mock |
| **L2 independent over-temperature cutoff** with its own sensor, in **HEAT− only** | heater only (fans keep cooling) | electronic limiter preferred: thermal fuses for ~260 °C blocks are scarce |
| **L3 dual-channel safety relay** on the head's +24 V, driven by the UR "System Stop" safety output + cell E-stop | everything on the head | the UR E-stop alone does not cut an external heater |

**Robot harness:**
- a torsion-rated cable (igus chainflex CFROBOT family; one hybrid layout matches the 11 conductors);
- an arm cable guide (igus triflex R UR10/UR10e kit);
- the flat ribbon only between the head and a breakout on the adapter.

**Marlin 2.1.3 compiles** for the SKR Mini E3 V3.0 (`STM32G0B1RE_btt`):
- **Size:** 146 KB flash (28 %), RAM 9.4 %.
- **Build:** a pinned, bit-reproducible build (`build_marlin.sh`; same sha256 on two clean builds).
  Overrides are YAML entries with a reason, verified line by line. 10 thermal-safety defaults are asserted,
  so the build fails if a base config changes them.
- **Fixes needed to compile:** four groups of compile errors were resolved, all caused by removing the
  LCD and the bed.
- **No homing needed for extrusion:** `G1 E` works at power-up, because `NO_MOTION_BEFORE_HOMING` is off.
  A variant without Y/Z axes also compiles. It needed a workaround for a Y-axis reference in the
  homing-current code, so the standard configuration is kept.

**Bench tool:** `sprite_diag.py` (pyserial).
- Commands: info, temperatures, fans, cold extrusion, supervised heating, E-stop.
- Heating needs `--safety-approved` plus typed confirmation, and is capped.
- Tested against a Marlin mock with injected faults: runaway, open thermistor and dead heater are each
  detected; 10 of 10 scenarios give the expected outcome.

## 7. Uncertainties

| Quantity | Value used | Status | Effect |
|---|---|---|---|
| Sprite back-face hole pattern | 4 × M3 at (±10, 12/40) mm | **placeholder** | adapter cannot be made |
| Nozzle position from the back face / across | 15 / 0 mm | estimate ±5 mm | TCP x/y, adapter position |
| Nozzle protrusion below the shroud | 14 mm | estimate ±5 mm | TCP z; **flat-bed tilt limit ≈ 12–23°** |
| Body height | 64.3 mm (retail listing; meaning unclear) | estimate | TCP z, filament gap |
| Sprite mass / CoG | 334 g / centre + 3 mm toward the motor | estimate (retail range 288–397 g) | payload, URDF inertia |
| SIGMA plate mass | 48 g (SIGMA CAD volume); our solid replica gives 78 g | estimate | ±30 g on the head mass |
| Thermistor type | Marlin type 1 (sensor sold as "100k 3950") | official config vs retail label | if B 3950: reads ≈ 24 °C low at 260 °C → targets capped at 250 °C until checked |
| Heater power | 40 W (retail; one listing 50 W) | retail, unverified | PSU / fuse sized for 50 W; measure R cold |
| Motor and fan currents | unknown (motor class 0.8–1.0 A) | estimate | E0 current 650 mA to start; read labels |
| Sprite kit cable pinout | 3 sources agree on all 24 pins (S1 Sprite) | cross-checked, not confirmed for the Pro | wiring: ohmmeter check before power-on |
| UR10e model | nominal kinematics and collision meshes | manufacturer model, no calibration | all reach numbers; absolute TCP position (see §10.2) |
| Head inertia | box of the bounding size | estimate | dynamics only |

## 8. Reproduce

```bash
cd robotic_3d_printing_ws
source /opt/ros/humble/setup.bash
./scripts/fetch_hardware_resources.sh                    # third-party references (optional, gitignored)
python3 -m venv ~/cadvenv && ~/cadvenv/bin/pip install cadquery python-fcl matplotlib pyyaml numpy scipy
~/cadvenv/bin/python hardware/mechanical/adapters/sprite_adapters.py   # CAD, meshes, head YAMLs
colcon build --symlink-install && source install/setup.bash
python3 scripts/check_heads.py --head sprite_pro_axial --head sprite_pro_offset
python3 scripts/render_heads.py && python3 scripts/render_robot.py --ur ur10e      # PNG renders (gitignored)
ros2 launch printing_bringup view_head.launch.py ur_type:=ur10e head:=sprite_pro_axial   # RViz
~/cadvenv/bin/python scripts/analyze_heads.py --step 0.05 --out results/head_comparison/$(date +%F)_bed
~/cadvenv/bin/python scripts/analyze_heads.py --step 0.05 --region=-1.3,1.3,-1.3,-0.2 \
    --out results/head_comparison/$(date +%F)_workspace
~/cadvenv/bin/python scripts/sample_head_collisions.py --out results/moveit_check/$(date +%F)
python3 scripts/moveit_check.py --out results/moveit_check/$(date +%F)
ros2 launch printing_bringup moveit_head.launch.py head:=sprite_pro_axial launch_rviz:=true  # interactive
# v2 (§10): variants + corrected reach + v1 regression + trajectories + sensitivity, ~25 min
PY=~/cadvenv/bin/python scripts/run_v2_simulation.sh
# firmware (§6): reproducible Marlin build, never flashes; bench tool tested on the mock
./hardware/firmware/marlin/build_marlin.sh
hardware/firmware/marlin/build/venv/bin/python hardware/firmware/marlin/tools/test_with_mock.py
# electrical checks and BOM
python3 hardware/electronics/analysis/pinout_crosscheck.py --out hardware/electronics/analysis/pinout_crosscheck.md
python3 hardware/procurement/make_bom.py
```

## 9. Remaining tasks

Updated 2026-12-03. Done since v1:
- the Marlin build (compiled, bit-reproducible, not flashed);
- the diagnostic tool;
- the three-source pinout;
- the electrical design, schematic and BOM;
- the corrected simulation (§10).

1. **Get the real Sprite geometry.** The back-face hole pattern, nozzle position and protrusion, body
   height and mass are still placeholders or estimates.
   - Measure them on the part, or obtain the STEP by hand and check it with `step_features.py`.
   - Update `sprite_pro_params.yaml`, then rerun `run_v2_simulation.sh`.
   - The sensitivity study (§10.4) shows which values matter. **No adapter is released before this.**
   - The final manufacturing CAD can be made in SolidWorks or with MecAgent from the same params.
2. **Configuration A stays the recommendation** (§5.3, unchanged by v2, robust in §10.4). B is the
   alternative if large tilts on non-planar layers become a goal; SIGMA V3 is the fallback.
3. **Order the essential BOM items** (`hardware/procurement/bom.md`), after the lab chooses the safety
   relay and the temperature limiter.
4. **Cold bench:** ohmmeter checks of the Pro's cable against the pin map, then flash
   `dist/sprite_pro_standalone/firmware.bin`, then `sprite_diag.py selftest` and `extrude-cold`.
5. **Safety file and approval**, then the hot tests:
   - build the L2 cutoff and the L3 safety relay chain;
   - run `sprite_diag.py heat`;
   - PID autotune;
   - settle the thermistor type with a two-point check.
6. **On the robot:**
   - weigh the head and set the UR payload/CoG;
   - TCP calibration;
   - bed registration by probing (§10.2).
7. **Phase 2:**
   - a `printing_moveit_config` with the bed in the planning scene;
   - Pilz LIN for print moves;
   - the q6 window as a joint constraint;
   - cross-check `trajectory_feasibility.py` with `compute_cartesian_path`.
8. **Phase 3:** extrusion synchronised to the TCP speed (Ė = dE/ds · v_TCP), by G-code streaming with
   `ADVANCED_OK` buffer feedback, or by UR tool I/O.

## 10. Corrected simulation methodology (v2, 2026-12-03)

The v1 results (§5) are kept unchanged in `results/head_comparison/2026-12-03_bed` and `_workspace`.
The v2 results are new folders, produced by one script, `scripts/run_v2_simulation.sh`:

| Folder | Content |
|---|---|
| `results/head_comparison/2026-12-03_v2_bed`, `_v2_workspace` | pose reachability, corrected area |
| `results/head_comparison/2026-12-03_v1_regression` | v2 code run in v1 mode |
| `results/trajectory_feasibility/2026-12-03_v2` | continuous print paths |
| `results/sensitivity/2026-12-03_bed`, `_traj` | uncertain Sprite geometry |

### 10.1 Reachable area: boundary over-count fixed

**v1 error.** The grid was `np.arange(x0, x1 + ε, step)`: endpoint-inclusive nodes, each counted as a
full step² cell. That adds one row and one column of cells. The 1.0 × 0.8 m bed was reported as
**0.8925 m²** (+11.6 %), and the workspace strip as 3.0475 m² instead of 2.86 m².

**v2.**
- One sample at the **centre** of each cell, so area = n_cells × step², exact for the region.
- An uncertainty of **± half the boundary cells**: a reachable cell with an unreachable neighbour is
  crossed by the reach boundary, so it holds between 0 and 1 cell of true area.
- `--grid nodes` reproduces v1. The regression run gives the v1 grids and areas exactly (9 of 9 variants
  identical).

| Region / metric | SIGMA V3 | Ender-3 (MECA500) | Sprite A | Sprite B |
|---|---|---|---|---|
| Bed, vertical, v1 | 0.8925 m² "100 %" | same | same | same |
| Bed, vertical, **v2** | **0.800 ± 0.000 m² (100 %)** | same | same | same |
| Bed, kinematic 45°, all 4 directions, v1 → **v2** | 89.1 → **93.8 ± 3.1 %** | 96.9 → **98.1 ± 1.6 %** | 88.0 → **93.1 ± 3.1 %** | 100 → **100 %** |
| Bed, kinematic 60°, all directions, v1 → **v2** | 80.1 → **83.1 %** | 89.1 → **92.5 %** | 79.6 → **83.1 %** | 98.6 → **100 %** |
| Workspace, vertical, v1 | 2.268 m² (74.4 %) | 2.328 (76.4 %) | 2.215 (72.7 %) | 2.513 (82.4 %) |
| Workspace, vertical, **v2** | **2.215 ± 0.063 m² (77.4 %)** | **2.255 ± 0.058 (78.8 %)** | **2.150 ± 0.065 (75.2 %)** | **2.400 ± 0.048 (83.9 %)** |
| Workspace, kinematic 45°, all directions, v1 → **v2** | 49.9 → **51.4 ± 3.0 %** | 55.6 → **57.7 ± 3.1 %** | 48.6 → **51.2 ± 3.0 %** | 64.4 → **67.1 ± 3.1 %** |

What changes:
- **Absolute areas go down** (v1 was inflated).
- **Some percentages go up.** v1 placed samples exactly on the region's edges, which are the hardest
  points: near the base and at full extension.
- **The ranking of the heads does not change.** B > Ender-3 > SIGMA ≈ A on the reach metrics. A and
  SIGMA are now within one boundary-uncertainty of each other.
- Flat-bed tilt results are unchanged: they depend on the head geometry, not on the grid.

### 10.2 Numerical accuracy vs physical positioning accuracy

These are **two different things**. v1 reported only the first one.

| Quantity | Value | Kind |
|---|---|---|
| Analytic IK → FK residual on every accepted pose (all heads, both regions) | ≤ 4 × 10⁻¹⁵ m, ≤ 1.5 × 10⁻¹⁴ rad | **numerical**: the IK is exact to machine precision |
| MoveIt (KDL) FK vs URDF at `nozzle_tcp` (v1 `moveit_check`) | 0 mm | numerical: same model in two code paths |
| TCP deviation between 5 mm joint-interpolated waypoints (§10.3) | ≤ 0.018 mm | numerical: path discretisation |
| UR10e pose repeatability, ISO 9283 | **± 0.05 mm** | **physical**, manufacturer [ur10e-datasheet] |
| UR10e absolute accuracy | **not specified by UR**. The simulation uses the **nominal** kinematics; each real arm has factory calibration offsets, which the ROS driver reads with `ur_calibration`. Expect deviations from the nominal model, unknown size until measured. | physical, uncalibrated |
| TCP offset `tool0 → nozzle_tcp` | ± 5 mm along the nozzle axis (protrusion / body height estimates, §10.4) | **physical, dominant** until measured |
| Adapter manufacturing tolerance | not yet defined (no drawing released) | physical |

Consequences for printing:
- **A sub-millimetre number from the simulation is not a positioning accuracy.** The numerical
  residuals only show that the kinematic model is solved exactly.
- The 0.2–0.3 mm layer height needs the nozzle-to-bed distance to within a few hundredths of a
  millimetre. That is at the level of the repeatability, and far below the TCP and absolute-model
  uncertainty. So before printing:
  - measure the TCP (UR TCP teach, or a touch-off on a reference);
  - **register the bed plane in the robot frame** by probing at least 3 points with the real robot;
  - keep the print moves relative to that plane, so the absolute error of the nominal model largely
    cancels and the repeatability (± 0.05 mm) becomes the floor.
- These steps belong to the hardware phase. The simulation cannot replace them.

### 10.3 Pose feasibility vs continuous-trajectory feasibility

**v1 counted a point as reachable** if *some* IK branch with *some* rotation about the nozzle worked
*there*, chosen independently at every point. A print move needs **one continuous joint trajectory**.
`scripts/trajectory_feasibility.py` tracks each path sample by sample (5 mm) with the analytic IK, and
checks:
- **continuity**: nearest solution with joints unwrapped, no step > 15° in 5 mm, so no branch change or
  wrist flip;
- **joint limits**;
- **the q6 cable window** (§10.5);
- **singularity margins**;
- **joint speed at 50 mm/s** against the UR10e limits (120/120/180/180/180/180 °/s);
- **collisions** at every sample;
- **path deviation** between waypoints.

The rotation about the nozzle is held constant per path (12 values tried), or follows the path tangent.
Every 4th sample is also tested as an independent pose, for comparison. Results (q6 window ±180°):

| Path | SIGMA V3 | Ender-3 | Sprite A | Sprite B | Points feasible as poses |
|---|---|---|---|---|---|
| Bed raster, 8 lines × 0.96 m | OK | OK | OK | OK | 100 % |
| Bed perimeter (rectangle) | OK | OK | OK | OK | 100 % |
| Circle r 0.3 m, head orientation fixed | OK | OK | OK | OK | 100 % |
| Circle r 0.3 m, **head follows the travel direction** | **FAIL**: q6 window | **FAIL** | **FAIL** | **FAIL** | 100 % |
| Raster tilted 30° (non-planar, head/bed contact ignored) | **FAIL** 1 of 8 lines (q6 window) | OK | **FAIL** 1 of 8 lines (start corner out of reach) | OK | 99.5–100 % |
| Line across the workspace, x ±1.0 m at y −0.6 m | OK | OK | OK | OK | 100 % |
| **Radial line 0.25 → 1.25 m** in front of the base | **FAIL** | **FAIL** | **FAIL** | **FAIL** | 100 % |

Findings:
- **Pose feasibility over-states printability.**
  - On the radial line every point is reachable as a pose, but no continuous trajectory exists: the
    candidates collide near the base (shoulder/forearm, head/upper arm), or reach the singularity margin
    at ≈ 82–85 % of the line, near full extension.
  - A planner must keep print moves away from the base and from full extension. Placing the bed at
    y −0.3…−1.1 m (§5) does that: every bed path passes.
- **Joint speed is not a limit at print speeds.** The worst feasible path still allows ≈ 600 mm/s at
  constant TCP speed; 50 mm/s uses < 10 % of the joint-speed limits.
- **Joint-space interpolation between 5 mm waypoints** stays within 0.018 mm of the straight path.
- **Limits of this check:**
  - it holds the head rotation constant per path, so it is conservative (a planner may vary it slowly);
  - travel moves between raster lines are not checked: they are free-space moves for MoveIt;
  - cross-checking these paths with MoveIt's `compute_cartesian_path` is the next step: Phase 2, with
    the bed in the planning scene.

### 10.4 Sensitivity to the uncertain Sprite geometry

Method:
- `sprite_adapters.py --variant` regenerates the Sprite envelope, the adapter, the meshes and the head
  YAML with **one parameter moved to each end of its uncertainty range**, outside the catalogue.
- The adapter is redesigned for each variant, as it would be in reality: in A the nozzle always lands on
  the flange axis, so an offset of the nozzle inside the body moves the body, not the TCP.
- Every variant then goes through `analyze_heads.py` (bed), and for A also through
  `trajectory_feasibility.py`.
- Full tables: `results/sensitivity/2026-12-03_bed/sensitivity.md` (+ `.csv`).

Configuration A (bed, v2 metrics):

| Variant (nominal) | TCP z [mm] | Vertical reach | Flat 15° all dirs | Flat 30° | Kin 45° all dirs | Max flat tilt worst / mean / best [°] | Bed print paths |
|---|---|---|---|---|---|---|---|
| nominal | 130.3 | 100 % | 100 % | 0 % | 93.1 % | 16.5 / 19.6 / 25.5 | same verdicts as §10.3 |
| nozzle protrusion 9 mm (14) | 125.3 | 100 % | 100 % | 0 % | 93.8 % | **10.0 / 14.2 / 23.5** | same |
| nozzle protrusion 19 mm (14) | 135.3 | 100 % | 100 % | **100 %** | 91.9 % | **22.0 / 29.3 / 42.0** | same |
| nozzle from back face 10 / 20 mm (15) | 130.3 | 100 % | 100 % | 0 % | 93.1 % | 15.0–18.0 / 19.1–20.3 / 25.5 | same |
| nozzle lateral ± 5 mm (0) | 130.3 | 100 % | 100 % | 0 % | 93.1 % | 15.5 / 19.6 / 28.5 | same |
| body height 59.3 / 69.3 mm (64.3) | 125.3 / 135.3 | 100 % | 100 % | 0 % | 93.8 / 91.9 % | 16.5 / 19.6 / 25.5 | same |
| Sprite mass 288 / 397 g (334) | 130.3 | 100 % | 100 % | 0 % | 93.1 % | unchanged | same |

What matters, and what does not:
- **The nozzle protrusion is the critical dimension.** It sets the flat-bed tilt limit: over the ±5 mm
  range the worst-orientation limit goes from 10° to 22°, and 30° flat-bed printing exists only at the
  long end.
  - Every tilt number for the Sprite in §5 and §10 carries this uncertainty: **measure the protrusion
    first**.
  - A longer nozzle (or an extended hot end) is the design lever if tilted printing becomes a goal.
- **Body height and protrusion move the TCP by ± 5 mm along the axis** (125–135 mm). The TCP must
  therefore be calibrated (§10.2). The kinematic 45° coverage changes by ≤ 1.2 points.
- **Back-face distance and lateral offset** shift the tilt limit by ≤ 3° and change nothing else. In A the
  adapter absorbs them. The adapter itself still cannot be made without the real values.
- **Mass** (288–397 g) changes only the payload (0.49–0.60 kg) and the static moment, still ≈ 0 N·m in
  A because the head is axial.
- **Continuous print paths: same verdicts for all 11 variants.** Bed raster, perimeter, fixed-orientation
  circle and the cross line are OK. The tangent circle, the 30° tilted raster (one line) and the radial
  line fail, as for the nominal. These conclusions are robust to the uncertain geometry.
- **Configuration B is fragile.** With a body 5 mm shorter than estimated (59.3 mm), the B adapter is
  geometrically invalid: its wall would end below the Sprite bottom face. Its wrist collisions (8.1–8.3 %
  of the q5 × q6 grid) stay in every variant. **A remains the recommendation.** Its pose and trajectory
  results do not change in any variant; only its tilt limit depends on the nozzle protrusion.
- **Modelling fix made during this study.** The first run gave 0 % reach for the 9 mm variant. The CAD
  stacked block, hex and cone downwards from the shroud, so the cone became negative. The hot end is now
  built upwards from the tip, with a 2.5 mm minimum cone, so the block recesses into the body as on a
  real part. The nominal meshes and YAMLs are byte-identical to before.

### 10.5 Cable and filament routing: the q6 window

The head cable and the PTFE filament tube are routed to the head across wrist 3. In v1, q6 could use
the full ± 360° joint range. In v2, trajectories must keep **|q6| ≤ 180° around the routing zero
q6 = 0**: half a turn either way. This assumes the harness is mounted relaxed at q6 = 0 and tolerates
± 180° of twist; the CFROBOT-class cables are rated ± 180°/m (`electrical_design.md` §4).

Results:
- **Constant head orientation:** every bed path fits inside the window. The q6 span of one path is at
  most ≈ 310° (raster), and the tracker finds a start that keeps it inside ± 180°.
- **Tangent-following head:** one closed loop needs a full 360° turn of q6. It **cannot** fit in
  ± 180° for any head; it passes only with ± 360° (the joint limits).
  - The firmware/planner must therefore keep the head orientation fixed (fine for an axisymmetric
    nozzle and cooling).
  - Otherwise, unwind q6 during travel moves between loops (one turn per layer at most).
  - A rotary passthrough would remove the limit.
- **Pose reachability is not affected.** Any orientation can be reached with q6 in ± 180°, because
  wrist 3 has 360° of rotation available. The window matters only along a path.
- **The window size is a parameter** (`--q6-window`). Set it from the real dress pack once it is built.
