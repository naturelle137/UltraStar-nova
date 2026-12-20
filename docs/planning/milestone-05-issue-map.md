---
id: milestone-05-issue-map
status: living
date: 2026-12-20
source: docs/planning/milestone-05-issues.yaml
---

# Milestone 5 – WP → GitHub issue map

All WP issues carry `work-package`, none `hq:hold` (M5-R2). Blocked-by links follow depends_on. WP-M5-01..09 created 2026-12-15, WP-M5-10 created 2026-12-17, WP-M5-11 created 2026-12-20. Closed: WP-M5-01..10.

| WP | Issue | REST id | Kind | Title | Blocked by |
|---|---|---|---|---|---|
| WP-M5-01 | [#731](https://github.com/naturelle137/UltraStar-nova/issues/731) | 7028883087 | implement | Collections and singing-evening lists in the product core: persistent store wired into the control interface and the library rescan (ML-C8) | — |
| WP-M5-02 | [#732](https://github.com/naturelle137/UltraStar-nova/issues/732) | 7028883786 | implement | Collections in the song list: create, rename and delete collections, add the focused song, show and filter by a collection (controller-operable) | #731 |
| WP-M5-03 | [#733](https://github.com/naturelle137/UltraStar-nova/issues/733) | 7028885057 | implement | Singing-evening lists: an ordered list of songs for the evening, reorder, and the next song offered after the result screen | #732 |
| WP-M5-04 | [#734](https://github.com/naturelle137/UltraStar-nova/issues/734) | 7028886310 | implement | Organise the song list by artist, genre, language and decade: group view, jump between groups, artist filter | #732 |
| WP-M5-05 | [#735](https://github.com/naturelle137/UltraStar-nova/issues/735) | 7028887446 | implement | English UI to the standard of the German one: every screen fits and reads in both locales, locale-aware formatting checked, new strings of M4 reviewed | — |
| WP-M5-06 | [#736](https://github.com/naturelle137/UltraStar-nova/issues/736) | 7028888271 | implement | Cache eviction in the product (DR-HW08): last use recorded, byte budget as a setting, oldest prepared results evicted and prepared again on demand | — |
| WP-M5-07 | [#737](https://github.com/naturelle137/UltraStar-nova/issues/737) | 7028889016 | qa | Measure background preparation against play (LC-2/MD2): harness, first run on DS-GATE songs and the shipped worker priority, SP-K8 and SP-K9 beside TL-K5, TL-K7, TL-K8 | — |
| WP-M5-08 | [#738](https://github.com/naturelle137/UltraStar-nova/issues/738) | 7028889782 | research | Compare worker priority policies under LC-2/MD2 (DR-HW04): nice, SCHED_BATCH and cgroup weight, with and without the RC-SIM ballast | #737 |
| WP-M5-09 | [#739](https://github.com/naturelle137/UltraStar-nova/issues/739) | 7028890903 | qa | Measure organisation and English at scale (AC-V3 rows 2 and 3): KPI-05 on the corpus, KPI-04 at DS-LIB-SCALE 5,000 in RC-SIM LC-U with collections and grouping | #733, #734, #735 |
| WP-M5-10 | [#778](https://github.com/naturelle137/UltraStar-nova/issues/778) | 7071558041 | research | Compare process models for background preparation under LC-2/MD2 and decide DR-AD11 (preparation/playback decoupling) | #738 |
| WP-M5-11 | [#812](https://github.com/naturelle137/UltraStar-nova/issues/812) | 7142723653 | qa | DR-EX14 verdict on the shipped chain: the full preparation pipeline at MD2 fits RC-SIM standalone and alongside play (AC-P4 rows 5 and 6 inputs) | #778 |
