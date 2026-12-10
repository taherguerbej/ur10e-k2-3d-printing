# WP4: standalone Klipper preparation

Projet 3A -- S9 · 2026-12-10 · builds on `standalone_klipper_feasibility.md`. **Tested offline and
against a mock only.** Nothing here has been connected to a board.

## 1. Install (no administrator rights, nothing flashed or started)

```bash
tools/setup_klipper_host.sh ~/k2_klipper     # upstream Klipper pinned at e6c3e65 + Python environment
```

Serial port access needs an administrator once: `sudo usermod -aG dialout $USER`, then log in again.
The board keeps its factory firmware. **No step needs flashing**, and flashing is forbidden: there is no
recovery route for the closed bootloader.

## 2. One configuration per stage

Folder `klipper_config/staged/`. Stage numbers match `staged_validation_protocol.md`.

| File | Can do | Cannot do |
|---|---|---|
| `stage3_communication.cfg` | connect and configure an empty board | touch any pin |
| `stage4_sensors.cfg` | read temperature, filament, fault and cutter lines | heat or step; PB8 is held low |
| `stage5_cold_motor.cfg` | turn the motor slowly with `COLD_TURN` | heat; no heater section exists |
| `stage7_heater.cfg.DISABLED` | heat: 60 °C target, shutdown at 80 °C, extrusion blocked | load: Klipper ignores it until it is renamed |

Safeguards: the serial path is a placeholder; stage 4 will not start until a thermistor variant has been
chosen by measurement; the heater file is disabled by name.

Copy the whole `klipper_config/` folder to the bench PC, set the serial path in `staged/common_mcu.cfg`,
then for each stage:

```bash
K=~/k2_klipper; $K/klippy-env/bin/python $K/klipper/klippy/klippy.py \
  klipper_config/staged/stage3_communication.cfg -l klippy_stage3.log -a /tmp/k2.sock -I /tmp/k2_tty
```

Commands go to `/tmp/k2_tty` from a second terminal (for example `echo COLD_TURN > /tmp/k2_tty`).

## 3. First contact: read-only identification

```bash
P="$K/klippy-env/bin/python tools/k2_toolhead_probe.py /dev/serial/by-id/<ADAPTER>"
$P listen                      # transmits nothing
$P identify --expect analysis/firmware_dicts/noz0_130_G30-noz0_021_000.dict.json --save board.json
```

`identify` sends one kind of message: Klipper's request for the firmware description. It configures no
pin. Expected: version `1.1.0.48-293-g493f9a0f…`, MCU `gd32f303xb`, "IDENTICAL".

If the answer is empty **and** levels, TX/RX and ground are correct, the board may be waiting in its
bootloader. With lab approval:

```bash
$P bootloader --i-have-lab-approval    # handshake and version only, 115200 baud
$P start-app  --i-have-lab-approval    # asks it to start the factory application
```

These bytes come from a static reading of Creality's `mcu_util`. The update opcode is deliberately not in
the tool. The bootloader mode was exercised only against our own mock.

## 4. Diagnostics

| Symptom | Where to look | Likely cause |
|---|---|---|
| nothing received | `listen`, then oscilloscope on J4 | power, ground, swapped TX/RX, wrong level |
| random bytes | `listen --baud 115200` | bootloader running, or wrong level or speed |
| "DIFFERENT" | saved `board.json` | other firmware: stop and review |
| drops out later | `klippy.log`, `Stats` lines: `bytes_retransmit`, `bytes_invalid` | cable, ground, noise |
| temperature absurd | stage 4 value against a thermometer | wrong variant or pull-up resistor |
| motor does not move | table in `motor_control_assessment.md`, section 6 | — |

Keep `klippy.log`, `board.json`, photos and current readings in `results/bench/<date>_stageN/`.

## 5. Offline test results (2026-12-10)

| Test | Result |
|---|---|
| `tests/run_staged_config_tests.sh` | all checks pass: no pin at stage 3, no heater at stages 4 and 5, PB8 low, EN idle high, `COLD_TURN` = 640 steps, variant interlock works, heater stage disabled |
| `tests/mock_toolhead.py` | 11 of 11 pass: listen is silent, identify sends only message 1, other firmware is reported, update opcode never sent |

Logs: `results/staged_configs/2026-12-10/`. The test found one real error: Klipper rejects macro names
such as `K2_…`.

**Not covered:** real serial timing, acknowledgements with the 2022-based firmware, restart behaviour (B4),
and whether the mock's bootloader behaves like the real one.
