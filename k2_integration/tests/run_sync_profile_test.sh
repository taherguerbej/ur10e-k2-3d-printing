#!/usr/bin/env bash
# WP7 hardware-free test: can Klipper (kinematics: none) reproduce E_dot = dE/ds * v_TCP?
# Runs both G-code styles through upstream klippy batch mode against the STOCK nozzle
# firmware dictionary and reconstructs the extruder step timing. Uses the same step-total
# retry as run_batch_tests.sh (batch-mode output race).
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
PY=${PY:-$ROOT/build/klippy-venv/bin/python}
KLIPPER=$ROOT/build/klipper_upstream
DICT=$ROOT/analysis/firmware_dicts/noz0_130_G30-noz0_021_000.dict.json
OUT=${OUT:-$ROOT/results/sync_profile/$(date +%F)}
rm -rf "$OUT"; mkdir -p "$OUT/cfg"
python3 -I "$ROOT/tools/make_sync_gcode.py" "$OUT"
cp "$ROOT/klipper_config/k2_toolhead_standalone.cfg" "$OUT/cfg/"
cp "$ROOT/klipper_config/variants/hotend_k2_k2pro_100k.cfg" "$OUT/cfg/hotend_variant.cfg"
cp "$ROOT/tests/batch_test_overrides.cfg" "$OUT/cfg/"
printf '[include k2_toolhead_standalone.cfg]\n[include batch_test_overrides.cfg]\n' > "$OUT/cfg/printer.cfg"
for c in A_extrude_only B_virtual_axis; do
  ok=0
  for attempt in 1 2 3 4 5 6; do
    env -u PYTHONPATH "$PY" "$KLIPPER/klippy/klippy.py" "$OUT/cfg/printer.cfg" -i "$OUT/$c.gcode" \
      -o "$OUT/$c.serial" -d "$DICT" -l "$OUT/$c.klippy.log" > /dev/null 2>&1
    env -u PYTHONPATH "$PY" "$KLIPPER/klippy/parsedump.py" "$DICT" "$OUT/$c.serial" > "$OUT/$c.decoded.txt" 2>&1 || true
    if python3 -I "$ROOT/tests/check_step_total.py" "$OUT/$c.decoded.txt" "$OUT/$c.gcode" 6.9 16 > "$OUT/$c.step_check.txt"; then ok=1; break; fi
  done
  echo "$c: attempts $attempt, $(cat "$OUT/$c.step_check.txt")"
  [ $ok = 1 ] || { echo "FAIL: incomplete stream for $c"; exit 1; }
done
python3 -I "$ROOT/tools/step_velocity_profile.py" "$OUT/profile.json" "$(python3 -c 'print(3200/6.9)')" \
  "$OUT/sync_profile.png" "$OUT/A_extrude_only.decoded.txt" "$OUT/B_virtual_axis.decoded.txt" | tee "$OUT/metrics.json"
