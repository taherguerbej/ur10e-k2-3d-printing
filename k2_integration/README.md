# K2 integration (Phase 2): native Creality K2 printing head on the UR10e

Projet 3A -- S9 · started 2026-12-03 · **simulation and software only: no hardware was powered,
flashed or heated.**

**Current status and index (start here): `PLAN_A_STATUS.md`** (2026-12-11). **Why this plan, and what changes it:** `docs/project_history.md`. Earlier handover: `docs/HARDWARE_HANDOVER.md`. **Full report:** `docs/k2_technical_investigation.md`. Recommendation of 2026-12-03: **CONDITIONAL GO**; since 2026-12-12 Plan A is the selected strategy, maintained through the implementation, with a final project validation on 5 March 2027. Buy one
toolhead board 4002010056, then clear blockers B1–B3 (`docs/blockers_and_questions.md`). **G-code, start, abort and temperature functions:** `docs/functional_validation_report.md`. Team decision of
2026-12-12: Plan A is maintained through the implementation; a failed test leads to correction, not to a
change of plan. The Sprite Pro + SKR + Marlin architecture (`feature/printing-pipeline`) stays documented
but frozen. Reports: [`../reports/`](../reports/).

| Folder | Content |
|---|---|
| `docs/` | report, source inventory, revision matrix, component inventory, communication diagrams, electrical architecture, Klipper feasibility, extrusion interface, mechanical note, measurement checklist, bench procedure, blockers |
| `klipper_config/` | minimal standalone Klipper config for the K2 toolhead + hot-end thermistor variants (choose by measurement) |
| `tests/` | hardware-free tests: `run_batch_tests.sh` (config × firmware dictionary, step-exact), `run_negative_controls.sh` (must fail), `run_sync_profile_test.sh` (Ė = dE/ds·v_TCP) |
| `tools/` | `fetch_sources.sh` (reproduce sources, toolchain, venv, firmware rebuild), `setup_klipper_host.sh` (host install), `extract_klipper_dict.py`, `make_sync_gcode.py`, `step_velocity_profile.py` |
| `analysis/` | firmware data dictionaries (stock and rebuilt), SHA-256 inventories |
| `mechanical_design/` | **CAD of the complete K2 head and three robot brackets**, STEP files, SolidWorks macros, figures, checks (2026-12-10) |
| `demo/`, `results/k2_virtual_print/` | virtual three-layer print with the K2 head and Klipper's steps |
| `final_verification/` | **supervisor, synchronization, fault tests, traceability, limits** (2026-12-10). The ROS 2 package is `../src/k2_execution` |
| `benchmark/` | three parts from CAD to virtual deposit: models, slicer settings, original G-code, results |
| `procurement/` | candidate minimum BOM (`bom_k2_minimum.md` / `.csv`) |
| `results/` | batch tests, negative controls, synchronisation profile (2026-12-03) |

Not versioned (re-created by `tools/fetch_sources.sh`): `sources/` (Creality and upstream Klipper
clones), `build/` (toolchain, venv, firmware build), and `analysis/binary_strings/` (string dumps of
Creality's proprietary binaries, kept local).

Reproduce everything:

```bash
tools/fetch_sources.sh            # ~400 MB download (repos + Arm GCC 9-2019-q4)
tests/run_batch_tests.sh
tests/run_negative_controls.sh
tests/run_sync_profile_test.sh
# added 2026-12-10 (KL = Klipper clone, PY = its Python, PIPE = printing-pipeline worktree)
tests/run_staged_config_tests.sh $KL $PY
python3 tests/mock_toolhead.py $PY
tests/run_xe_sync_study.py $PIPE $KL $PY /tmp/xe_study
```
