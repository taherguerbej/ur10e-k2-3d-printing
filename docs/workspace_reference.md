# Workspace reference: `robotic_3d_printing_ws`

> Moved here from the top-level README on 2026-12-12. The project overview is now the [README](../README.md). This page keeps the workspace details: packages, frames, head catalogue, commands.

SIGMA Clermont S9 project: an FDM print head on a Universal Robots arm, **simulation only**.
This workspace mounts any head from a catalogue on a UR3e or UR10e, using one launch argument for each
(`ur_type:=ur10e|ur3e`, `head:=<name>`). **The project robot is the UR10e** (default everywhere); UR3e stays supported for comparison.

Tested on ROS 2 **Humble** (Ubuntu 22.04): ur_description 2.9.0, ur_robot_driver 2.11.0, MoveIt 2.5.9.

> **Simulation only.** Nothing here may connect to a real robot. The only allowed `robot_ip` values are
> `localhost` / `127.0.0.1` (mock hardware) or a local URSim container.

## Three-layer virtual print

The Phase 2 demo publishes simulated UR10e motion and filament deposition in RViz. The runbook covers the mock extruder, the two synchronization strategies, the archived trajectories and the measured interpolation discrepancy. [Phase 2 runbook and results](phase2_virtual_print.md)

## Native K2 head: from CAD to a supervised virtual print

Branch `feature/k2-integration`. A supervisor (`src/k2_execution`) starts, monitors and stops the UR10e (official driver, URSim) and the
Creality K2 extruder (unmodified Klipper, virtual board) together. Three parts were sliced and printed this way **in simulation**.
Start at [`k2_integration/PLAN_A_STATUS.md`](../k2_integration/PLAN_A_STATUS.md); evidence in
[`k2_integration/final_verification/`](../k2_integration/final_verification/README.md).

## Quick start

```bash
cd robotic_3d_printing_ws
./scripts/fetch_third_party_heads.sh        # optional: MECA500 and UR_Slicer meshes -> third_party/
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash
python3 scripts/check_heads.py              # headless validation of every head on ur3e + ur10e
ros2 launch printing_bringup view_head.launch.py ur_type:=ur10e head:=sigma_v3
```

## Packages

| Package | Content | Status |
|---|---|---|
| `printhead_catalog` | `config/heads/*.yaml`: one file per head (the single source of truth) | Phase 1 |
| `printhead_description` | `printhead.xacro` (generic macro reading a head YAML), `ur_with_printhead.urdf.xacro`, `srdf/ur_with_printhead.srdf.xacro` (UR's SRDF + head), `meshes/sprite_pro/` (our generated meshes) | Phase 1 (+ SRDF preview of Phase 2) |
| `printing_bringup` | `view_head.launch.py`, `moveit_head.launch.py` (move_group for any head, planning only) | Phase 1 (+ MoveIt preview) |
| `printing_moveit_config` | MoveIt 2 config with the nozzle as the tool tip | Phase 2 |
| `printing_interfaces`, `mock_extruder`, `printing_demos` | Mock extruder and test-square demo | Phase 3 |
| `k2_execution` | Execution supervisor, UR10e and Klipper interfaces, watchdog (not a safety controller) | tested in simulation |

`third_party/` (gitignored) holds fetched meshes. It is never copied into the packages.
`hardware/` holds the Sprite Pro + SKR Mini E3 V3.0 integration: parameters, parametric CAD, wiring,
firmware notes. Third-party downloads go in its gitignored `original/` folders
(`scripts/fetch_hardware_resources.sh`). Start at `docs/sprite_pro_integration.md`.

## Frame convention

```
world -> base_link ... wrist_3_link -> flange -> printhead_mount -> printhead_base -> nozzle_tcp
                                          \-> tool0   (UR's own frame, same pose as printhead_mount)
```

- The head is attached to the UR **`flange`** frame, as UR recommends for end effectors. `flange` has
  +x out of the flange, so `printhead_mount` is rotated by rpy (π/2, 0, π/2) from it (the
  `flange -> tool0` rotation of `ur_description`).
- **`printhead_mount`** = the flange face, **+z out of the flange**. It coincides exactly with `tool0`;
  `check_heads.py` verifies this.
- **`printhead_base`** = the head's own origin: `printhead_mount` + `mount_offset` (e.g. an adapter plate).
  All visuals, collisions and the inertial are attached here.
- **`nozzle_tcp`** = the nozzle tip. **Its +z points out of the nozzle, towards the bed.** The
  deposition direction is +z of `nozzle_tcp`. When printing on a horizontal bed, `nozzle_tcp` +z = world −z.
- Optional `correction` block: if a head's upstream placement turns out to be wrong, the correction is
  added as an extra fixed transform (`*_uncorrected` frames), and the upstream values stay untouched.

## Head YAML schema (`printhead_catalog/config/heads/<name>.yaml`)

All values are SI (m, kg, rad). Unknown values are written as best guesses and commented
`# PLACEHOLDER: measure/verify`. A head must load even when it is full of placeholders.

```yaml
name: <name>                 # must equal the file name
description: "..."
source: "..."                # where the geometry comes from
license: "..."
status: placeholder|estimated|measured
warning: "..."               # optional, printed by launch files and check_heads.py when loaded
mount_offset: {xyz: [x, y, z], rpy: [r, p, y]}    # printhead_mount -> printhead_base
visuals:                     # list, attached to printhead_base
  - name: <unique>
    geometry: {type: box, size: [x, y, z]}
            | {type: cylinder, radius: r, length: l}       # axis = local z
            | {type: sphere, radius: r}
            | {type: mesh, third_party: <repo dir>, path: <path in repo>, scale: [sx, sy, sz]}
            | {type: mesh, uri: "package://..." or "file://...", scale: [...]}
    origin: {xyz: [...], rpy: [...]}
    color: [r, g, b, a]
    collision_padding: 0.0   # optional per-item override (e.g. the nozzle)
    parent: <frame name>     # optional: attach to a named frame (see `frames`) instead of printhead_base
collisions: from_visuals     # or a list with the same item format
collision_padding: 0.005     # grows primitive collisions on every side; meshes are not padded
frames:                      # optional named intermediate frames (fixed joints), e.g. coupling_plate
  - {name: <frame>, parent: printhead_base|<frame>, xyz: [...], rpy: [...]}
nozzle_tcp: {xyz: [...], rpy: [...], parent: <frame>}   # nozzle tip; parent defaults to printhead_base
correction:                  # optional
  mount: {xyz: [...], rpy: [...]}                # applied after mount_offset
  nozzle_tcp: {xyz: [...], rpy: [...]}           # applied after nozzle_tcp
inertial: {mass: m, cog: [x, y, z], box_size: [x, y, z]}   # inertia = solid box about the CoG
```

## Head catalogue

`tool0 -> nozzle_tcp` as computed by `scripts/check_heads.py`. It is the same on ur3e and ur10e.

| Head | Source / licence | Status | Fits UR10e | Mass (est.) | tool0 → nozzle_tcp xyz [m] | rpy [rad] |
|---|---|---|---|---|---|---|
| `sigma_v3` | Previous SIGMA team (2A 2025-26) **STEP CAD**, converted by `scripts/convert_sigma_cad.py` into `third_party/sigma_v3_cad/` (internal, gitignored) | estimated (CAD geometry, mass est.) | yes | 0.47 kg | (−0.0050, 0.0110, 0.1378) | (0, 0, π): nozzle along tool0 +z |
| `meca500_ender3` | [MECA500_3D_Printing](https://github.com/rishika2024/MECA500_3D_Printing) @ `b0b7110`, Apache-2.0 + our adapter plate | estimated | yes | 0.235 kg | (0, 0.0250, 0.0805) | (0, 0, 0) |
| `ur_slicer_endeffector` | [UR_Slicer](https://github.com/jbliv/UR_Slicer) @ `6b0389c`, **licence unclear: local evaluation only** | placeholder | **no** (bore Ø75.5 vs wrist Ø92–103) | 0.35 kg | (−0.0002, 0.1735, −0.0043) | (π/2, 0, π): **side-mounted**, nozzle along tool0 +y |
| `ur_slicer_endeffector_ur10e` | same mesh + our Ø63 × 40 mm spacer | placeholder | yes | 0.47 kg | (−0.0002, 0.1735, 0.0357) | (π/2, 0, π): side-mounted |
| `ur_slicer_toolhead2` | UR_Slicer `Toolhead2.stl` (mm, scale 0.001), **no licence**; lower half of the EndEffector housing, no nozzle | estimated (TCP assumed) | **no** | 0.28 kg | (−0.0002, 0.1735, −0.0043) | (π/2, 0, π) |
| `wasp_ldm3` | LDM WASP Extruder 3.0 (**clay, not FDM**) on the [WASP_Clay_Kit_on_UR10e](https://github.com/cxlso/WASP_Clay_Kit_on_UR10e) @ `daedea9` mount, **CC BY-NC-SA 4.0**; extruder = our primitives | estimated | yes | 0.95 kg | (0, 0.1493, 0.0380) | (−π/2, 0, 0): side-mounted, nozzle along tool0 +y |
| `sprite_pro_axial` | **Creality Sprite Extruder Pro**, configuration A: on the flange axis under an L-bracket on the SIGMA plate tab. Our parametric CAD (`hardware/mechanical/`), **estimated envelope** | estimated (hole pattern = placeholder) | yes | 0.54 kg | (0, 0, 0.1303) | (0, 0, π): nozzle along tool0 +z |
| `sprite_pro_offset` | Sprite Pro, configuration B: beside wrist 3, top 42 mm behind the flange face | estimated (hole pattern = placeholder) | yes (8 % of the q5 × q6 grid collides with wrist 1/forearm) | 0.50 kg | (0, 0.0807, 0.0363) | (0, 0, 0): nozzle along tool0 +z |
| `generic_box` | Parametric placeholder (donor Ender-3 V3 SE / commercial head) | placeholder | yes | placeholder | (0, 0, 0.115) | (0, 0, 0) |

"Fits UR10e" = no head vertex inside the convex hull of the UR10e wrist collision meshes. All heads fit the UR3e.
Masses are estimated from mesh volumes × material densities (see each YAML), not weighed.

Head notes (details and the measurements behind them are in each YAML):
- **`sigma_v3`**: built from the team's final-prototype CAD (head assembly + coupling plate STEP files,
  meshed with gmsh). Direct-drive extruder with a NEMA 14, heat block + nozzle, two 3010 fans, a stainless
  bracket bolted under the coupling plate's side tab. Placement from the CAD: the bracket's 4 holes land
  on the tab holes, and the plate's dowel hole sits on the UR pin hole (tool0 −y). The nozzle points straight
  down, 137.8 mm from the flange and 12 mm off its axis. The plate's 3 mm centring boss sits in the flange
  recess (hence 3 mm "behind the flange face" in `check_heads.py`). To regenerate the meshes:
  `python3 -m venv /tmp/cadvenv && /tmp/cadvenv/bin/pip install gmsh numpy`, then
  `/tmp/cadvenv/bin/python scripts/convert_sigma_cad.py "General/Annexes_rapport/Dossier technique/Prototype_final"`.
- **`meca500_ender3`**: upstream, the assembly starts 11 mm above the Meca500 flange. The adapter plate is
  ours, so the e_plate is seated directly on it (head origin moved 11 mm towards the flange). The model
  tip is exactly the end of `nozzle.stl`; upstream measured 14–20 mm instead of 8 mm on their physical rig,
  so the real TCP must be calibrated before printing.
- **`ur_slicer_endeffector`** (TCP corrected): a Ø75.5 mm bore slips 36.8 mm over a UR5e wrist, with the
  bolting floor exactly on upstream's flange plane, so the upstream mount is kept. Side mount: the nozzle is
  perpendicular to the flange axis (tool0 +y). Only the TCP is corrected (+90° about x), so its +z points
  out of the nozzle. Does not fit the UR10e wrist: use `ur_slicer_endeffector_ur10e`.
- **`ur_slicer_endeffector_ur10e`**: the same head on a 40 mm spacer (36.8 mm skirt + 3.2 mm clearance),
  so nothing is behind the flange face. Costs 40 mm of extra lever arm. Alternative (not modelled): cut
  the skirt off and bolt the floor straight to the flange.
- **`wasp_ldm3`**: a clay/paste (LDM) extruder, not FDM. A stepper-driven screw meters clay that a
  pressurised 3 l tank (compressor ≥ 8 bar) pushes through a Ø12 mm hose. The 3D-printed mount is real
  CAD from a working UR10e setup. WASP gives no CAD for the extruder, so it is modelled with primitives
  placed from the reference shapes in the mount's Rhino file (Ø32 × 75.3 mm body, NEMA 17 motor, axis
  38 mm in front of the flange). Side-mounted, tip 149 mm from the flange axis (the nozzle length is
  estimated from photos). The 685k-triangle mount mesh is used for visuals only; collisions use boxes.
  In that setup the UR controller drives the extruder through an analogue output (0–5 V) read by an Arduino
  that generates step/direction pulses: the same interface our mock extruder will simulate.
- **`sprite_pro_axial` / `sprite_pro_offset`** (generated by `hardware/mechanical/adapters/sprite_adapters.py`
  from `hardware/mechanical/sprite_pro/sprite_pro_params.yaml`; do not edit by hand): the selected head
  for the project. Both reuse the SIGMA V3 coupling plate and add an aluminium L-bracket on its tab.
  Frames: `tool0 → coupling_plate → sprite_adapter → sprite_pro_link (filament inlet) → nozzle_tcp`.
  No manufacturer CAD of the Sprite Pro is available, so the body is an **estimated envelope**: the
  nozzle position is ±5 mm and the back-face hole pattern is a placeholder. **The adapters are not
  released for manufacture**; see `hardware/mechanical/README.md` for the measurements needed.
- **`ur_slicer_toolhead2`**: matched against EndEffector (62 % of vertices within 0.5 mm after a pure
  shift): it is the lower 52.5 mm of the same housing, without the nozzle cone and the top cover. It gets
  the EndEffector placement; its TCP assumes the same hot end.

**Licences.** WASP_Clay_Kit_on_UR10e is CC BY-NC-SA 4.0: non-commercial use only, with credit, and any
derived file must keep the same licence. Its mount mesh stays in `third_party/` like the others.
MECA500 files are Apache-2.0: see `THIRD_PARTY_NOTICES.md` and
`third_party/MECA500_3D_Printing/msr_meca500_robot/LICENSE` (the repo has no top-level LICENSE; each
package carries its own). UR_Slicer has **no top-level licence**. Its `ur_printer_description` package, which holds the
meshes, has a BSD-3-Clause `LICENSE` that reads "Copyright (c) 2022, Universal Robots A/S" and looks
copied from UR's template, so it is unclear whether it covers the authors' own meshes. Until that is
settled, its meshes are used for local evaluation only, and must never be committed, copied into a
package or redistributed. Loading a UR_Slicer head prints a warning.

## Adding a head

1. `cp src/printhead_catalog/config/heads/generic_box.yaml src/printhead_catalog/config/heads/<name>.yaml`
2. Edit it (`name` must equal `<name>`). Mark every unmeasured value `# PLACEHOLDER: measure/verify`.
3. If it uses third-party meshes, add the repo (pinned commit, sparse paths) to
   `scripts/fetch_third_party_heads.sh` and reference meshes with `third_party:` + `path:`.
4. `colcon build --symlink-install && source install/setup.bash` (new files must be installed once).
5. `python3 scripts/check_heads.py --head <name>`, then view it in RViz.

No xacro or code changes are needed.

## Values still to measure on the real heads

The CAD resolved the SIGMA V3 geometry (bracket, tab direction and attachment, nozzle position, part sizes).
What CAD cannot give:

| Head | Value | Current value | How |
|---|---|---|---|
| `sprite_pro_*` | Back-face hole pattern, nozzle position, body height, mass | placeholder / estimates | Caliper, height gauge, scale; see `hardware/mechanical/README.md` |
| `sigma_v3` | TCP on the real robot | (−5.0, 11.0, 137.8) mm from CAD | UR TCP calibration (4-point) with the head mounted; the nozzle length depends on how far it is screwed in |
| `sigma_v3` | Mass / CoG | 0.47 kg, CoG from CAD volumes | Weigh the head; the UR payload wizard estimates the CoG |
| `meca500_ender3` | TCP | 80.5 mm from CAD | Upstream measured 14–20 mm instead of 8 mm for the tip gap on their rig: calibrate |
| `wasp_ldm3` | Nozzle length, mass | ~30 mm (photos), 0.95 kg | Measure the extruder once available |
| all | Mass / CoG | estimates from mesh volumes | Weigh |

## Commands

| Purpose | Command |
|---|---|
| Fetch third-party meshes | `./scripts/fetch_third_party_heads.sh` (`--force` to re-fetch) |
| Build | `colcon build --symlink-install && source install/setup.bash` |
| Render all heads to PNG (headless) | `python3 scripts/render_heads.py` → `renders/<head>.png` (gitignored) |
| Render every head on the arm in a printing pose | `python3 scripts/render_robot.py [--ur ur10e] [--head NAME]` → `renders/robot/` (gitignored) |
| Validate all heads (headless) | `python3 scripts/check_heads.py [--head NAME] [--ur-type ur10e]` |
| View a head | `ros2 launch printing_bringup view_head.launch.py ur_type:=ur10e head:=sigma_v3` |
| View with a custom start pose | `ros2 launch printing_bringup view_head.launch.py initial_positions_file:=/abs/pose.yaml` (default: UR default pose) |
| View a YAML outside the catalogue | `ros2 launch printing_bringup view_head.launch.py head_yaml:=/abs/path.yaml` |
| MoveIt move_group for a head (headless) | `ros2 launch printing_bringup moveit_head.launch.py ur_type:=ur10e head:=sprite_pro_axial [launch_rviz:=true]` |
| MoveIt/TF compatibility check (IK on `nozzle_tcp`, validity, FCL vs MoveIt) | `python3 scripts/moveit_check.py [--head NAME]` → `results/moveit_check/<date>/` |
| Head comparison (reach, tilt, wrist clearance, singularities) | `<venv>/bin/python scripts/analyze_heads.py [--step 0.05] [--region x0,x1,y0,y1]` → `results/head_comparison/<date>/` (needs `python-fcl`, `matplotlib`) |
| Sprite Pro CAD + head YAMLs | `<venv>/bin/python hardware/mechanical/adapters/sprite_adapters.py` (needs `cadquery`) |
| Fetch hardware datasheets, pinouts, firmware references | `./scripts/fetch_hardware_resources.sh` → `hardware/**/original/` (gitignored) |
| Raw URDF | `xacro install/printhead_description/share/printhead_description/urdf/ur_with_printhead.urdf.xacro ur_type:=ur10e name:=ur10e head:=sigma_v3` (`name:=` is required, as upstream) |

## Roadmap

| Phase | Content | Gate |
|---|---|---|
| 0 | Environment audit | done |
| 1 | Head catalogue, description, headless checks, viewer | ⛔ visual check of each head |
| 2 | MoveIt 2 with the nozzle as tool tip (mock hardware), print bed, IK check. *Preview done for the head comparison: `moveit_head.launch.py`, IK on `nozzle_tcp` with UR's `ur_manipulator` group* | ⛔ |
| 2b | Sprite Pro integration (hardware research, CAD, URDF, simulation, wiring and firmware on paper): `docs/sprite_pro_integration.md`. Next: measure the part, release the adapter, safety approval before hot tests | ⛔ |
| 3 | Mock extruder + 3-layer test square; trajectory test (TCP error, speed, timing) and extrusion-synchronisation test (Ė = dE/ds · v_TCP, including a forced slowdown) | ⛔ |
| 4 | G-code-driven printing: parse G-code (building on MECA500 `msr_gcode`, Apache-2.0), bed frame, MoveIt trajectories, synchronised mock extrusion; square, then calibration cube | ⛔ |
| 5 | URSim (optional, on request) | ⛔ |
