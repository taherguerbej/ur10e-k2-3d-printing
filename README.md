# UR10e × Creality K2: robotic 3D printing

**SIGMA Clermont · Projet 3A, semester 9 (2026–2027)**
Students: Guerbej Mohamed Taher, Jomaa Mohamed Ali · Supervisors: A. Babut, C. Bouzgarrou

A Universal Robots **UR10e** arm carrying the print head of a **Creality K2** printer (original extruder, hotend and toolhead board), driven by **ROS 2** on the robot side and by **unmodified Klipper** on the extruder side, with one supervisor that starts, watches and stops both together.

![status](https://img.shields.io/badge/status-simulation%20verified%2C%20hardware%20not%20started-orange)
![ROS 2](https://img.shields.io/badge/ROS%202-Humble-blue)
![robot](https://img.shields.io/badge/robot-UR10e-lightgrey)
![extruder](https://img.shields.io/badge/extruder-Creality%20K2%20%2B%20Klipper-green)
![final validation](https://img.shields.io/badge/final%20validation-5%20March%202027-red)

<p align="center">
  <img src="k2_integration/mechanical_design/figures/mounting_axial.png" width="44%" alt="K2 print head on the A1 axial carrier (CAD)">
  <img src="docs/readme/cube.gif" width="54%" alt="Virtual print of the hollow cube on the UR10e">
</p>
<p align="center"><sub>Left: the K2 head on the A1 axial carrier (CAD, before measurement of the real parts). Right: replay of the hollow-cube print, recorded from URSim joint states and Klipper's decoded motor steps (sped up).</sub></p>

> **Simulation only so far.** Nothing has been bought, powered, flashed or heated. Every result below is a software result. The physical work starts with the inventory and the purchase of the toolhead board (December 2026).

## Where the project stands (12 December 2026)

| Done (in simulation and on paper) | Next (hardware) |
|---|---|
| Strategy chosen: **Plan A, native K2**, kept through the whole implementation (a failed test leads to correction, not to a change of plan) | Inventory and measurement of the recovered motor, hotend and nozzles |
| Execution supervisor (8 states, watchdog, 103 unit tests), UR10e and Klipper interfaces | Buy the K2 toolhead board (4002010056) and an RS-232 cable |
| Three parts sliced and printed virtually on URSim with unmodified Klipper: all **COMPLETED** | Staged bench protocol: identification, power, Klipper link, motor, protections, heating, extrusion |
| 24 fault scenarios, common start within −5.9 ± 1.0 ms | CAD from measured dimensions, prototype, manufacturing |
| CAD of the complete head and three carriers (173 automatic consistency checks; no real part measured yet) | Mounting on the UR10e, calibration, synchronised tests, first real prints |
| Feasibility report (French, 60 pages) and implementation roadmap (English) | Final validation, **Friday 5 March 2027** |

The goal for 5 March 2027 is a **functional** printing system, not an optimised one. It is meant as a technical foundation that future SIGMA student groups can take over: functional integration, safe operation, modularity and clear documentation come first, and measured limitations are documented rather than hidden.

## Virtual prints

Three benchmark parts went from CAD to slicer G-code to a supervised virtual print: robot in URSim, extruder in Klipper with a virtual board, deposit reconstructed from the recorded data.

| Square, one layer | Hollow cube | Two towers |
|---|---|---|
| ![square](docs/readme/square.gif) | ![cube](docs/readme/cube.gif) | ![towers](docs/readme/towers.gif) |
| [full video (WebM)](k2_integration/final_verification/media/square.webm) | [full video (WebM)](k2_integration/final_verification/media/cube.webm) | [full video (WebM)](k2_integration/final_verification/media/towers.webm) |

| Check | Limit | Square | Hollow cube | Two towers |
|---|---|---|---|---|
| Duration | – | 180 s | 433 s | 420 s |
| Filament | – | 118.79 mm | 374.83 mm | 235.50 mm |
| Placement error, 95 % of the path | 0.225 mm | 0.033 mm | 0.064 mm | 0.036 mm |
| Local flow error, 95 % of 1 mm pieces | 5 % | 2.9 % | 4.7 % | 3.3 % |
| Final state | – | COMPLETED | COMPLETED | COMPLETED |

Open point: a fourth, hand-written file with fast curves misses the 5 % flow limit as recorded (6.2 %). Details, figures and fault tests: [`k2_integration/final_verification/`](k2_integration/final_verification/README.md).

<p align="center">
  <img src="k2_integration/final_verification/figures/cube_whole.png" width="70%" alt="Placement and flow errors along the hollow-cube print">
</p>

## Print head and carrier

<p align="center">
  <img src="k2_integration/mechanical_design/figures/toolhead_exploded.png" width="49%" alt="K2 toolhead, exploded">
  <img src="k2_integration/mechanical_design/figures/section_filament_path.png" width="40%" alt="Section through the filament path">
</p>
<p align="center">
  <img src="k2_integration/mechanical_design/figures/mountings_side_view.png" width="70%" alt="Three carriers: A1 axial bridge, A2 L-bracket, A3 offset backplate">
</p>

The original K2 extruder, hotend and toolhead board are kept; a custom carrier replaces the moulded K2 housing and fixes the head to the UR10e flange through the SIGMA coupling plate. Three carriers were designed; **A1, the axial bridge**, is recommended (nozzle on the flange axis, wrist free at every angle, about 0.66 kg); A2 is the fallback if the filament drags in the tube bend. Geometry is conceptual until the recovered parts are measured. STEP files, parameters, regeneration scripts and SolidWorks macros: [`k2_integration/mechanical_design/`](k2_integration/mechanical_design/README.md).

## Architecture

<p align="center">
  <img src="k2_integration/final_verification/figures/architecture.png" width="55%" alt="Software architecture">
</p>

- **One plan, two machines.** The slicer G-code becomes one common print plan: joint path for the robot, filament amount along the path for the extruder.
- **Robot side:** ROS 2 Humble, MoveIt 2, `ur_robot_driver`, External Control on the UR10e (URSim in simulation).
- **Extruder side:** standard Klipper host and the K2 toolhead board's factory firmware over RS-232; a virtual path axis keeps the extrusion rate proportional to the tool speed.
- **Supervisor** (`src/k2_execution`): state machine, common start, monitoring, coordinated stop, recording. It is a watchdog, **not a safety controller**: safety relies on the robot's own safety functions and on independent hardware protections.

## Plan to the final validation

<p align="center">
  <img src="docs/readme/gantt.png" width="80%" alt="Provisional Gantt chart, December 2026 to 5 March 2027">
</p>

- **December 2026:** inventory, laboratory confirmation, first purchase, first software tasks.
- **W1–W7, 4 January – 19 February 2027:** bench tests, mechanics, integration on the robot; target: an operational system before the holiday week.
- **Holiday, 22–26 February:** nothing scheduled.
- **W8, 1–5 March:** final prints, evaluation, corrections, handover documentation, demonstration. **Final validation on Friday 5 March 2027.**

Every powered step needs verified electrical compatibility and the laboratory's approval; no firmware is flashed during the initial characterisation. The dates are a planning target: delays extend the schedule, they never shorten a safety gate. Full plan: [implementation roadmap](reports/plan_A_implementation_roadmap/roadmap.pdf).

## Documents

| Document | Language | Content |
|---|---|---|
| [Implementation roadmap](reports/plan_A_implementation_roadmap/roadmap.pdf) | English | work packages, Gantt chart, purchases, decision gates, responsibilities, project handover |
| [Feasibility report](reports/plan_A_feasibility/report.pdf) | French | design, electrical and software architecture, numerical verification, test protocol; the technical reference |
| [Plan A status](k2_integration/PLAN_A_STATUS.md) | English | index of the K2 integration work |
| [Software verification](k2_integration/final_verification/README.md) | English | supervisor, synchronisation, faults, limitations |
| [Staged validation protocol](k2_integration/docs/staged_validation_protocol.md) | English | bench and robot test stages with pass criteria |
| [Purchasing list](k2_integration/procurement/purchasing_list_plan_a.md) | English | parts, references, conditions |
| [Workspace reference](docs/workspace_reference.md) | English | packages, frames, head catalogue, commands |

## Repository layout

| Path | Content |
|---|---|
| `src/` | ROS 2 packages: head catalogue and description, bring-up, printing interfaces, `k2_execution` supervisor |
| `k2_integration/` | native K2 work: Klipper configuration, CAD, benchmark, tests, verification, procurement |
| `reports/` | LaTeX sources and PDFs of the reports (`make` in each folder rebuilds the PDF) |
| `hardware/`, `docs/` | earlier head studies (SIGMA V3, Sprite Pro) and phase notes |
| `media/` | videos, including the first UR10e cube simulation of November 2026 |
| `scripts/`, `results/` | analysis scripts and their results |

| Branch | Content |
|---|---|
| `main` | current state (same as `feature/k2-integration`) |
| `feature/k2-integration` | Plan A, native K2: active branch |
| `feature/printing-pipeline` | three-layer virtual print and Sprite Pro study (frozen) |
| `investigation/sigma-v3-1-hybrid-k2` | Plan B study, SIGMA V3.1 hybrid (documented, not pursued) |

## Quick start (simulation)

```bash
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash
python3 -m pytest src/k2_execution/test                      # supervisor tests, no simulator needed
ros2 launch printing_bringup view_head.launch.py ur_type:=ur10e head:=k2_plus_axial
```

Klipper, URSim and the full campaign: [`k2_integration/final_verification/README.md`](k2_integration/final_verification/README.md#reproduce).

## Safety

- Nothing in this repository may connect to a real robot without the laboratory's approval and the staged protocol. The default `robot_ip` values are `localhost` or a local URSim container.
- The K2 toolhead board talks **RS-232**: never connect a 3.3 V USB-UART to it.
- No firmware is flashed during the initial characterisation; firmware changes would follow a separate, laboratory-approved procedure.

## History

<p align="center"><img src="docs/readme/first_cube_v1.gif" width="45%" alt="First cube simulation, November 2026"></p>

The project started in November 2026 with a catalogue of candidate heads in simulation (SIGMA V3, MECA500 head, UR_Slicer, Sprite Pro). The native K2 head was chosen on 10 December 2026. Earlier work stays on its branches and in [`docs/`](docs/).

## Licences and third-party material

See [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md). The reports contain Creality product photos and images from the previous SIGMA team: check the rights before making this repository public.
