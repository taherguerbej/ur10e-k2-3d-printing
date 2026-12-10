# WP5: offline robot and extruder synchronization

Projet 3A -- S9 · 2026-12-10 · **Offline schedule only.** This measures what Klipper *would* send to the
motor, compared with the planned robot trajectory. It assumes that both start at the same instant. It
proves neither real-time synchronization nor anything physical.

## Result

- **Amount of filament: correct.** 15,703 steps decoded, 15,702.6 expected (33.86 mm).
- **Timing: late, and getting later.** Each stroke adds 0.6 to 3.3 ms of delay. The delays add up to
  **98 ms after 73 s**.
- **The cause is known exactly**, and shortening the planned rests removes the build-up: the largest
  stroke-boundary error falls to **3.3 ms**.

![Synchronization results](../results/xe_sync_study/2026-12-10/xe_sync_study.png)

## 1. Method

1. Input: the committed three-layer trajectory `results/phase2/demo/trajectory.npz` of the pipeline branch
   (`75b3d81`), 1,827 samples at 40 ms.
2. Codex's converter `virtual_axis.py`, imported unchanged, gives G-code with path length as X and filament
   as E.
3. Upstream Klipper (`e6c3e65`) plans it in batch mode against the **stock** K2 firmware dictionary.
4. The E steps are decoded from the binary output and compared with the reference. Both use Klipper's own
   clock.

```bash
tests/run_xe_sync_study.py <pipeline worktree> <klipper dir> <klippy python> <output dir>
```

## 2. Results

"Final lag" is the end of the last stroke. "Path error" is the largest distance between Klipper's virtual
X and the robot's path length.

| Case | Final lag (ms) | Added per stroke, mean / max (ms) | Largest filament error (mm) | Path error (mm) |
|---|---|---|---|---|
| **As converted**: 40 ms, 3000 mm/s² | **98.4** | 1.82 / 3.27 | 0.130 | 2.29 |
| Acceleration limit 200 mm/s² | 1476 | 27.3 / 49.0 | 1.353 | 24.1 |
| 500 mm/s² | 591 | 10.9 / 19.6 | 0.731 | 13.0 |
| 1000 mm/s² | 295 | 5.5 / 9.8 | 0.382 | 6.8 |
| 10,000 mm/s² | 29.5 | 0.55 / 0.98 | 0.040 | 0.69 |
| Samples every 20 ms | 59.1 | 1.09 / 2.09 | 0.079 | 1.38 |
| Samples every 10 ms | 33.4 | 0.62 / 1.23 | 0.045 | 0.78 |
| Samples every 5 ms | 18.1 | 0.33 / 0.68 | 0.025 | 0.42 |
| Rests removed | 96.3 | 2.14 / 5.38 | 0.127 | 2.24 |
| Pressure advance 0.038 s | 98.4 | 1.82 / 3.27 | 0.080 | 2.29 |
| One move per stroke (slicer style) | −28,543 | −529 / −212 | 12.7 | 288 |
| **Rests shortened to absorb the lag** | **1.3** | 1.82 / 3.27 | **0.002** | **0.035** |

All numbers, with every stroke boundary: `results/xe_sync_study/2026-12-10/metrics.json`.

## 3. Why it is late

The robot reference changes speed at every sample. Klipper takes the sample's average speed as a *maximum*
and needs time to reach it. A speed change Δv costs

  **lost time = Δv² / (2 · a · v)**, with a the acceleration limit and v the faster of the two speeds.

Summed over the trajectory, this predicts Klipper's plan **to 0.01 ms** in all eight cases where it applies
(five acceleration limits, three finer samplings).

- **Acceleration:** lag is proportional to 1/a. With no robot axis on Klipper, `max_accel` is only a
  planning limit here, but the real motor has to follow it. 3000 mm/s² along the path is about 170 mm/s² of
  filament.
- **Sampling:** halving the interval roughly halves the lag.
- **Look-ahead:** no effect of its own. `minimum_cruise_ratio` = 0 gives the same plan, and removing the
  rests changes little, because the robot already stops at each stroke end.
- **Travel moves:** no E step is emitted for them, but they lose the most time (2.3 to 3.3 ms each),
  because they are short and accelerate harder.
- **Rests (0.2 s):** kept exactly. They do not reset the lag, but they leave room to absorb it.
- **Pressure advance:** shifts filament earlier on purpose. Its smaller error here is not an improvement in
  timing.
- **Slicer-style moves are unusable.** Giving only the peak speed ends the program 28.5 s early. The time law
  of the robot must be carried by the samples.

## 4. Recommendation

1. Keep one G-code line per robot sample, and **shorten each rest by the predicted lag**. In this study the
   compensation is applied after the conversion; Codex's branch is unchanged. It could be proposed to Codex
   as an option of the converter.
2. Use 10 ms samples for paths without rests, and generate them from the robot's real interpolation law. The
   splines used here are an assumption.
3. Set `max_accel` from the measured motor response, then recompute.

Placing the lag in context: at 24 mm/s, 98 ms is 2.3 mm of path, so deposition would visibly lag behind the
robot by the third layer. 3.3 ms is 0.08 mm.

## 5. Fit with the generic ROS 2 extruder interface

The existing `ExtruderCommand` / `ExtruderStatus` pair suits setup and diagnostics of a K2 back end:
temperature, slow moves, stop, fault text. It has no way to say "start this prepared program at time T", which
synchronized printing needs. That is the optional scheduled-run action already described in Codex's
`docs/virtual_axis_integration.md`. We agree with that proposal and did not change the interface.

## 6. Corrected test artefact

The first runs with finer samples showed up to 7.5 s of lag. That was **not real**. Klipper's batch mode reads
the file in 4096-byte blocks, and its debug-only flush empties the motion queue between blocks, which adds
0.25 s stops in mid-stroke. The runner now feeds the file in one block, and the analysis rejects any run with an
unplanned gap. The as-converted case was not affected. On a live host, a genuinely empty queue would cause the same
stop, so the G-code must be sent well ahead.

## 7. Not included

Start offset between robot and Klipper, clock drift, UR speed scaling and tracking error, motor response, slip,
and pressure delay in the hotend. Each needs hardware, and the last can exceed every number above.
