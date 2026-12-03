# K2 integration (Phase 2) — pointer

The native Creality K2 printing-head investigation lives in `k2_integration/`
(start with `k2_integration/README.md` and `k2_integration/docs/k2_technical_investigation.md`).

On this branch (`feature/k2-integration`, from the consolidation commit `772ee18`), the K2 work
adds files only:
- `k2_integration/` — reports, standalone Klipper config, hardware-free tests, BOM, sources inventory
- `src/printhead_catalog/config/heads/k2_native_axial.yaml` — PLACEHOLDER head envelope
- `results/head_comparison/2026-12-03_k2_bed/` — unchanged `analyze_heads.py` run with the K2 placeholder

No Sprite Pro / SKR / Marlin file and no shared file was modified.
