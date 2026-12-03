#!/usr/bin/env bash
# Reproduce the hardware-free K2 research environment (no sudo, nothing touches hardware):
#   sources/upstream/K2_Series_Klipper   @ bc0a5207 (Creality, GPL-3.0 + binary-only parts)
#   sources/upstream/klipper_upstream    @ e6c3e65f (Klipper3d, GPL-3.0)
#   build/toolchains/gcc-arm-none-eabi-9-2019-q4-major (MD5 checked)
#   build/klippy-venv                    (Python venv for klippy batch tests)
#   build/k2fork_nozzle/out/klipper.bin  (nozzle firmware rebuilt from Creality source)
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"
K2_COMMIT=bc0a52078ace1e4d82995e396b38457b9f441024
UP_COMMIT=e6c3e65fd583f2759f60dbec20a559e45d08fbd3
GCC_URL=https://developer.arm.com/-/media/Files/downloads/gnu-rm/9-2019q4/gcc-arm-none-eabi-9-2019-q4-major-x86_64-linux.tar.bz2
GCC_MD5=fe0029de4f4ec43cf7008944e34ff8cc
mkdir -p sources/upstream build/toolchains
clone() { [ -d "$2" ] || git clone --quiet "$1" "$2"; git -C "$2" checkout --quiet "$3"; echo "$2 @ $(git -C "$2" rev-parse HEAD)"; }
clone https://github.com/CrealityOfficial/K2_Series_Klipper.git sources/upstream/K2_Series_Klipper $K2_COMMIT
clone https://github.com/Klipper3d/klipper.git sources/upstream/klipper_upstream $UP_COMMIT
if [ ! -x build/toolchains/gcc-arm-none-eabi-9-2019-q4-major/bin/arm-none-eabi-gcc ]; then
  curl -sSL -o build/toolchains/gcc9.tar.bz2 "$GCC_URL"
  echo "$GCC_MD5  build/toolchains/gcc9.tar.bz2" | md5sum -c -
  tar -C build/toolchains -xjf build/toolchains/gcc9.tar.bz2
fi
if [ ! -x build/klippy-venv/bin/python ]; then
  python3 -m venv build/klippy-venv
  build/klippy-venv/bin/pip install -q "cffi==1.14.6" "pyserial==3.4" "greenlet==2.0.2" \
     "Jinja2==2.11.3" "markupsafe==1.1.1" "msgspec==0.19.0"
fi
# Nozzle firmware from Creality's published source, with the compiler of the stock image.
[ -d build/k2fork_nozzle ] || git clone --quiet --local sources/upstream/K2_Series_Klipper build/k2fork_nozzle
( cd build/k2fork_nozzle && git checkout --quiet $K2_COMMIT && \
  export PATH=$ROOT/build/toolchains/gcc-arm-none-eabi-9-2019-q4-major/bin:$PATH && \
  make clean >/dev/null && cp src/configs/F008_noz0_130_G30_defconfig .config && \
  make olddefconfig >/dev/null && make -j"$(nproc)" out/klipper.elf >/dev/null && \
  arm-none-eabi-objcopy -O binary out/klipper.elf out/klipper.bin && ls -l out/klipper.bin )
python3 -I tools/extract_klipper_dict.py sources/upstream/K2_Series_Klipper/fw/F008/noz0_130_G30-noz0_021_000.bin \
  --out analysis/firmware_dicts/noz0_130_G30-noz0_021_000.dict.json > analysis/firmware_dicts/noz0_130_G30-noz0_021_000.txt
python3 -I tools/extract_klipper_dict.py build/k2fork_nozzle/out/klipper.bin \
  --out analysis/firmware_dicts/rebuilt_noz0_130_G30.dict.json > analysis/firmware_dicts/rebuilt_noz0_130_G30.txt
echo "Environment ready. Next: tests/run_batch_tests.sh, tests/run_negative_controls.sh, tests/run_sync_profile_test.sh"
