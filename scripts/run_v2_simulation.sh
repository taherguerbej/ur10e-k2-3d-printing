#!/usr/bin/env bash
# Re-run the corrected (v2, 2026-12-03) simulation methodology. The v1 results are NOT touched:
#   v1: results/head_comparison/2026-12-03_bed, 2026-12-03_workspace  (node grid, pose feasibility only)
#   v2: results/head_comparison/<date>_v2_bed, <date>_v2_workspace     (cell grid + uncertainty + IK residual)
#       results/trajectory_feasibility/<date>_v2                        (continuous paths, q6 cable window)
#       results/sensitivity/<date>_{bed,traj}                           (uncertain Sprite geometry)
#       results/head_comparison/<date>_v1_regression                    (v2 code with --grid nodes = v1 numbers)
# Usage: PY=<python with cadquery, python-fcl, matplotlib> scripts/run_v2_simulation.sh
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PY:-$HOME/cadvenv/bin/python}"
D="$(date +%F)"
set +u; source /opt/ros/humble/setup.bash; source install/setup.bash; set -u
V=results/sensitivity/variants

# 0. Sprite geometry variants (CAD -> meshes + head YAMLs, never into the catalogue)
gen() { "$PY" hardware/mechanical/adapters/sprite_adapters.py --variant "$1" ${2:+--set "$2"} | grep -E '^(axial|offset|\[variant)' | sed 's/, interference.*//'; }
gen nominal
gen prot09 sprite_pro.nozzle_protrusion=9;     gen prot19 sprite_pro.nozzle_protrusion=19
gen back10 sprite_pro.nozzle_from_back_face=10; gen back20 sprite_pro.nozzle_from_back_face=20
gen latm5 sprite_pro.nozzle_lateral=-5;          gen latp5 sprite_pro.nozzle_lateral=5
gen h59 sprite_pro.body_height=59.3;             gen h69 sprite_pro.body_height=69.3
gen m288 sprite_pro.mass=288;                    gen m397 sprite_pro.mass=397

# 1. regression: v2 code in v1 mode must give the v1 numbers
"$PY" scripts/analyze_heads.py --grid nodes --head sprite_pro_axial --out "results/head_comparison/${D}_v1_regression" >/dev/null

# 2. corrected pose reachability
"$PY" scripts/analyze_heads.py --step 0.05 --out "results/head_comparison/${D}_v2_bed"
"$PY" scripts/analyze_heads.py --step 0.05 --region=-1.3,1.3,-1.3,-0.2 --out "results/head_comparison/${D}_v2_workspace"

# 3. continuous trajectories (q6 window 180 = cable/filament limit, 360 = joint limits only)
"$PY" scripts/trajectory_feasibility.py --q6-window 180 360 --out "results/trajectory_feasibility/${D}_v2"

# 4. sensitivity to the uncertain Sprite geometry
args=(); for y in "$V"/*/sprite_pro_*__*.yaml; do args+=(--head-yaml "$y"); done
"$PY" scripts/analyze_heads.py --step 0.05 "${args[@]}" --out "results/sensitivity/${D}_bed"
args=(); for y in "$V"/*/sprite_pro_axial__*.yaml; do args+=(--head-yaml "$y"); done
"$PY" scripts/trajectory_feasibility.py --q6-window 180 "${args[@]}" --out "results/sensitivity/${D}_traj"
"$PY" scripts/report_sensitivity.py "results/sensitivity/${D}_bed" "results/sensitivity/${D}_traj"
echo "v2 simulation done"
