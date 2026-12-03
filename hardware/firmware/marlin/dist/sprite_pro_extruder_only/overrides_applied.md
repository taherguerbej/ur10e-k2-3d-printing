| file | line | define | action | resulting line | why | status |
|---|---|---|---|---|---|---|
| Configuration.h | 66 | STRING_CONFIG_H_AUTHOR | set | #define STRING_CONFIG_H_AUTHOR "(Projet 3A S9, Sprite Pro standalone)" // Original author or contributor. | identification | design |
| Configuration.h | 149 | CUSTOM_MACHINE_NAME | set | #define CUSTOM_MACHINE_NAME "UR10e Sprite Pro" | shown by M115 | design |
| Configuration.h | 73 | MOTHERBOARD | expect | #define MOTHERBOARD BOARD_BTT_SKR_MINI_E3_V3_0 | our board | official_example |
| Configuration.h | 88 | SERIAL_PORT | set | #define SERIAL_PORT -1 | USB CDC is the primary port (the ROS 2 PC); no TFT | design |
| Configuration.h | 111 | SERIAL_PORT_2 | disable | //#define SERIAL_PORT_2 -1 | USB already primary | design |
| Configuration.h | 101 | BAUDRATE | expect | #define BAUDRATE 115200 | ignored by USB CDC | official_example |
| Configuration.h | 3286 | CR10_STOCKDISPLAY | disable | //#define CR10_STOCKDISPLAY | no display on the robot | design |
| Configuration.h | 609 | TEMP_SENSOR_0 | expect | #define TEMP_SENSOR_0 1 | [marlin-cfg-s1pro], [beardooks]: Sprite Pro uses type 1 (100k EPCOS); [thest33v] uses 13 | to_verify |
| Configuration.h | 701 | HEATER_0_MAXTEMP | expect | #define HEATER_0_MAXTEMP 275 | max target = 275 - 15 (HOTEND_OVERSHOOT) = 260 C until the thermistor type is confirmed; Sprite Pro is rated 300 C | design |
| Configuration.h | 617 | TEMP_SENSOR_BED | set | #define TEMP_SENSOR_BED 0 | no heated bed on this controller | design |
| Configuration.h | 847 | PIDTEMPBED | disable | //#define PIDTEMPBED | no bed | design |
| Configuration.h | 994 | THERMAL_PROTECTION_BED | disable | //#define THERMAL_PROTECTION_BED// Enable thermal protection for the heated bed | no bed (hot-end protection stays on) | design |
| Configuration.h | 974 | EXTRUDE_MAXLENGTH | set | #define EXTRUDE_MAXLENGTH 200 | limits one runaway G1 E command; robot moves never need more | design |
| Configuration.h | 1396 | DEFAULT_AXIS_STEPS_PER_UNIT | set | #define DEFAULT_AXIS_STEPS_PER_UNIT { 80, 80, 400, 424.9 } | [creality-manual] E 424.9 steps/mm; X/Y/Z unused | manufacturer |
| Configuration.h | 1949 | INVERT_E0_DIR | expect | #define INVERT_E0_DIR true | [beardooks] same board + Sprite Pro; check with a cold move | to_verify |
| Configuration_adv.h | 3351 | E0_CURRENT | expect | #define E0_CURRENT      650 | [beardooks]; Sprite Pro motor rating unknown: watch motor temperature | to_verify |
| Configuration_adv.h | 3531 | STEALTHCHOP_E | disable | //#define STEALTHCHOP_E | SpreadCycle on E: more torque for direct drive | design |
| Configuration_adv.h | 2503 | LIN_ADVANCE | disable | //#define LIN_ADVANCE | keep E strictly proportional for the later robot synchronisation; tune later if wanted | design |
| Configuration_adv.h | 726 | E0_AUTO_FAN_PIN | expect | #define E0_AUTO_FAN_PIN FAN1_PIN | Sprite heatsink fan on FAN1, on above 50 C | official_example |
| Configuration_adv.h | 737 | EXTRUDER_AUTO_FAN_TEMPERATURE | expect | #define EXTRUDER_AUTO_FAN_TEMPERATURE 50 | heat-creep protection | official_example |
| Configuration_adv.h | 616 | CONTROLLER_FAN_PIN | expect | #define CONTROLLER_FAN_PIN FAN2_PIN       // Set a custom pin for the controller fan | box fan on FAN2 | official_example |
| Configuration_adv.h | 569 | HOTEND_IDLE_TIMEOUT | enable | #define HOTEND_IDLE_TIMEOUT | hot end cools down if the robot program stops sending moves | design |
| Configuration_adv.h | 2884 | EMERGENCY_PARSER | expect | #define EMERGENCY_PARSER | M112/M108 act at once over USB | official_example |
| Configuration_adv.h | 3594 | MONITOR_DRIVER_STATUS | enable | #define MONITOR_DRIVER_STATUS | TMC2209 fault reporting during bring-up | design |
| Configuration_adv.h | 3742 | TMC_DEBUG | enable | #define TMC_DEBUG | M122 details | design |
| Configuration_adv.h | 2915 | ADVANCED_OK | enable | #define ADVANCED_OK | buffer state in 'ok' for G-code streaming from ROS | design |
| Configuration_adv.h | 2456 | BABYSTEPPING | disable | //#define BABYSTEPPING | no LCD, Z unused | design |
| Configuration_adv.h | 2071 | CONFIGURATION_EMBEDDING | disable | //#define CONFIGURATION_EMBEDDING | keep the default (off) | design |
| Configuration_adv.h | 1960 | SDCARD_SORT_ALPHA | disable | //#define SDCARD_SORT_ALPHA | needs an LCD (SanityCheck error) | design |
| Configuration_adv.h | 1989 | SCROLL_LONG_FILENAMES | disable | //#define SCROLL_LONG_FILENAMES// Scroll long filenames in the SD card menu | LCD only | design |
| Configuration_adv.h | 3119 | ADVANCED_PAUSE_FEATURE | disable | //#define ADVANCED_PAUSE_FEATURE | M600 filament change parks XYZ and unloads 400 mm; not applicable on the robot (load/unload by G1 E) | design |
| Configuration.h | 2235 | MESH_BED_LEVELING | disable | //#define MESH_BED_LEVELING | no printer bed on this controller: levelling is done by the robot/bed frame | design |
| Configuration.h | 2409 | LCD_BED_LEVELING | disable | //#define LCD_BED_LEVELING | LCD only | design |
| Configuration.h | 2418 | LCD_BED_TRAMMING | disable | //#define LCD_BED_TRAMMING | LCD only | design |
| Configuration_adv.h | 4430 | HOST_START_MENU_ITEM | disable | //#define HOST_START_MENU_ITEM// Add a menu item that tells the host to start | LCD menu item | design |
| Configuration_adv.h | 4431 | HOST_SHUTDOWN_MENU_ITEM | disable | //#define HOST_SHUTDOWN_MENU_ITEM// Add a menu item that tells the host to shut down | LCD menu item | design |
| Configuration.h | 993 | THERMAL_PROTECTION_HOTENDS | expect | #define THERMAL_PROTECTION_HOTENDS // Enable thermal protection for all extruders | thermal runaway protection on the hot end (L0 of the safety architecture) | official_example |
| Configuration.h | 687 | HEATER_0_MINTEMP | expect | #define HEATER_0_MINTEMP   5 | open/unplugged thermistor -> MINTEMP error | official_example |
| Configuration.h | 718 | HOTEND_OVERSHOOT | expect | #define HOTEND_OVERSHOOT 15   // (°C) Forbid temperatures over MAXTEMP - OVERSHOOT | max settable target = MAXTEMP - 15 = 260 C | official_example |
| Configuration.h | 966 | PREVENT_COLD_EXTRUSION | expect | #define PREVENT_COLD_EXTRUSION | no E move below EXTRUDE_MINTEMP unless M302 | official_example |
| Configuration.h | 967 | EXTRUDE_MINTEMP | expect | #define EXTRUDE_MINTEMP 170 | cold-extrusion limit | official_example |
| Configuration.h | 973 | PREVENT_LENGTHY_EXTRUDE | expect | #define PREVENT_LENGTHY_EXTRUDE | rejects single E moves > EXTRUDE_MAXLENGTH | official_example |
| Configuration_adv.h | 316 | THERMAL_PROTECTION_PERIOD | expect | #define THERMAL_PROTECTION_PERIOD        40 // (seconds) | runaway: 40 s window | official_example |
| Configuration_adv.h | 317 | THERMAL_PROTECTION_HYSTERESIS | expect | #define THERMAL_PROTECTION_HYSTERESIS     4 // (°C) | runaway: 4 C band | official_example |
| Configuration_adv.h | 339 | WATCH_TEMP_PERIOD | expect | #define WATCH_TEMP_PERIOD  40               // (seconds) | heating must rise WATCH_TEMP_INCREASE within 40 s | official_example |
| Configuration_adv.h | 340 | WATCH_TEMP_INCREASE | expect | #define WATCH_TEMP_INCREASE 2               // (°C) | heating watch: +2 C | official_example |
| Configuration.h | 174 | Y_DRIVER_TYPE | disable | //#define Y_DRIVER_TYPE TMC2209 | no Y axis | design |
| Configuration.h | 175 | Z_DRIVER_TYPE | disable | //#define Z_DRIVER_TYPE TMC2209 | no Z axis | design |
| Configuration.h | 1396 | DEFAULT_AXIS_STEPS_PER_UNIT | set | #define DEFAULT_AXIS_STEPS_PER_UNIT { 80, 424.9 } | X (unused) + E | manufacturer |
| Configuration.h | 1408 | DEFAULT_MAX_FEEDRATE | set | #define DEFAULT_MAX_FEEDRATE { 500, 25 } | X + E | official_example |
| Configuration.h | 1421 | DEFAULT_MAX_ACCELERATION | set | #define DEFAULT_MAX_ACCELERATION { 500, 5000 } | X + E | official_example |
| Configuration.h | 2497 | HOMING_FEEDRATE_MM_M | set | #define HOMING_FEEDRATE_MM_M { (20*60) } | X only | official_example |
| Configuration.h | 2642 | NOZZLE_PARK_FEATURE | disable | //#define NOZZLE_PARK_FEATURE | needs X, Y and Z | design |
| Configuration_adv.h | 1337 | AXIS_RELATIVE_MODES | set | #define AXIS_RELATIVE_MODES { false, false } | X + E | official_example |
| Configuration_adv.h | 964 | HOMING_BUMP_MM | set | #define HOMING_BUMP_MM { 5 }       // (linear=mm, rotational=°) Backoff from endstops after first bump | X only | official_example |
| Configuration_adv.h | 965 | HOMING_BUMP_DIVISOR | set | #define HOMING_BUMP_DIVISOR { 2 }       // Re-Bump Speed Divisor (Divides the Homing Feedrate) | X only | official_example |
| Configuration_adv.h | 1589 | MANUAL_FEEDRATE | set | #define MANUAL_FEEDRATE { 50*60, 2*60 } // (mm/min) Feedrates for manual moves along X, Y, Z, E from panel | X + E | official_example |
| Configuration_adv.h | 3212 | X_CURRENT_HOME | disable | //#define X_CURRENT_HOME (X_CURRENT/2) // (mA) RMS current for homing. (Typically lower than *_CURRENT.) | homing-current code assumes Y/Z exist (motion.cpp, Marlin 2.1.3) | design |
