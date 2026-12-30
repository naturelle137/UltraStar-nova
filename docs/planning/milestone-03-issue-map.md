---
id: milestone-03-issue-map
status: living
date: 2026-12-10
source: docs/planning/milestone-03-issues.yaml
---

# Milestone 3 – WP → GitHub issue map

All WP issues carry `work-package`, none `hq:hold` (M3-R2). Blocked-by links follow depends_on. Created 2026-12-10; WP-M3-15..17 cut 2026-12-12 (M3-RP1).

| WP | Issue | REST id | Kind | Title | Blocked by |
|---|---|---|---|---|---|
| WP-M3-01 | [#597](https://github.com/naturelle137/UltraStar-nova/issues/597) | 6919808277 | implement | Product: measure frame cost of the play screen on the iGPU in RC-SIM and set the glow level that fits | #588 |
| WP-M3-02 | [#598](https://github.com/naturelle137/UltraStar-nova/issues/598) | 6919808920 | qa | Measure TL-K7 and TL-K5 against Q on DS-GATE-C in RC-SIM LC-1 | #597 |
| WP-M3-03 | [#599](https://github.com/naturelle137/UltraStar-nova/issues/599) | 6919809513 | qa | Measure live input and scoring reproducibility against Q in RC-SIM LC-1 | — |
| WP-M3-04 | [#600](https://github.com/naturelle137/UltraStar-nova/issues/600) | 6919810078 | qa | Measure TL-K2.P against Q on DS-GATE-C in RC-SIM LC-1 | #588 |
| WP-M3-05 | [#601](https://github.com/naturelle137/UltraStar-nova/issues/601) | 6919810646 | qa | Measure TL-K8 resource fit of the game in RC-SIM LC-1 | — |
| WP-M3-06 | [#602](https://github.com/naturelle137/UltraStar-nova/issues/602) | 6919811189 | qa | Measure corpus-scale import and rescan in RC-SIM | — |
| WP-M3-07 | [#603](https://github.com/naturelle137/UltraStar-nova/issues/603) | 6919811885 | qa | Measure search and browse at 5,000 entries in RC-SIM and credit ML-C7 | — |
| WP-M3-08 | [#604](https://github.com/naturelle137/UltraStar-nova/issues/604) | 6919812526 | implement | Product: complete every flow by controller alone in nested Gamescope (KPI-08) | #588 |
| WP-M3-09 | [#605](https://github.com/naturelle137/UltraStar-nova/issues/605) | 6919813054 | research | Spike three package formats and decide the packaging ADR (DR-EX18, DR-AD10) | — |
| WP-M3-10 | [#606](https://github.com/naturelle137/UltraStar-nova/issues/606) | 6919813577 | implement | Product: build an installable artefact in CI with install guide and gaming-mode launch entry | #605, #610 |
| WP-M3-11 | [#607](https://github.com/naturelle137/UltraStar-nova/issues/607) | 6919814117 | qa | Verify the packaged game with KPI-14 on Bazzite and a non-Bazzite Linux | #606 |
| WP-M3-12 | [#608](https://github.com/naturelle137/UltraStar-nova/issues/608) | 6919814721 | implement | Package the RC-SIM-CAL calibration so the owner can run it on the NUC | — |
| WP-M3-13 | [#609](https://github.com/naturelle137/UltraStar-nova/issues/609) | 6919815438 | implement | Pay TD-004: the auto-prep chain uses the current voicing gate | — |
| WP-M3-14 | [#610](https://github.com/naturelle137/UltraStar-nova/issues/610) | 6919816022 | implement | Product: generate third-party notices and SBOM for the whole release build | — |
| WP-M3-15 | [#672](https://github.com/naturelle137/UltraStar-nova/issues/672) | 6971153562 | implement | Gate package for the ML-P2 owner session: checklist file, install guide, songs, CI build | — |
| WP-M3-16 | [#673](https://github.com/naturelle137/UltraStar-nova/issues/673) | 6971156608 | docs | Gate decision bundle for ML-P2 in plain German | #598, #671 |
| WP-M3-17 | [#674](https://github.com/naturelle137/UltraStar-nova/issues/674) | 6971156883 | qa | Gate exit pack and exit-M3 report | #598, #671, #672, #673 |
