#!/usr/bin/env bash
# Offline check of klipper_config/staged: each stage parses against the stock K2 nozzle
# dictionary, has no heater, and only stage 5 can step the motor. No hardware.
# Usage: run_staged_config_tests.sh KLIPPER_DIR KLIPPY_PYTHON
set -uo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd); KLIPPER=$1; PY=$2
DICT=$ROOT/analysis/firmware_dicts/noz0_130_G30-noz0_021_000.dict.json
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; st=0
say() { echo "$1  $2"; [ "$1" = PASS ] || st=1; }
run() { # name sensor-variant gcode
  cp "$ROOT"/klipper_config/staged/*.cfg "$T/"; [ "$2" = - ] || cp "$T/$2" "$T/sensor_variant.cfg"
  printf '%s\nM400\n' "$3" > "$T/in.gcode"; : > "$T/dec"
  for i in 1 2 3 4 5; do
    env -u PYTHONPATH "$PY" "$KLIPPER/klippy/klippy.py" "$T/$1.cfg" -i "$T/in.gcode" -o "$T/o" -d "$DICT" -l "$T/log" >/dev/null 2>&1 || { tail -3 "$T/log"; return 1; }
    env -u PYTHONPATH "$PY" "$KLIPPER/klippy/parsedump.py" "$DICT" "$T/o" > "$T/dec" 2>/dev/null
    grep -q finalize_config "$T/dec" && return 0
  done; return 1; }
steps() { grep -oE 'queue_step oid=[0-9]+ interval=[0-9]+ count=[0-9]+' "$T/dec" | sed 's/.*=//' | paste -sd+ | bc; }
no_heater() { grep -q finalize_config "$T/dec" && ! grep -qE '^\[(extruder|heater)' "$ROOT/klipper_config/staged/$1.cfg" && ! grep -qE 'set_digital_out_pwm_cycle|config_pwm_out' "$T/dec"; }
run stage3_communication - "" && say PASS "stage3 parses" || say FAIL "stage3 parses"
grep -qE 'config_(digital_out|stepper|analog_in|buttons)|PB8' "$T/dec" && say FAIL "stage3 configures no pin" || say PASS "stage3 configures no pin"
for v in sensor_only_k2_k2pro_100k sensor_only_k2plus_260k; do
  run stage4_sensors $v.cfg "" && say PASS "stage4 parses ($v)" || say FAIL "stage4 parses ($v)"
  no_heater stage4_sensors && say PASS "stage4 has no heater" || say FAIL "stage4 has no heater"
  grep -q 'config_stepper' "$T/dec" && say FAIL "stage4 has no motor" || say PASS "stage4 has no motor"
  grep -qE 'pin=PB8 value=0 default_value=0' "$T/dec" && say PASS "stage4 holds PB8 low" || say FAIL "stage4 holds PB8 low"
done
for i in 1 2 3 4 5 6; do run stage5_cold_motor - "COLD_TURN" || break; [ "$(steps)" = 640 ] && break; done
[ "$(steps)" = 640 ] && say PASS "stage5 COLD_TURN = 640 steps (0.69 mm out and back)" || say FAIL "stage5 steps: $(steps)"
no_heater stage5_cold_motor && say PASS "stage5 has no heater" || say FAIL "stage5 has no heater"
grep -qE 'pin=PB2 value=1 default_value=1' "$T/dec" && say PASS "stage5 starts with EN high (motor disabled)" || say FAIL "stage5 EN idle level"
rm -f "$T/sensor_variant.cfg"; cp "$ROOT"/klipper_config/staged/*.cfg "$T/"
env -u PYTHONPATH "$PY" "$KLIPPER/klippy/klippy.py" "$T/stage4_sensors.cfg" -i "$T/in.gcode" -o "$T/o" -d "$DICT" -l "$T/log" >/dev/null 2>&1
grep -q 'sensor_variant.cfg' "$T/log" && say PASS "stage4 refuses to start without a chosen sensor variant" || say FAIL "stage4 variant interlock"
[ -z "$(find "$ROOT/klipper_config/staged" -name '*heater*.cfg')" ] && say PASS "heater stage is disabled" || say FAIL "heater stage is disabled"
exit $st
