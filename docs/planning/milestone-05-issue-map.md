---
id: milestone-05-issue-map
status: living
date: 2026-12-15
source: docs/planning/milestone-05-issues.yaml
---

# Milestone 5 – WP → GitHub issue map

All WP issues carry `work-package`, none `hq:hold` (M5-R2). Blocked-by links follow depends_on. Issues are created after the plan PR merges; the table is filled in the same cycle.

| WP | Issue | REST id | Kind | Title | Blocked by |
|---|---|---|---|---|---|
| WP-M5-01 | to be created | — | implement | Collections and singing-evening lists in the product core: persistent store wired into the control interface and the library rescan (ML-C8) | — |
| WP-M5-02 | to be created | — | implement | Collections in the song list: create, rename and delete collections, add the focused song, show and filter by a collection (controller-operable) | WP-M5-01 |
| WP-M5-03 | to be created | — | implement | Singing-evening lists: an ordered list of songs for the evening, reorder, and the next song offered after the result screen | WP-M5-02 |
| WP-M5-04 | to be created | — | implement | Organise the song list by artist, genre, language and decade: group view, jump between groups, artist filter | WP-M5-02 |
| WP-M5-05 | to be created | — | implement | English UI to the standard of the German one: every screen fits and reads in both locales, locale-aware formatting checked, new strings of M4 reviewed | — |
| WP-M5-06 | to be created | — | implement | Cache eviction in the product (DR-HW08): last use recorded, byte budget as a setting, oldest prepared results evicted and prepared again on demand | — |
| WP-M5-07 | to be created | — | qa | Measure background preparation against play (LC-2/MD2): harness, first run on DS-GATE songs and the shipped worker priority, SP-K8 and SP-K9 beside TL-K5, TL-K7, TL-K8 | — |
| WP-M5-08 | to be created | — | research | Compare worker priority policies under LC-2/MD2 (DR-HW04): nice, SCHED_BATCH and cgroup weight, with and without the RC-SIM ballast | WP-M5-07 |
| WP-M5-09 | to be created | — | qa | Measure organisation and English at scale (AC-V3 rows 2 and 3): KPI-05 on the corpus, KPI-04 at DS-LIB-SCALE 5,000 in RC-SIM LC-U with collections and grouping | WP-M5-03, WP-M5-04, WP-M5-05 |
