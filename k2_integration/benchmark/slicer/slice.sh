#!/usr/bin/env bash
# STL -> G-code with PrusaSlicer 2.8.1. Usage: slice.sh PRUSASLICER_APPRUN [PART ...]
set -e; cd "$(dirname "$0")/.."; PS=$1; shift
declare -A OPT=([square]="--bottom-solid-layers 1" [cube]="--bottom-solid-layers 3" [towers]="")
for p in ${@:-square cube towers}; do
  env -i HOME="$(mktemp -d)" PATH=/usr/bin:/bin LC_ALL=C.UTF-8 "$PS" --load slicer/k2_ur10e_pla.ini ${OPT[$p]} --center 110,110 --export-gcode --output "gcode/$p.gcode" "cad/$p.stl" 2>&1 | grep -viE "^$|=>|Slicing result" || true
  sha256sum "gcode/$p.gcode" "cad/$p.stl"
done | tee gcode/SHA256SUMS
