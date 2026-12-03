#!/usr/bin/env bash
# Fetch the public hardware resources for the Sprite Pro + SKR Mini E3 V3.0 integration into hardware/,
# pinned to fixed commits / URLs, and record their sha256 in hardware/SOURCES.lock.
#
#   ./scripts/fetch_hardware_resources.sh          # fetch what is missing
#   ./scripts/fetch_hardware_resources.sh --force  # re-download everything
#
# Every downloaded file lands in a folder named original/ or original_cad/, which is gitignored:
# these files belong to their authors (several have no licence) and are NOT redistributed with the
# workspace. hardware/SOURCES.md lists each one with its URL, version, licence and verification status.
#
# Not fetched (need a browser login or refuse automated access; download them by hand, see SOURCES.md):
#   - GrabCAD "Creality Sprite Extruder (work in progress)": STEP model of the Sprite
#   - Printables / Thingiverse Sprite mounts
set -euo pipefail

WS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HW="${WS_DIR}/hardware"
LOCK="${HW}/SOURCES.lock"
FORCE=0
[[ "${1:-}" == "--force" ]] && FORCE=1
mkdir -p "${HW}"
: > "${LOCK}.tmp"

# get <dest relative to hardware/> <url>
get() {
  local dest="${HW}/$1" url="$2"
  mkdir -p "$(dirname "${dest}")"
  if [[ -s "${dest}" && ${FORCE} -eq 0 ]]; then
    echo "[fetch] have  $1"
  else
    echo "[fetch] get   $1"
    curl -sSfL --retry 2 -A "Mozilla/5.0 (robotic_3d_printing_ws fetch script)" -o "${dest}.part" "${url}"
    mv "${dest}.part" "${dest}"
  fi
  printf '%s  %s  %s\n' "$(sha256sum "${dest}" | cut -d' ' -f1)" "$1" "${url}" >> "${LOCK}.tmp"
}
gh() { # gh <repo> <commit> <path in repo> <dest>
  local p; p="$(python3 -c 'import sys,urllib.parse; print(urllib.parse.quote(sys.argv[1]))' "$3")"
  get "$4" "https://raw.githubusercontent.com/$1/$2/${p}"
}

# ---- Creality Sprite Extruder Pro Kit: official user manual V1.0 (Creality download centre, (c) Creality)
SP=mechanical/sprite_pro/documentation/original
get "${SP}/Sprite_Extruder_Pro_Kit_User_Manual_V1.0.pdf" \
  "https://cdn.creality.com/ow/official/3b0ebb15-f9d3-4d9a-8bc3-7b1877c608a4.pdf"

# ---- 7Up-Extruder-PCB (MIT): open replacement for the Sprite / Sprite Pro toolhead adapter board
R=kvanderlaag/7Up-Extruder-PCB; C=7b9dedf723371b47e452c985f7e764d77cd4da27
D=electronics/wiring/original/7Up-Extruder-PCB
for f in LICENSE README.md SpritePCB.sch SpritePCB.kicad_pcb Sprite.dxf Sprite.svg images/SpritePCB-front.png images/SpritePCB-rear.png; do
  gh "$R" "$C" "$f" "$D/$f"
done

# ---- Ender-3 S1 toolhead breakout, mainboard side (no licence: local reference only)
R=Snolte1001/Ender-3-S1-Toolhead-Breakout-Mainboard-side-; C=9df5e5bf0f8e3ecc3e51b43727a203f30d64c624
D=electronics/wiring/original/S1-Toolhead-Breakout
for f in README.md "wiring diagram.jpg" PCB_TOP.png ToolHeadAdapter2.sch; do gh "$R" "$C" "$f" "$D/$f"; done

# ---- BIGTREETECH SKR Mini E3 V3.0 hardware files (repo has no licence: local reference only)
R=bigtreetech/BIGTREETECH-SKR-mini-E3; C=d7fd822006628143222d1c3c8cdea85ffee29e66
B="hardware/BTT SKR MINI E3 V3.0/Hardware"
D=electronics/skr_mini_e3_v3/original
for f in "BTT E3 SKR MINI V3.0_PIN.pdf" "BTT E3 SKR MINI V3.0_SCH.pdf" "BTT E3 SKR MINI V3.0_SIZE_20220301.pdf" \
         "BTT SKR MINI E3 V3.0 user manual.pdf" "BTT E3 SKR MINI V3.0_TOP_Slik_Screen_Printing.pdf"; do
  gh "$R" "$C" "$B/$f" "$D/$f"
done
gh "$R" "$C" "hardware/BTT SKR MINI E3 V3.0/3D/BTT E3 SKR MINI V3.0.step" "$D/BTT E3 SKR MINI V3.0.step"
gh "$R" "$C" "firmware/V3.0/Klipper/SKR-mini-E3-V3.0-klipper.cfg" "$D/SKR-mini-E3-V3.0-klipper.cfg"

# ---- Marlin 2.1.3 (GPL-3.0): board pin map + official Ender-3 / SKR Mini E3 3.0 example configuration
D=firmware/marlin/original
gh MarlinFirmware/Marlin 1f3bcf236341b088251353026ab3757dd101e4d4 \
  Marlin/src/pins/stm32g0/pins_BTT_SKR_MINI_E3_V3_0.h "$D/Marlin-2.1.3/pins_BTT_SKR_MINI_E3_V3_0.h"
for f in Configuration.h Configuration_adv.h; do
  gh MarlinFirmware/Configurations a586268619dcd11103ba7bba742eeed31401d131 \
    "config/examples/Creality/Ender-3/BigTreeTech SKR Mini E3 3.0/$f" "$D/Configurations-2.1.3_Ender-3_SKR-Mini-E3-3.0/$f"
done

# Official Marlin example for the printer that ships with the Sprite Pro (Ender-3 S1 Pro, Creality board):
# reference values for the Sprite Pro hot end (thermistor type, max temp, E-steps)
gh MarlinFirmware/Configurations a586268619dcd11103ba7bba742eeed31401d131 \
  "config/examples/Creality/Ender-3 S1 Pro/Configuration.h" "$D/Configurations-2.1.3_Ender-3_S1_Pro/Configuration.h"

# ---- Integration examples (GPL-3.0)
R=BearDooks/Ender3Pro_Firmware; C=00087eb74c1d78612a2d309c7054091ce6e5c333   # Ender-3 Pro + SKR Mini E3 V3 + Sprite Pro
for f in LICENSE README.md Configuration.h Configuration_adv.h pins_BTT_SKR_MINI_E3_V3_0.h; do
  gh "$R" "$C" "$f" "$D/BearDooks_Ender3Pro_Firmware/$f"
done
R=theSt33v/Ender-3-S1-Skr-Mini-E3V3-Edition; C=c0c0993c98e5426638ee4d41855d570ba18d3ae4   # Ender-3 S1 (Sprite) + SKR Mini E3 V3
gh "$R" "$C" README.md "$D/theSt33v_Ender-3-S1-SKR-Mini-E3V3/README.md"
gh "$R" "$C" "Firmware/LICENSE" "$D/theSt33v_Ender-3-S1-SKR-Mini-E3V3/LICENSE"
gh "$R" "$C" "Firmware/configurations/Ender 3 S1 300C/Configuration.h" "$D/theSt33v_Ender-3-S1-SKR-Mini-E3V3/Configuration_S1_300C.h"
# images embedded in that README (cable pinout of the Sprite kit cable, SKR header table)
get "$D/theSt33v_Ender-3-S1-SKR-Mini-E3V3/sprite_breakout_cable.jpg" \
  "https://user-images.githubusercontent.com/21251502/175834915-9b917591-e566-4f89-9b6c-b4fb4ac3028d.jpg"
get "$D/theSt33v_Ender-3-S1-SKR-Mini-E3V3/skr_wiring_table.png" \
  "https://user-images.githubusercontent.com/21251502/175834947-6702b760-99b9-4b7f-9450-cad1b066bfbb.png"

# ---- x86-39/3d_printer_configs_ender3 (Unlicense): OpenSCAD parts modelled on a real Sprite Pro
R=x86-39/3d_printer_configs_ender3; C=93d64af2a3c481de5b7ba93b339304adbb4eb9db
for f in openscad/creality_sprite_pro_40mm_fan_duct.scad openscad/creality_sprite_pro_bltouch_raiser.scad; do
  gh "$R" "$C" "$f" "mechanical/sprite_pro/original_cad/x86-39/$(basename "$f")"
done

mv "${LOCK}.tmp" "${LOCK}"
echo "[fetch] sha256 manifest -> ${LOCK}"
