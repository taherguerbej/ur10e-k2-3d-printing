#!/usr/bin/env bash
# Rebuild the complete CAD project from parameters/*.yaml: STEP, GLB, meshes, robot model, SolidWorks tables, figures,
# validation report, ZIP. About 5 minutes.   Usage: PY=<python with cadquery, trimesh, scipy, vtk, pyyaml> scripts/regenerate_all.sh
# Environment:  python3 -m venv ~/.venvs/cad && ~/.venvs/cad/bin/pip install cadquery trimesh scipy pyyaml numpy pillow rtree
set -euo pipefail
cd "$(dirname "$0")"
PY="${PY:-$HOME/.venvs/cad/bin/python}"
"$PY" derive_from_renders.py > /dev/null || echo "render images not on this computer: dimensions already stored in parameters/dimensions.yaml are used"
"$PY" generate_components.py
"$PY" generate_brackets.py
"$PY" generate_assemblies.py
"$PY" bracket_estimate.py > /dev/null
"$PY" render_figures.py
"$PY" test_solidworks_macros.py || echo "macro test failed or LibreOffice missing: see solidworks/README.md"
"$PY" validate_geometry.py
"$PY" package.py
