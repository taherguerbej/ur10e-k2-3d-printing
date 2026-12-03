# Consolidation ledger

Full recoverable archives and Git bundle are in the sibling private directory phase2-local-snapshots. Verify SHA256SUMS, clone the bundle, then extract the chosen tar.zst into a fresh matching checkout. Original worktrees retained.

Used main for latest shared files, cell checkout for its unique files and opt-in robot xacro. Identical shared paths: 99. Divergent shared files and selected source:

- .gitignore — main
- docs/sprite_pro_integration.md — main
- hardware/README.md — main
- hardware/SOURCES.md — main
- hardware/electronics/wiring/sprite_pro_to_skr_mini_e3_v3.dot — main
- hardware/electronics/wiring/sprite_pro_to_skr_mini_e3_v3.md — main
- hardware/electronics/wiring/sprite_pro_to_skr_mini_e3_v3.svg — main
- hardware/firmware/marlin/README.md — main
- hardware/firmware/marlin/build_marlin.sh — main
- hardware/firmware/marlin/config/sprite_pro_standalone.yaml — main
- hardware/firmware/marlin/dist/sprite_pro_extruder_only/build.log — main
- hardware/firmware/marlin/dist/sprite_pro_extruder_only/overrides_applied.md — main
- hardware/firmware/marlin/dist/sprite_pro_standalone/build.log — main
- hardware/firmware/marlin/dist/sprite_pro_standalone/build_info.json — main
- hardware/firmware/marlin/dist/sprite_pro_standalone/firmware.bin — main
- hardware/firmware/marlin/dist/sprite_pro_standalone/overrides_applied.md — main
- hardware/mechanical/README.md — main
- hardware/mechanical/adapters/sprite_adapters.py — main
- hardware/mechanical/sprite_pro/sprite_pro_params.yaml — main
- scripts/analyze_heads.py — main
- scripts/report_head_comparison.py — main
- src/printhead_description/urdf/ur_with_printhead.urdf.xacro — cell
