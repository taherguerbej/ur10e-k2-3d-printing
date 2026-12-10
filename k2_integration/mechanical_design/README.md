# Mechanical design of the native K2 toolhead on the UR10e

Projet 3A -- S9 · 2026-12-10. Parametric CAD, STEP files, SolidWorks macros, robot model.

**Conceptual geometry: no K2 part has been measured. Do not machine anything from these files yet.**

![A1 axial bridge](figures/mounting_axial.png)

## Start here

| You want to | Open |
|---|---|
| Understand the design in 5 minutes | [docs/mechanical_design_report.md](docs/mechanical_design_report.md) |
| Look at the CAD | `cad/assemblies/UR10e_K2_Axial_Bridge.step` (SolidWorks) or the `.glb` next to it (browser viewer) |
| Work in SolidWorks | [solidworks/README.md](solidworks/README.md) |
| Measure the parts we have | [docs/measurement_checklist.md](docs/measurement_checklist.md) |
| Know what to buy | [docs/bill_of_materials.csv](docs/bill_of_materials.csv) |
| Know how it is assembled | [docs/assembly_instructions.md](docs/assembly_instructions.md) |
| See what was checked | [validation/validation_report.md](validation/validation_report.md) |

## Files

| Folder | Content |
|---|---|
| `cad/assemblies/` | `K2_Toolhead_Complete`, `K2_Toolhead_Exploded`, `UR10e_K2_Axial_Bridge`, `UR10e_K2_L_Bracket`, `UR10e_K2_Offset`, `UR10e_K2_Mounting_Exploded`, `K2_Original_Head_Concept` (STEP AP214 and GLB, separate named parts) |
| `cad/custom_brackets/` | the 13 parts we must make, one STEP each |
| `cad/generated_components/` | 40 reconstructed or standard parts, one STEP each |
| `cad/original_components/` | only a list of sources: third-party CAD is not redistributed |
| `parameters/` | `dimensions.yaml` (values, source, status, confidence), `custom_parts.yaml` (features of our parts), `materials.yaml`, `dimension_sources.csv` |
| `scripts/` | generators, figures, checks |
| `solidworks/` | VBA macros, tables, instructions |
| `meshes/` | visual and collision meshes used by ROS |
| `figures/`, `docs/`, `validation/` | drawings, documents, reports |

## Rebuild everything

After changing a value in `parameters/dimensions.yaml`:

```bash
python3 -m venv ~/.venvs/cad && ~/.venvs/cad/bin/pip install cadquery trimesh scipy pyyaml numpy pillow rtree   # once
scripts/regenerate_all.sh          # 4 minutes: CAD, meshes, robot model, figures, macro test, checks, ZIP
```

The ZIP for the SolidWorks computer is `dist/K2_UR10e_mechanical_design.zip`. `dist/` is not in git: run the script, or only `scripts/package.py`, to create it.

Robot analyses (ROS 2 Humble, 15 minutes): `scripts/robot_analyses.sh`. Virtual print: see section 6 of the report.

Coordinates: `tool0` is the UR flange, z away from the robot. The toolhead has its own frame K: origin at the filament inlet, z towards the nozzle, y to the front.
