#!/usr/bin/env bash
# Hardware-free Klipper batch-mode tests for the K2 toolhead standalone configuration.
# What this proves: (1) klippy parses the config, (2) every MCU command it would send
# exists, with matching parameters, in the given firmware data dictionary, (3) the
# generated binary command stream decodes. It does NOT prove MCU communication, the
# electrical interface, or that the closed-loop E-motor moves.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
PY=${PY:-$ROOT/build/klippy-venv/bin/python}
UPSTREAM_COMMIT=${UPSTREAM_COMMIT:-e6c3e65fd583f2759f60dbec20a559e45d08fbd3}
KLIPPER=$ROOT/build/klipper_upstream
OUT=${OUT:-$ROOT/results/batch_tests/$(date +%F)}
if [ ! -d "$KLIPPER" ]; then
  git clone --quiet --local "$ROOT/sources/upstream/klipper_upstream" "$KLIPPER"
fi
git -C "$KLIPPER" checkout --quiet "$UPSTREAM_COMMIT"
mkdir -p "$OUT"; rm -f "$OUT/summary.txt"
declare -A DICTS=(
  [stock_noz0_021]=$ROOT/analysis/firmware_dicts/noz0_130_G30-noz0_021_000.dict.json
  [rebuilt_noz0_src]=$ROOT/analysis/firmware_dicts/rebuilt_noz0_130_G30.dict.json
)
status=0
for variant in hotend_k2_k2pro_100k hotend_k2plus_260k; do
  for dname in "${!DICTS[@]}"; do
    case_dir=$OUT/${variant}__${dname}
    rm -rf "$case_dir"; mkdir -p "$case_dir"
    cp "$ROOT/klipper_config/k2_toolhead_standalone.cfg" "$case_dir/k2_toolhead_standalone.cfg"
    cp "$ROOT/klipper_config/variants/$variant.cfg" "$case_dir/hotend_variant.cfg"
    cp "$ROOT/tests/batch_test_overrides.cfg" "$case_dir/"
    printf '[include k2_toolhead_standalone.cfg]\n[include batch_test_overrides.cfg]\n' > "$case_dir/printer.cfg"
    if ! python3 -I "$ROOT/tests/lint_config.py" "$case_dir/printer.cfg" > "$case_dir/lint.txt"; then
      echo "FAIL  $variant x $dname  (static lint: $(grep 'LINT FAIL' "$case_dir/lint.txt" | tr '\n' ' '))" | tee -a "$OUT/summary.txt"
      status=1; continue
    fi
    # Klipper batch mode can drop the tail of the output stream at exit (race seen at
    # upstream e6c3e65: identical inputs gave 538-868 bytes). We therefore require the decoded
    # extruder step total to equal the G-code E distance, retrying up to 5 times.
    result=FAIL; attempt=0
    while [ $attempt -lt 5 ] && [ $result = FAIL ]; do
      attempt=$((attempt+1))
      if env -u PYTHONPATH "$PY" "$KLIPPER/klippy/klippy.py" "$case_dir/printer.cfg" \
           -i "$ROOT/tests/extrusion_smoke.gcode" -o "$case_dir/out.serial" \
           -d "${DICTS[$dname]}" -l "$case_dir/klippy.log" -v > "$case_dir/stdout.txt" 2>&1; then
        env -u PYTHONPATH "$PY" "$KLIPPER/klippy/parsedump.py" "${DICTS[$dname]}" "$case_dir/out.serial" \
           > "$case_dir/decoded_mcu_commands.txt" 2>&1 || true
        if python3 -I "$ROOT/tests/check_step_total.py" "$case_dir/decoded_mcu_commands.txt" \
             "$ROOT/tests/extrusion_smoke.gcode" 6.9 16 > "$case_dir/step_check.txt"; then result=PASS; fi
      else
        break   # klippy itself failed: config or dictionary error, no retry
      fi
    done
    n=$(grep -c . "$case_dir/decoded_mcu_commands.txt" 2>/dev/null || echo 0)
    echo "$result  $variant x $dname  (attempts $attempt, $n decoded MCU messages; $(cat "$case_dir/step_check.txt" 2>/dev/null))" | tee -a "$OUT/summary.txt"
    [ $result = PASS ] || status=1
  done
done
echo "klipper upstream commit: $(git -C "$KLIPPER" rev-parse HEAD)" >> "$OUT/summary.txt"
exit $status
