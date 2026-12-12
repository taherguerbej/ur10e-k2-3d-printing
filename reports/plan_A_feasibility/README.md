# Rapport : tête Creality K2 sur UR10e (plan A)

Résultats au 11 décembre 2026, révision du 12 décembre 2026 (voir `CHANGELOG.md`). Simulation uniquement : rien n'a été alimenté ni essayé sur matériel.

## Compiler
Il faut TeX Live 2021 ou plus récent avec `latexmk` et `biber`.

    make        # produit report.pdf
    make zip    # produit ../plan_A_feasibility.zip

## Dossiers
- `main.tex`, `preamble.tex`, `references.bib`
- `chapters/` : résumé, vue d'ensemble (00), puis chapitres 1 à 19
- `appendices/` : preuves, programme Klipper, calcul, défauts, traçabilité, étalonnage
- `tables/defauts.tex` : produit par `tools/make_tables.py`
- `figures/architecture/` : schémas TikZ ; `figures/results/` : graphiques ; `figures/mechanical/` : vues CAO ; `figures/simulation/` : captures ; `figures/hardware/` : photos

## Refaire les graphiques
Les données brutes ne sont pas dans cette archive. Sur la machine du projet, `CAMPAGNE` étant `k2_integration_research/results_2026-12-11_fixes/campaign` :

    python3 tools/make_figures.py CAMPAGNE figures/results
    python3 tools/make_parts.py   CAMPAGNE figures/results
    python3 tools/make_tables.py  CAMPAGNE tables/defauts.tex

`tools/make_cad_views.py` redessine les vues CAO à partir des fichiers STEP (CadQuery).

## Droits et confidentialité
Les photos de pièces et vues éclatées viennent de Creality ; le plan et les photos du prototype viennent du dossier SIGMA. À vérifier avant toute diffusion hors de l'école.

## Éléments indisponibles
- photo officielle de la petite carte d'adaptation de la tête chauffante (4004010288)
- brochage vérifié des connecteurs J3, J4, J5 et des ventilateurs
- dimensions mesurées des pièces récupérées
- captures de l'interface de PrusaSlicer : les trajectoires sont redessinées depuis le G-code réel
- prix des protections, de la fabrication et de la turbine
