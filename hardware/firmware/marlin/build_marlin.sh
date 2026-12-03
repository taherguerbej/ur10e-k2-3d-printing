#!/usr/bin/env bash
# Reproducible Marlin build for the Sprite Pro on the BTT SKR Mini E3 V3.0 (standalone extrusion).
# Builds only: never flashes, never talks to a board.
#
#   ./hardware/firmware/marlin/build_marlin.sh [config-name]     # default: sprite_pro_standalone
#
# Steps (all pinned):
#   1. Python venv with PlatformIO ${PIO_VERSION} in build/venv
#   2. Marlin ${MARLIN_TAG} (commit ${MARLIN_COMMIT}) shallow clone in build/Marlin-<config>
#   3. official example config (Configurations ${CONFIG_TAG}, BigTreeTech SKR Mini E3 3.0) copied in
#   4. config/<config-name>.yaml applied and verified by apply_config.py
#   5. pio run -e ${PIO_ENV}  (PlatformIO downloads the pinned ststm32 platform + ARM GCC into ~/.platformio
#      the first time; set PLATFORMIO_CORE_DIR to put them elsewhere)
#   6. dist/<config-name>/: firmware.bin, final Configuration*.h, overrides report, build_info.json
# Flashing (NOT done here): copy firmware.bin to the root of a FAT32 micro-SD card as firmware.bin, insert it,
# power the board; the BTT bootloader flashes it and renames it FIRMWARE.CUR.
set -euo pipefail
unset PYTHONPATH   # keep ROS (or other) Python packages out of the PlatformIO venv

CONFIG="${1:-sprite_pro_standalone}"
PIO_VERSION="6.1.19"
MARLIN_TAG="2.1.3"
MARLIN_COMMIT="1f3bcf236341b088251353026ab3757dd101e4d4"
CONFIG_TAG="a586268619dcd11103ba7bba742eeed31401d131"     # MarlinFirmware/Configurations tag 2.1.3
EXAMPLE="config/examples/Creality/Ender-3/BigTreeTech SKR Mini E3 3.0"
PIO_ENV="STM32G0B1RE_btt"

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BUILD="${HERE}/build"
SRC="${BUILD}/Marlin-${CONFIG}"
DIST="${HERE}/dist/${CONFIG}"
mkdir -p "${BUILD}" "${DIST}"

# 1. PlatformIO
if [[ ! -x "${BUILD}/venv/bin/pio" ]]; then
  python3 -m venv "${BUILD}/venv"
  "${BUILD}/venv/bin/pip" install -q --upgrade pip
  "${BUILD}/venv/bin/pip" install -q "platformio==${PIO_VERSION}" pyyaml
fi
PIO="${BUILD}/venv/bin/pio"

# 2. Marlin source (fresh copy each build so the config is always applied to pristine files)
rm -rf "${SRC}"
git -c advice.detachedHead=false clone -q --depth 1 --branch "${MARLIN_TAG}" https://github.com/MarlinFirmware/Marlin.git "${SRC}"
got="$(git -C "${SRC}" rev-parse HEAD)"
[[ "${got}" == "${MARLIN_COMMIT}" ]] || { echo "Marlin tag ${MARLIN_TAG} is ${got}, expected ${MARLIN_COMMIT}"; exit 1; }

# 3. example configuration
for f in Configuration.h Configuration_adv.h _Bootscreen.h _Statusscreen.h; do
  url="https://raw.githubusercontent.com/MarlinFirmware/Configurations/${CONFIG_TAG}/$(python3 -c 'import sys,urllib.parse;print(urllib.parse.quote(sys.argv[1]))' "${EXAMPLE}/${f}")"
  curl -sSfL --retry 2 -o "${SRC}/Marlin/${f}" "${url}"
done

# 4. our overrides
"${BUILD}/venv/bin/python" "${HERE}/apply_config.py" "${SRC}/Marlin" "${HERE}/config/${CONFIG}.yaml" \
  --report "${DIST}/overrides_applied.md"

# 5. build
# - remove any previous binary, so a failed build can never hand back a stale firmware.bin
# - SOURCE_DATE_EPOCH = Marlin commit time: GCC uses it for __DATE__/__TIME__ (printed by Marlin at boot and
#   by M115), so the same inputs give a bit-identical firmware.bin
rm -f "${SRC}"/.pio/build/${PIO_ENV}/firmware*.bin
export SOURCE_DATE_EPOCH="$(git -C "${SRC}" log -1 --format=%ct)"
( cd "${SRC}" && "${PIO}" run -e "${PIO_ENV}" ) 2>&1 | tee "${DIST}/build.log" | grep -E 'RAM:|Flash:|SUCCESS|FAILED|error:|Error' || true
BIN="$(ls "${SRC}"/.pio/build/${PIO_ENV}/firmware*.bin 2>/dev/null | head -1 || true)"
[[ -n "${BIN}" ]] || { echo "[build_marlin] build FAILED, see ${DIST}/build.log"; exit 1; }

# 6. artefacts
cp "${BIN}" "${DIST}/firmware.bin"
cp "${SRC}/Marlin/Configuration.h" "${SRC}/Marlin/Configuration_adv.h" "${DIST}/"
"${BUILD}/venv/bin/python" - "${DIST}" "${PIO_VERSION}" "${MARLIN_TAG}" "${MARLIN_COMMIT}" "${CONFIG_TAG}" "${PIO_ENV}" "${CONFIG}" <<'PY'
import hashlib, json, sys, datetime, subprocess, re
d, piov, tag, commit, ctag, env, cfg = sys.argv[1:]
b = open(f'{d}/firmware.bin', 'rb').read()
log = open(f'{d}/build.log').read()
info = dict(config=cfg, built=datetime.datetime.now().isoformat(timespec='seconds'), platformio=piov,
            marlin_tag=tag, marlin_commit=commit, configurations_commit=ctag, pio_env=env,
            firmware_bytes=len(b), firmware_sha256=hashlib.sha256(b).hexdigest(),
            ram=(re.findall(r'RAM:.*', log) or [''])[-1].strip(), flash=(re.findall(r'Flash:.*', log) or [''])[-1].strip(),
            flashed=False, note='Built only. Not flashed, not tested on hardware.')
json.dump(info, open(f'{d}/build_info.json', 'w'), indent=1)
print(json.dumps(info, indent=1))
PY
