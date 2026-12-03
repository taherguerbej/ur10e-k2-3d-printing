# sprite_diag.py against mock_marlin.py (no hardware)

| scenario | injected fault | expected exit | exit | verdict | s | output |
|---|---|---|---|---|---|---|
| selftest | none | 0 | 0 | OK | 7.0 | [PASS] info: machine name is ours / [PASS] info: E-steps 424.9 / [PASS] info: thermal protection compiled in / [PASS] info: emergency parser compiled in / [PASS] info: room temperature plausible (5-45 |
| extrude_cold_refused_without_flag | none | 1 | 1 | OK | 2.0 | extrude-cold: remove the filament from the extruder, then add --no-filament |
| extrude_cold | none | 0 | 0 | OK | 2.0 | [PASS] E position advanced by the commanded length / note: Firmware counts only. Mark the drive gear: it must turn the way that pushes filament DOWN (if not, flip INVERT_E0_DIR). 424.9 steps/mm x leng |
| heat_refused_without_approval | none | 1 | 1 | OK | 2.0 | heat: refused. Needs the laboratory safety approval, the independent thermal cutoff, the E-stop wired and an operator present; then add --safety-approved |
| heat_refused_above_cap | none | 1 | 1 | OK | 2.0 | heat: target 280.0 C above --max-target 260.0 C |
| heat_ok | none | 0 | 0 | OK | 9.0 | [PASS] target reached without anomaly / [PASS] no overshoot > 10 C / end: target reached |
| heat_runaway_detected | runaway | 1 | 1 | OK | 4.0 | [FAIL] target reached without anomaly / [FAIL] no overshoot > 10 C / end: ABORTED: overshoot: 71.08 C for target 60.0 C |
| heat_open_thermistor_detected | thermistor_open | 1 | 1 | OK | 2.1 | [FAIL] target reached without anomaly / [PASS] no overshoot > 10 C / end: ABORTED: Error:MINTEMP triggered, system stopped! Heater_ID: 0 |
| heat_no_rise_detected | no_heat | 1 | 1 | OK | 62.1 | [FAIL] target reached without anomaly / [PASS] no overshoot > 10 C / end: ABORTED: no temperature rise >= 5 C within 60 s (heater or thermistor fault?) |
| estop | none | 0 | 0 | OK | 3.1 | [PASS] kill acknowledged / note: Marlin is now halted: power-cycle or reset the board before the next test. |
