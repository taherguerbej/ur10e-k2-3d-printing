# Third-party notices

No third-party files are committed in this repository. Third-party meshes are fetched into
`third_party/` (gitignored) by `scripts/fetch_third_party_heads.sh`, which also writes
`third_party/NOTICE.md`.

## MECA500_3D_Printing: Apache License 2.0

- Source: https://github.com/rishika2024/MECA500_3D_Printing, commit
  `b0b7110a1071f91d864cc4be22ee7576136064e2`, package `msr_meca500_robot`.
- Licence: Apache-2.0 (`msr_meca500_robot/LICENSE` and `package.xml`; the repo has no top-level LICENSE).
- What we use: the Ender-3 extruder STL meshes (`msr_meca500_robot/meshes_extruder/*.stl`), referenced in
  place and unmodified.
- What is derived and committed: the visual origins and colours from
  `msr_meca500_robot/urdf/ender3_extruder.urdf`, the `nozzle_joint` origin, and the 8 mm tip offset from
  `msr_meca500_print_pipeline/config/machine_settings.yaml`, copied into
  `src/printhead_catalog/config/heads/meca500_ender3.yaml`.
- Our changes: the assembly is placed on our own primitive Ø63 mm adapter plate for the UR
  ISO 9409-1-50-4-M6 flange, and `nozzle_tcp` is placed at the tip (nozzle_joint + 8 mm along +z).

## UR_Slicer: no licence

- Source: https://github.com/jbliv/UR_Slicer, commit `6b0389c10f37b2815699ca06d21bb2e40f867d9f`.
- No licence file: all rights reserved by the authors. Meshes are used for **local evaluation only**
  and are never committed, copied into packages or redistributed.
- Committed: only the mounting offsets from `ur_printer_description/urdf/custom_nozzle.xacro`
  (numbers, in `ur_slicer_endeffector.yaml`), with attribution.

## Universal Robots ROS 2 description: BSD-3-Clause

- `src/printhead_description/urdf/ur_with_printhead.urdf.xacro` is adapted from
  `ur_description/urdf/ur.urdf.xacro` (ur_description 2.9.0, BSD-3-Clause). The installed package is
  used as is and not modified.

## Sprite Pro / SKR Mini E3 V3.0 hardware resources

Fetched by `scripts/fetch_hardware_resources.sh` into gitignored `hardware/**/original/` and
`hardware/**/original_cad/` folders, never committed. Full list with URLs, commits, licences and
verification status: `hardware/SOURCES.md`.

- What is committed: **facts and numbers** taken from these sources, each cited in
  `hardware/mechanical/sprite_pro/sprite_pro_params.yaml` and the hardware docs. These are dimensions,
  pin assignments and firmware setting values, with attribution. Sources:
  - the Creality Sprite Extruder Pro user manual (© Creality);
  - the x86-39/3d_printer_configs_ender3 OpenSCAD parts (Unlicense);
  - Marlin and Marlin Configurations 2.1.3 (GPL-3.0);
  - BearDooks/Ender3Pro_Firmware and theSt33v/Ender-3-S1-Skr-Mini-E3V3-Edition (GPL-3.0);
  - kvanderlaag/7Up-Extruder-PCB (MIT);
  - BIGTREETECH-SKR-mini-E3 and Snolte1001's breakout (no licence: consulted only).
- No GPL code is copied: `hardware/firmware/marlin/README.md` lists setting values to apply to an
  official Marlin checkout. Any firmware built from it is GPL-3.0, like Marlin.
- The Sprite Pro envelope, the adapters and the SIGMA plate replica are our own models (Apache-2.0).
  The plate replica is redrawn from the previous SIGMA team's dimensioned drawing (internal school data,
  numbers only).
