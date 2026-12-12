# Staged experimental validation protocol, Plan A

Projet 3A -- S9 · 2026-12-10 · **replaces `bench_validation_procedure.md`.** Details of each measurement:
`measurement_checklist.md`. Updated 2026-12-10 (evening): equipment per stage, reasons for every limit, stages 10 to 12 rewritten
for the execution supervisor. Updated 2026-12-11: calibration of the real cell (stage 11-0), timing limit of stage 11a given as change of position per millimetre, measured with the robot's own clock.

> **No stage from 2 onwards is authorised by this document.** Each needs verified electrical compatibility and
> written laboratory approval. No firmware flashing at any stage.

General rules: two people for every powered stage. Change connections only with power off. Log photos, currents
and `klippy.log` in `results/bench/<date>_stageN/`. A failed stage blocks the next one until the fault is investigated, corrected and the stage repeated (team decision of 2026-12-12: Plan A is maintained; see `project_history.md`). No firmware is flashed during this initial protocol.

| Stage | Power | Entry | Test | Pass | Stop if |
|---|---|---|---|---|---|
| **0. Recovered parts** | none | now | Photograph motor, hotend, cables, SIGMA plate. Measure thermistor, heater, insulation, D5–D7, D10 | 90–110 or 230–290 kΩ; 8–12 Ω; insulation > 1 MΩ; shaft turns freely | any value outside, or damage |
| **1. Board, unpowered** | none | board received | Checks of `board_revision_assessment.md` §3. Draw the J3, J4, J5 and fan pin maps; a second person repeats them | every needed contact identified twice; no short between supply and ground | unknown contact, unexpected chip, short |
| **2. Board alone, power** | 24 V, **150 mA limit** | stage 1, lab approval | Nothing connected but supply. Measure rails, idle voltage of the J4 transmit contact, and record **PB8** (heater) and **PB2** (motor enable) on the oscilloscope from power-on and through a reset. Supply through the J4 plug, checked contact by contact beforehand; no clips | rails correct; transmit contact near −5 V (RS-232); PB8 and PB2 in their off state the whole time, including the first milliseconds (PB2 off = high, to confirm) | limit reached, heating, transmit contact at +3.3 V (not RS-232) |
| **3. Communication** | same | stage 2; adapter alone passed a loop-back test at 230,400 baud (its TX joined to its RX), its unused wires insulated | `listen`, `identify --expect`, then `stage3_communication.cfg` for 30 min; power cycle; `FIRMWARE_RESTART` | dictionary identical; no retransmission growth; reconnects each time | different firmware; no answer after the bootloader step |
| **4. Sensors** | same | stage 3; hotend connected, **heater wires off** | `stage4_sensors.cfg`: temperature, filament, PB12, PB9 | within 3 °C of a thermometer; inputs change as expected | absurd temperature |
| **5. Cold motor** | 24 V, limit raised in steps from 0.5 A to at most 1.5 A | stage 4; motor free, no filament, heater wires off | Power up with EN high. `COLD_TURN`, marked and filmed. Then 1, 2 and 5 turns, slow to fast | 36° ± 5° and back; no PB12 event; motor below 50 °C | see decision table in `motor_control_assessment.md` §6 |
| **6. Protection, dry** | 24 V | stage 5; heater replaced by a resistor or lamp | Trip the independent cut-off, the E-stop and the robot safety output. Pull the serial cable and stop Klipper while the dummy heater is on | every action removes heater power; the cut-off works with **no** software running | any path leaves power on |
| **7. First heating, 60 °C** | full fuse | stage 6 signed; heatbreak fan running | Enable the heater file; 60 °C for 10 min with a second thermometer | agrees within 5 °C; stable | disagreement, smell, overshoot > 10 °C |
| **8. Heating to 210 °C** | same | stage 7 | 100, 150, 210 °C; PID tuning; 15 min hold. Repeat the link-loss test at 150 °C | ± 2 °C; heater off within 5 s of link loss (target to agree) | heater stays on: **stop the project path** |
| **9. Extrusion, bench** | same | stage 8; kit fitted | 100 mm of PLA at 1 mm/s, five times; calibrate `rotation_distance`; find the maximum flow | error < 1 %, spread < 2 % | slipping, jamming, PB12 event |
| **10. Timing, bench** | same | stage 9 | Extruder only, through the supervisor's Klipper interface: run the square, then the cube (7 min). Record step pulses (PB5) and motor motion on one clock | pulses within 2 ms of the plan at the end of the 7 min; motor delay constant within 5 ms; no PB12 event | schedule error grows; `EXTRUDER_SCHEDULE` or `EXTRUDER_UNDERRUN` |
| **11-0. Calibration of the cell** | robot powered and moved **from the teach pendant only**, by a trained person; head fitted, cold and unpowered | bracket and cell approved; can be done before stage 10 | Arm geometry, nozzle point, mass, bed: [table below](#calibration-of-the-real-cell-stage-11-0). Then enter the values, plan all parts again and repeat the checks before motion | driver log: calibration matches; nozzle tip stays within 0.3 mm while the wrist turns about it; bed within ± 0.05 mm over the print area; new plans without collision | calibration warning of the driver; head loose on the flange; protective stop |
| **11a. Robot alone** | robot, head fitted but unpowered | stages 10 **and 11-0**, bracket and cell approved, **UR driver packages updated (below)**, PC with a low-latency or PREEMPT_RT kernel ([UR driver recommendation](https://docs.ros.org/en/humble/p/ur_robot_driver/_sources/doc/installation/real_time.rst.txt)), speed slider low first | Approach, then the square in air, 50 mm above the bed. Measure the arm's delay, its time error at constant speed and the path error | delay constant within ± 2 ms over 5 runs: enter it as `robot_lag`; **along the path, the position error changes by ≤ 0.05 mm within any 1 mm (95 % of the pieces)**, at the first-layer speed and at the fastest speed of the slicer file, timed with the robot's own clock (RTDE `timestamp`); path error ≤ 0.10 mm | vibration, protective stop, joint torque warning |
| **11b. Common start** | robot + board, cold, no filament | stage 11a | 20 starts of `tests/data/start_test.gcode`; step pulses and a robot digital output on one oscilloscope | offset ≤ 10 ms in all 20; standard deviation ≤ 3 ms | any start outside 20 ms |
| **11c. Coordinated stop** | same | stage 11b | While moving: pause, 50 % speed, robot network cable, board serial cable, PB12 simulated, supervisor process killed, PC switched off | both machines stopped ≤ 0.5 s after the event; **board serial cable: last motor step ≤ 1 s, arm stopped ≤ 2.5 s** (reason below); for PC off: robot by its own watchdog, heater by the limiter | **one side continues: no printing** |
| **12. First print** | full | stages 6, 8, 9, 11 passed; cell approved | single stroke; square (1 layer); cube; two towers | see "First print" below | any supervisor fault that is not understood |

### Equipment per stage

| Stage | Needed |
|---|---|
| 0, 1 | multimeter, calipers, magnifier, camera, ESD strap |
| 2 | bench supply 24 V with current limit, line fuse, switch, oscilloscope, **J4 plug with wires** |
| 3, 4 | plus USB to **RS-232** cable, thermometer; hotend cable |
| 5 | plus motor cable(s), logic analyser, motor thermometer |
| 6 | plus independent limiter, contactor, fuses, lamp or resistor of about 10 Ω, 100 W |
| 7 to 9 | plus second thermometer on the block, heatbreak fan, extrusion kit, scale (0.01 g) |
| 11-0 | teach pendant, fixed sharp point, set square, feeler gauges, scale (10 g) |
| 10 to 11 | plus 2-channel oscilloscope or logic analyser with at least 10 min of memory |

What to buy and when: [`../procurement/purchasing_list_plan_a.md`](../procurement/purchasing_list_plan_a.md).

### Before ROS moves a real arm: update the UR driver

`ur_controllers` 2.11.0, installed on our PC, has a fault: while the speed is **below 100 %**, its trajectory controller can jump to the
**last point** of the trajectory. Our simulation hit it twice within about one second. Others saw the jump on a real robot, with a protective stop
([upstream issue 1749](https://github.com/UniversalRobots/Universal_Robots_ROS2_Driver/issues/1749)). It is corrected in 2.14.0
([change 1894](https://github.com/UniversalRobots/Universal_Robots_ROS2_Driver/pull/1894)). Version 2.15.0 is in the ROS repository:

```bash
sudo apt update && sudo apt install --only-upgrade 'ros-humble-ur*' 'ros-humble-*controller*' 'ros-humble-hardware-interface' 'ros-humble-realtime-tools' 'ros-humble-control-toolbox'
ros2 pkg xml ur_controllers | grep '<version>'      # must show 2.14.0 or newer
```

Afterwards repeat the simulation tests of `final_verification/` once, then test with the slider at 50 % on the real arm **in free space**.

### Before stage 11a: a low-latency kernel on the robot PC

The UR driver's documentation [strongly recommends a low-latency or PREEMPT_RT kernel](https://docs.ros.org/en/humble/p/ur_robot_driver/_sources/doc/installation/real_time.rst.txt),
because the e-Series works with a 2 ms cycle. Our simulation cannot show the effect: its recording resolves the arm's timing only to one cycle
(`final_verification/`, document 5). The simple variant, done by an administrator:

```bash
sudo apt install linux-lowlatency      # then reboot and check: uname -r ends in -lowlatency
```

With an NVIDIA graphics driver, make sure it is also built for the new kernel before rebooting. Then repeat the timing measurement of stage 11a.

The arm's trajectory runs on the PC's system clock. Before every run from stage 11a on: clock synchronised and no correction running
(`timedatectl timesync-status`: offset below 1 ms), no suspend, preferably a wired network. In the simulation a large correction after a suspend made the arm run up to 3.2 % fast.
`systemd-timesyncd` (Ubuntu's default) has no setting for its correction rate; chrony has one ([`maxslewrate`](https://manpages.ubuntu.com/manpages/jammy/man5/chrony.conf.5.html), default 83 333 ppm, about 8 %).
Proposed for the robot PC, to be tested at stage 11a: chrony with `maxslewrate 500` (0.05 %, half of what the clock trim follows) and `makestep 0.1 3` (steps only in the first three updates, at start-up).

### Calibration of the real cell (stage 11-0)

Every result so far uses **nominal values**: UR's nominal arm, the nozzle point of our CAD, a perfect bed. The simulator has the same nominal arm, so it cannot
show these errors. Order: 1 before 2 and 4, because ROS calculates every position from the arm geometry.

| | What | How | Where it goes | Check |
|---|---|---|---|---|
| 1 | **Arm geometry.** Each UR arm is measured in the factory; without these values the nozzle can be [centimetres](https://docs.ros.org/en/humble/p/ur_robot_driver/_sources/doc/installation/robot_setup.rst.txt) away from where ROS believes | `ros2 launch ur_calibration calibration_correction.launch.py robot_ip:=<address> target_filename:=<file>` (only reads from the robot) | robot model, argument `kinematics_params`. *To write: planner and `robot.launch.py` must pass it on* | driver log says "Calibration checked successfully", **not** "calibration parameters … don't match" |
| 2 | **Nozzle point (TCP)**, position and direction | clean, cold nozzle. Teach pendant, TCP set-up: touch one fixed sharp point from at least four directions. Direction: nozzle square to the bed, checked with a set square from two sides | robot installation **and** `nozzle_tcp` of the head. *To write: a place for measured values, because `k2_plus_axial.yaml` is generated from the CAD* (today 159.5 mm straight below the flange) | turn the wrist about the tip: it stays within 0.3 mm |
| 3 | **Mass and centre of gravity** | weigh the head with its cables; or the payload estimation of the teach pendant. Today an estimate: 0.66 kg | robot installation (payload), and the head's `inertial` entry | in free drive the arm does not drift |
| 4 | **Bed: position and tilt** | touch at least five points (corners and centre of the print area) over a feeler gauge of known thickness, with the calibrated nozzle | *To write: position as a setting* (`base_at_centre`, today a constant in `gcode_plan.py`). Tilt: the planner knows only a horizontal bed, so level the bed mechanically | all points within ± 0.05 mm of one horizontal plane |
| 5 | **Plan again** with the new values | `python3 -m k2_execution.plan`, then `prepare` without starting | – | reach, joint limits and collisions pass with the measured bed; MoveIt and plan agree on the nozzle within 0.05 mm (checked automatically) |

Repeat 2 after every change of nozzle or collision with the head, 4 after every move of the bed. Keep the files with the date in `results/bench/<date>_stage11-0/`.
A real robot address is refused by our launch file on purpose; opening it is part of the approval of stage 11a.

### Why these limits

| Limit | Reason |
|---|---|
| 150 mA at stage 2 | the logic needs tens of mA; a wiring error stays harmless for the few seconds before power-off |
| 36° ± 5° at stage 5 | one tenth of a turn. 5° is the reading error of a marked gear; a wrong step subdivision would be a factor of 2 or more |
| 50 °C motor | PLA softens near 55–60 °C and the motor touches the filament path |
| Heater off within 5 s of link loss | firmware limit 3 s after the last scheduled update, plus what was already scheduled |
| Filament error < 1 % at stage 9 | same size as the diameter tolerance of good filament (1.75 ± 0.02 mm gives 2.3 % in area) |
| 2 ms at stage 10 | the offline chain stays within 0.6 ms; crystals of 50 ppm would give 22 ms in 7 min without the correction, so this tests the correction |
| 5 ms motor delay | at 25 mm/s this is 0.13 mm, about half of the placement limit |
| 10 ms start offset | at 15 mm/s (first layer) 0.15 mm; below the placement limit of 0.225 mm = half a line width |
| 0.05 mm per 1 mm of path | this *is* the limit of 5 % local flow: the extruder feeds at the planned rate while the arm covers 0.95 to 1.05 mm. It holds at every speed. Use the robot's time stamps: the driver's joint states repeat samples, and one repeat looks like 0.05 mm at 25 mm/s (`final_verification/`, document 5; in simulation 2.9 to 4.7 % as recorded) |
| 0.3 mm nozzle point (11-0) | a constant error only moves the whole part; what hurts is a wrong height, and the bed row covers that. Proposed, to be decided |
| ± 0.05 mm bed (11-0) | one sixth of the 0.3 mm first layer. Proposed, to be decided |
| 0.10 mm path error | a quarter of the nozzle; UR states ± 0.05 mm pose repeatability for the UR10e |
| 0.5 s to stop both | an arm at 25 mm/s moves at most 12 mm in this time; the simulation needs 0.1 to 0.4 s |
| 2.5 s for the board serial cable | **Observed in simulation:** the loss is seen 1.2 s or 2.2 s after the cut, depending on the moment, because Klipper renews its link counters once per second (by design 1 to 2.3 s). The extruder runs dry about 0.6 s after the cut; the part is lost. **Proposed limit, to be decided:** 2.5 s. At 15 mm/s the arm then travels at most 15 × (2.5 − 0.6) = 29 mm without filament; at 25 mm/s, 48 mm. The cell assessment must accept this travel, otherwise the faster check of document 10 is needed first. The heater has its own limit (stage 8). Pull the cable at least five times, at different moments. Record the last step, the first standstill and the 10 mm lift separately, from the moment of the cut |

### First print (stage 12)

| Part | Measure | Pass |
|---|---|---|
| Single stroke, 100 mm | width every 10 mm | 0.45 mm ± 10 %, no gap at start or end |
| Square, 1 layer | mass, size, look | mass within 3 % of the plan; 30.0 ± 0.3 mm; closed surface |
| Cube, hollow | mass, wall thickness, height, seam | mass within 3 %; walls 0.9 ± 0.1 mm; **height 9.9 ± 0.2 mm** (33 layers) |
| Two towers | strings, start blobs, height | no gap after a travel; strings can be removed by hand |

These first-print values are proposals for the team. They follow common desktop-printer tolerances, loosened for an uncalibrated arm.

At stage 4, unplugging the thermistor makes Klipper shut down on purpose. That is correct behaviour.

## Three safety functions needed before printing

**1. Independent heater protection.** Klipper must not be the only barrier. A separate limiter with its own sensor
on the heater block cuts the heater supply. It must latch, and work with the PC off. At stage 2 we also learn
whether the heater output stays off while the bootloader runs. If not, an external pull resistor or an
interlocked supply is needed.

**2. Loss of communication.** The firmware switches the heater off at most 3 s after the last update the host had
*scheduled*. This is a timeout, **not** a link monitor, so the real delay can be longer and must be measured. Motion
already queued continues: Klipper normally keeps about 1 s of moves in advance, so the extruder may feed for about
a second after the link is lost. A supervisor has to stop the robot as well.

**3. Coordinated stop.** The software part exists now and was tested in simulation; the hardware parts do not exist.

| Event | Robot | Extruder | Mechanism |
|---|---|---|---|
| Emergency stop | stops (its own safety) | 24 V removed | hardware: robot safety output drives the supply contactor |
| Robot protective stop | stopped | stops feeding at once | supervisor (tested in simulation); hardware cut if it does not react |
| Extruder fault (PB12, temperature, lost link) | stops on the path, then lifts 10 mm | off | supervisor (tested in simulation) |
| Supervisor process dies | would continue to the end of the part | would run dry after 1 s, heater on | **watchdog process**: while printing both at rest about 0.4 s after the kill, during the approach after about 1.2 s (tested in simulation) |
| PC crash or power loss | External Control stops by itself when set-points stop | heater timeout, then the independent limiter | none may depend on the PC; **to test at 11c** |

Removing 24 V also stops the heatbreak fan, so filament may soften and jam. That is accepted for an emergency and
is a reason not to use it for ordinary pauses. Klipper's own emergency
stop, used by the supervisor for every fault, switches the heater off and leaves the heatbreak fan at full speed
(`shutdown_speed: 1.0`; confirm at stage 6 that the board really does this). No hardware protection exists today.
