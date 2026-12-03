# Mechanical integration of the Creality Sprite Extruder Pro on the UR10e

> **The adapters are NOT released for manufacture.** Three things are missing:
> - the Sprite Pro's back-face hole pattern (`mount_holes_xz` is a **placeholder**);
> - the nozzle position relative to the body (an estimate, ±5 mm);
> - the body height (an estimate).
>
> All three must be measured on the part (or read from a trustworthy STEP) before any drawing is
> issued. See "Measurements needed" below.

## Layout

```
hardware/mechanical/
├── sprite_pro/
│   ├── sprite_pro_params.yaml      single source of every dimension, each tagged with status + source
│   ├── original_cad/               third-party CAD, fetched (gitignored): x86-39 OpenSCAD; put the GrabCAD STEP here
│   ├── processed_cad/              OUR estimated envelope of the Sprite Pro (STEP/STL): body + hot end
│   ├── drawings/                   SVG views of the adapters (iso, front, side, top): for review, not for manufacture
│   └── documentation/original/     Creality user manual (fetched, gitignored)
├── adapters/
│   ├── sprite_adapters.py          parametric CadQuery model: plate replica, adapters A/B, assemblies, YAMLs
│   │                               (--variant NAME --set key=value: sensitivity variants, outside the catalogue)
│   └── generated/                  adapter_axial, adapter_offset, coupling_plate_sigma_replica (STEP/STL)
├── assemblies/                     sprite_pro_{axial,offset}_assembly.step, sprite_pro_mass_properties.json
└── tools/step_features.py          hole features of a STEP (bbox, cylinders by diameter/axis, spacings) -> params
```

Regenerate everything (CAD, meshes in `printhead_description/meshes/sprite_pro/`, both head YAMLs,
mass properties):

```bash
python3 -m venv ~/cadvenv && ~/cadvenv/bin/pip install cadquery pyyaml numpy
~/cadvenv/bin/python hardware/mechanical/adapters/sprite_adapters.py
colcon build --symlink-install && source install/setup.bash
```

## Design principle: reuse the SIGMA V3 coupling plate

The SIGMA V3 coupling plate stays on the robot. It is:
- a Ø63 × 6 mm disc;
- with a Ø31.5 boss in the flange recess;
- bolted on the ISO 9409-1-50-4-M6 pattern;
- located by a Ø6 dowel at tool0 (0, −25).

Its tab, on tool0 +y, carries four Ø6 holes on a 30 × 16 mm pattern. Each head is an aluminium
bracket bolted to this tab with **4 × M5 × 16 + nuts**. Changing heads is then four bolts, with no
change on the flange. The plate replica in the CAD is redrawn from the SIGMA team's dimensioned drawing
(values tagged `drawing`); the SIGMA CAD itself is not redistributed.

Frames (URDF, all fixed):
`tool0 = printhead_mount → printhead_base → coupling_plate (z +6 mm, plate front face) → sprite_adapter → sprite_pro_link (filament inlet, +z along the filament) → nozzle_tcp (tip, +z out of the nozzle)`.

## Configuration A: axial (`sprite_pro_axial`)

The Sprite hangs under an L-bracket on the flange axis, nozzle pointing along tool0 +z.
- **Bracket:**
  - a 6 mm top plate on the tab, z 6–12 mm, with Ø12 clearances over the M6 flange-bolt heads;
  - a 6 mm web at y 15–21 mm down to the Sprite's back face;
  - two side gussets.
- **The Sprite** is turned 180° about z: its back face is towards the tab and the motor towards tool0 −y.
- **Filament:** inlet at tool0 (0, 0, 52) mm. The 40 mm gap between the top plate and the inlet lets
  the filament or PTFE tube come in sideways, along x. That gap is roughly one PTFE 4 × 2 bend radius.
- **Results** (`assemblies/sprite_pro_mass_properties.json`):
  - TCP tool0 (0, 0, 130.3) mm, on the flange axis;
  - head mass 540 g (estimate);
  - CoG (0, 0.4, 62.5) mm, a negligible moment about the flange axis.
- **Pros:**
  - wrist 3 rotation spins the head about the nozzle, so the TCP is insensitive to q6 calibration;
  - symmetric;
  - simple bracket.
- **Cons:**
  - long flange-to-nozzle distance (130 mm vs 138 mm for SIGMA V3): every wrist-orientation error is
    amplified at the tip;
  - the filament makes a sharp sideways entry.

## Configuration B: offset (`sprite_pro_offset`)

The Sprite sits beside wrist 3, on the tab side. Its top is behind the flange face, at tool0 z = −42 mm
(wrist 2 begins at z = −48.6 mm). The nozzle is parallel to the flange axis.
- **Bracket:**
  - a foot on the tab, y 27–65.7 mm, z 6–12 mm;
  - a wall at y 59.7–65.7 mm from z −44 mm down to 8 mm below the plate face. The wall is kept short
    so it does not limit the tilt.
- **The Sprite** back face is on the wall.
- **Filament:** inlet at tool0 (0, 80.7, −42) mm. The filament arrives **straight**, parallel to the
  wrist, with no sharp bend.
- **Results:**
  - TCP tool0 (0, 80.7, 36.3) mm: a short axial distance but an 80.7 mm lateral offset;
  - head mass 500 g;
  - CoG (0, 77.3, −10.0) mm, a static moment of 0.38 N·m about the flange axis. This is negligible for
    the UR10e (12.5 kg payload), but it is felt by wrist 3.
- **Cons:**
  - the head moves with wrist 3 on an 81 mm radius: re-orienting the nozzle about its own axis needs
    large arm motions;
  - **8 % of the q5 × q6 grid collides with wrist 1 / the forearm**. This is a real configuration
    constraint for the planner. See `results/head_comparison/`.

## Comparison (simulation, estimates)

Full table and figures: `results/head_comparison/<date>_bed/comparison.md` (representative bed in front
of the robot) and `<date>_workspace/` (the whole reachable floor strip). Method: `docs/sprite_pro_integration.md`.

## Tilted printing

The robot can reach 30/45/60° tilts kinematically almost everywhere (see the "kinematic only" rows).
On a **flat bed**, the limit is the head geometry: the lowest non-nozzle part sits only about 5.5 mm
above the tip.
- **Sprite A** allows 16.5° worst / 25.5° best. The limit is the body's shroud corner, about 14 mm above
  the tip and 44 mm off-axis.
- **Sprite B** allows 14.5° / 25.5°. In its worst direction, the plate and bracket 111 mm off-axis touch first.
- **SIGMA V3** allows 23° / 36°.

The Sprite's tilt limit depends directly on the **estimated** nozzle protrusion (14 mm, ±5 mm). To first
order, the limit is atan(h / d), with d ≈ 44 mm: protrusion 9 / 14 / 19 mm gives about 12° / 18° / 23°.
This is the first thing to measure. A longer nozzle (e.g. a Volcano-type) or a slimmer shroud are
the levers if tilted printing on flat beds becomes a requirement.

## Filament routing and strain relief (proposal)

- **Spool** on the robot base or a ceiling-mounted dispenser, **not** on the arm. A PTFE 4 × 2 tube runs
  along the upper arm and forearm with clips.
- **A:** the tube enters sideways in the 40 mm gap. A printed tube guide on the adapter web holds the
  end on the inlet axis.
- **B:** the tube follows wrist 2/3 and enters straight from behind.
- **Cable:** the Sprite kit's 1.3 m flat ribbon is not suitable for continuous flexing. Use a short
  ribbon to a breakout on the adapter, then a robot-rated round cable with strain relief at the head
  and at each wrist crossing (see `electronics/wiring/`).
- **Leave slack loops** of about ±180° at wrist 3 (and at wrist 1/2 for B), and keep q6 within that
  range in the planner (a path constraint), or the tube and cable will wind up.

## Mass and inertia

Mass items (`sprite_pro_mass_properties.json`):
- Sprite Pro, 334 g: an estimate. Retailers quote 288–397 g; **weigh it**.
- Adapter A, 118 g / adapter B, 78 g: CAD volume × 2.70 g/cm³.
- SIGMA plate, 48 g: from the SIGMA CAD volume. Our simplified replica gives 78 g because it is solid,
  without the pockets.
- Cable, 25 g, and fasteners, 15 g: estimates.

The URDF inertia is that of a homogeneous box of the head's bounding size, centred on the estimated CoG.
That is good enough for planning and payload settings, not for dynamics identification.

## Measurements needed before releasing an adapter

| Quantity | Why | How |
|---|---|---|
| Back-face hole pattern (4 × M3) + thread depth | bolting the Sprite to the adapter | caliper on the backplate, or the GrabCAD STEP checked against the part |
| Nozzle axis position (from the back face, across the width) | TCP, adapter position | caliper + pin in the nozzle |
| Nozzle tip below the body / shroud bottom | TCP z, tilt limit | height gauge |
| Body height (top face → shroud bottom) and inlet position | filament gap, TCP | caliper |
| Mass, CoG | payload setting, URDF | scale; CoG by balancing on two axes |
| SIGMA plate as built (tab hole positions) | the 4 M5 bolts must line up | caliper on the real plate |

Once measured:
1. edit `sprite_pro_params.yaml` (set `status: measured`);
2. re-run `sprite_adapters.py`, `scripts/check_heads.py` and `scripts/analyze_heads.py`;
3. only then make the manufacturing drawing (tolerances, M3 counterbores, anodising).

## Search for manufacturer geometry (status 2026-12-03)

**What was searched**:
- **Creality**: the product page, the manual and the CrealityOfficial GitHub. The GitHub has the
  Ender-3 S1 firmware (GPL) only: **no CAD, no mounting drawing**.
- **GitHub code search** for Sprite mounts, backplates, ducts and probe brackets. Three repositories
  were read:
  - **[x86-39]**, already used: fan-duct base 54 × 50.5 mm;
  - **[sefc]**, marcelolcosta/SEFC, GPL-3.0: filament cutter, with STEP files;
  - **[rewolff]**, pcb_and_touch_mount, no licence: OpenSCAD, read only.
  None of them contains the **back-face (4 × M3) pattern**.
- **GrabCAD, Printables and Thangs** host Sprite models, but they need a login or refuse automated
  access. Not worked around.

**What was found**: one cross-checked dimension. Two independent models that mount on the **top** of the
Sprite have two Ø2.6 mm holes **48.0 mm** ([sefc], measured with `tools/step_features.py`) and
**48.3 mm** ([rewolff]) apart. This is recorded as `top_face_holes` (`third_party_measured`) in the
params file:
- it gives the **spacing only**; their position relative to the inlet is unknown;
- it can become a second, anti-rotation fixation once checked on the part;
- **it does not replace the back-face pattern.**

**So `mount_holes_xz` stays a placeholder and no adapter is released.** The model keeps working for
simulation. Every result that depends on the uncertain dimensions now has a sensitivity run:
`results/sensitivity/` and `docs/sprite_pro_integration.md` §10.

### Integrating real geometry when it arrives

| Source of the geometry | Steps |
|---|---|
| STEP downloaded by hand (GrabCAD, after login, licence permitting) | Put it in `sprite_pro/original_cad/` (gitignored). Run `tools/step_features.py part.step` to list the hole groups. Choose `--origin` (inlet on the top face) and `--axes` so that the output is in `sprite_pro_link`, then `--yaml` to get candidate lines. **Check one or two dimensions with a caliper on the real part**, then copy them into `sprite_pro_params.yaml` with `status: third_party_measured`. |
| Measurements on the part (caliper, height gauge, scale) | Write them in the params with `status: measured`. |
| A model built in **SolidWorks** or with **MecAgent** from measurements | Export a STEP and treat it like a downloaded one. SolidWorks (or MecAgent, which generates CAD from a description) is the better tool for the **final** manufacturing design: drawing, tolerances, threads, counterbores. The CadQuery script stays the parametric reference used by the simulation. Keep the two consistent through the params file: the final CAD must reproduce the frames `coupling_plate → sprite_adapter → sprite_pro_link → nozzle_tcp`. |

Then:
1. regenerate: `sprite_adapters.py`, then `colcon build`;
2. rerun `scripts/check_heads.py` and `scripts/run_v2_simulation.sh`;
3. **only when the `placeholder` and `estimate` values that drive the adapter are replaced** (back-face
   holes, nozzle position, body height), make the manufacturing drawing.

### Variants for sensitivity studies

```bash
~/cadvenv/bin/python hardware/mechanical/adapters/sprite_adapters.py --variant prot19 --set sprite_pro.nozzle_protrusion=19
```

This writes the CAD, the meshes and the head YAMLs (`sprite_pro_axial__prot19`, with `file://` mesh URIs)
into `results/sensitivity/variants/prot19/`. **The catalogue is never touched**, and `--set` without
`--variant` is refused.

If a variant makes adapter B geometrically invalid, B is skipped with a message. With the nominal params
it is an error.

## Bill of materials

See [`../procurement/bom.md`](../procurement/bom.md), generated from `bom.csv`: essential vs optional,
references, estimated prices, uncertainties. Mechanical items:
- E15: adapter + screws, **blocked** until the geometry is verified;
- E13: PTFE tube;
- O1: arm cable guide.
