---
id: milestone-04-issue-map
status: living
date: 2026-12-17
source: docs/planning/milestone-04-issues.yaml
---

# Milestone 4 – WP → GitHub issue map

All WP issues carry `work-package`, none `hq:hold` (M4-R2). Blocked-by links follow depends_on. WP-M4-01..05 created 2026-12-14, WP-M4-06..09 created 2026-12-15, WP-M4-10..12 created 2026-12-17. Closed: WP-M4-01..09.

| WP | Issue | REST id | Kind | Title | Blocked by |
|---|---|---|---|---|---|
| WP-M4-01 | [#691](https://github.com/naturelle137/UltraStar-nova/issues/691) | 6989380593 | implement | Owner recording package for DS-REC-I: song list, recording command, German steps, consent text (VM-07) | — |
| WP-M4-02 | [#692](https://github.com/naturelle137/UltraStar-nova/issues/692) | 6989380816 | research | Re-derive the SP-K2..K4 candidate values under scoring rules v1 (ADR-0034 note) | — |
| WP-M4-03 | [#693](https://github.com/naturelle137/UltraStar-nova/issues/693) | 6989381139 | qa | Verify readiness states under failure injection (KPI-07, VM-12) on the product's real preparation worker | — |
| WP-M4-04 | [#694](https://github.com/naturelle137/UltraStar-nova/issues/694) | 6989381380 | qa | Measure SP-K6.S of the product's preparation chain on DS-DEV under rules v1 | — |
| WP-M4-05 | [#695](https://github.com/naturelle137/UltraStar-nova/issues/695) | 6989381615 | research | Compare pipeline compositions (mix vs stem input, sequential vs joint, note-informed alignment) and decide DR-AD07 and DR-AD08 | #692, #694 |
| WP-M4-06 | [#722](https://github.com/naturelle137/UltraStar-nova/issues/722) closed | 7020302303 | implement | Score auto-prepared songs by contour scoring (`:auto`, SP-F5) and show the reduced mode to the player | — |
| WP-M4-07 | [#723](https://github.com/naturelle137/UltraStar-nova/issues/723) | 7020302654 | implement | Auto-prepared songs as first-class library items: verdict and mode shown, result persisted and reused, flagged songs playable and scorable | #722 |
| WP-M4-08 | [#724](https://github.com/naturelle137/UltraStar-nova/issues/724) | 7020303020 | implement | Correction path for auto songs: export the prepared song as classic .txt, re-import the edited file, score it as classic (ML-A7) | #723 |
| WP-M4-09 | [#725](https://github.com/naturelle137/UltraStar-nova/issues/725) closed | 7020303750 | implement | Readiness contract v1, state-transition part (DR-AD09): decide the open points of RDY-41 on the evidence of WP-M4-03 | #722 |
| WP-M4-10 | [#775](https://github.com/naturelle137/UltraStar-nova/issues/775) | 7071556542 | qa | SP-K6 pilot on the recorded DS-REC-I takes: sigma_take and SP-K6.R in both scoring modes on 3 songs, after the specific bleed check (#757) | #757 |
| WP-M4-11 | [#776](https://github.com/naturelle137/UltraStar-nova/issues/776) | 7071557037 | qa | KPI-03 on plain audio entries: import robustness and rescan correctness of audio-only library entries on fault cases and the corpus (ML-C6 L2:auto) | — |
| WP-M4-12 | [#777](https://github.com/naturelle137/UltraStar-nova/issues/777) | 7071557445 | qa | Scripted user flow with a freely licensed song (AC-P3 row 7): drop the audio, prepare, play, sing, result with the contour label; CI test and demo record | — |
