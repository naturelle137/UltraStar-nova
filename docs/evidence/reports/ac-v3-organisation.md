---
id: ac-v3-organisation
evidence: ML-E4 (KPI-04 at DS-LIB-SCALE with lists, RC-SIM LC-U); ML-E2 (KPI-05 through the product index, KPI-06 with lists); ML-E5 recorded, not credited
wp: WP-M5-09
traces: DR-M23, AC-V3 rows 2 and 3, AC-P4 row 7 (evidence part), KPI-04, KPI-05, KPI-06, KPI-09, DS-LIB-SCALE, DS-Q, LC-U, ML-C8, ML-C22, ADR-0018, ADR-0021, ADR-0036
date: 2026-12-17
---

# AC-V3 rows 2 and 3: organisation and English at scale

Aggregates only: counts, numbers and class names. No title, artist, tag value, path or per-song row. Per-song records stay under `$USN_WORK_DIR/runs/`. Machine-readable summaries: [ac-v3-organisation.json](ac-v3-organisation.json).

## 1. Verdict

| Item | Result |
|---|---|
| KPI-05 F, owner collection (525 songs) | **pass**: every field present in the source tags is surfaced as the tag says (title, artist, language, decade: 525/525; genre: 323/323); no wrong value shown; 0 misses (§3) |
| KPI-05 per-field coverage | title, artist, language, decade 100 %; genre 61.5 % (the other 202 songs carry no genre tag). Q is TH-X (OA-16): reported, not judged |
| Derived fields | none: the product derives no field. Language detection is not part of the product; reported as "not derived", not as a failure (it was not needed here: every song carries a language tag) |
| KPI-04 at DS-LIB-SCALE 5,000, RC-SIM LC-U, 50 lists loaded | **pass F and Q**: SRCH p95 27 ms, NAV p95 20 ms, BG.SRCH 28 ms, BG.NAV 20 ms (F 1.0 s, Q 0.1 s) |
| Group change, collection switch, filter change at 5,000 | each p95 ≤ 20 ms in every run, max 35 ms (§4.2) |
| KPI-04 at 500, RC-SIM LC-U, 50 lists | SRCH, NAV p95 20 ms (no F/Q limit defined at 500 by `usn.response`; below the 5,000 Q limit); BG.NAV has no samples at this size (§5) |
| Rescan with 50 lists present | 6 of 6 runs: every list and its members survive all rescans (225 rescans at 5,000, 674 at 500) |
| KPI-06 suite with 50 lists (RC-DEV) | green at 500 and 5,000; grouping (4 groupings, group jump) and artist filter (alone, with query, with genre) 100 % |
| English suite (KPI-09 en), KPI-06 suite | green on `main` in CI: `CI` run on `621b37e4` (contains `a2278937`, WP-M5-05) and on `a2278937` concluded `success`; `scripts/product-check.sh` runs all of `product/tests` |
| Failures | none counted; one unreproduced harness error (§5) |
| L credits | none given (§6) |

## 2. Stamps (KPI-G42)

| Stamp | Value |
|---|---|
| metrics.md version | 0.17 (on `main`); no procedure statement of KPI-04 or KPI-05 found wrong, `metrics.md` not edited |
| KPI block versions | KPI-04 v1; KPI-05 v1; KPI-06 and KPI-09 = VM-01 suites (not versioned, KPI-G13) |
| Split / gate list | none (generated libraries; full owner corpus) |
| Corpus | owner copy (`USN_CORPUS_DIR`), 525 songs. Against `corpus-v2` (full manifest sha256 `2e906d39…4caa`): all 525 `.txt` unchanged (`txt_sha256` equal); the audio file of 1 song differs (its `audio_sha256`), which does not touch KPI-05 (tags only) |
| RC / LC | RC-SIM `rc-sim/0.2-uncalibrated`, LC-U (KPI-04); RC-DEV (KPI-05, KPI-06) |
| Commit | product and harness `3032207d` (`main` `a2278937` + the harness change of this PR); the runs are on a clean tree |
| Methods | `product/tests/measure_search.py` through the control interface (DR-IF10): phase `kpi05` (new), phase `kpi04` with `--lists 50` (collection switch added), phase `kpi06` with `--lists 50`; evaluation `usn.response`; Rust core release build; Godot 4.7.2 (Compatibility renderer, OpenGL, Mesa 26.3.1); null audio driver |
| Lists | `seed_lists`: 50 lists of 10 songs each (25 collections, 25 evening lists) in the product's own store file before the product starts (WP-M5-01 format) |
| GPU / display | RC-SIM: iGPU `Intel UHD Graphics 630` in every run (the harness fails a run with another device); window 1920×1080 in a nested headless Gamescope at 60 Hz (fps 60.0–60.1). RC-DEV: headless |
| Seeds | library and DS-Q 7; input order and pauses 8, 9, 10 (runs 1–3) |
| Corpus access | read-only through `with-corpus` (M1-R1); KPI-04 and KPI-06 generated libraries |
| Run ids | `j9558-k05b` (KPI-05), `j9558-n-sim-5000`, `j9558-n-sim-500` (KPI-04), `j9558-p-dev-500`, `j9558-p-dev-5000b` (KPI-06) |

## 3. KPI-05 through the product index

Method: the product lists the corpus; its rows give title and artist, and one filter per facet value (artist, language, decade, genre) lists each song under every value it carries (genre and language are comma lists, a song lists under each item). The source is the `.txt` header read by the reference codec (`usn.codec`, raw header where the codec rejects the file). Empty tag = absent. Decade = year // 10 × 10. Surfaced = shown by the product; preserved = shown exactly as the tag says (every item); surplus = a value shown that no tag item gives.

| Field | Source-available | Surfaced | Derived (surfaced without a tag) | Preserved exactly | Surplus values | Coverage (surfaced / 525) |
|---|---|---|---|---|---|---|
| title | 525 | 525 | 0 | 525 | 0 | 100 % |
| artist | 525 | 525 | 0 | 525 | 0 | 100 % |
| language | 525 | 525 | 0 | 525 | 0 | 100 % |
| decade | 525 | 525 | 0 | 525 | 0 | 100 % |
| genre | 323 | 323 | 0 | 323 | 0 | 61.5 % |

- F (100 % preservation): met. Miss classes: none (classes the check knows: absent, case-or-diacritics, other).
- 2 songs have a fatal codec verdict; their header fields are surfaced like the others (raw header read).
- Language accuracy of a derived value: not applicable, the product derives no language.
- Q (TH-X, OA-16): not judged. Offered to the owner: 38.5 % of the songs have no genre, so grouping by genre has an own group for them (the missing value, last).

## 4. KPI-04 at DS-LIB-SCALE, RC-SIM LC-U, 50 lists loaded

Three runs per size, each with a fresh configuration holding the 50 lists; values from the product event log (`ui_presented.t_ms − input_t_ms`), as in [ac-p2-search](ac-p2-search.md) §4. NAV holds in every ten inputs: a collection switch (set, cleared), a grouping (set by artist, genre, language, decade in turn, removed) and an artist filter (set, cleared), plus line and page moves. BG: type, erase and two list moves per requested rescan, every `.txt` touched first so that all songs are read again.

### 4.1 Pooled values

| Size | Quantity | n | p95 ms pooled | p95 per run | max ms | F (1.0 s) | Q (0.1 s) |
|---|---|---|---|---|---|---|---|
| 5,000 | SRCH | 920 | 27 | 27, 23, 27 | 47 | pass | pass |
| 5,000 | NAV | 900 | 20 | 19, 20, 20 | 35 | pass | pass |
| 5,000 | BG.SRCH | 450 | 28 | 28, 27, 28 | | pass | pass |
| 5,000 | BG.NAV | 450 | 20 | 19, 20, 20 | | pass | pass |
| 500 | SRCH | 940 | 20 | 20, 19, 20 | 26 | not defined | not defined |
| 500 | NAV | 900 | 20 | 20, 19, 20 | 33 | not defined | not defined |
| 500 | BG.SRCH | 900 | 20 | 20, 19, 20 | | not defined | not defined |
| 500 | BG.NAV | 0 | | | | | |

Against [ac-p2-search](ac-p2-search.md) (RC-SIM, 5,000, no lists): SRCH 28 → 27 ms, NAV 20 → 20, BG.SRCH 28 → 28, BG.NAV 20 → 20. No regression with 50 lists, groupings, filters and collection switches in NAV.

### 4.2 NAV by operation (input to presentation)

| Size | Operation | n per run | p95 ms per run | max ms |
|---|---|---|---|---|
| 5,000 | collection switch (set and clear) | 60 | 19, 20, 20 | 35 |
| 5,000 | group change (set and remove) | 60 | 19, 20, 20 | 22 |
| 5,000 | artist filter (set and clear) | 60 | 19, 20, 20 | 24 |
| 5,000 | line and page moves | 120 | 19, 20, 20 | 25 |
| 500 | each of the four | 20 | 19–20 | |

### 4.3 Other quantities

| Quantity | 5,000 | 500 |
|---|---|---|
| IMP, initial import with 50 lists | 1.50–1.58 s in 3 runs (F met; Q is TH-X, OA-16, not judged) | 0.16–0.17 s |
| LIST p90 (rescan requested by the harness, diagnostic) | 0.97 s (n = 30) | 0.13 s (n = 30) |
| Product listed the watched file without a request | after 2.2–2.6 s | after 3.9–5.0 s |
| Requested rescan during BG | 1.02–1.24 s (75 per run) | 0.11–0.15 s (219–235 per run) |
| Lists after the rescans | 50 of 50 in every run; a collection shows its 10 songs | the same |
| RC-SIM validity | all 3 runs valid at each size, no rejected run; non-scope CPU ≤ 0.50 % of the host, ≤ 0.21 % of the group (limit 10 %); no violation, ballast share met; no OOM kill | |
| Memory peak of the scope | 0.63–0.97 GB | 0.51–0.53 GB |

## 5. Limits, residual bias, failures catalogued

- Nested headless Gamescope: no monitor, desktop compositor or scan-out in the measured path. "Input" is the product taking a control command, not a controller event (controller operation: KPI-08).
- BG at 500: a rescan lasts 0.11–0.15 s, shorter than the paced NAV inputs of one rescan, so BG.NAV has no sample and BG.SRCH holds the type and erase inputs only. BG is judged at 5,000 (rescans of about 1 s).
- The collections of the run hold 10 songs each; a collection switch to a list of hundreds of songs is not measured. Switching and grouping act on the 5,000 songs of the library and the shown list of at most 5,000 rows is walked page-wise by the UI.
- IMP and BG read freshly written files from the page cache: no cold-cache value.
- RC-SIM is uncalibrated; UHD 630 is not the NUC's iGPU (R-19). Generated libraries use a small vocabulary; one corpus of one owner (R-07).
- Host load by other agent jobs: one RC-SIM KPI-06 attempt at 5,000 with lists was rejected by RC-SIM after about 38 min (non-scope CPU 10.71 % of the host, limit 10 %) and stopped by this job; it counts nothing. KPI-06 at 5,000 is therefore reported from RC-DEV (the correctness result does not depend on the RC) plus the CI reference. The RC-SIM KPI-06 figure of [ac-p2-search](ac-p2-search.md) stays the reference for RC-SIM.
- **Unreproduced harness error**: the first RC-DEV KPI-06 run at 5,000 with 50 lists (`j9558-p-dev-5000`) ended in the grouping/filter check with the product reply `no-focus` to a `navigate` after a `search` (artist filter + query step). The retry (`j9558-p-dev-5000b`) and two standalone repetitions of the grouping/filter check at 5,000 (with and without lists) passed. Cause not established: either a read of the shown list before the search result is in place (harness) or a transient empty list after `search` (product). Not counted as a failure of an acceptance row; no issue filed for lack of a reproducer. The owner of the harness may add a wait for a settled list before the walk.

## 6. Credits and owner judgement

| Level | Evidence | State |
|---|---|---|
| ML-C8 L2 | KPI-05 measured on the corpus through the product index (§3); collection CRUD tests in CI | supported |
| ML-C8 L4 | RC-SIM LC-U values ≥ F with lists, groups, filters and collection switches at DS-LIB-SCALE 5,000 (§4); scope: library operations, no playback | **supported** (cto credits; ML-E4) |
| ML-C8 L5 | needs the owner acceptance OA-16 (ML-E6, M5-C04); KPI-05 Q is TH-X; KPI-04 Q values are met (§4) | not credited |
| ML-C22 L3 for en | English catalogue complete, all UI from catalogues, every screen fits and reads in both locales: [kpi-09-en](kpi-09-en.md); suite green on `main` (CI) | **supported** (cto credits) |
| ML-C22 L5:en | needs the owner acceptance OA-11 (ML-E6, M5-C04) | not credited |

What the owner is asked to judge (M5-C04):

- OA-16: is organisation usable on the own collection: grouping by artist, genre, language, decade; filter by artist; collections and singing-evening lists; is the import time acceptable (§4.3: 1.5 s for 5,000 generated songs in RC-SIM; the corpus import time is in [ac-p2-import](ac-p2-import.md)); is the genre coverage of the own collection (61.5 %, the rest in the missing-value group) enough for the organisation UX (KPI-05 Q, TH-X).
- OA-11: does the English UI read as English on every screen (not only fit).

## 7. Recompute (GOV-RV2)

```
# host, after scripts/dev/with-cargo.sh product/build.sh --release; USN_GODOT = Godot 4.7.x
# W = /var/home/critter/lokal/dev/ultrastar-nova-data/with-corpus
# X = bwrap --dev-bind / / --tmpfs /tmp/.X11-unix --tmpfs /dev/input --die-with-parent --
# M = uv run --project tools --locked python -I product/tests/measure_search.py
W M --run-id NEW_A --set corpus --phase kpi05
W X M --run-id NEW_B --set 5000 --phase kpi04 --bg 300 --lists 50 --rcsim --display gamescope
W X M --run-id NEW_C --set 500  --phase kpi04 --bg 300 --lists 50 --rcsim --display gamescope
W M --run-id NEW_D --set 5000 --phase kpi06 --lists 50
# stored runs: usn.response over $USN_WORK_DIR/runs/ID/kpi04-rN/response.jsonl and response-bg.jsonl
```
