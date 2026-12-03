# Electrical analysis scripts (reproducible, no hardware)

| Script | Input | Output | What it settles |
|---|---|---|---|
| `pinout_crosscheck.py` | `../wiring/original/` (fetched by `scripts/fetch_hardware_resources.sh`, gitignored): 7Up `SpritePCB.kicad_pcb`, Snolte `ToolHeadAdapter2.sch` | `pinout_crosscheck.md` | net of each of the 24 IDC pins in two open designs vs the [thest33v] image |
| `thermistor_check.py <Marlin>/src/module/thermistor` | Marlin 2.1.3 tables (cloned by `firmware/marlin/build_marlin.sh`) | `thermistor_check.md` | displayed vs real temperature if the Marlin type does not match the sensor |

```bash
python3 pinout_crosscheck.py --out pinout_crosscheck.md
python3 thermistor_check.py ../../firmware/marlin/build/Marlin-sprite_pro_standalone/Marlin/src/module/thermistor --out thermistor_check.md
```
Both use only the Python standard library.
