# Preliminary printing cell CAD

This folder contains the editable parametric cell model, its configuration, component STEP files,
combined STEP/STL exports and review drawings. Every project-specific, unmeasured interface is tagged as
an estimate or placeholder in `printing_cell_params.yaml` and the design note.

## Build

From the workspace root:

```bash
python3 -m venv /tmp/printing-cell-cad-venv
/tmp/printing-cell-cad-venv/bin/pip install cadquery PyYAML
/tmp/printing-cell-cad-venv/bin/python hardware/mechanical/printing_cell/build_printing_cell.py
```

The script imports the official BTT SKR Mini E3 V3.0 STEP already in
`hardware/electronics/skr_mini_e3_v3/original/` and places it inside the configurable enclosure. The source
STEP remains the source of truth; the combined cell STEP contains a placed copy. The PSU, connector,
frame height, heater stack thickness and cable route are placeholders. The spool guide and harness paths
are visual envelopes, not collision models.

Output: `generated/printing_cell.step`, `generated/printing_cell.stl`, and a named STEP for each
mechanical component. Drawings in `drawings/` are dimensioned review illustrations, not manufacturing
drawings. The STL is a visual mesh; collision envelopes used by MoveIt are separately simplified in the
cell xacro.

The combined STEP covers the stationary cell peripherals, including the placed BTT board model; it does
not include the UR10e arm or a static Sprite assembly pose. The repository has the UR robot description
meshes for ROS visualization and the estimated Sprite adapter/head STEP assemblies, but no dimensionally
verified robot STEP or laboratory layout. The complete robot + head + cell is shown through the ROS launch
configuration. Merge a robot CAD assembly in SolidWorks after the lab provides its preferred UR CAD model
and the robot pose/layout is surveyed.

## Interface freeze conditions

Do not machine the bed plate or frame until the actual heater hole pattern, heater thickness, aluminum
flatness, Sprite inlet/nozzle positions, bed-to-table transform, PSU/safety components, and support-frame
height have been surveyed or selected. Confirm the three M6 adjusters and thermal-expansion relief in the
actual support design.
