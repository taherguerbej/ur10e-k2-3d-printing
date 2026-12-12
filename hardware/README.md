# hardware/: Sprite Extruder Pro + SKR Mini E3 V3.0 integration

> **Status on 2026-12-12.** This Sprite Pro design is **Plan C, frozen since 2026-12-10**, kept complete and documented; it is not an automatic fallback. The selected strategy is Plan A, the native K2 head: see [`k2_integration/PLAN_A_STATUS.md`](../k2_integration/PLAN_A_STATUS.md). The text below is the state of 2026-12-03.

Hardware files for the head selected for the UR10e: the **Creality Sprite Extruder Pro** (direct drive,
300 °C) driven by a **BTT SKR Mini E3 V3.0** running Marlin over USB. The SIGMA V3 head stays as the
fallback. Overview, method and results: [`docs/sprite_pro_integration.md`](../docs/sprite_pro_integration.md).

> Simulation, paper design and a compiled (not flashed) firmware. Nothing has been measured, wired or
> energised. Two things are not done yet:
> - **Adapters:** not released for manufacture: the back-face hole pattern is still a placeholder.
> - **Hot tests:** they need an independent heater cutoff, electrical protection and laboratory safety
>   approval (`electronics/electrical_design.md` §5).

```
hardware/
├── SOURCES.md                     every external resource: URL, version, licence, verification status
├── SOURCES.lock                   sha256 of the fetched files (written by scripts/fetch_hardware_resources.sh)
├── mechanical/                    README: configurations A/B, CAD search status, how to integrate a real STEP
│   ├── sprite_pro/                sprite_pro_params.yaml (all dimensions), processed_cad/, drawings/,
│   │                              original_cad/ + documentation/original/ (fetched, gitignored)
│   ├── adapters/                  sprite_adapters.py (parametric CadQuery, --variant for sensitivity), generated/
│   ├── assemblies/                assembly STEPs, mass properties
│   └── tools/step_features.py     hole features of a STEP -> candidate params values
├── electronics/
│   ├── electrical_design.md       confirmed vs assumed specs, power budget, connectors, harness, safety layers
│   ├── schematic/                 draw_schematic.py -> sprite_pro_power_schematic.svg/.png (preliminary)
│   ├── analysis/                  pinout_crosscheck.py (3 sources), thermistor_check.py (Marlin tables)
│   ├── wiring/                    sprite_pro_to_skr_mini_e3_v3.md + .dot/.svg diagram; original/ (fetched)
│   └── skr_mini_e3_v3/original/   BTT pinout, schematic, size drawing, STEP, manual (fetched)
├── firmware/marlin/               README: build, results, extrusion without XYZ, bench tools
│   ├── build_marlin.sh            reproducible PlatformIO build (pinned Marlin 2.1.3), never flashes
│   ├── apply_config.py, config/   overrides as YAML (each with why + status), verified line by line
│   ├── dist/<config>/             firmware.bin (bit-reproducible), final Configuration*.h, build_info.json
│   └── tools/                     sprite_diag.py (bench CLI), mock_marlin.py, test_with_mock.py
└── procurement/                   bom.csv -> make_bom.py -> bom.md (essential / optional, estimated prices)
```

Rules for this tree:
- Downloads go only into `original/` or `original_cad/`. Both are gitignored: third-party files, some
  without a licence, one of 17.7 MB. Re-fetch with `./scripts/fetch_hardware_resources.sh`.
- Everything else is ours and generated or written here: the params file, the CAD script, its STEP/STL
  outputs, the docs.
- Every number carries its status: `manufacturer`, `drawing`, `third_party_measured`, `estimate`,
  `design`, `placeholder`, and later `measured`. Never promote an estimate without measuring.
