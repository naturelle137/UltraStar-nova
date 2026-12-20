---
id: milestone-05
title: Operational plan M5 – organisation, English and background-preparation groundwork (toward ML-V3 and ML-P4); partial cut, parallel to M4; re-cut after M5-RP1/RP5/RP6/RP7
status: approved
version: 0.6
date: 2026-12-20
depends_on: [milestone-04, maturity-levels, metrics, development-roadmap, strategic-roadmap, governance, process, ADR-0002, ADR-0013, ADR-0018, ADR-0021, ADR-0026, ADR-0028, ADR-0029, ADR-0036, ADR-0040, ADR-0041]
traces: [ML-V3, ML-P4, AC-V3, AC-P4, SR-H2, SR-SY-P4, DR-M22, DR-M23, DR-HW08, DR-EX14, DR-AD11, GOV-P2, GOV-P5, GOV-HQ9, GOV-RG3, GOV-OB1, GOV-DOR1..5]
prefix: WP-M5-
---

# Operational plan M5

SSOT for M5 scope and cut. Next milestone, cut in parallel to M4 as M4 was cut in parallel to M3 (PL-3): the "current milestone" pointer stays at M4 until the M4 exit PR (PL-4). Format, field meanings, rules M1-R1..R6 and gating follow [milestone-01.md](milestone-01.md) (PL-1, ADR-0026) and are not restated; cut rule M2-R1 / M3-R1 / M4-R1 and WP size per GOV-P5. Version 0.6 (PL-5, GOV-FB6): WP-M5-01..10 are closed; M5-RP1, M5-RP2, M5-RP5, M5-RP6 and M5-RP7 fired; #749 is closed (TL-K5 on the shipped play path: 0 events in 1.83 h on 30 valid chunks, [lc2-md2-tlk5-749 §9.4](../evidence/reports/lc2-md2-tlk5-749.md)); WP-M5-11 is cut (§3); the other coarse rows stay gated (§5). `milestone-05-issues.yaml` = one-time issue-creation input; GitHub issues are the operational copy; [milestone-05-issue-map.md](milestone-05-issue-map.md) = WP → issue mapping.

## 0. Frame and cut rules

| ID | Statement | Marker |
|---|---|---|
| M5-00 | Partial cut, triggered by M4-RP6 / PL-3 (fired 2026-12-15): at that cut no M4 WP could be cut, because M4-C06..C09 wait on the owner takes (OB-04.1) or on WP-M4-06..08. M5 takes the rows of [development-roadmap §13](../development/development-roadmap.md) whose inputs exist and that depend neither on owner takes nor on M4-C06..C09: DR-M23 (independent of F3), DR-HW08 and the measurement prerequisites of DR-EX14 / DR-AD11 (DR-M22). | [DERIVED PL-3, M4-RP6, GOV-RG3] |
| M5-R1 | Cut rule M4-R1 applies: a row or separable part is cut only when every input exists or is a WP or open issue linked as blocked-by; an open gate keeps it coarse (§5) with the gate named. Each WP names its checked inputs in `notes`. | [DECISION ADR-0026 cut rules, applied] |
| M5-R2 | M1-R1..R6 apply to every WP. WPs carry no `hq:hold` (GOV-HQ9) and are sequenced by blocked-by links. Backlog `issue_kind`: qa for qa WPs, research for research WPs, none for implement. | [DERIVED GOV-HQ9, M1-R4] |
| M5-R3 | `priority`: P0 = on the path to AC-V3 rows 2 and 3 (M5-X1); P1 = needed by ML-P4 but not on that path; P2 = optional. | [DECISION ADR-0026, adapted] |
| M5-R4 | No M5 WP changes the preparation chain, the scoring rules or the readiness contract. WP-M5-02..04 touch the song list screen that WP-M4-07 and WP-M4-08 also change: the later PR rebases and keeps the Komet side (UID-F6). Measurements that depend on the chain (WP-M5-07, 08) are repeated if M4-C06 reverts ADR-0040 (M5-RP3). | [DERIVED M4-R4, ADR-0040] |
| M5-R5 | Measured runs (WP-M5-07..09) run on the host inside the RC-SIM scope wrapper under the host lock (ADR-0018, ADR-0021), in short chunks, with the corpus only through with-corpus; no DS-HO song is read (KPI-G40). No M5 WP credits a maturity level: L5 credits need the owner acceptance (ML-E6, M5-C04). | [DERIVED ADR-0018, ADR-0021, ML-E6] |

## 1. Milestone definition

### 1.1 Identity

| ID | Item | Content | Marker |
|---|---|---|---|
| M5-D1 | Name / target | M5 – organisation, English and background-preparation groundwork: the evidence and product parts of ML-V3 (ML-P2 + English + organisation, AC-V3) and the measurable prerequisites of ML-P4 that exist before ML-P3 is exited. Not a release and not a product milestone ML-Pn. | [DERIVED ML-V3, ML-P4] |
| M5-D2 | Scope (DR rows) | DR-M23 (ML-C8 organisation and collections, ML-C22 en): WP-M5-01..05, 09. DR-HW08 (cache eviction policy): WP-M5-06. DR-M22 prerequisites (DR-EX14 measurement, DR-HW04 priority policy as DR-AD11 input): WP-M5-07, 08; DR-AD11 process model: WP-M5-10; DR-EX14 verdict on the shipped chain: WP-M5-11. Coarse: §5. | [DERIVED DR §13] |
| M5-D3 | Critical path | WP-M5-01 → 02 → 03 and 02 → 04, with WP-M5-05 in parallel, → WP-M5-09 (AC-V3 rows 2 and 3 evidence, done). Now: WP-M5-11; M5-C04 behind the release-line decision (M5-RP2). Off the path: WP-M5-06 (independent), WP-M5-07 → 08 → 10 → 11. | [DERIVED AC-V3] |
| M5-D4 | Owner inputs | None blocks an agent (GOV-HQ4). The owner acceptance of the organisation UX and of the English UI (OA-16, OA-11) belongs to the release gate of ML-V3 or ML-P4 (M5-C04); no owner bundle is drafted before that gate is decided. | [DERIVED GOV-OB1, OA-11, OA-16] |
| M5-D5 | Player-visible increments | WP-M5-01: none (core). WP-M5-02: collections. WP-M5-03: singing-evening lists with next-song offer. WP-M5-04: grouping by artist, genre, language and decade, artist filter. WP-M5-05: the English UI complete and legible on every screen. WP-M5-06: storage budget and free-space action for prepared songs. WP-M5-07..11: none (evidence and decision). | [DERIVED ML-P4, VIS-24] |

### 1.2 Inputs checked before planning (M5-R1)

| ID | Finding | Consequence | Marker |
|---|---|---|---|
| M5-S0 | ML-C8 is at L0 in the product, but its parts exist: the filter UI for genre, edition, tag, language and decade (WP-M2-44, PFS-48), the `usn-collections` crate with the conformance suite `tests/conformance/collections`, the browse contract, DS-LIB-SCALE and the KPI-04 / KPI-06 measurements (kpi-06-04-product). The crate is not a dependency of usn-core; artist as a filter facet and grouping are missing. | WP-M5-01 wires the store, WP-M5-02..04 deliver what ML-C8 `In` lists; no new requirement beyond ML-C8, FLD-33/34/36, VIS-24. | [DERIVED ML-C8, PFS-16, PFS-48] |
| M5-S1 | ML-C22 en: both catalogues hold 308 keys with equal key sets (test_catalogue.py), the Settings fit probe runs both locales at both window sizes, the i18n-format suite exists. What is missing is the same check on every other screen, a wording review and the L5:en acceptance (OA-11). | WP-M5-05 is a completion and review WP, not a translation WP. | [DERIVED ML-C22, KPI-09] |
| M5-S2 | DR-HW08 has two tooling references (`usn.cachepolicy` dry run, `usn.cachereal` on the real store, issues #159 and #221) and the product has a background queue (`queue.json`, MD2 per ADR-0032) but no eviction and no last-use record. The byte budget is TH-X (TL-K8 storage). | WP-M5-06 brings the policy into the product with eviction off by default; the budget value stays M5-C03. | [DERIVED DR-HW08, TL-K8] |
| M5-S3 | DR-EX14 needs the chain at MD2 under LC-2/MD2. The harness and the baseline exist ([lc2-md2-baseline](../evidence/reports/lc2-md2-baseline.md): 46 TL-K5 events in 3.84 h against 0 in 8.73 h at LC-1), the priority comparison is done ([dr-ex14-priority](../evidence/reports/dr-ex14-priority.md): no priority policy separates from nice 19; only a paused worker removes the later events) and #749 holds the open events during play ([lc2-md2-tlk5-749](../evidence/reports/lc2-md2-tlk5-749.md): the worker's computation is the trigger, not its presence). The chain may still change (M4-C06 can revert ADR-0040). | WP-M5-10 measures the process models that take the worker off the CPU and decides DR-AD11; the DR-EX14 verdict on the chain that ships is WP-M5-11. | [DERIVED DR-EX14, DR-HW04] |

### 1.3 Shortfall (named, not filled)

| ID | Statement | Marker |
|---|---|---|
| M5-S4 | M5 does not reach ML-V3 or ML-P4: L5 credits of ML-C8 and ML-C22:en need the owner acceptance on the NUC (M5-C04), ML-P4 needs ML-P3 (M4), a decided DR-AD11 and the L5[P4] re-evidence (WP-M5-11, M5-C02, C05). | [DERIVED ML-V3, ML-P4] |
| M5-S5 | The storage budget (TL-K8 storage) and the acceptable background preparation time (OQ-10, SP-K8) are TH-X values the CEO sets. WP-M5-06 and 07 measure and mechanise; they set no value. | [DERIVED TL-K8, OQ-10] |

## 2. Exit conditions

| ID | Condition | Carrier | Marker |
|---|---|---|---|
| M5-X1 | Evidence for AC-V3 rows 2 and 3 exists in RC-SIM LC-U: KPI-09 suite green in en, KPI-05 measured on the owner collection, KPI-04 and KPI-06 at DS-LIB-SCALE 5,000 with collections and grouping; the cto proposes the credits it supports (no L5 without ML-E6). | WP-M5-01..05, 09 | [SOURCE AC-V3] |
| M5-X2 | ML-C8 `In` complete in the product: filter and group by artist, genre, language and decade, user collections, singing-evening lists. | WP-M5-01..04 | [SOURCE ML-C8] |
| M5-X3 | DR-HW08 decided by ADR and implemented in the product, eviction off by default. | WP-M5-06 | [DERIVED DR-HW08] |
| M5-X4 | The DR-EX14 prerequisites are measured: the LC-2/MD2 baseline of the chain as shipped, the worker priority comparison and the process-model comparison with the DR-AD11 decision; the DR-EX14 verdict on the shipped chain follows (AC-P4 rows 5 and 6 inputs). | WP-M5-07, 08, 10, 11 | [DERIVED DR-EX14] |
| M5-X5 | All P0 WPs merged or superseded by a recorded re-plan; open P1/P2 WPs carried over with reason; coarse rows cut, carried by M6 or dropped by plan PR; registers, TD rows and ADR triggers reviewed (GOV-RK1, GOV-TD3, GOV-AD2). Exit PR (GOV-V3, GOV-RV3) with `docs/evidence/reports/exit-M5.md`; no owner gate (GOV-RG3). | all | [DERIVED PL-4, GOV-AC4] |

## 3. Work packages

### 3.1 Summary (authoritative for ID, kind, priority, strand and dependencies)

WP-M5-NN = this plan. Issues: [milestone-05-issue-map.md](milestone-05-issue-map.md). WP-M5-01..10 are closed. Sizes per GOV-P5: all eleven are M; WP-M5-07 and 10 list two milestone PRs, the others are one job and one PR.

| WP | Title | Size | Kind | Prio | Crit | Strand | DR row | Depends on |
|---|---|---|---|---|---|---|---|---|
| WP-M5-01 | Collections and singing-evening lists in the product core: persistent store wired into the control interface and the library rescan (ML-C8) | M | implement | P0 | yes | F2 | DR-M23 (ML-C8 collections and singing-evening lists, core part) | — |
| WP-M5-02 | Collections in the song list: create, rename and delete collections, add the focused song, show and filter by a collection (controller-operable) | M | implement | P0 | yes | F2×F1 | DR-M23 (ML-C8 user collections, UI part) | WP-M5-01 |
| WP-M5-03 | Singing-evening lists: an ordered list of songs for the evening, reorder, and the next song offered after the result screen | M | implement | P0 | yes | F2×F1 | DR-M23 (ML-C8 singing-evening lists, UI and flow part) | WP-M5-02 |
| WP-M5-04 | Organise the song list by artist, genre, language and decade: group view, jump between groups, artist filter | M | implement | P0 | no | F2×F1 | DR-M23 (ML-C8 filter/group by artist, genre, language, decade) | WP-M5-02 |
| WP-M5-05 | English UI to the standard of the German one: every screen fits and reads in both locales, locale-aware formatting checked, new strings of M4 reviewed | M | implement | P0 | yes | F1 | DR-M23 (English catalogue, ML-C22 en) | — |
| WP-M5-06 | Cache eviction in the product (DR-HW08): last use recorded, byte budget as a setting, oldest prepared results evicted and prepared again on demand | M | implement | P1 | no | F2×F3 | DR-HW08 (cache eviction policy, due before ML-P4) | — |
| WP-M5-07 | Measure background preparation against play (LC-2/MD2): harness, first run on DS-GATE songs and the shipped worker priority, SP-K8 and SP-K9 beside TL-K5, TL-K7, TL-K8 | M | qa | P1 | no | F3×F4 | DR-M22 (DR-EX14 prerequisite: LC-2/MD2 measurement, DR-AD11 input) | — |
| WP-M5-08 | Compare worker priority policies under LC-2/MD2 (DR-HW04): nice, SCHED_BATCH and cgroup weight, with and without the RC-SIM ballast | M | research | P1 | no | F3×F4 | DR-M22 (DR-EX14 prerequisite: worker priority settings, DR-AD11 input) | WP-M5-07 |
| WP-M5-09 | Measure organisation and English at scale (AC-V3 rows 2 and 3): KPI-05 on the corpus, KPI-04 at DS-LIB-SCALE 5,000 in RC-SIM LC-U with collections and grouping | M | qa | P0 | yes | F2 | DR-M23 (AC-V3 rows 2 and 3, AC-P4 row 7: evidence part) | WP-M5-03, WP-M5-04, WP-M5-05 |
| WP-M5-10 | Compare process models for background preparation under LC-2/MD2 (pause during play, core limit) and decide DR-AD11 | M | research | P1 | no | F3×F4 | DR-M22 (DR-AD11 process model, DR-EX14 input) | WP-M5-08 |
| WP-M5-11 | DR-EX14 verdict on the shipped chain: the full preparation pipeline at MD2 fits RC-SIM standalone and alongside play (AC-P4 rows 5 and 6 inputs) | M | qa | P1 | no | F3×F4 | DR-M22 (DR-EX14 verdict, AC-P4 rows 5 and 6 inputs) | WP-M5-10 |

### 3.2 WP details

#### WP-M5-01 Collections and singing-evening lists in the product core: persistent store wired into the control interface and the library rescan (ML-C8)

```yaml
id: WP-M5-01
size: M
kind: implement
priority: P0
traces: DR-M23, ML-C8, FLD-34, FLD-36, VIS-24, PFS-16, PFS-48, ADR-0020, ADR-0028, ADR-0036, KPI-04, KPI-06, DR-TV02
goal: 'The collections crate that already passes the collections suite is the product''s store of user collections and evening lists: the running product can create, rename, delete, fill, reorder and read them, they survive restart and rescan, and nothing in the UI is needed to check it.'
files:
- 'product/core/crates/usn-core (control commands for lists: lists, create, rename, delete, add, remove, reorder, members; the store file beside the settings and highscores, new row in docs/development/config-files.md with schema and unusable-file rule), product/core/crates/usn-gdext (the same commands), product/core/crates/library (song identity handed to the store: the library entry key; `rescan` after every scan so vanished songs are reported as missing members, never dropped)'
- 'product/tests (control-interface scripts: persistence across restart, rescan with a vanished and a renamed song file, damaged store file, 5,000-entry DS-LIB-SCALE library with 50 lists), tests/conformance/collections (run against the product adapter by tools/src/usn/collconf.py, as for the other product suites)'
- 'docs/decisions/0036-library-storage.md (revisit trigger `user collections` reviewed: the list store is a second file and the song index stays rebuildable; edited in place if the decision text changes), docs/development/plain-file-songs.md PFS-16 and PFS-48 rows (wiring of `collections` delivered)'
acceptance:
- 'The collections suite passes unchanged against the product through its control interface (`collconf run --impl` with the product adapter); the same commands work in the running headless game; a failed command changes nothing; the store file is written atomically and a damaged file gives an empty store, is kept and is reported with a catalogue reason, never silently replaced'
- 'Lists survive a restart and a rescan; a member whose song file vanished stays in its list marked missing and is live again when the file returns; the member key is the library entry identity and its choice, with the effect of renaming or moving a song folder, is stated in the PR and in config-files.md'
- 'KPI-04 and KPI-06 at DS-LIB-SCALE 5,000 do not regress beyond their existing margin with 50 lists loaded (RC-DEV check in the PR; the RC-SIM figure is WP-M5-09); no song title or path is written outside the user''s own data directory; no UI change in this WP'
validation: 'GOV-RV1/RV2; ML-E1, ML-E5; scripts/check.sh.'
host_execution: 'Offline on RC-DEV; no RC-SIM claim (library scale evidence is WP-M5-09).'
notes: 'Input check at the cut: crate `usn-collections` (store, rescan, filter, group, atomic commit), `tests/conformance/collections` and `usn.collconf` exist; the crate is not yet a dependency of usn-core. Blocks WP-M5-02 and WP-M5-04.'
```

#### WP-M5-02 Collections in the song list: create, rename and delete collections, add the focused song, show and filter by a collection (controller-operable)

```yaml
id: WP-M5-02
size: M
kind: implement
priority: P0
traces: DR-M23, ML-C8, FLD-34, VIS-24, PFS-48, UID-S3, UID-F6, ML-C22, ADR-0002, ADR-0029, KPI-08, KPI-09, KPI-04
goal: 'A player makes a collection, puts the focused song into it and later shows only that collection in the song list, with a controller alone, in German and English.'
files:
- 'product/godot/ui (collection panel next to the filter panel of PFS-48: list of collections with song count, new, rename, delete; name entry with the character wheel of the player screen), product/godot/library/songlist.gd (action `add to collection` on the focused song, membership chips on the row, a collection as one more filter together with search, sort and the facet filters; missing members shown as unavailable), product/godot/main.gd (button mapping)'
- 'product/godot/i18n/de.po and en.po (all new strings, both locales), product/tests (probe in the style of filter_probe.gd, test_filter.py extended, KPI-08 flow catalogue of tools/src/usn/padsuite.py extended by the collection flows)'
- 'docs/development/ui-direction.md (row for the collection panel in UID-S3 or a new UID-S row), docs/development/plain-file-songs.md PFS-48'
acceptance:
- 'Scripted flow with CI fixture songs: create a collection, add three songs, rename it, filter the list to it, remove one song, delete the collection; state after a restart matches; only on keyboard and on the virtual pad of the KPI-08 suite; the suite stays green'
- 'Komet style (UID-F6: every box through `ui/komet.gd`), legible at 1280x800 and 1920x1080 in both locales (fit probe as in test_settings.py), no hard-coded UI string (test_catalogue.py green)'
- 'Frontend: the app runs and the PR carries screenshots of the song list with a collection filter, of the panel and of a missing member in German and English'
validation: 'GOV-RV1/RV2; ML-E1, ML-E5; scripts/check.sh; frontend screenshots in the PR.'
host_execution: 'Offline on RC-DEV; no RC-SIM claim.'
notes: 'Touches the same song list screen as WP-M4-07 and WP-M4-08; whichever merges second rebases and keeps the Komet side (UID-F6). Owner acceptance of the organisation UX is OA-16 at the release gate (M5-C04), not this WP.'
```

#### WP-M5-03 Singing-evening lists: an ordered list of songs for the evening, reorder, and the next song offered after the result screen

```yaml
id: WP-M5-03
size: M
kind: implement
priority: P0
traces: DR-M23, ML-C8, FLD-36, VIS-24, PFS-48, UID-S3, UID-S4, ML-C4, ML-C22, KPI-08, KPI-09
goal: 'A player compiles an evening list on the spot, puts the songs in the order they will be sung, and after each result the game offers the next song of the list.'
files:
- 'product/godot/ui and library (evening list as the second kind in the collection panel: add to the evening, move up and down, remove, clear; the list is shown as an ordered queue with the position), product/godot/main.gd and the game flow (after the result screen of a song of the evening the next entry is offered, confirm starts it, back returns to the list; a missing or unplayable entry is skipped with a message, never blocks the evening)'
- 'product/core/crates/usn-core (the `reorder`, `remove_at` and position commands of WP-M5-01 used by the flow; no new store semantics), product/godot/i18n/de.po and en.po, product/tests (gameflow_probe.gd and KPI-08 flow catalogue extended by the evening flow)'
- 'docs/development/ui-direction.md (row for the evening list)'
acceptance:
- 'Scripted flow with three CI fixture songs: build an evening list, reorder it, sing the first song, result screen offers the second, confirm starts it, the third is skipped when its file is missing and the end of the list returns to the song list; highscores, player turns (UID-S5) and the result screen behave as for a song chosen from the list'
- 'Same input on keyboard and virtual pad (KPI-08 suite green); legible in both locales at both window sizes; no hard-coded UI string'
- 'Frontend: the app runs and the PR carries screenshots of the evening list, of the next-song offer and of a skipped entry in German and English; the flow adds no requirement beyond ML-C8 `singing-evening lists` and FLD-36 (order, next offer, skip); anything further is listed in the PR as a proposal for the owner session'
validation: 'GOV-RV1/RV2; ML-E1, ML-E5; scripts/check.sh; frontend screenshots in the PR.'
host_execution: 'Offline on RC-DEV; no RC-SIM claim.'
notes: 'The flow reading of `compile an evening` (ordered queue, next offer) is a [PROPOSAL] of this plan; OA-16 judges it.'
```

#### WP-M5-04 Organise the song list by artist, genre, language and decade: group view, jump between groups, artist filter

```yaml
id: WP-M5-04
size: M
kind: implement
priority: P0
traces: DR-M23, ML-C8, FLD-33, VIS-24, PFS-16, PFS-48, KPI-05, KPI-04, KPI-06, ML-C7, ML-C22, KPI-08
goal: 'The song list can be grouped by artist, genre, language or decade, the player jumps from group to group with a controller, and artist joins genre, language and decade as a filter; songs without a value form one group at the end.'
files:
- 'product/core/crates/browse and library (group keys through the `group` operation semantics of the collections suite: ascending key, missing value last; artist added to the filter facets of `usn_library::filter::Filter`; jump between groups on the browse contract), product/core/crates/usn-core and usn-gdext (control and state: `group by`, active grouping)'
- 'product/godot/library/songlist.gd and ui/filter_panel.gd (grouping choice next to the sort choice, group headers with counts, group jump on the controller, artist facet), product/godot/i18n/de.po and en.po, product/tests (test_filter.py and browse tests extended; KPI-06 suite classes for group and artist filter on DS-LIB-SCALE)'
- 'tests/conformance/browse and tools/src/usn/libbrowse.py only where the group jump becomes a new case; docs/development/plain-file-songs.md PFS-48'
acceptance:
- 'On DS-LIB-SCALE 500 and 5,000 and on the fixture library: every grouping lists every song exactly once, ordered by the folded key (diacritics, articles as the browse contract), the missing value last; the artist filter combined with search and the other facets gives the intersection; the KPI-06 suite is green including the new classes'
- 'Group change and filter change stay inside KPI-04.NAV at DS-LIB-SCALE 5,000 on RC-DEV (the RC-SIM figure is WP-M5-09); the selection survives a regroup as for a re-sort (browse contract)'
- 'Frontend: the app runs and the PR carries screenshots of each grouping in both locales; the mood facet and any facet not in ML-C8 are not added'
validation: 'GOV-RV1/RV2; ML-E1, ML-E5; scripts/check.sh; frontend screenshots in the PR.'
host_execution: 'Offline on RC-DEV; no RC-SIM claim.'
notes: 'Does not need WP-M5-03; both touch the song list screen, the second to merge rebases (UID-F6).'
```

#### WP-M5-05 English UI to the standard of the German one: every screen fits and reads in both locales, locale-aware formatting checked, new strings of M4 reviewed

```yaml
id: WP-M5-05
size: M
kind: implement
priority: P0
traces: DR-M23, ML-C22, KPI-09, ADR-0002, ADR-0028, UID-F5, UID-F6, DR-IF15, KPI-08, VIS-24
goal: 'The product in English is as complete and as legible as in German on every screen it delivers: no German leftover, no text cut off at 1280x800 or 1920x1080, numbers, dates and durations formatted by the locale, and the English wording reviewed once as a whole.'
files:
- 'product/tests (the locale and window-size fit probe of test_settings.py generalised to every screen: start, menu, who sings, song list with filter panel, play, pause, result and highscores, settings topics, calibration, readiness and failure messages; table of screens x locales x sizes in the PR), product/godot (layout fixes where a string does not fit; no string moved out of the catalogue)'
- 'product/godot/i18n/en.po and de.po (wording review of all keys including the keys added by WP-M4-06..08 and the readiness catalogue of DR-IF15; keys and msgid sets stay equal, test_catalogue.py green), tests/conformance/i18n-format (cases run through the product for the locale-formatted values shown in the UI)'
- 'docs/evidence/reports/kpi-09-en.md (new: screen table, defects found and fixed, residual list)'
acceptance:
- 'Per screen and locale the probe reports fit and the minimum font size of the Settings probe (22 px); a German word in the English catalogue (list generated from the German values) or an untranslated key fails the gate; locale formatting of scores, dates and durations in the UI equals the i18n-format reference in en and de'
- 'Every defect found is fixed in this WP or opened as an issue with severity; the report lists the screens not reachable by a script (named) so that the owner check OA-11 has a bounded list; strings that WP-M5-02..04 add are covered by the same gate and are not part of this WP'
- 'Frontend: the app runs and the PR carries screenshots of every screen in English at both sizes; ML-C22 L5:en is not credited (owner acceptance OA-11, M5-C04)'
validation: 'GOV-RV1/RV2; ML-E5; scripts/check.sh; frontend screenshots in the PR.'
host_execution: 'Offline on RC-DEV; no RC-SIM claim.'
notes: 'Input check at the cut: both catalogues have 308 keys and equal key sets, the settings fit probe runs both locales, the i18n-format suite and the Rust i18n crate exist. The wording review is a text review, not a translation service.'
```

#### WP-M5-06 Cache eviction in the product (DR-HW08): last use recorded, byte budget as a setting, oldest prepared results evicted and prepared again on demand

```yaml
id: WP-M5-06
size: M
kind: implement
priority: P1
traces: DR-HW08, DR-IF04, DR-SUB07f, TL-K8, SP-K9, SP-F4, RDY-35, ML-C9, ML-C6, ADR-0032, ADR-0036, ADR-0040, KPI-07
goal: 'Prepared results do not fill the disk of a user machine: the player can set a storage budget for prepared songs and free space on demand, the product then removes the results of the songs used longest ago first, protects what is queued, preparing or in use, and shows an evicted song as not prepared with the offer to prepare it again.'
files:
- 'docs/decisions/00NN-cache-eviction-policy.md (new ADR, next free number, authority cto per DR-HW08: eviction order, protected entries, accounting, default; takes the policy of tools/src/usn/cachepolicy.py and cachereal.py as the starting point and records each deviation), docs/development/development-roadmap.md DR-HW08 row (pointer, state only)'
- 'product/core/crates/usn-core (last use recorded per store entry when a song is started or prepared, plan and apply of an eviction over `<store>`, journal resumable after a crash, deletion only inside the store directory and never through a symlink), product/prep (store layout unchanged unless the ADR says otherwise), product/core/crates/readiness (an evicted result is `not-prepared`, RDY-35 for a damaged one)'
- 'product/godot (Settings topic Songs: storage budget row and a `free space` action with the bytes that would be freed shown first; German and English strings), product/tests (eviction scenarios on synthetic store entries: order, protection of queued, preparing, pinned and classic songs, interrupted apply, symlink and escaping path, budget unattainable), tests/conformance/readiness where a state row is affected'
acceptance:
- 'Scenarios agree with the reference tooling: for the same entries and budget the product plan equals the plan of `usn.cachepolicy` (same order, same reasons, same `missing_bytes`); the product never deletes a source audio file, a classic song file or an entry of a queued or preparing song, and a failed deletion leaves a consistent state that the next run resumes'
- 'Default stated in the ADR and the Settings row: no budget set means no automatic eviction, so a user who never opens the setting loses nothing; the value of a recommended budget is TH-X (TL-K8 storage, M5-C03) and is not invented here; a free-space action always shows what it will remove and asks for confirmation'
- 'Frontend: the app runs and the PR carries screenshots of the Settings row, of the confirmation and of an evicted song with the prepare-again offer in both locales; the song prepared again plays and scores as before (CI fixture audio)'
validation: 'GOV-RV1/RV2; ML-E1, ML-E5; scripts/check.sh; frontend screenshots in the PR.'
host_execution: 'Offline on RC-DEV; no RC-SIM claim.'
notes: 'Input check at the cut: tooling reference with dry run (`usn.cachepolicy`, issue #159) and real-store eviction (`usn.cachereal`, issue #221), the product store with `queue.json` and prep.json per entry, RDY-35 in readiness-semantics.md. Touches the readiness contract only to name the evicted result (ADR-0041 stays).'
```

#### WP-M5-07 Measure background preparation against play (LC-2/MD2): harness, first run on DS-GATE songs and the shipped worker priority, SP-K8 and SP-K9 beside TL-K5, TL-K7, TL-K8

```yaml
id: WP-M5-07
size: M
kind: qa
priority: P1
traces: DR-EX14, DR-AD11, DR-HW04, DR-M22, ML-F11, SP-K8, SP-K9, TL-K5, TL-K7, TL-K8, KPI-G33, LC-2, BZ-19, ADR-0018, ADR-0021, ADR-0040
goal: 'The question of DR-EX14 has a first measured answer for the chain as shipped: how much a queue of two or more songs prepared in the background disturbs a song being played, and how long the preparation takes meanwhile, in RC-SIM under the load condition LC-2/MD2.'
files:
- 'product/tests/measure.py (`--lc LC-2/MD2`: the headless game plays a gate song while the product queue prepares at least two other songs of the same scope at product default priority, as the condition LC-2/MD2 of metrics.md defines it; the measurement run does not suppress the queue in this mode), product/tests/measure_prepare.py (reuse of the preparation setup), tools/src/usn (rcsim record, TL-K5 and TL-K7 reading, resfit summed profile; no new metric)'
- 'tools/tests (harness logic on recorded fixtures), product/tests/test_measure_*.py (new cases for the mode)'
- 'docs/evidence/reports/lc2-md2-baseline.md and .json (new, aggregates only, no titles or lyrics)'
acceptance:
- 'Milestone PR 1: the harness runs the condition end to end (queue of at least two songs preparing during play, scope, ballast, records) and a short run proves it on one gate song; the RC-SIM rules are followed (host lock, chunked runs, no foreign load; ADR-0018, ADR-0021) and the record names calibration status and profile version'
- 'Milestone PR 2: the run on the DS-GATE songs of AC-P2 (same songs and counts as the LC-1 run) with the shipped worker priority: TL-K5 xruns, TL-K7 offsets, SP-K8 RTF per preparation and SP-K9 summed profile, each next to the LC-1 figure of the same song; failures catalogued with song, time and cause; no threshold edited, no L credit, no `passes` claim: the report states differences and gives the figures for DR-AD11 and the next WP'
- 'Any disturbance found (TL-K5 or TL-K7 miss that LC-1 does not show) is opened as an issue with the evidence; the report names the next experiment (priority policy: WP-M5-08)'
validation: 'GOV-RV2/RV3; ML-E4; scripts/check.sh.'
host_execution: 'Measured runs on the host inside the RC-SIM scope wrapper (ADR-0018), never via distrobox enter (ADR-0021); the host lock queue applies; per-song outputs under USN_WORK_DIR; models only through USN_MODEL_DIR.'
notes: 'Input check at the cut: measure.py with `--lc`, measure_prepare.py (LC-0), rcsim.py with ballast, the resfit summed profile, the product queue (`queue.json`, nice 19 for the worker in platform/linux.rs), DS-GATE songs and the AC-P2 reports exist. Chain-dependent figures are re-measured if ADR-0040 is reverted (M5-RP3).'
```

#### WP-M5-08 Compare worker priority policies under LC-2/MD2 (DR-HW04): nice, SCHED_BATCH and cgroup weight, with and without the RC-SIM ballast

```yaml
id: WP-M5-08
size: M
kind: research
priority: P1
traces: DR-EX14, DR-AD11, DR-HW04, DR-M22, ML-F11, TL-K5, TL-K7, SP-K8, KPI-G33, ADR-0013, ADR-0018, ADR-0021
goal: 'The priority setting of the preparation worker is chosen from measurement: which of nice, SCHED_BATCH and a cgroup CPU weight keeps play undisturbed under LC-2/MD2 at the smallest cost in preparation time, with and without the ballast.'
files:
- 'experiments/DR-EX14-priority/ (new, ADR-0022; README with the rules committed before the run: arms, songs, repetitions, decision rule), product/core/crates/usn-core platform/linux.rs only as far as an arm needs it behind a switch for the experiment (default unchanged unless the report decides)'
- 'docs/evidence/reports/dr-ex14-priority.md and .json (new, aggregates only), docs/development/development-roadmap.md DR-HW04 row (state pointer if the policy is decided)'
acceptance:
- 'ADR-0013 fields in the PR: serves TL-P4 / BZ-19; hypothesis: a worker at nice 19 alone can starve behind other load and a SCHED_BATCH or weighted worker keeps TL-K5 and TL-K7 at the LC-1 level (DR-HW04: never SCHED_IDLE); metric TL-K5 xruns and TL-K7 offsets (deciding), SP-K8 RTF (cost); minimum effect and decision rule fixed in the README before the run; timebox 2 jobs; fallback: keep nice 19 as shipped'
- 'Arms: shipped policy, SCHED_BATCH plus nice, cgroup weight; each under LC-2/MD2 with and without the ballast on the same DS-GATE songs as WP-M5-07, equal repetitions, paired by song; harness and RC-SIM rules as WP-M5-07'
- 'The report names the policy that keeps play at the LC-1 level at the smallest preparation-time cost, or states that none does and what that means for DR-AD11 and ML-A5/ML-A6 (SR-DP09 path, KPI-G33 guard: no permanent redirect from this report); no thresholds edited, no L credit'
validation: 'GOV-RV1/RV2; ML-E4; scripts/check.sh.'
host_execution: 'Measured runs on the host inside the RC-SIM scope wrapper (ADR-0018), never via distrobox enter (ADR-0021); the host lock queue applies; per-song outputs under USN_WORK_DIR.'
notes: 'Research WP: the result is a decision input for the DR-AD11 ADR (WP-M5-10), not the ADR.'
```

#### WP-M5-09 Measure organisation and English at scale (AC-V3 rows 2 and 3): KPI-05 on the corpus, KPI-04 at DS-LIB-SCALE 5,000 in RC-SIM LC-U with collections and grouping

```yaml
id: WP-M5-09
size: M
kind: qa
priority: P0
traces: DR-M23, ML-C8, ML-C22, AC-V3, AC-P4, KPI-04, KPI-05, KPI-06, KPI-09, DS-LIB-SCALE, DS-Q, LC-U, VM-01, ML-E4, ML-E5, ADR-0018, ADR-0021, ADR-0036
goal: 'The organisation and English parts of AC-V3 have measured evidence: metadata coverage on the owner collection, library responsiveness with lists and groups at 5,000 songs in RC-SIM, and the English suite green.'
files:
- 'product/tests (measure_search.py and measure_import.py extended by the list and group operations; a KPI-05 run through the product index: per field source-available, surfaced, derived), tools/src/usn (reuse of libcollect, libbrowse and the KPI-05 tooling; no new metric)'
- 'docs/evidence/reports/ac-v3-organisation.md and .json (new, aggregates only, no titles, no per-song rows)'
- 'docs/strategy/metrics.md only if a procedure statement of KPI-05 or KPI-04 is found wrong (cto decides thresholds, VM-10; none edited here)'
acceptance:
- 'KPI-05: on the owner collection through with-corpus, every field present in the source tags is surfaced (F: 100 % preservation, any miss listed by class) and per-field coverage reported for artist, title, language, decade, genre; fields the product does not derive (language detection) are reported as not derived, not as failures; the Q value is TH-X and is not judged'
- 'KPI-04.SRCH, NAV, group change and collection switch at DS-LIB-SCALE 500 and 5,000 in RC-SIM LC-U (p95, repetitions as in ac-p2-search), with 50 lists loaded, against the F and Q values of KPI-04 v1; rescan with lists present; failures catalogued; the English suite (KPI-09, en) and the KPI-06 suite green on main (CI reference)'
- 'No L credit: ML-C8 L5 and ML-C22 L5:en need the owner acceptance OA-16 and OA-11 (ML-E6, M5-C04); the report lists what the owner is asked to judge and the credits the evidence supports (ML-C8 L4 scope, ML-C22 L3 for en) for the cto'
validation: 'GOV-RV2/RV3; ML-E4, ML-E5; scripts/check.sh.'
host_execution: 'Measured runs on the host inside the RC-SIM scope wrapper (ADR-0018), never via distrobox enter (ADR-0021); the host lock queue applies; corpus only through with-corpus.'
notes: 'Carrier of exit condition M5-X1. Input check at the cut: DS-LIB-SCALE generator, measure_search.py, measure_import.py, ac-p2-search and kpi-06-04-product reports, the corpus wrapper exist; WP-M5-03..05 supply the operations and strings.'
```

#### WP-M5-10 Compare process models for background preparation under LC-2/MD2 and decide DR-AD11 (preparation/playback decoupling)

```yaml
id: WP-M5-10
size: M
kind: research
priority: P1
traces: DR-AD11, DR-EX14, DR-HW04, DR-M22, ML-F11, ML-A5, ML-A6, SP-K8, SP-K9, TL-K5, TL-K7, TL-K8, KPI-G33, LC-1, LC-2, BZ-19, ADR-0013, ADR-0018, ADR-0021, ADR-0032, ADR-0040, dr-ex14-priority, lc2-md2-tlk5-749
goal: 'The process model of background preparation next to play is decided from measurement: whether and how the product takes the worker off the CPU while a song plays (pause, core limit), at what cost in preparation time, and what is left of the TL-K5 events at the stream start.'
files:
- 'experiments/DR-EX14-process/ (new, ADR-0022; README with the rules committed before the run: arms, songs, repetitions, decision rule), product/core/crates/usn-core queue and platform/linux.rs only as far as an arm needs it behind a switch for the experiment (default unchanged until the ADR decides; the decided model is implemented by a later WP, M5-RP6)'
- 'docs/evidence/reports/dr-ex14-process.md and .json (new, aggregates only), docs/decisions/00NN-process-model.md (new ADR, next free number, authority cto per DR-AD11), docs/development/development-roadmap.md DR-AD11 row (pointer, state only)'
acceptance:
- 'Milestone PR 1: ADR-0013 fields in the PR: serves TL-P4 / BZ-19; hypothesis: preparation that is paused while a song plays, or a worker limited to cores the game does not use, keeps TL-K5 and TL-K7 at the LC-1 level (0 events in 8.73 h, [ac-p2-sync](../evidence/reports/ac-p2-sync.md)) where nice 19, SCHED_BATCH and cgroup weight do not ([dr-ex14-priority](../evidence/reports/dr-ex14-priority.md)); metric TL-K5 events and TL-K7 offsets (deciding), SP-K8 RTF and the share of preparation time lost to play (cost); minimum effect and decision rule fixed in the README before the run; timebox 2 jobs; fallback: the ADR records that no tested model reaches the LC-1 level, M5-C02 stays gated and the open events are carried by #749'
- 'Arms (README): `real` (nice 19 without the play CPU limit, `USN_WORKER_PLAY_CPUS=all`; the worker of WP-M5-07/08), `capped` (shipped since #789: nice 19, one CPU while a song plays), `pause-in-product` (the queue holds new jobs and the product suspends the running worker and its in-process decode while a play session is active, resumes at the result screen), `core-limit` (worker confined to the cores that the RC-SIM profile leaves free of the game and audio threads); each under LC-2/MD2 with and without the ballast on all 30 DS-GATE-C songs of WP-M5-08, equal repetitions, paired by song (the `real`/`capped` pair over the 30 songs is the remaining pairing of #749); the stream-start events of #749 are reported per arm as their own class (`event_moments`); harness and RC-SIM rules as WP-M5-07'
- 'Milestone PR 2: the run, the report (figures per arm, pairs, preparation time cost, what each model means for the evening use case: songs prepared per hour of play) and the ADR: the process model with the reason per arm, the ADR-0013 verdict, and the follow-up WP for the product (named in the report; cut by M5-RP6); no thresholds edited, no L credit, no `passes` claim, no permanent redirect (KPI-G33 guard, ML-A5/ML-A6 unchanged unless the report shows that no model reaches the LC-1 level, which it then states for the cto)'
validation: 'GOV-RV1/RV2; ML-E4; scripts/check.sh.'
host_execution: 'Measured runs on the host inside the RC-SIM scope wrapper (ADR-0018), never via distrobox enter (ADR-0021); the host lock queue applies; chunked runs; per-song outputs under USN_WORK_DIR; models only through USN_MODEL_DIR.'
notes: 'Input check at the cut: usn-lc2run with `--background`, `--worker` and `--keep-traces`, the `USN_EXPERIMENT_WORKER_POLICY` switch and its `paused` arm (SIGSTOP), compare.py of DR-EX14-priority, lc2-md2-baseline, dr-ex14-priority and lc2-md2-tlk5-749 exist. The #749 fix slice (PR #789) is merged; it changes only the worker CPU affinity during play, not the chain, and `real` reproduces the WP-M5-07/08 worker, so M5-RP3 does not fire and 07/08 are not repeated. The follow-up diagnosis and fixes ran under #749 (closed).'
```

#### WP-M5-11 DR-EX14 verdict on the shipped chain: the full preparation pipeline at MD2 fits RC-SIM standalone and alongside play (AC-P4 rows 5 and 6 inputs)

```yaml
id: WP-M5-11
size: M
kind: qa
priority: P1
traces: DR-EX14, DR-M22, DR-AD11, AC-P4, SP-K8, SP-K9, TL-K5, TL-K7, TL-K8, LC-1, LC-2, ADR-0018, ADR-0021, ADR-0040, ADR-0045, lc2-md2-baseline, dr-ex14-priority, lc2-md2-tlk5-749
goal: 'The DR-EX14 question has its verdict on the chain that ships: the full preparation pipeline at MD2 fits RC-SIM standalone and alongside play, as measured inputs for AC-P4 rows 5 and 6.'
files:
- 'experiments/DR-EX14-verdict/ (new, ADR-0022; README with the rules committed before the run: scopes, songs, repetitions, verdict rule per AC-P4 row), reuse of usn-lc2run and the harness of WP-M5-07 and 10; product code unchanged'
- 'docs/evidence/reports/dr-ex14-verdict.md and .json (new, aggregates only, no titles or lyrics)'
acceptance:
- 'The report gives the verdict per AC-P4 row 5 (full pipeline at MD2 standalone) and row 6 (alongside play) on the shipped chain (ADR-0045 process model, nice 19, core-limit), with TL-K5, TL-K7, TL-K8 and SP-K8, SP-K9 beside it; failures catalogued with song, time and cause'
- 'Measured on the host inside RC-SIM under the host lock, in short chunks, corpus only through with-corpus, no DS-HO song (M5-R5); the record names calibration status and profile version'
- 'No TH-X value is set (OQ-10 stays with the CEO), no threshold edited, no L credit, no `passes` claim'
validation: 'GOV-RV2/RV3; ML-E4; scripts/check.sh.'
host_execution: 'Measured runs on the host inside the RC-SIM scope wrapper (ADR-0018), never via distrobox enter (ADR-0021); the host lock queue applies; short chunks; corpus only through with-corpus; per-song outputs under USN_WORK_DIR; models only through USN_MODEL_DIR.'
notes: 'Input check at the cut (M5-R1): lc2-md2-baseline, dr-ex14-priority, lc2-md2-tlk5-749 and ADR-0045 exist. Chain decision (cto, M5-RP7): the chain on main under ADR-0040 is the chain that ships. If M4-C06 reverts or changes ADR-0040, M5-RP3 repeats the measurement.'
```

## 4. Dependency graph

`Depends on` of §3.1 is authoritative; edges are GitHub blocked-by links. Chains: 01 → 02 → 03; 02 → 04; 03 + 04 + 05 → 09; 07 → 08 → 10 → 11. Closed: 01..10. #749 (defect, no WP, no blocked-by) is closed: TL-K5 on the shipped play path has 0 events in 1.83 h on 30 valid chunks ([lc2-md2-tlk5-749 §9.4](../evidence/reports/lc2-md2-tlk5-749.md)). The worker side (limit, pause, queue) is decided in [ADR-0045](../decisions/0045-preparation-process-model.md) and is not changed under #749. The dropouts of the paused arm without ballast concern a model that does not ship: they are examined only if M5-C02 takes up a pause again. WP-M5-05 and 06 stand alone. WP-M5-02..04 have no link to the open M4 issues (#723, #724); the rebase rule is M5-R4.

## 5. Coarse rows

No WP, no issue, no named files; cut by plan PR (GOV-DR15) when the gate opens, taking the next free WP-M5 number.

| ID | DR row: content | Gate |
|---|---|---|
| M5-C02 | DR-M22: MD2 background scheduling of the whole song folder (automatic queue, budget ledger, pause under play), ML-C9 and ML-C16 L4@MD2 | WP-M5-11 merged (DR-AD11 is decided, ADR-0045: a running worker is not stopped under play); OQ-10 (acceptable background preparation time) answered by the CEO |
| M5-C03 | DR-HW08 remainder: the recommended storage budget and its default | NUC storage capacity known (RC-SIM-CAL step 1, OA-19) and TL-K8 storage TH-X set by the CEO |
| M5-C04 | DR-M23 L5 credits: ML-C8 L5 and ML-C22 L5:en by the owner acceptance OA-16 and OA-11 (AC-V3 row 4); owner bundle | WP-M5-09 merged; the decision between ML-V3 and ML-P4 as the first regular release (maturity-levels.md §11; cto proposes, CEO decides) |
| M5-C05 | DR-M24: L5[P4] re-evidence under LC-2/MD2, RSS-U run (KPI-G18), AC-P4 gate | ML-P3 exit (M4-C09), WP-M5-11 and M5-C02 merged |

## 6. Re-planning triggers

| ID | Trigger (detectable) | Action | Authority | Marker |
|---|---|---|---|---|
| M5-RP1 | WP-M5-07 and 08 merged. **Fired 2026-12-17** (#737, #738) | Done: M5-C01 cut in part as WP-M5-10 (process model and DR-AD11 ADR; the priority policies are decided "none"); the verdict was cut by M5-RP7 | cto (GOV-DR15) | [DERIVED DR-EX14] |
| M5-RP2 | WP-M5-09 merged. **Fired 2026-12-17** (#739) | Done: credits proposal below; the decision request ML-V3 versus ML-P4 (GOV-ES3) is open with the CEO, cto proposes ML-V3 first; M5-C04 stays coarse until it is answered (no cut, no owner bundle) | cto; CEO decides the release line | [DERIVED ML-V3] |

M5-RP2 credits proposal (cto decides; basis [ac-v3-organisation](../evidence/reports/ac-v3-organisation.md) §6, ML-E4/ML-E5): ML-C8 L4 (scope: library operations, no playback) and ML-C22 L3:en. No L5 is claimed: ML-C8 L5 and ML-C22 L5:en need the owner acceptance OA-16 and OA-11 (ML-E6, M5-C04). [PROPOSAL]
| M5-RP3 | M4-C06 reverts or changes ADR-0040, or the chain changes otherwise | Repeat WP-M5-07, 08 and 10 on the new chain before WP-M5-11 is credited; record in this plan | cto | [DERIVED ADR-0040] |
| M5-RP4 | M4 exit PR merged (PL-4) | The exit PR moves the "current milestone" pointer to M5 or to a newer plan; re-check §3 against the then-open issues | cto | [DERIVED PL-4] |
| M5-RP5 | Fewer executable WPs than HQ `issue_buffer` and none can be cut. **Fired 2026-12-17** (one open WP, #739) | Done: WP-M5-10 cut; every other coarse row is gated by a CEO answer, by WP-M5-09 or by M4 (§5) | cto | [SOURCE PL-3] |
| M5-RP6 | WP-M5-10 merged. **Fired 2026-12-19** (#778) | Done: no implement WP, because ADR-0045 keeps the shipped process model; its reading of `core-limit` (worker on two of the four product CPUs) is confirmed; the follow-up diagnosis ran under #749, not a second WP. The DR-EX14 verdict was cut by M5-RP7, M5-C02 stays behind OQ-10 | cto | [DERIVED DR-AD11] |
| M5-RP7 | M5-C01 gate review at v0.6. **Fired 2026-12-20** | Done: M5-C01 cut as WP-M5-11 (DR-EX14 verdict on the shipped chain). Decision (cto, GOV-DR15): the gate "the chain is the one that ships" is met by the chain on main under ADR-0040, because the reversible default ships now; if M4-C06 later reverts or changes ADR-0040, M5-RP3 repeats the measurement and that is no reason to keep M5-C01 coarse. The gate "#749 closed" is met (#749 closed 2026-12-20, TL-K5 0 events in 1.83 h on 30 valid chunks, [lc2-md2-tlk5-749 §9.4](../evidence/reports/lc2-md2-tlk5-749.md)) | cto | [DERIVED DR-EX14, ADR-0040] |

## 7. Registers touched

| Item | Reference |
|---|---|
| Decisions | DR-HW08 ADR (WP-M5-06); DR-HW04 priority policy (WP-M5-08 input); DR-AD11 (decided by WP-M5-10, ADR-0045; nothing to implement); DR-EX14 verdict (WP-M5-11); ADR-0036 trigger `user collections` reviewed (WP-M5-01) |
| Open questions | OQ-10 (M5-C02, M5-S5); none added |
| Risks | R-19 (simulation versus device, WP-M5-07..09); none added |
| Technical debt | none new |
| Third-party register | none (own code, no new component) |
