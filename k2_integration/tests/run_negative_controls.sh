#!/usr/bin/env bash
# Negative controls for run_batch_tests.sh: each case MUST fail, otherwise the batch test
# has no teeth. Hardware-free.
#   N1  stock dictionary with config_stepper removed  -> "Unknown command: config_stepper"
#   N2  extruder step_pin set to a pin the MCU lacks  -> "not a valid pin name"
#   N3  Creality fork klippy on this x86 host          -> binary-only ARMv7 mymovie module
set -uo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
PY=${PY:-$ROOT/build/klippy-venv/bin/python}
OUT=${OUT:-$ROOT/results/negative_controls/$(date +%F)}
DICT=$ROOT/analysis/firmware_dicts/noz0_130_G30-noz0_021_000.dict.json
rm -rf "$OUT"; mkdir -p "$OUT"
prep() { mkdir -p "$1"; cp "$ROOT/klipper_config/k2_toolhead_standalone.cfg" "$1/";
  cp "$ROOT/klipper_config/variants/hotend_k2_k2pro_100k.cfg" "$1/hotend_variant.cfg";
  cp "$ROOT/tests/batch_test_overrides.cfg" "$1/";
  printf '[include k2_toolhead_standalone.cfg]\n[include batch_test_overrides.cfg]\n' > "$1/printer.cfg"; }
run() { # dir klippy_dir dict expected_regex
  env -u PYTHONPATH "$PY" "$2/klippy/klippy.py" "$1/printer.cfg" -i "$ROOT/tests/extrusion_smoke.gcode" \
    -o "$1/out.serial" -d "$3" -l "$1/klippy.log" > "$1/stdout.txt" 2>&1; rc=$?
  if [ $rc -ne 0 ] && cat "$1"/*.log "$1/stdout.txt" 2>/dev/null | grep -qE "$4" || { [ $rc -ne 0 ] && grep -qE "$4" "$1/stdout.txt"; }; then
    echo "OK (failed as expected, rc=$rc): $(basename "$1") -> $(cat "$1/klippy.log" "$1/stdout.txt" 2>/dev/null | grep -m1 -oE "$4")"
  else echo "BROKEN CONTROL: $(basename "$1") rc=$rc"; return 1; fi; }
st=0
prep "$OUT/N1_no_config_stepper"
python3 -I -c "import json,sys; d=json.load(open(sys.argv[1])); d['commands']={k:v for k,v in d['commands'].items() if not k.startswith('config_stepper')}; json.dump(d,open(sys.argv[2],'w'))" "$DICT" "$OUT/N1_no_config_stepper/dict.json"
run "$OUT/N1_no_config_stepper" "$ROOT/build/klipper_upstream" "$OUT/N1_no_config_stepper/dict.json" "Unknown command: config_stepper" || st=1
prep "$OUT/N2_invalid_pin"; sed -i 's/^step_pin: PB5/step_pin: PD9/' "$OUT/N2_invalid_pin/k2_toolhead_standalone.cfg"
run "$OUT/N2_invalid_pin" "$ROOT/build/klipper_upstream" "$DICT" "not a valid pin name" || st=1
[ -d "$ROOT/build/k2fork_host" ] || git clone --quiet --local "$ROOT/sources/upstream/K2_Series_Klipper" "$ROOT/build/k2fork_host"
prep "$OUT/N3_creality_fork_x86"
run "$OUT/N3_creality_fork_x86" "$ROOT/build/k2fork_host" "$DICT" "No module named 'mymodule.mymovie'" || st=1
exit $st
