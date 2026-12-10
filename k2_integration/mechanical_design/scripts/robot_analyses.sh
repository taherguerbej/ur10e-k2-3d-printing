#!/usr/bin/env bash
# Reach, wrist clearance, tilt, continuous paths and sensitivity of the K2 heads (about 15 minutes, simulation only).
# Before: source /opt/ros/humble/setup.bash && source <workspace>/install/setup.bash.   Usage: PY=... scripts/robot_analyses.sh
set -euo pipefail
cd "$(dirname "$0")"
PY="${PY:-$HOME/.venvs/cad/bin/python}"
variant() { n=$1; shift; "$PY" generate_assemblies.py --variant "$n" "$@"; }
variant duct_low --set duct_above_tip=3
variant tip_plus5 --set hs_to_tip=39.8
variant heatsink_render --set hs_h=23.5 --set hs_d=16.8 --set hs_axis_from_back=8.4 --set hs_top_scr_y=6.6 --set hs_to_tip=33.1
variant motor_plus8 --set motor_body_l=26
variant gap35 --configs axial --set axial_gap=35 --set ptfe_bend_r=25
variant gap55 --configs axial --set axial_gap=55
variant no_blower --no-cooling
variant original_duct --original-duct
cd ../../..
R=k2_integration/mechanical_design/validation/robot
H="--head sigma_v3 --head sprite_pro_axial --head sprite_pro_offset --head k2_plus_axial --head k2_plus_lbracket --head k2_plus_offset"
"$PY" scripts/analyze_heads.py $H --step 0.05 --out $R/head_comparison
"$PY" scripts/trajectory_feasibility.py $H --q6-window 180 360 --out $R/trajectory
"$PY" scripts/analyze_heads.py --head k2_plus_axial $(ls k2_integration/mechanical_design/validation/variants/*/*.yaml | sed 's/^/--head-yaml /') --step 0.1 --out $R/sensitivity
"$PY" k2_integration/mechanical_design/scripts/report_robot.py
