# UR10e virtual printing pipeline

The demo prints three simulated layers using the catalogue nozzle TCP and a replaceable ROS extruder interface. It runs in 73.04 seconds of simulation time. The default head is the estimated axial Sprite, retained as a kinematic reference. The preferred K2/Klipper hardware belongs to the separate hardware investigation. The baseline tag is `baseline-sprite-skr-marlin-v1` (772ee18), and development is on `feature/printing-pipeline`. The two original checkouts and private recovery archives remain available. [Consolidation ledger](phase2_consolidation.md)

## Run on ROS 2 Humble

The demo includes the tested reference trajectory. From the pipeline worktree on the project host:

```bash
cd ~/Projet_3A/printing-pipeline-worktree
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash
export ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=91
ros2 launch printing_pipeline virtual_print.launch.py strategy:=feedback
```

RViz shows simulated UR joints and the nozzle pose. Green segments represent measured positive simulated filament displacement along a moving TCP, orange points represent extrusion at a stopped TCP, and blue lines show travel. The viewer stays open after completion. Close the launch with Ctrl-C before running a new backend. Use `strategy:=planned` for the other experiment, `rviz:=false` for headless operation, `speed:=5` for faster playback and `output:=/tmp/my-print` for an alternate output directory. Playback speed changes wall time only. Each run writes a CSV trace and JSON metrics. The marker representation uses a fixed line width. Its colors and geometry do not predict molten polymer flow.

## Generate a trajectory and reproduce the comparison

The generator uses the existing workspace URDF, analytic UR10e IK, FK and FCL collision checker. The Python environment needs access to Humble's system packages. The example creates an isolated environment, uses the versions exercised on this host and writes to a new directory. Running the included Sprite trajectory in RViz requires neither python-fcl nor CadQuery. Catalogue heads that rely on external meshes need the local resources documented in the main README. Keep restricted models in the local third_party directory.

```bash
# From the sourced workspace in the previous block.
python3 -m venv --system-site-packages /tmp/printing-analysis
/tmp/printing-analysis/bin/pip install numpy==1.24.4 python-fcl==0.7.0.11
OUT=$(mktemp -d)
OPENBLAS_NUM_THREADS=1 /tmp/printing-analysis/bin/python src/printing_pipeline/bin/virtual_print \
  --workspace . --head sprite_pro_axial --generate --out "$OUT"
ros2 launch printing_pipeline virtual_print.launch.py trajectory:="$OUT/trajectory.npz" \
  output:="$OUT/ros" strategy:=planned
```

To repeat only the comparison from the saved plan:

```bash
ros2 run printing_pipeline virtual_print --trajectory results/phase2/demo/trajectory.npz --out /tmp/printing-comparison
colcon test --return-code-on-test-failure
colcon test-result --verbose
python3 scripts/check_virtual_print.py --rviz
```

The last command launches both strategies sequentially, captures actual ROS joint and marker messages, verifies the final six joint positions and compares every summary metric against the offline run. Its default evidence directory is results/phase2/demo. It refreshes its integration JSON and launch logs. Each launch must have its own free ROS domain or run sequentially.

## Execution and motion validation

The virtual plane is at z = 50 mm in base_link. The tool begins at the first corner. Each layer has a 24 mm square, five 16 mm raster lines and a circle of radius 4 mm. Travel connects strokes. Lift, translation and lowering connect layers. The first tip height is 50.3 mm, and layer pitch is 0.3 mm. The circle uses 80 chords. The nozzle points down at constant orientation. The detailed bed and its peripherals remain frozen.

Reference poses use quintic progress along each primitive, with zero nominal speed and acceleration at its endpoints, a 24 mm/s nominal peak speed and a 200 ms dwell. The planner selects the nearest unwrapped IK solution, checks position limits, the existing 10° elbow/wrist singularity filters, the shoulder margin and the ±180° wrist window. It checks FCL collisions at samples against the existing head/arm and simple bed volumes. The inherited head/bed model exempts the nozzle collision element. Finite-difference joint velocities and accelerations are checked against URDF and MoveIt limits. The finite 40 ms grid bounds the strength of these checks.

The kinematic execution simulator slows progress during a print stroke, pauses briefly and catches up by the end. It interpolates joints and recomputes TCP pose by FK. The ROS driver advances through those simulated states, requests filament rate, reads actuator feedback, and publishes joints and material at each interval. The robot trace is predetermined and the mock extrusion drive advances live. This provides a controlled comparison of both strategies on identical motion. Hardware controller tracking, process force, pressure, melting, heating of the bed and acceleration of a real payload remain unmeasured.

The archive contains 1,827 time samples with the six joint names, layer, motion type, reference target positions, and separate plan and simulated joint positions, velocities, accelerations, TCP XYZ, XYZW orientation, linear velocity, spatial deviation and collision flags. Coordinates are in base_link. Joint units are rad, rad/s and rad/s². Position and linear velocity use mm and mm/s. Spatial deviation compares FK to the spatial target at the trajectory's progress. Tracking RMS separately compares reference and simulated positions at the same timestamp. Peak simulated joint speed and acceleration were 0.0595 rad/s and 0.734 rad/s². Peak joint increment was 0.00239 rad. The 1.596 mm disturbed tracking RMS is predominantly a timing effect. [Motion archive](../results/phase2/demo/trajectory.npz)

## MoveIt Cartesian interpolation and Pilz LIN

The original cell regression again reached four valid corners and returned fraction 1.0. A separate UR10e/Sprite planning probe requested the 880 mm square at 5 mm and 2 mm spatial steps. MoveIt logged **178 and 443 geometric points** internally. The archived Cartesian service responses both contained **24 timed points**, with 0.1 s intervals except at the end. The longest FK chord between returned samples was 81.99 and 82.30 mm. Maximum distance of a returned TCP position from the nearest requested edge was 0.176 and 0.118 mm respectively. The installed time-parameterization header gives a default 0.1 s resampling interval. Together these observations explain why dividing the perimeter by the requested spatial step does not predict the final trajectory message size. Validity checks on returned samples cannot certify motion between them.

Pilz LIN planned one 220 mm edge, returning 116 timed points, maximum FK spacing 2.001 mm and maximum deviation 0.0026 mm at the chosen velocity scaling. Both Cartesian cases and LIN returned success. The probe records positions, derivatives from the joint trajectory message, timestamps, independently queried FK, TCP velocities and MoveIt validity/contacts at each returned point. The probe uses the head-only MoveIt scene. The separate cell regression exercises the stationary obstacles. These planner comparison paths were never executed. [Full planner traces](../results/phase2/demo/moveit_probes.json) · [Cell regression](../results/phase2/regression/phase2-cell.json)

To replay the probe, start the planner in one sourced terminal and run the script from a second terminal with the same environment:

```bash
export ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=90
ros2 launch printing_bringup moveit_head.launch.py planner:=pilz head:=sprite_pro_axial
# Second sourced terminal
export ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=90
python3 scripts/phase2_moveit_probe.py --out /tmp/moveit_probes.json
```

A repeat after restarting MoveIt returned 179 and 442 geometric points, again reduced to 24 returned samples in each case. IK sampling can vary between launches. [Independent probe replay](../results/phase2/regression/interpolation_replay.txt)

## Extruder adapter contract for the hardware workstream

The ROS contract is single-tool and all motion quantities refer to **input filament**. A backend advertises its version, supported operations, source clock, feedback provenance, readiness, fault and limits on extruder/status and in responses from extruder/command. A backend may omit operations such as rate. Unknown operations return accepted=false and reason=unsupported. An accepted motion command can still be queued. A caller observes length, rate and readiness for completion. An unsupported measurement should be marked unavailable and carried as NaN. A future adapter that has only step estimates must label them accordingly. [Message and service definitions](../src/printing_interfaces/)

| Command | Units and behavior |
|---|---|
| status, connect, heartbeat | Status is read-only. Connect does not heat or move. Heartbeat refreshes the command watchdog. |
| temperature | Extruder target in °C. Command acceptance precedes thermal readiness. |
| rate | Requested signed mm/s. Backends advertise support and maximum rate. Support does not imply deterministic timing. |
| displace, retract | Signed relative mm for displacement, positive mm for retraction. The mock rejects overlapping relative requests while busy. A rate command supersedes displacement control when applied. |
| stop | Software stop request. In the mock it empties the queue, sets rate/heater target to zero and latches a fault. Restart the mock to reset. A physical adapter needs its own documented queue, confirmation and watchdog semantics. An independent hardware emergency-stop system remains necessary. |

The ROS mock supports steady updates with its own timer or external simulation time through extruder/mock_step. The demo uses external time so results can be reproduced without scheduler jitter. That service is specific to simulation. With its clock paused the mock watchdog also pauses. The default heat model is first order from 22 °C with a 4 s time constant. Operational readiness requires at least 160 °C and a target error ≤2 °C. The demo target is 190 °C. Positive heat or motion activates a 0.4 s command watchdog. A timeout, simulated communication fault or emergency-stop injection latches the drive off. Configurable ROS parameters include latency, response_delay, max_rate, acceleration, thermal_tau, min_hot, max_hot, watchdog, feedback_enabled and feedback_scale. [Mock source](../src/printing_pipeline/printing_pipeline/extruder.py)

Claude Code reviewed the proposed boundary before shared planner changes. Accepted-versus-completed commands, source timestamps, optional rate support, heater readiness, loss of communications and feedback provenance were the main handoff points. The demo requires a simulation-capable rate backend. Marlin/SKR and Klipper/K2 are future adapters. Their actual capabilities, watchdog ownership and behavior of queued moves after a link failure require hardware-specific evidence.

## Synchronization experiment

Both strategies use a rectangular 0.45 × 0.30 mm bead and circular 1.75 mm filament, giving dE/ds ≈ 0.0561 mm/mm. Strategy A multiplies this factor by reference TCP speed. Strategy B estimates actual TCP speed causally from simulated positions with 0.006 mm per-axis noise (fixed seed 431) and a first-order vector filter. Both gate the requested rate by stroke type. The drive models 60 ms transport latency, 40 ms response delay, 4 mm/s² acceleration and a 0.9 mm/s rate limit. At 24 mm/s TCP speed the model requests about 1.35 mm/s, so saturation is part of the experiment.

| Scenario | Strategy | Requested / simulated filament (mm) | Rate RMSE against ideal (mm/s) | Best fit command lag (ms) | Filament during stops (mm) | Moving deposition CV |
|---|---|---:|---:|---:|---:|---:|
| Nominal | Planned | 33.859 / 28.237 | 0.198 | 80 | 0.110 | 0.697 |
| Nominal | Feedback | 33.626 / 28.363 | 0.264 | 80 | 0.539 | 1.053 |
| Disturbed | Planned | 33.859 / 28.237 | 0.374 | 80 | 2.918 | 0.678 |
| Disturbed | Feedback | 33.482 / 26.993 | 0.487 | 120 | 3.207 | 1.413 |

The disturbed speed RMSE was 7.646 mm/s. The planned and feedback controllers exceeded the mock rate cap in 522 and 345 intervals. Rate RMSE against the issued command was 0.198 and 0.363 mm/s respectively. Filament measured during moving travel was zero in both runs. A communication fault at 6.00 s ended each fault run after 151 samples, at 3.336 mm of simulated filament for planned and 3.092 mm for feedback. The drive's output dropped to zero and queued work was discarded.

Under these conditions feedback had higher deposition error. It estimates speed after motion occurs, smooths it and then encounters the same actuator delay and saturation. The experiment evaluates the combined effects. It does not isolate a causal contribution for each or establish which strategy performs best on physical hardware. The comparison uses no fitted material parameters.

Moving deposition CV is the standard deviation divided by the mean of delivered/ideal filament per interval over printing intervals above 1 mm/s. The stop metric integrates delivered filament below 0.01 mm/s. Best fit lag minimizes rate mean-square error over integer multiples of 40 ms, so it need not equal the modelled 100 ms delay. CSV rows include planned and actual speed, estimated speed, requested/actual/ideal extrusion rate, cumulative length, interval extrusion and print gate. [Comparison plot](../results/phase2/demo/synchronization.png) · [Deposition by layer](../results/phase2/demo/material_by_layer.png) · [Six experiment traces and summaries](../results/phase2/demo/)

## Validation record

* All five ROS packages built. Fifteen pytest cases cover readiness, latency, limits, displacement, retraction, fault latching, simulated measurement, deposition gating and pipeline failure cutoff. Colcon aggregates the pytest wrapper as well. [Build](../results/phase2/regression/pipeline_build.log) · [Test summary](../results/phase2/regression/pipeline_test.txt)
* All 18 catalogue head/arm checks passed. The four head MoveIt regressions each checked TF, FK, six nozzle IK poses and validity. For each head, 10 colliding and 10 free samples agreed with the independent checker. [Catalogue](../results/phase2/regression/phase2-heads.log) · [MoveIt](../results/phase2/regression/summary.txt)
* Replaying the legacy node-grid Sprite regression reproduced the archived tilt grids. Regenerating the demo reproduced the joint and TCP arrays within numerical tolerance and the discrete fields exactly. [Numeric replay](../results/phase2/regression/numeric_replay.json)
* The generator also completed the same three layers with the catalogue SIGMA V3 TCP and collision model. The recovered physical head has not been measured in this experiment. [SIGMA simulation](../results/phase2/regression/sigma_demo.json)
* Both installed ROS launches opened RViz and completed all 1,827 samples. An independent subscriber checked the final joints, observed deposited lines, stationary deposits and travel markers, and compared the live metrics with the offline model. [ROS integration record](../results/phase2/demo/ros_integration.json)

The frozen CAD, older sensitivity sweeps and firmware results remain in the baseline and private snapshots. This phase exercised the software simulation. Hardware calibration, execution on UR controllers and physical extrusion remain open.
