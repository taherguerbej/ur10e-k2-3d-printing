# SolidWorks: files, macros, import

**State of the tests.** The STEP files were read back with OpenCASCADE only. The macros ran to the end in LibreOffice Basic against a mock of the SOLIDWORKS API, and the recorded calls reproduce the project geometry ([test report](../validation/solidworks_macro_test.md)). **Nothing has been opened or run in SOLIDWORKS, SOLIDWORKS connected to 3DEXPERIENCE or xDesign.** No `.SLDPRT`, `.SLDASM` or `.swp` file is delivered: the macros create the first two, and you create the `.swp` once (2 minutes, below).

## Which way to use

| You have | Use | You get |
|---|---|---|
| SOLIDWORKS Desktop | Macros 1 and 2 | Our parts as native features you can edit, Creality parts as imported solids, assemblies with transforms and plane mates |
| SOLIDWORKS Desktop, just to look | Open `cad/assemblies/*.step` | Same geometry, no features, no mates |
| SOLIDWORKS connected to 3DEXPERIENCE | Open the STEP files, then save to the platform. Macro 1 can also be tried | See the section below: macros may not be allowed to save local files |
| xDesign in the browser | Import the STEP, or the native files zipped | See the section below |

## Run the macros (Desktop)

1. Unzip the package in a folder where you may write, for example `C:\K2`.
2. SOLIDWORKS: **Tools > Macro > New**, save it as `K2.swp` in the folder `solidworks` of the package, next to `config.ini`.
3. In the VBA editor: delete the empty module, then **File > Import File** for the six `.bas` files: `K2Common`, `K2Platform`, `GenerateParts`, `BuildAssemblies`, `UpdateParameters`, `ExportAndValidate`. Save.
4. If the default templates are not in **mm part / mm assembly**, or if SOLIDWORKS asks for a template, set `part_template` and `assembly_template` in `config.ini`.
5. **Tools > Macro > Run**, choose `K2.swp`, then run in this order:

| Order | Procedure | Result in `solidworks\output` |
|---|---|---|
| 1 | `Main_GenerateParts` | `parts\*.SLDPRT`: 13 parts, one named feature per line of `data\features.csv` |
| 2 | `Main_BuildAssemblies` | `components\*` (converted STEP) and `assemblies\*.SLDASM`: toolhead, A1, A2, A3, with sub-assemblies |
| 3 | `Main_UpdateParameters` (when needed) | Parts rebuilt with the values you type |
| 4 | `Main_ExportAndValidate` | `step\*.step`, list of rebuild errors |

6. Read the `.log` file of each macro. Macro 1 compares the volume and the box of each part with the CadQuery model (limits 0.5 % and 0.1 mm) and writes `FAILED` if they differ.

If macro 1 stops at the first part, send the log and the highlighted line: the most likely causes are the template path and a different argument list of `FeatureExtrusion3` or `FeatureCut4` in your release.

Units: all tables are in mm and degrees. The API works in metres; every conversion uses the constant `MM` of `K2Common`.

## Change a dimension after a measurement

- **Quick, in SOLIDWORKS**: macro 3, for example `motor_ear_pitch = 44.6`. Our parts follow. Creality parts and positions do not; the macro warns when that matters.
- **Complete**: edit `parameters/dimensions.yaml`, run `scripts/regenerate_all.sh` on the Linux computer, copy the new ZIP, run macros 1 and 2.

## What a STEP import keeps

| Kept | Lost, to be recreated |
|---|---|
| Exact solid geometry, in mm | Sketches, features, parameters: our parts have them back with macro 1 |
| Part names, sub-assembly names, hierarchy | Mates. Macro 2 creates plane mates; mates between screws and holes are left to you, after the measurements |
| Position of each component | Materials and masses of the imported parts (`validation/mass_properties.json` has our estimates) |
| Colours (AP214) | Exploded view steps: the exploded state is a separate STEP file; make a native one with Exploded View |

In **System Options > Import**, keep the assembly structure (do not merge into one multibody part). SOLIDWORKS help: [STEP files](https://help.solidworks.com/2024/english/SolidWorks/Sldworks/c_Step_Files.htm) (bodies, faces and colours of AP214), [import options](https://help.solidworks.com/2024/English/SolidWorks/Sldworks/t_reading_step_iges_acis_sw.htm). If *3D Interconnect* is on, the import stays linked to the STEP file; break the link to edit.

## SOLIDWORKS connected to 3DEXPERIENCE

- The [API help (2026)](https://help.solidworks.com/2026/English/api/sldworksapiprogguide/Overview/SOLIDWORKS_Connected.htm) says that macros run, but that documents "cannot be saved locally", only to a collaborative space. The user interface does have [Save to This PC](https://blogs.solidworks.com/products/solidworks/save-to-my-pc-save-anywhere-with-3dexperience-works/). So the macros first try to save an empty part:
  - if it works, use them as on Desktop;
  - if it is refused, macro 1 leaves the 13 parts open for you to save by hand, and macro 2 stops, because it needs files on the disk. Import `cad/assemblies/*.step` instead.
- Saving to the platform is a separate manual step: open the local assembly, then **Save to 3DEXPERIENCE** and choose the collaborative space. The macros never do it.
- Templates of a connected installation can live on the platform. Put a local `.prtdot` and `.asmdot` in `config.ini` if the macro gets none.

## xDesign (browser)

- **Import File** in the xDesign widget, **File on Disk**, choose the format in the *File Format* list, choose the collaborative space ([SOLIDWORKS lesson](https://blogs.solidworks.com/products/solidworks/solidworks-xdesign-lesson-5-importing-files-and-using-bookmarks/)). The list shows what your installation accepts. We found no official page that confirms STEP assemblies with names and colours there: check it with the small file `cad/custom_brackets/cable_clamp.step` first.
- Safer route for assemblies: run macro 2 on Desktop, **Pack and Go** to a ZIP, import the ZIP as *SOLIDWORKS Assembly*.
- The lesson warns that the default planes are aligned differently from SOLIDWORKS: compare the position of the nozzle tip with the table of the validation report.

## 3DXML

Not produced. 3DXML is a proprietary Dassault format and we found no reliable open converter. SOLIDWORKS itself can save as 3D XML once the assembly is open. Use STEP for exchange, GLB for viewing in a browser.

## Files

`K2Platform.bas` contains everything that depends on the host. `data/` is generated by `scripts/generate_brackets.py` and `generate_assemblies.py`: do not edit it by hand. `test/` holds the mock used by `scripts/test_solidworks_macros.py`.
