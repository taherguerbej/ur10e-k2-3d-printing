# ROS trajectory to Klipper virtual X/E

**Decision.** Use the accepted, time-parameterized UR joint plan as the common reference. Compile its nozzle FK into a buffered virtual-axis program. Treat a plan as eligible for joint execution only after both its timing profile and its start mechanism have been qualified. The converter delivered here is offline.

Reviewed `feature/printing-pipeline@f1f9178` (motion.py, experiment.py, trajectory.npz and printing_interfaces) and `feature/k2-integration@4753a5e` (k2_integration/tools/make_sync_gcode.py, standalone config and results/sync_profile/2026-12-03/metrics.json). In the latter's 12-segment batch example, virtual X produced 2,082 E steps and 3.6991 s against a 3.7000 s reference. That evidence covers the shape of one generated step train. It supplies no robot-to-MCU start offset or physical filament measurement.

## Conversion and timing fidelity

For interval ending at sample i, use its mode, elapsed time Δt and 3D TCP chord length Δs from **plan_xyz_mm**. Advance absolute X by Δs even for reversals, travel and Z transitions. Under standalone Klipper's `kinematics: none`, X is a scalar path coordinate and only E drives a motor. Use relative E = kΔs for perimeter, raster and circle, zero for travel/lift/lower. Use Phase 2's rectangular 0.45 × 0.30 mm bead and 1.75 mm filament (k ≈ 0.0561), rather than importing the K2 example's 0.20 mm layer height. Orientation-only or stationary intervals consume their original duration as a dwell. A moving interval labelled stop is rejected. Retraction would need its own signed displacement and time allocation.

The converter writes `G1 X... E... F...` with F = 60Δs/Δt in mm/min, or `G4 P...` in milliseconds. Each interval carries its sample index and target end time in a comment. A final M400 is a drain barrier. Absolute X carries arc length through corners, so Klipper cannot infer a robot corner or its slowdown from X geometry. The timed samples carry that information. In the archived 73.04 s plan, 1,826 intervals yield 1,556 moves, 270 dwell intervals, X = 739.661012 mm and total E = 33.858726 mm.

**F specifies nominal speed, not an arrival deadline.** These commands retain interval-average speed and its changes, but Klipper look-ahead, acceleration limits, extrusion-ratio changes and step quantization determine the executed profile. At integration, expand the *final* controller trajectory on its actual interpolation law, refine samples around curvature, starts and stops, then compare Klipper's decoded cumulative E(t), speed and acceleration against the reference at a common epoch. Evaluate timing error at stroke boundaries as well as over the whole run. Preserve dwells and print gates during any coalescing. If tolerances fail, retime both plans together or require an adapter capable of explicit time-tagged segments. Increasing F or sending a command every 40 ms cannot guarantee acceleration matching.

## Start, buffering and faults

1. **Prepare.** Assign a run ID and digest to the joint plan and derived schedule, including ratio and tool configuration. Position the robot at the initial pose, establish thermal readiness and reserve both controllers. Verify compatible speed/acceleration limits, queue capacity and clocks. Stage data on the host while output is inhibited. Streaming G1 to an ordinary live Klipper queue can start motion immediately.
2. **Arm and start.** Require both endpoints to acknowledge the same plan and a future epoch T0 with sufficient lead. Map host monotonic time to the UR controller's accepted start reference and to Klipper print time/MCU clock, with uncertainty bounds. Use a qualified scheduled-release facility or a measured shared trigger. Stock G-code plus a ROS service acknowledgement supplies neither. Until a mechanism is demonstrated, restrict aligned launches to characterization. Record the observed first robot movement and first expected E step, accounting for an initial travel or dwell.
3. **Run.** Feed numbered, acknowledged chunks ahead of execution. Track prepared, queued and executed-through times separately. Choose a low watermark above measured worst-case refill latency plus jitter, and a high watermark that bounds irrevocably queued motion. Pipeline travel along X with E held constant. Preserve planned rests using dwells and place drain barriers only at agreed checkpoints. Speed scaling, protective stops or pauses on the UR invalidate the nominal wall-time schedule. Hold at a shared zero-speed boundary when sufficient horizon remains; unplanned divergence requires a coordinated abort.
4. **Fault and recover.** On stale status, underrun risk, excessive phase error, temperature fault, controller stop or disconnection, inhibit further submissions, request both controllers to stop and latch the run failed. A lost link may leave queued motion executing. A missing ACK has an unknown outcome; query run ID/sequence before any retry, never blindly replay relative E. Resume only from a confirmed drained boundary with known robot pose, X/E origin and newly agreed epoch. Otherwise discard the run. Software cancellation has no independent emergency-stop guarantee.

## Interface delta and remaining work

Keep the existing immediate command/status service for setup and diagnostics. Its operation/value pair, accepted flag and single source timestamp cannot express a scheduled run. Add an **optional scheduled-execution action or equivalent transaction** with prepare/upload, arm, commit, progress, cancel and terminal state. Include immutable run ID, digest, indexed intervals/chunks and units; idempotent acknowledgement; supported start clock and lead time; queue horizon and cancel semantics; accepted start, observed start, progress timestamp, uncertainty and fault reason. Advertise this capability separately from immediate rate requests. Distinguish generated/queued steps from measured filament. Reject synchronized hardware execution when either endpoint lacks the required capability. The mock clock remains simulation-specific.

| Remaining integration task | Evidence needed |
|---|---|
| Offline timing qualification | Run the converted Phase 2 schedule through the pinned decoder, compare cumulative E/time and boundary velocities, and define acceptance limits from permitted deposition error. This review did not rerun the previous experiments. |
| Controller start and clock qualification | On hardware, measure host↔UR and host↔MCU offset, drift, timestamp resolution, start skew and repeatability under load. Verify future start or shared-trigger support and UR speed-scaling/hold telemetry. |
| Queue and stop qualification | Measure usable buffer horizon, refill jitter, ACK meaning, execution-status age, drain/cancel latency and residual movement after link loss or a one-sided stop. Establish watermarks and maximum phase error from these measurements. |
| Physical flow timing | Correlate recorded UR TCP motion, E pulses, motor/filament movement and material onset/cessation. This separates controller timing from motor lag, slip and hot-end pressure delay. |
| Implementation | Implement the optional transaction and dual-controller supervisor only after the above capabilities and limits are known. |

**Offline reproduction** from the sourced pipeline worktree:

```bash
colcon build --packages-select printing_pipeline --symlink-install
source install/setup.bash
python3 -m printing_pipeline.virtual_axis results/phase2/demo/trajectory.npz /tmp/reference-xe.gcode
python3 -m pytest -q src/printing_pipeline/test/test_virtual_axis.py
```
