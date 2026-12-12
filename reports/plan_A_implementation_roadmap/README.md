# UR10e x Creality K2 -- Implementation Roadmap (Plan A)

Mini-report in English, 12 December 2026. It complements the feasibility report in `../plan_A_feasibility/`
(revision of 12 December 2026), which stays the technical reference for every design choice, protocol criterion and
numerical value quoted here. The schedule is provisional.

## Build
TeX Live 2021 or newer with `latexmk`, `pgfgantt`, `tcolorbox`, `siunitx`, `pifont`. No bibliography.

    make          # produces roadmap.pdf
    make clean

## Files
- `main.tex` -- cover page and section order; `preamble.tex` -- same colours, headings and boxes as the feasibility report, in English
- `sections/1_status.tex` ... `sections/9_handover.tex` -- the nine sections (9 = project handover and future improvements)
- `figures/workflow.tex` -- overall workflow (WP1, WP2 and software lanes, WP3, WP4, gates, cross-package dependencies)
- `figures/gantt.tex` -- provisional dated Gantt chart (pgfgantt, 53 working-day columns: December 2026 current phase, W1-W7 4 Jan - 19 Feb 2027, holiday week 22-26 Feb (grey, nothing scheduled), W8 1-5 Mar, final validation Fri 5 Mar 2027; badges 1 / 2 / 1+2 for Person 1, Person 2, both; 8 critical dependency links; reserves hatched)
- `figures/gates.tex` -- decision-gate flowchart with correction loops
- `figures/img/` -- SIGMA logo, A1 CAD view, Creality supplier photos of the parts to buy (copied from the feasibility report)

## Conventions
- Plan A is kept for the whole implementation; a failed gate leads to correction and repetition, never to a change of strategy.
- Unresolved electrical or safety issues block the affected operations (gates G2, G5, G8).
- No firmware flashing during the initial characterisation; a separate, laboratory-approved procedure may follow later.
- No team member is assigned to a task in this document.
- Prices: the Basis column says store (Creality EU, incl. VAT, 10-11 Dec 2026), est., excl. (without VAT), quote or lab; delivery not included.

## Updating the schedule
Columns are working days: 1-5 = 14-18 Dec, 6-8 = 21-23 Dec, then W1 = 9-13 ... W7 = 39-43, holiday = 44-48, W8 = 49-53
(the column map is at the top of `figures/gantt.tex`). Change the bars there, then the dates of the milestone table in
`sections/6_gantt.tex` and, if needed, the responsibility table.

## Revision of 12 December 2026 (calendar, team, handover)
- Dated calendar; December work shown as continuity, 4 January is the start of the scheduled period, not of the project.
- Two anonymous persons: Person 1 = WP1, Person 2 = WP2 including software tasks, both = WP3, WP4 and all powered or robot sessions; responsibility allocation table (`tab-raci`).
- Objective restated: a functional system by 5 March 2027 that future student groups can take over; documented limitations accepted, safety gates unchanged.
- Polymer prototype = cold fit only; final material chosen on evidence. Final TCP, payload and cell calibration with the retained head. Dedicated straight-line G-code.
- Purchasing: Basis column (store / est. / excl. / quote / lab); P6 only after the laboratory check.
- New section 9, Project handover and future improvements.
