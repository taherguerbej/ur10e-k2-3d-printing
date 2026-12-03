# Marlin for the Sprite Pro on the SKR Mini E3 V3.0: standalone extrusion

> **Compiled, NOT flashed, NOT tested on hardware.** The firmware drives the Sprite Pro *alone* from a
> PC over USB: heating, extruding, fans. There is **no real-time synchronisation** with the UR10e.
>
> Before any power-on, read:
> - `hardware/electronics/wiring/sprite_pro_to_skr_mini_e3_v3.md` (wiring);
> - `hardware/electronics/electrical_design.md` (protection and safety).

## Build (reproducible, nothing is flashed)

```bash
./hardware/firmware/marlin/build_marlin.sh                            # config/sprite_pro_standalone.yaml
./hardware/firmware/marlin/build_marlin.sh sprite_pro_extruder_only   # experiment, see below
```

What the script does:
1. Creates a venv `build/venv` with PlatformIO 6.1.19 and PyYAML.
2. Shallow-clones Marlin tag **2.1.3**, then checks the commit is `1f3bcf23…`.
3. Copies the official example `Configurations` 2.1.3 @ `a5862686`,
   `config/examples/Creality/Ender-3/BigTreeTech SKR Mini E3 3.0/`.
4. Applies `config/<name>.yaml` with `apply_config.py`. Every override must match **exactly one**
   `#define` line, or the build stops. `expect` entries assert values without changing them: the build fails
   if a future base config drops a safety define.
5. Runs `pio run -e STM32G0B1RE_btt`. The first build downloads ststm32 17.1.0 and ARM GCC 12.3 into
   `~/.platformio`.
6. Writes `dist/<name>/`:
   - `firmware.bin`
   - the final `Configuration.h` and `Configuration_adv.h`
   - `overrides_applied.md` (line by line)
   - `build.log`
   - `build_info.json` (sha256, RAM/Flash, `flashed: false`)

**Bit-reproducible.** `SOURCE_DATE_EPOCH` is set to the Marlin commit time. Two clean builds gave the
same sha256. The old `firmware.bin` is deleted before each build, so a failed build can never hand back a
stale binary.

Host requirements: `git`, `curl`, Python ≥ 3.8 with `venv`. No sudo needed.

### Results (2026-12-03)

| Config | Overrides | Result | Flash | RAM | sha256 (firmware.bin) |
|---|---|---|---|---|---|
| `sprite_pro_standalone` | 46 (incl. 10 safety `expect`) | **SUCCESS**, 1 warning | 146 120 B (28.3 %) | 13 916 B (9.4 %) | see `dist/sprite_pro_standalone/build_info.json` |
| `sprite_pro_extruder_only` | 58 (standalone + 12) | **SUCCESS** | 128 028 B (24.8 %) | 13 488 B (9.1 %) | see `dist/sprite_pro_extruder_only/build_info.json` |

Compile errors resolved, in order. All of them came from removing the LCD and the bed from the example:

| Error (SanityCheck / compiler) | Fix in `sprite_pro_standalone.yaml` |
|---|---|
| `SDCARD_SORT_ALPHA requires an LCD` | disable `SDCARD_SORT_ALPHA`, `SCROLL_LONG_FILENAMES` |
| `FILAMENT_CHANGE_UNLOAD_LENGTH must be <= EXTRUDE_MAXLENGTH` (our 200 mm cap) | disable `ADVANCED_PAUSE_FEATURE` (M600 parks XYZ and unloads 400 mm: meaningless on the robot) |
| `LCD_BED_LEVELING is not supported by the selected LCD` | disable `MESH_BED_LEVELING`, `LCD_BED_LEVELING`, `LCD_BED_TRAMMING` |
| `HOST_START_MENU_ITEM … require MarlinUI` | disable `HOST_START_MENU_ITEM`, `HOST_SHUTDOWN_MENU_ITEM` |

Remaining warning: *"Motherboard DIAG jumpers must be removed when SENSORLESS_HOMING is disabled"*. It
concerns the X/Y/Z endstop pins only, which are unused: leave the jumpers off.

## What the standalone config sets

See `config/sprite_pro_standalone.yaml`; every line has a `why` and a `status`. The main points:
- **USB CDC is the only serial port** (`SERIAL_PORT -1`), with no display.
- **E-steps 424.9** [creality-manual].
- `INVERT_E0_DIR true` and `E0_CURRENT 650` from [beardooks]: *to verify*.
- **Thermistor type 1**: *to verify*. See `hardware/electronics/electrical_design.md` §1.1: a B3950 sensor
  read as type 1 shows ≈ 24 °C low at 260 °C.
- **HEATER_0_MAXTEMP 275**, so the highest target Marlin accepts is 260 °C. Print targets stay
  ≤ 250 °C until the type is settled.
- **No bed**: `TEMP_SENSOR_BED 0`, and bed PID, protection and levelling are off.
- **Hot-end safety asserted**:
  - `THERMAL_PROTECTION_HOTENDS` (40 s / 4 °C runaway window; heating watch +2 °C in 40 s);
  - `HEATER_0_MINTEMP 5`;
  - `PREVENT_COLD_EXTRUSION` (170 °C);
  - `PREVENT_LENGTHY_EXTRUDE` with `EXTRUDE_MAXLENGTH 200`;
  - `EMERGENCY_PARSER`;
  - `HOTEND_IDLE_TIMEOUT`.
- **Fans**:
  - FAN0 = part fan (`M106 P0`);
  - FAN1 = heatsink fan, automatic above 50 °C (`E0_AUTO_FAN_PIN`);
  - FAN2 = controller/box fan.
- `ADVANCED_OK` (planner and buffer state in each `ok`, for streaming from ROS 2), plus
  `MONITOR_DRIVER_STATUS` and `TMC_DEBUG` for bring-up.
- **Linear advance off**, so E stays strictly proportional for the later robot synchronisation.

## Extrusion without physical X/Y/Z, endstops or homing

Findings, from the Marlin 2.1.3 source and the two builds:
1. **No homing is needed for E moves.** `G0/G1` is refused before homing only if
   `NO_MOTION_BEFORE_HOMING` is enabled (`Motion::gcode_motion_ignored()` in `src/module/motion.cpp`). It
   is disabled in the example and in our config. E has no software endstops, so `G1 E…` and `M83` work at
   power-up.
2. **The X/Y/Z drivers can stay on the board with no motor.** The standalone build keeps them: steps sent to
   them go nowhere.
   - **Never send X/Y/Z moves**: the ROS 2 side only sends E, temperature and fan commands.
   - `M122` may report "open load" on X/Y/Z: expected.
3. **Removing Y and Z is possible but not worth it.** Marlin 2.1 allows fewer linear axes (X is mandatory).
   `sprite_pro_extruder_only.yaml` removes Y and Z and compiles (−18 KB flash). It needed 12 more
   overrides, among them:
   - every per-axis array shrunk to `{X, E}`;
   - `NOZZLE_PARK_FEATURE` disabled;
   - **`X_CURRENT_HOME` disabled**: `motion.cpp` references `Y_AXIS` in the homing-current code, a
     compile error with Y removed.

   It is not a Marlin configuration anyone else runs. **Decision: use `sprite_pro_standalone`**, which
   stays close to the official example; keep the extruder-only variant as a documented experiment.
4. **Idle behaviour to keep in mind for robot printing.**
   - `DEFAULT_STEPPER_TIMEOUT_SEC 120` and `DISABLE_IDLE_E` switch the E motor off after 120 s
     without moves. For long robot travels without extrusion, raise it (`M18 S<sec>` / `M84 S<sec>`), or
     send a keep-alive.
   - `HOTEND_IDLE_TIMEOUT` lowers the hot end after a long idle: intended.

## Bench diagnostics (`tools/`)

| File | What |
|---|---|
| `tools/sprite_diag.py` | pyserial diagnostic CLI (see below). Logs every line sent and received to `results/bench/<date>/*.jsonl`, plus a `_result.json` |
| `tools/mock_marlin.py` | Marlin look-alike on a pseudo-terminal with a first-order thermal model and injectable faults (`runaway`, `thermistor_open`, `no_heat`) |
| `tools/test_with_mock.py` | runs the diagnostic tool against the mock for 10 scenarios and checks each expected outcome |

```bash
PY=hardware/firmware/marlin/build/venv/bin/python     # has pyserial (comes with PlatformIO)
$PY hardware/firmware/marlin/tools/sprite_diag.py selftest --port /dev/ttyACM0            # cold: info, temps, fans
$PY hardware/firmware/marlin/tools/sprite_diag.py extrude-cold --no-filament --port /dev/ttyACM0
$PY hardware/firmware/marlin/tools/sprite_diag.py heat --target 100 --safety-approved --port /dev/ttyACM0
$PY hardware/firmware/marlin/tools/test_with_mock.py        # no hardware: 10/10 scenarios behave as expected
```

Safety behaviour of `sprite_diag.py`. It comes **on top of** Marlin's protection, never instead of it:
- **Heating needs two things**: the `--safety-approved` flag, and typing `HOT` (or `--yes` in scripted
  runs).
- **The target is capped** at `--max-target` (default 260 °C).
- **Heating aborts on** any `Error:` line, no rise of ≥ 5 °C within 60 s, overshoot > 10 °C, an
  implausible reading, or Ctrl-C.
- **On exit it always sends `M104 S0`**, and falls back to `M112` if that fails.
- **Cold extrusion refuses to run** unless `--no-filament` is given. It restores `M302 S170` afterwards.

Mock test results (2026-12-03), from `results/bench_mock/2026-12-03/summary.md`:
- selftest: pass;
- cold extrusion: E count advances by the commanded length;
- heating refused without approval, and refused above the cap;
- heating to 60 °C: reached, no overshoot;
- injected runaway → aborted on overshoot;
- injected open thermistor → aborted on Marlin's MINTEMP error;
- injected dead heater → aborted on "no rise within 60 s";
- M112: kill acknowledged.

The mock validates the **tool's logic and parsing only**, not Marlin and not the hardware.

## First tests on the bench (when approved)

Use the order in the wiring document §4:
1. `sprite_diag.py info`, then `temps`, then `fans`.
2. `extrude-cold --no-filament`: mark the drive gear and check the direction.
3. **Hot steps** need the lab approval, the independent cutoff, the E-stop chain and an operator present:
   - `heat --target 100`;
   - `M303 E0 S220 C8` (PID autotune), then `M301 …` and `M500`.

E-steps calibration:
- mark the filament 120 mm above the inlet;
- extrude 100 mm at temperature;
- measure what remains;
- new value = 424.9 × 100 / (120 − remaining).

Flashing, when the time comes. **Not done here.**
1. Copy `dist/sprite_pro_standalone/firmware.bin` to the root of a FAT32 micro-SD card.
2. Insert the card and power the board **from USB only**. The BTT bootloader flashes the file and
   renames it `FIRMWARE.CUR`.
3. Check with `sprite_diag.py info`. The machine name must be `UR10e Sprite Pro` and the E-steps 424.9.

## Licence

Marlin is GPL-3.0. `dist/*/firmware.bin` and the `Configuration*.h` files derived from the example are
GPL-3.0 works: anyone who receives the binary is entitled to the source, which the pinned commits and
`build_marlin.sh` reproduce exactly. See `THIRD_PARTY_NOTICES.md`.

## What this does not do

- No synchronisation with the robot. Extrusion speed coupled to the TCP speed (Ė = dE/ds · v_TCP) is a
  later phase. The options include:
  - G-code streaming timed by the ROS 2 node, using `ADVANCED_OK` for buffer feedback;
  - a UR tool-I/O or analog line driving the extrusion rate.
