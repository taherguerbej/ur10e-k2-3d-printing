# End-to-end printing benchmark (simulation)

Three parts go through the complete software chain. **No hardware is operated.**

```
cad/make_models.py (CadQuery) → STL → PrusaSlicer 2.8.1 → G-code → k2_execution plan → supervisor
   → MoveIt 2 + UR driver + URSim (UR10e)                          → recorded joint positions ┐
   → unmodified Klipper host + virtual K2 board (Klipper protocol) → recorded step pulses     ┴→ virtual deposit
```

| Part | Size | Why |
|---|---|---|
| Square | 30 × 30 × 0.3 mm, 1 layer | extrusion, start, corners, retraction |
| Hollow cube | 20 × 20 × 10 mm, walls 0.9 mm, floor 0.9 mm | layers, height, corners |
| Two towers | 10 × 10 × 10 mm each, 15 mm apart | travel and priming, twice per layer |

A fourth file, `../tests/data/representative.gcode`, adds curves, very short segments and flow changes. It has no CAD model.

## Files

| Path | Content |
|---|---|
| `cad/` | parametric source, STEP, STL, `parts.json` (volumes, validity) |
| `slicer/` | configuration, command, [every parameter explained](slicer/README.md) |
| `gcode/` | **original slicer output, never edited**, with checksums |
| `results/` | [final run](results/README.md): numbers, trajectories every 0.1 s, events and checks. The full recordings (about 20 MB per part) stay outside git |
| `../final_verification/figures/`, `media/` | plots, pictures, videos |

## How the deposit is made

The tool position comes from the **recorded joint angles** of the simulated robot, the filament from the **recorded step pulses**
at the board. Every 2 ms the filament that really left is laid down where the nozzle really was, with a width that conserves
volume. Retracted filament must first be pushed back before anything is laid down. The CAD model is used only afterwards, for comparison.

This is a **geometric** model. It knows nothing about temperature, pressure, flow of plastic, sagging, cooling or adhesion.

## Results

Final run on 2026-12-11: square COMPLETED, hollow cube COMPLETED, two towers COMPLETED. Comparison and discussion: [final verification, document 8](../final_verification/docs/08_virtual_print.md); numbers: [`results/comparison.md`](results/comparison.md).

- Placement error, 95 % of the path: at most 0.064 mm (limit 0.225 mm).
- Local flow per 1 mm (95th percentile) 2.9 to 4.7 % against a limit of 5 %; the extruder alone gives at most 2.7 %.
- Open: the fourth file (curves, 20 to 30 mm/s) misses the flow limit as recorded (6.2 %) and meets it when repeated robot samples are removed (3.3 to 4.6 %); the recording resolves the arm's timing only to 2 ms.
- Filament: final error at most 0.0011 mm; distance from the path while depositing at most 0.056 mm (limit 0.10).
- What the recording can resolve, and why the arm's timing is not measured here: [document 5](../final_verification/docs/05_synchronization.md#how-much-of-the-arms-error-is-real).

## Run it again

Needs the Klipper checkout and Python environment of `../docs/standalone_klipper_preparation.md` (`$B`) and URSim ([`../tools/ursim`](../tools/ursim/README.md)).

```bash
colcon build --packages-select printing_interfaces printhead_catalog printhead_description printing_bringup k2_execution --symlink-install && source install/setup.bash
python3 k2_integration/benchmark/cad/make_models.py                                  # CAD → STEP, STL
k2_integration/benchmark/slicer/slice.sh /path/to/PrusaSlicer/AppRun           # STL → G-code
NS=k2_integration/tools/ursim/ns.sh                                            # URSim and the driver must run
$NS python3 k2_integration/benchmark/run_benchmark.py $B/klipper_upstream $B/klippy-venv/bin/python OUT      # about 20 min
python3 k2_integration/benchmark/report.py OUT FIGURES                         # numbers, plots, comparison
python3 k2_integration/benchmark/make_video.py OUT/cube cube.webm              # RViz replay; DISPLAY on a virtual screen
```

Without URSim: `run_benchmark.py … --hardware mock` with `robot.launch.py hardware:=mock`. The mock arm follows perfectly, so
its robot errors mean nothing.
