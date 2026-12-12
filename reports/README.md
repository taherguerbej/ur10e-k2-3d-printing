# reports/

Projet 3A -- S9 · UR10e × Creality K2 · updated 12 December 2026

| File or folder | Status | Content |
|---|---|---|
| [`plan_A_implementation_roadmap/`](plan_A_implementation_roadmap/roadmap.pdf) | **active** (English) | implementation plan: work packages, dated Gantt chart to the final validation of 5 March 2027, two-person organisation, purchases, decision gates, project handover |
| [`plan_A_feasibility/`](plan_A_feasibility/report.pdf) | **active, technical reference** (French) | design, architecture, numerical verification, test protocol; revision of 12 December 2026, see its `CHANGELOG.md` |
| [`hardware_strategies_progress/`](hardware_strategies_progress/report.pdf) | historical, 3 December 2026 | progress report comparing Plans A, B and C before Plan A was selected |
| `CC_NEXT_STEPS.md`, `CC_NEXT_STEPS_REPORT.md` | historical, 11 December 2026 | software review handoff and its report (corrections, final campaign); the "local only, no remote" remark predates the GitHub repository |
| `CHATGPT_BRIEF.md`, `for_chatgpt/` | working briefs, state of 11 December with the decisions of 12 December added on top | self-contained summaries for discussion with another assistant |

**Current decisions (12 December 2026):** Plan A is maintained throughout the implementation; a failed test leads to investigation, corrective actions and a repeated validation; Plans B and C are documented, not automatic fallbacks; unresolved electrical or safety issues block the affected operations; no firmware flashing during the initial characterisation. Goal: a functional system by the final project validation on Friday 5 March 2027, handed over to future SIGMA student groups. Details: [`../k2_integration/docs/project_history.md`](../k2_integration/docs/project_history.md).

The working copies are edited in `~/Projet_3A/reports/` and copied here before each commit. LaTeX build files are not versioned: run `make` in a report folder.
