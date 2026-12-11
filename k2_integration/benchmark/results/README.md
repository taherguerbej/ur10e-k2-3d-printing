# Results of the final benchmark run (2026-12-11)

URSim 5.21.3 with the UR driver 2.11.0, unmodified Klipper with a virtual K2 board, code of commit `7a889b4`. Simulation only. The filament is inferred from the commanded motor steps, not measured.

| File | Content |
|---|---|
| `comparison.md` | the comparison table of document 8 |
| `<part>_metrics.json` | every number of the analysis (`analysis.py`) |
| `<part>_planned.csv`, `<part>_executed.csv` | trajectories every 0.1 s: plan, and execution from the recorded joint angles and step pulses |
| `<part>_plan.json` | plan summary: robot checks, G-code command treatment, planner settings |
| `<part>_events.json` | supervisor events: states, start, faults, pauses |
| `<part>_moveit_check.json` | collision check of every planned joint state |
| `<part>_fan_pin.json` | part fan pin as set by `M106`/`M107` |

## Full recordings, kept outside git

Every robot sample (500 Hz), every step pulse, Klipper's motion queue and the supervisor's samples: about 20 MB per part.
**To get them:** they are on the project PC in `Projet_3A/k2_integration_research/results_2026-12-11_fixes/campaign/`; ask the project team for a copy of that folder. Check it with `sha256sum -c raw_manifest.sha256` from inside the folder (the list is in [`final_verification/results/`](../../final_verification/results/raw_manifest.sha256)). `report.py` and `make_video.py` read them. They can also be recorded again: see [the benchmark](../README.md#run-it-again).

| File | Size | SHA-256 |
|---|---|---|
| `square/record.npz` | 6.0 MB | `937ff55be28ad96abc8662953d9df6c1db443497bc2cf4ba194740b00145d289` |
| `square/plan.npz` | 2.3 MB | `559f326bf83c231a27c6ec3d3d2334003249b661166b23e797ae4a70dc494511` |
| `square/klipper_program.gcode` | 0.8 MB | `56ddc9183ccdbc9a2f2decb214f5fbb8245fba449883730efca6ccee636ae89d` |
| `cube/record.npz` | 14.8 MB | `fca4d43ca271acad8f9aef9fca08d578bdd4f15ba86d87f5cb3f442f7a7ab692` |
| `cube/plan.npz` | 5.1 MB | `3dad4ee3e2c31ab4ef4ca8061c9a86ebaf3c411f74a073693edcd65ecd3c5f29` |
| `cube/klipper_program.gcode` | 1.9 MB | `98fcb85680636b6b48a1020a55c42911033373c4ec85f1f38247ff5fa880533f` |
| `towers/record.npz` | 14.1 MB | `ac437f2a4ac4dbea0a12d1df23aaf5a86b9db47901ec34cfbb26b9d1ce836b95` |
| `towers/plan.npz` | 4.6 MB | `c80dbf28a3717403ed5dd12e3cc7234326ce877fd2bab4235215521c97c2acb6` |
| `towers/klipper_program.gcode` | 1.8 MB | `f78d61d8855fec477f7c945f7af51fee8f9d38ae708c2033a04a93026fc28c49` |
| `representative/record.npz` | 0.4 MB | `3578614483404b5e59a6ffc6b7d1e2131c7b4c39159862c4509bd04d697dfe77` |
| `representative/plan.npz` | 0.1 MB | `01d3001fd29ae9f2efe146a393f532de9881cc294f3ab51ce1669aa5910d2022` |
| `representative/klipper_program.gcode` | 0.0 MB | `b510acdef1321b3a70a3db8dc6b699324293f750ec1a8eb07f1ad04786b0e3b4` |
