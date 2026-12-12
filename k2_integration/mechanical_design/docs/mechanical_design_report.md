# Native K2 toolhead on the UR10e: mechanical design

Projet 3A -- S9 · 2026-12-10 · Guerbej Mohamed Taher, Jomaa Mohamed Ali

**Status: conceptual digital prototype. No K2 part has been measured, nothing has been made, powered or mounted.** The motor must first turn under standard Klipper (step 5 of the bench protocol) before the extruder kit is bought; until then the mechanics stay conceptual. *(2026-12-10: "Plan A remains a conditional GO". Since 2026-12-12 Plan A is maintained through the implementation; a failed motor test is investigated and corrected, then repeated.)*

## 1. Short version

- The complete K2 Plus head can be put on the UR10e **on paper**. The CAD closes: no unintended overlap, straight filament path, every screw reachable.
- One important part is missing and cannot be bought: the moulded **housing that holds everything together**. We designed a carrier to replace it.
- We recommend mounting **A1, the axial bridge**: the nozzle stays on the flange axis and the wrist stays free.
- Before any machining, three measurements decide the carrier: heatsink depth, heatsink height, motor length. The parts are already in our hands ([checklist](measurement_checklist.md)).
- Only one purchase is needed now: the toolhead board, €12.99.

![A1 axial bridge](../figures/mounting_axial.png)

## 2. How the original K2 head is built

Read from Creality's exploded views ([174](https://vip.creality.com/en/exploded-view-detail/174), [175](https://vip.creality.com/en/exploded-view-detail/175), [176](https://vip.creality.com/en/exploded-view-detail/176)) and repair guides ([wiki](https://wiki.creality.com/en/k2-flagship-series/k2-plus/)).

![Original head](../figures/original_head_exploded.png)

| Part | Held by | For our robot |
|---|---|---|
| Moulded housing (carrier) | 6 M3 to the X axis | **No spare number and no listing found. Must be replaced** |
| Motor 4004100081 | 2 M3, with the extruder | Keep, recovered |
| Extruder: gears, idler, sensor, shell (kit 4001020083) | 3 M3 on the housing | Buy later. **The kit does not contain the housing** |
| Strain-gauge plate 4001010038 | 4 M3 under the housing | **Keep: it carries the hotend.** The probing function is not used |
| Ceramic hotend and heatsink | 2 vertical M3 to the plate, 2 horizontal M3 to the housing | Keep, recovered, to identify |
| Nozzle and heatbreak, one piece | quick fit | Keep |
| Hotend adapter board | right of the heatsink | Keep. Look for it on the recovered hotend |
| Heatbreak fan 4004110136 | left of the heatsink | Required before any heating |
| Motor fan 4004110135 | beside the motor | Optional for PLA: Creality asks for it for ABS or a hot chamber |
| Model-fan module 4004110137 | clips, 2 M3, pin | Leave out: it ends about 1.4 mm above the tip |
| Toolhead board 4002010056 | 4 M2, behind the motor | Buy first |
| Cutter, camera, wiper, drag chain | — | Leave out: one material, no gantry |

![Interconnection](../figures/interconnection.png)

Connector contacts are not known yet. They must be measured on the board (`k2_integration/docs/hardware_architecture.md` in the repository).

## 3. Where the geometry comes from

| Geometry | Class | Confidence |
|---|---|---|
| SIGMA plate, UR flange | Documented dimensions | high |
| Motor body, ears, shaft; hotend height and tip | Recovered original CAD (previous team) | medium |
| Extruder envelope, gauge plate, board position | Reverse-engineered from official images | medium to low |
| Fans, gears, board outline | Documented dimensions (listings) or photos | medium |
| Gear teeth, reduction, plugs, spring, sleeve details | Estimated: drawn as plain shapes | low |
| Original housing, fan module | Estimated, for understanding only | low |
| Carrier, brackets, tray, supports, duct | Our design | depends on the rows above |

Every number has its source, status and confidence in [`parameters/dimensions.yaml`](../parameters/dimensions.yaml); the table is [`dimension_sources.csv`](../parameters/dimension_sources.csv). **No manufacturer CAD of the toolhead exists in public**, as far as we found.

Two sources disagree, so we must measure: the heatsink is 24.3 × 30 mm in the team CAD and 16.8 × 23.5 mm in the Creality image. The motor axis is 0 or 3.3 mm beside the filament.

## 4. The design

**Carrier.** A 62 mm wide, 6 mm thick aluminium plate with a shelf, with the motor passing through it, the extruder and the hotend in front and the board behind. It keeps the original screws. It has the same interface for the three brackets, so changing the mounting does not change the head.

**Three brackets** on the existing SIGMA plate:

![Side views](../figures/mountings_side_view.png)

| | A1 axial bridge | A2 L-bracket | A3 offset backplate |
|---|---|---|---|
| Nozzle in `tool0` (mm) | (0, 0, 159.5) | (0, 68, 135.5) | (0, 106.5, 82.5) |
| Mass, estimated | 0.66 kg | 0.65 kg | 0.70 kg |
| Moment about the flange axis | 0.14 N·m | 0.29 N·m | 0.52 N·m |
| Wrist angles blocked by the head | 0 % | 1.9 % | 9.6 % |
| Tube bend radius | **25 mm, tight** | 60 mm | 60 mm |
| Screw access | free | blower off first | board off first |
| Stress, stated loads | 7 MPa | 6 MPa | 7 MPa |

**Choice: A1.** Turning the head about the nozzle costs no arm motion, the wrist is completely free and all screws are accessible. Its weak point is the tube, which turns 90° in 45 mm. **If the filament does not slide easily through a 25 mm bend, take A2**: same head, other bracket. A3 brings nothing that A2 does not.

**Strength** is not a concern: the [hand calculation](../validation/bracket_estimate.md) with 10 N at the nozzle gives less than 10 MPa. Stiffness matters more: about 0.1 mm at the nozzle, mostly from the 6 mm SIGMA tab. Use aluminium for the bracket and the carrier.

**Cooling.** Our duct stays 8 mm above the tip, which allows 22.5° of tilt. Only its outer shape is designed; the air flow is not computed.

**Heat.** The bracket never touches the hotend. The carrier does, at the cold heatsink, as in the original. Its temperature is not computed: measure it at the first heating.

## 5. On the robot (simulation)

![Three mountings on the arm](../figures/robot_overview.png)

Details: [robot analyses](../validation/robot/summary.md).

- All three mountings reach the whole 1.0 × 0.8 m bed with a vertical nozzle, and at 30° tilt in at least one direction.
- They follow the test paths of the project; the few failures are the same kind as for SIGMA V3 and Sprite Pro (full turn of wrist 3, tilted raster near the edge).
- Against SIGMA V3, the K2 head is 0.2 kg heavier and 22 mm longer, with nearly the same tilt. Against our Sprite Pro design, it tilts more before touching the bed, 22.5° instead of 16.5°.
- MoveIt gives the same nozzle position as the CAD, solves the 6 test poses of each mounting and agrees with our own collision check on all 50 compared states.
- A3 is always closer than 10 mm to the last wrist: one more reason to leave it.
- The missing dimensions do not change the choice of A1: they move the nozzle height between 149 and 169 mm.

## 6. Virtual print

The K2 head replays the three-layer print already validated in the project, with the step timeline computed by Klipper. One command:

```bash
ros2 launch printing_pipeline k2_virtual_print.launch.py head:=k2_plus_axial speed:=4
```

![Virtual print in RViz](../figures/virtual_print_rviz.png)

Rebuild the data: `demo/build_k2_demo.py`. Check the recorded topics: `demo/check_k2_demo.py`.

| What | Nature |
|---|---|
| Extruder steps (topic `k2/klipper_steps`) | **Real Klipper output**, computed offline |
| Robot motion | Planned joint trajectory, simulated |
| Motor (`k2/simulated_filament_mm`) | **Simulated**: an ideal motor that makes every step on time |
| Deposit (orange lines) | **Simulated**: drawn where the nozzle is while steps arrive |

| Check | Result |
|---|---|
| Trajectory samples, duration | 1,827; 73.04 s |
| Klipper steps, filament | 15,703; 33.86 mm |
| Filament scheduled against nozzle path | 0.0009 mm difference |
| Step time against nozzle position | 0.7 ms typical, 1.8 ms at most |
| Steps outside the printing lines | 0 |

This shows that geometry, motion and steps fit together. It does not show that the real motor follows or that plastic is deposited.

## 7. Feasibility today

| Question | Answer |
|---|---|
| Can all parts be obtained? | Yes, except the housing, which we make |
| Does it fit on the robot? | In the model, yes. Really: after the measurements |
| Is a better mounting possible later? | Yes: the bracket can be changed without touching the head |
| What could delay the project? | **The motor** not turning under standard Klipper. Then heating safety. Not the mechanics. A failure blocks the following steps until corrected; Plan A is maintained (decision of 2026-12-12) |

**Order of work:** measure the recovered parts → buy the board → identify it, then turn the motor cold → only then buy the extruder kit, plate and fans → measure them, rebuild the CAD → print plastic fit models → machine.

## 8. Limits

- Gear mesh, spring force and filament grip are not designed; they come with the kit.
- The harness passes 1.5 mm from the A1 bracket in the model: to adjust on the robot.
- Screw lengths are calculated from unmeasured parts.
- Files were never opened in SOLIDWORKS. See [`solidworks/README.md`](../solidworks/README.md).
