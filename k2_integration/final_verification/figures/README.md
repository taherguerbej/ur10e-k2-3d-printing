# Figures

All curves come from simulated runs of 2026-12-11 (URSim, unmodified Klipper, virtual board), code of commit `7a889b4`. Nothing was measured on hardware.
Made by `benchmark/report.py` from the recordings listed in [`../results/raw_manifest.sha256`](../results/raw_manifest.sha256).

| Figure | Shows | Part | Revision |
|---|---|---|---|
| [`architecture.png`](architecture.png) | drawing, from `architecture.dot` | – | – |
| [`cube_deposit.png`](cube_deposit.png) | virtual deposit against the CAD section, **inferred** from commanded motor steps | cube | `7a889b4` |
| [`cube_detail.png`](cube_detail.png) | robot and extruder against the plan, a few seconds enlarged. The regular saw-tooth of the robot curve is repeated samples, not motion (document 5) | cube | `7a889b4` |
| [`cube_whole.png`](cube_whole.png) | robot and extruder against the plan over the whole part | cube | `7a889b4` |
| [`faults.png`](faults.png) | detection and stop times of the fault scenarios | towers | `7a889b4` |
| [`flow_by_phase.png`](flow_by_phase.png) | flow error by kind of motion | square, cube, towers | `7a889b4` |
| [`representative_detail.png`](representative_detail.png) | robot and extruder against the plan, a few seconds enlarged. The regular saw-tooth of the robot curve is repeated samples, not motion (document 5) | representative | `7a889b4` |
| [`square_deposit.png`](square_deposit.png) | virtual deposit against the CAD section, **inferred** from commanded motor steps | square | `7a889b4` |
| [`square_detail.png`](square_detail.png) | robot and extruder against the plan, a few seconds enlarged. The regular saw-tooth of the robot curve is repeated samples, not motion (document 5) | square | `7a889b4` |
| [`square_whole.png`](square_whole.png) | robot and extruder against the plan over the whole part | square | `7a889b4` |
| [`start.png`](start.png) | start offset, 20 starts per case | `tests/data/start_test.gcode` | `7a889b4` |
| [`state_machine.png`](state_machine.png) | drawing, from `state_machine.dot` | – | – |
| [`strategies_50.png`](strategies_50.png) | strategies S1, S2, S3 at 50 % robot speed | towers | `7a889b4` |
| [`strategies_80.png`](strategies_80.png) | strategies S1, S2, S3 at 80 % robot speed | towers | `7a889b4` |
| [`towers_deposit.png`](towers_deposit.png) | virtual deposit against the CAD section, **inferred** from commanded motor steps | towers | `7a889b4` |
| [`towers_detail.png`](towers_detail.png) | robot and extruder against the plan, a few seconds enlarged. The regular saw-tooth of the robot curve is repeated samples, not motion (document 5) | towers | `7a889b4` |
| [`towers_whole.png`](towers_whole.png) | robot and extruder against the plan over the whole part | towers | `7a889b4` |

## Input files

| Part | File | SHA-256 |
|---|---|---|
| square | [`benchmark/gcode/square.gcode`](../../benchmark/gcode/square.gcode) | `c87f4dff9cfb4bb3be58c9c1f48e20c9df695f3d86e9d9bff5019af551fb61ee` |
| cube | [`benchmark/gcode/cube.gcode`](../../benchmark/gcode/cube.gcode) | `c08f97d3a3158304f812e5c4fccdfc589f17a4f327ae524aaebf6f448b436934` |
| towers | [`benchmark/gcode/towers.gcode`](../../benchmark/gcode/towers.gcode) | `420bfb2a4d4759002c47c54965321f03146e61daef9817af2cd914ee2afdf7b4` |
| representative | [`tests/data/representative.gcode`](../../tests/data/representative.gcode) | `a134a238c25a73592e1c21e3d9916dddc3278970d08a7103732c89c8df373d0a` |
| start study | [`tests/data/start_test.gcode`](../../tests/data/start_test.gcode) | `77d4e39685cea2261994815f856b629d49eaada03ae840cce6cf6ef8a073f831` |

The videos in [`../media/`](../media/) replay the same recordings of square, cube and towers.
