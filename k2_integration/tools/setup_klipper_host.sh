#!/usr/bin/env bash
# Reproducible host installation for the STANDALONE K2 toolhead: upstream Klipper (pinned),
# user space only, no sudo, no flashing. Target: Ubuntu 22.04 x86-64 PC or Raspberry Pi OS.
#
#   tools/setup_klipper_host.sh [PREFIX]          default PREFIX=$HOME/k2_klipper
#
# Result: PREFIX/klipper (git @ pinned commit), PREFIX/klippy-env, PREFIX/printer_data/config
# with the K2 config copied in. It does NOT start Klipper, choose the hotend variant or the
# serial port: those need the bench measurements (docs/measurement_checklist.md).
set -euo pipefail
SRC=$(cd "$(dirname "$0")/.." && pwd)
PREFIX=${1:-$HOME/k2_klipper}
UP_COMMIT=e6c3e65fd583f2759f60dbec20a559e45d08fbd3
mkdir -p "$PREFIX/printer_data/config" "$PREFIX/printer_data/logs" "$PREFIX/printer_data/comms"
[ -d "$PREFIX/klipper" ] || git clone --quiet https://github.com/Klipper3d/klipper.git "$PREFIX/klipper"
git -C "$PREFIX/klipper" fetch --quiet origin && git -C "$PREFIX/klipper" checkout --quiet "$UP_COMMIT"
python3 -m venv "$PREFIX/klippy-env"
"$PREFIX/klippy-env/bin/pip" install -q -r "$PREFIX/klipper/scripts/klippy-requirements.txt"
cp "$SRC/klipper_config/k2_toolhead_standalone.cfg" "$PREFIX/printer_data/config/"
cp -r "$SRC/klipper_config/variants" "$PREFIX/printer_data/config/"
[ -f "$PREFIX/printer_data/config/printer.cfg" ] || \
  printf '[include k2_toolhead_standalone.cfg]\n' > "$PREFIX/printer_data/config/printer.cfg"
cat <<MSG
Installed upstream Klipper $(git -C "$PREFIX/klipper" describe --tags) in $PREFIX.

Before the first start (bench stage 4 only, with lab approval):
  1. choose the hotend variant from the T1 measurement:
       cp $PREFIX/printer_data/config/variants/<variant>.cfg $PREFIX/printer_data/config/hotend_variant.cfg
  2. set [mcu] serial: to the adapter's /dev/serial/by-id/... path
  3. your user needs access to the serial port (needs an administrator, NOT done here):
       sudo usermod -aG dialout \$USER
  4. run in the foreground and watch the log:
       $PREFIX/klippy-env/bin/python $PREFIX/klipper/klippy/klippy.py \\
         $PREFIX/printer_data/config/printer.cfg -l $PREFIX/printer_data/logs/klippy.log \\
         -a $PREFIX/printer_data/comms/klippy.sock
Moonraker (optional, for the ROS 2 bridge): https://github.com/Arksine/moonraker, pointed at
$PREFIX/printer_data. Not installed by this script.
MSG
