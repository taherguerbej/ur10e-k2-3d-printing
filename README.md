# robotic_3d_printing_ws

SIGMA Clermont S9 project: an FDM print head on a Universal Robots arm, **simulation only**.
This workspace mounts any head from a catalogue on a UR3e or UR10e, using one launch argument for each
(`ur_type:=ur3e|ur10e`, `head:=<name>`).

Tested on ROS 2 **Humble** (Ubuntu 22.04): ur_description 2.9.0, ur_robot_driver 2.11.0, MoveIt 2.5.9.

> **Simulation only.** Nothing here may connect to a real robot. The only allowed `robot_ip` values are
> `localhost` / `127.0.0.1` (mock hardware) or a local URSim container.

## Quick start

```bash
cd robotic_3d_printing_ws
./scripts/fetch_third_party_heads.sh        # optional: MECA500 and UR_Slicer meshes -> third_party/
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash
python3 scripts/check_heads.py              # headless validation of every head on ur3e + ur10e
ros2 launch printing_bringup view_head.launch.py ur_type:=ur3e head:=sigma_v3
```

## Packages

| Package | Content | Status |
|---|---|---|
| `printhead_catalog` | `config/heads/*.yaml`: one file per head (the single source of truth) | Phase 1 |
| `printhead_description` | `printhead.xacro` (generic macro reading a head YAML), `ur_with_printhead.urdf.xacro` | Phase 1 |
| `printing_bringup` | `view_head.launch.py` (more launch files in later phases) | Phase 1 |
| `printing_moveit_config` | MoveIt 2 config with the nozzle as the tool tip | Phase 2 |
| `printing_interfaces`, `mock_extruder`, `printing_demos` | Mock extruder and test-square demo | Phase 3 |

`third_party/` (gitignored) holds fetched meshes. It is never copied into the packages.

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
collisions: from_visuals     # or a list with the same item format
collision_padding: 0.005     # grows primitive collisions on every side; meshes are not padded
nozzle_tcp: {xyz: [...], rpy: [...]}             # printhead_base -> nozzle tip
correction:                  # optional
  mount: {xyz: [...], rpy: [...]}                # applied after mount_offset
  nozzle_tcp: {xyz: [...], rpy: [...]}           # applied after nozzle_tcp
inertial: {mass: m, cog: [x, y, z], box_size: [x, y, z]}   # inertia = solid box about the CoG
```

## Head catalogue

`tool0 -> nozzle_tcp` as computed by `scripts/check_heads.py`. It is the same on ur3e and ur10e.

| Head | Source / licence | Status | tool0 → nozzle_tcp xyz [m] | rpy [rad] |
|---|---|---|---|---|
| `sigma_v3` | Previous SIGMA team drawings (2D), primitives only | estimated | (0, 0, 0.141) | (0, 0, 0) |
| `meca500_ender3` | [MECA500_3D_Printing](https://github.com/rishika2024/MECA500_3D_Printing) @ `b0b7110`, Apache-2.0 + our adapter plate | estimated | (0, 0.0250, 0.0915) | (0, 0, 0) |
| `ur_slicer_endeffector` | [UR_Slicer](https://github.com/jbliv/UR_Slicer) @ `6b0389c`, **licence unclear: local evaluation only** | placeholder | (−0.0002, 0.1735, −0.0043) | (π/2, 0, π): **side-mounted**, nozzle along tool0 +y |
| `ur_slicer_toolhead2` | UR_Slicer `Toolhead2.stl` (mm, scale 0.001), **no licence**, no known placement | placeholder | (0, 0, 0) | (0, 0, 0) |
| `generic_box` | Parametric placeholder (donor Ender-3 V3 SE / commercial head) | placeholder | (0, 0, 0.115) | (0, 0, 0) |

Known issues, reported by `check_heads.py` and left uncorrected on purpose:
- **`ur_slicer_endeffector`** (TCP corrected): the head has a Ø75.5 mm bore that slips over the
  wrist, with its bolting floor exactly on upstream's flange plane, so the upstream mount is kept. The
  36.8 mm of geometry behind the flange face is a skirt around the wrist, by design; Phase 2 must
  check that it clears the UR3e/UR10e wrist (it was designed for a UR5e). Side mount: the nozzle is
  perpendicular to the flange axis (tool0 +y). Only the TCP is corrected (+90° about x), so its +z
  points out of the nozzle.
- **`meca500_ender3`**: the assembly starts 11 mm above the adapter face (upstream has no part touching
  the flange). The upstream config also notes the nozzle-frame-to-tip gap may be 14–20 mm rather than 8 mm.
- **`ur_slicer_toolhead2`**: placement unknown; the mesh simply sits at the flange origin.

**Licences.** MECA500 files are Apache-2.0: see `THIRD_PARTY_NOTICES.md` and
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

## Values to measure on the real SIGMA V3 head

All are in `sigma_v3.yaml`, marked `PLACEHOLDER`:

| Value | Current placeholder | Notes |
|---|---|---|
| `nozzle_tcp` xyz | (0, 0, 0.141) m | x, y unknown (assumed on the flange axis); z = 6 mm plate + ~135 mm |
| Mass | 0.6 kg | |
| Centre of gravity | (0, 0, 0.07) m | |
| Bracket sheet thickness | 2 mm | Bracket top length 120 mm and leg height 71 mm are also estimates |
| Extruder body depth | 35 mm | 50 × 50 mm face is firm |
| Side-tab direction and attachment | +x, 59.16 mm beyond the plate edge | Interpretation of the drawing |
| Motor, heatsink, heater/nozzle, fan sizes | Ø36×25, 25×25×30, Ø14×32, 30×30×10 mm | All (est.) |
| Fan layout | 45 mm across the fans | The drawing envelope says ~70 mm |

And for the other heads: the MECA500 adapter-plate thickness (8 mm) and the mass/CoG of every head.

## Commands

| Purpose | Command |
|---|---|
| Fetch third-party meshes | `./scripts/fetch_third_party_heads.sh` (`--force` to re-fetch) |
| Build | `colcon build --symlink-install && source install/setup.bash` |
| Render all heads to PNG (headless) | `python3 scripts/render_heads.py` → `renders/<head>.png` (gitignored) |
| Validate all heads (headless) | `python3 scripts/check_heads.py [--head NAME] [--ur-type ur3e]` |
| View a head | `ros2 launch printing_bringup view_head.launch.py ur_type:=ur3e head:=sigma_v3` |
| View with a custom start pose | `ros2 launch printing_bringup view_head.launch.py initial_positions_file:=/abs/pose.yaml` (default: UR default pose) |
| View a YAML outside the catalogue | `ros2 launch printing_bringup view_head.launch.py head_yaml:=/abs/path.yaml` |
| Raw URDF | `xacro install/printhead_description/share/printhead_description/urdf/ur_with_printhead.urdf.xacro ur_type:=ur3e name:=ur3e head:=sigma_v3` (`name:=` is required, as upstream) |

## Roadmap

| Phase | Content | Gate |
|---|---|---|
| 0 | Environment audit | done |
| 1 | Head catalogue, description, headless checks, viewer | ⛔ visual check of each head |
| 2 | MoveIt 2 with the nozzle as tool tip (mock hardware), print bed, IK check | ⛔ |
| 3 | Mock extruder + 3-layer test square; trajectory test (TCP error, speed, timing) and extrusion-synchronisation test (Ė = dE/ds · v_TCP, including a forced slowdown) | ⛔ |
| 4 | G-code-driven printing: parse G-code (building on MECA500 `msr_gcode`, Apache-2.0), bed frame, MoveIt trajectories, synchronised mock extrusion; square, then calibration cube | ⛔ |
| 5 | URSim (optional, on request) | ⛔ |
