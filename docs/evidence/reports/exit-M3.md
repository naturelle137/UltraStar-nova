---
id: exit-M3
evidence: release-candidate exit report (GOV-V3, GOV-RV3, GOV-RV4, GOV-RG1, GOV-RP2); merge of its PR = plan M3 closed and the gate package handed over; ML-P2 is credited only after the owner gate (GOV-RG2 steps 3–5)
wp: WP-M3-17
traces: GOV-V3, GOV-RV3, GOV-RV4, GOV-RG1, GOV-RG2, GOV-RG3, GOV-RK1, GOV-TD3, GOV-AD2, ML-R1, ML-R3, ML-R8, ML-R9, ML-E4, ML-E5, AC-P2, ML-P2, M3-R5, M3-X1..M3-X4, KPI-G44, DR-REL-R1
date: 2026-12-14
commit: 912a376 (main assessed; every re-measured row, the first build and the CI artefacts are of this commit). Main moved by #701 (preparation failure reasons) before the merge; its effect on the rows is checked in §2 (KPI-03 re-run on the merged tree, gate re-run). The exit PR adds only documents, the KPI-08 job and its guard test
---

# Exit report M3: classic play on the reference platform, release candidate for ML-P2 (ML-V1)

Lyric-free: counts, numbers and run ids only. Thresholds in [metrics.md](../../strategy/metrics.md), level meanings in [maturity-levels.md](../../strategy/maturity-levels.md) §5. Machine-readable values of every row re-measured here: [exit-M3.json](exit-M3.json). Raw runs: `$USN_WORK_DIR/runs/<run id>` (ids in §2).

## 1. Verdict

| Item | Result |
|---|---|
| AC-P2 rows 1–8 and 10 | **pass**, every row at `912a376` (§2). Rows 2–7 were re-measured in RC-SIM LC-1 / LC-U on that commit because later changes touched their paths (M3-R5); row 1 stands on the final product (no later change on its path). Row 9 is the owner's run (ML-E6) and follows |
| GOV-RG1 (a)–(e) | (a) met, (b) met with the credits of §5, (c) met, (d) met; **(e) not met as worded**: no candidate tag exists. The CI build of the same artefact exists (two builds of `912a376`, installed and played on three hosts), but a `v*` tag makes the Artefact workflow publish a GitHub release, which is a CEO act (GOV-RG4, GOV-RG2 (6)). Decision request in §3 and the PR description |
| Release candidate | **declared with the one open item (e)**; it closes with the candidate tag, not with more measurement. ML-P2 is **not** reached and not credited: it needs row 9 and the L5 levels that need ML-E6 |
| M3-X1..X4 | X1: met except the tag part; X2: met (#672, #673); X3: met (§4, §7); X4: with the merge of this PR |
| Defect found by this exit | the KPI-08 job (`product/tests/kpi08.py`) failed 4 of 17 flows on `912a376`: its settings navigation was written before #637 grouped the settings by topic. The product works (screenshot-checked); the job was repaired, 17 of 17 pass on both backends, and a guard test keeps its topic table equal to the settings tests (§6) |
| Not claimed | ML-P2; any L5 that needs ML-E6; device latency (OQ-18, AT-02 only); the real NUC; the real microphone |

## 2. AC-P2 (metrics.md §9), row by row (M3-R5)

Column "Later change" = commits after the measurement of the row's report that touch the code the row exercises (`git log <measured commit>..912a376 -- product/core product/godot`). "Re-measured" = new run at `912a376`, not the old value re-used. RC-SIM = `rc-sim/0.2-uncalibrated` (R-19, R-20): no claim about the reference machine.

| Row | Report, measured commit | Later change on the path | Re-measured at `912a376` | Verdict |
|---|---|---|---|---|
| 1 Playback and sync | [ac-p2-sync](ac-p2-sync.md): TL-K7 on `23b3651`/`3991d2b`, TL-K5 final on `606277a` | since `606277a`: #700, #704, #702 touch only preparation results, readiness, the queue, the song list and the note-span check of `song.rs`; no change to playback, audio clock, capture or display | not needed for the path; TL-K7 Q **re-derived from the raw chunks of the final product** (run `wp-m3-02-k5-598`, build `606277a`, 122 quiet chunks): 30 of 30 songs pass, 12,665 of 12,665 markers matched, offsets −30.1 .. +72.1 ms, 4 late events (all isolated), 95 % upper bound of the late rate 0.072 % (limit 0.5 %), audio↔scoring drift at most 7.2 ms (limit 10), sync song 30 of 30 passes. TL-K5: 10.047 h counted, 0 events | **pass** (TL-K7 Q, TL-K5 Q within AT-02) |
| 2 Live input | [ac-p2-input-scoring](ac-p2-input-scoring.md): `9fb088e` | yes: live score off the frame thread (#631), stream warm-up and lead-in (#678, #682), settings, library | runs `m3x-k` (KPI-01), `m3x-s`, `m3x-r`: TL-K4.S sung RPA 0.9912 [0.9893, 0.9932], synthetic 0.9941 [0.9915, 0.9966]; TL-K3.S p95 \|e\| 23.7 ms (median −8.0 ms, n = 49,490); KPI-01.FB median 41.3 ms, p95 52.1 ms, 200 of 200 matched (Q 100 ms); KPI-01.RTL 42.69 ms, SD 0.00 ms (software path) | **pass** Q |
| 3 Scoring reproducibility | same | same | `m3x-r`: TL-K6.D, 15 recordings × ≥ 10 replays (120 sung replays in valid chunks, none failed or displaced): range 0.00 %, median SD 0.00 %, all replays identical; KPI-10 on 10 of 10 DS-SYN songs with the product binary `usn-scoring` | **pass** Q (headline TL-K6.D; TL-K6.L open, OQ-18) |
| 4 Start time (prepared) | [ac-p2-start](ac-p2-start.md): `0dd25ae` | yes (23 commits) | run `m3x-row4b`: 90 sessions (30 songs × 3), all defined, 3 valid rounds: **median 1.403 s, p90 1.790 s** (F 10 s, Q 5 s); P-warm 1.388 s / 1.761 s; `t_play` validation 20 of 20 within 10 ms (maximum 7.6 ms) | **pass** Q (margin 64 %) |
| 5 Resources | [ac-p2-resources](ac-p2-resources.md): `e8147a6` | yes: frame-cost and glow (#616, #631), preview (#618), models (#619), settings, USDB | run `m3x-tlk8`: all 30 songs played whole (6,637 s), 10 of 10 chunks valid; `memory.peak` 1.566 GB = 1.46 GiB of 12 GiB (12.2 %; Q limit 10.2 GiB), 0 OOM kills, 0 xruns; product CPU 25.8 / 31.2 / 48.7 % (min / median / max of one CPU); iGPU render engine 41 – 43 % busy, 59.8 – 60.0 fps; footprint 886 MB before packaging | **pass** F and Q (RAM) |
| 6 Import at corpus scale | [ac-p2-import](ac-p2-import.md): `4b416b8` | yes (23 commits incl. #700, #702 in the scan path) | run `m3x-imp` (LC-U, 15 of 15 runs valid): KPI-02 522 of 525 playable, 3 of 3 failures catalogued (`RC-TXT-NOTE-ORDER` 2, `RC-SCR-DURATION-LONGER` 1), 523 of 523 listed songs played with first line shown, 0 xruns; KPI-03 3 of 3 suite cases, corpus part 0 verdict differences against the reference scanner, duplicates and missing files as expected, 0 corpus files changed (after #701, which changed the preparation failure path and the KPI-03 tests, the KPI-03 suite was run again in RC-SIM LC-U on the merged tree `598dfd4`: run `m3x-kpi03b`, valid, 11 of 11 pass); KPI-04.IMP 525 songs in 0.59 s (3 runs 0.30 s at the library level), rescan 0.18 s, restart 0.21 s; TL-K8 peak 3.45 GiB (28.8 % of 12 GiB), 0 OOM kills | **pass** |
| 7 Search at scale | [ac-p2-search](ac-p2-search.md): `d2929b2` | yes (songlist, UI, preview, settings) | runs `m3x-a`, `m3x-b`, `m3x-c` (LC-U, all valid, host non-scope 0.3 – 0.7 %): KPI-06 green on 5,000 entries and on the corpus (every deterministic class 100 %; fuzzy reported); KPI-04 at 5,000, 3 repetitions: SRCH p95 24 ms, NAV p95 20 ms, BG.SRCH 23 ms, BG.NAV 20 ms (Q 100 ms), list p90 0.70 s; rendering on the iGPU in every run | **pass** Q |
| 8 Controller, i18n de, install | [kpi-08-gamescope](kpi-08-gamescope.md): `ece2be5`; [kpi-14](kpi-14.md): `b416451` | yes: settings by topic (#637), glibc 2.39 build (#666), loader message (#667), install fix (#665) | KPI-08 job at `912a376`: **17 of 17** flows on nested Wayland and on headless (after the repair of §6; 13 of 17 before). KPI-14 on two CI builds of `912a376`: **pass** on Bazzite 45 (glibc 2.44), Ubuntu 24.04.5 (glibc 2.39; failed at `b416451`, fixed by #666) and Ubuntu 26.04.1 (glibc 2.43); both builds pass, install 1.7 – 8.9 s, start 0.3 – 0.6 s, play the sync song 9.8 – 10.2 s, no finding. KPI-09 (de) and KPI-15 suites: `scripts/check.sh` §6 | **pass** |
| 9 Owner acceptance | [gate package](../../gate/ml-p2/README.md) (#672), [decision bundle](../../planning/owner-bundle-03.md) §5 (#673) | — | not an agent row; follows (GOV-RG2 steps 3–5, §9) | open, by design |
| 10 RC-SIM-STRESS | [ac-p2-sync](ac-p2-sync.md) §4.1, §4.2 | audio path unchanged since the lead-in (#682) | triggered (events were observed in a TL-K5 zero-event run, metrics.md §2.1). TL-K5 under stress after the lead-in: 0 events in 72 starts (builds `c28e251` / `76b1d63`, product audio code identical to `606277a`). TL-K2.P under stress at `912a376`, run `m3x-row10` (f_core 0.4, quota 160 %, ballast share 0.60 in the run record; 60 sessions = 30 songs × 1 repetition, both runs valid, host non-scope 0.3 – 0.7 %): **median 1.655 s, p90 2.071 s** (F 10 s, and inside Q 5 s); P-warm 1.627 s / 2.032 s; `t_play` validation 20 of 20 within 10 ms | **pass** (F holds for TL-K5 and TL-K2.P) |

Run ids at `912a376`: `m3x-row4b`, `m3x-k`, `m3x-s`, `m3x-r`, `m3x-tlk8`, `m3x-a`, `m3x-b`, `m3x-c`, `m3x-imp`, `m3x-row10`. The stress variant of `m3x-row10` is the `usn-syncrun --stress` rule (`f_core` × 0.8, [ac-p2-sync](ac-p2-sync.md) §5) applied to the TOML config of `usn.rcsim` through a `sitecustomize` outside the repository, because `tlk2_product.py` has no stress switch; the effective config of the run is `runs/m3x-row10-validate-*/config.json`. Method and commands: the "Recompute" or "Reproduce" section of each row's report, with the data-set and harness it names; no threshold, method or split changed.

Differences against the earlier reports, for the reviewer: row 4 median 1.344 → 1.403 s and p90 1.717 → 1.790 s (the 40 ms lead-in, #682; same machine, release build); row 5 peak 1.59 → 1.46 GiB; row 2 KPI-01.FB p95 57.6 → 52.1 ms; row 7 SRCH p95 28 → 24 ms. None crosses a threshold.

Limits that travel with the rows: AT-02 software audio path only (no device latency, OQ-18); RC-SIM uncalibrated (R-19, R-20); one dev PC shared with other jobs (hygiene rule of metrics.md §2.2 applied: invalid chunks are not counted, listed in the run records); display: the dev session had an active output, the product ran in nested Gamescope with the headless backend (deviation as in ac-p2-sync §2); synthetic voices only for rows 2 and 3 (R-35).

## 3. GOV-RG1 (a)–(e)

| Cond. | Check | Result |
|---|---|---|
| (a) every AC row except the ML-E6 row passes in RC-SIM | §2: rows 1–8 and 10 | met. Row 8 is CI plus nested Gamescope by definition (AC-P2 table) |
| (b) required levels credited except those needing ML-E6 | §5: ML-C1 L5[P2], ML-C2/C3 L4, ML-C4 L3:full → L4, ML-C5 L4, ML-C6 L4:classic, ML-C7 L4, ML-C17 L3, ML-C18 L4, ML-C19 L3, ML-C21 L3 proposed; ML-C22 and ML-C23 as before | met with this PR. The L5 levels of ML-C2, 3, 4, 7, 17, 18, 21, 22 need ML-E6 and wait for row 9 |
| (c) no open `severity: blocker` / `critical` issue | `gh issue list --state open --label "severity: blocker"` and `"severity: critical"`: 0 and 0 at 2026-12-14. Open issues: #589 (bug, prepared-song quality, outside the cut, M3-R4), #699 (bug, low severity, readiness reasons), #691 (WP-M4-01), #695 (WP-M4 plan), this one | met |
| (d) no credit flagged under an outdated RC-SIM version (KPI-G44) | every L4/L5 evidence of this exit is `rc-sim/0.2-uncalibrated`, the current profile (in each run record); before this PR no L4 or L5 existed | met: none flagged |
| (e) CI build from a candidate tag (DR-REL-R1) | no tag exists (`git tag`: evidence tags only). Workflow Artefact, `workflow_dispatch`, runs [49224814769](https://github.com/naturelle137/UltraStar-nova/actions/runs/49224814769) and [49230532351](https://github.com/naturelle137/UltraStar-nova/actions/runs/49230532351) on `912a376`: tarball job green on `ubuntu-24.04` (glibc 2.39 check, install smoke), artefact 198.5 MB, the two builds differ in checksum as documented in kpi-14 §4 and both pass KPI-14. The release job ran in neither (it needs a tag or `draft`) | **open**: see decision request |

Decision request (GOV-ES3, CEO class: publishing is irreversible): "A tag `v0.1.0-rc.1` triggers the workflow's release job, which publishes a public GitHub release of the artefact. May the cto push such a tag before the owner gate?" Recommendation: **no tag now**; keep the dispatch build as the candidate artefact (it is what the gate package carries, #672), and push `v0.1.0` only after the CEO go (GOV-RG2 (6)); (e) is then read as "the same workflow builds the same artefact", and the first tag build is the release build itself. Alternative: first change the release job so that a tag with a `-rc` suffix publishes a draft or pre-release (a workflow edit, cto), then push the candidate tag. Reversible default taken here: no tag. Nothing else waits for it.

## 4. Exit conditions (milestone-03.md §2)

| ID | State | Evidence / carry-over |
|---|---|---|
| M3-X1 | met except the tag part of (e) | §2, §3 |
| M3-X2 | met | gate package [docs/gate/ml-p2](../../gate/ml-p2/README.md) with checklist and install guide ([#672](https://github.com/naturelle137/UltraStar-nova/issues/672), PR #679); decision bundle in plain German [owner-bundle-03](../../planning/owner-bundle-03.md) §5 ([#673](https://github.com/naturelle137/UltraStar-nova/issues/673), PR #685); §5.1 numbers of the bundle are updated to this report in this PR (GOV-RV4: complete, drafted, notices below) |
| M3-X3 | met | all 17 WPs WP-M3-01..17 are merged or this PR and their issues are closed; the two P2 WPs (WP-M3-12 RC-SIM-CAL package, WP-M3-13 TD-004) are merged as well, so **no P1/P2 WP is carried over**. Carried to M4 by plan: M3-C03..C06 ([milestone-04](../../planning/milestone-04.md): AT-03 device evidence, DR-M02/M03, DR-M04 L2, lead-vocal isolation). Outside the cut and still open: #589 (prepared-song quality; M3-R4), #699 (low severity, readiness reasons). Registers, TD rows and ADR triggers: §7 |
| M3-X4 | with the merge | this report; PR scope `exit` + `release candidate` (GOV-RV3, GOV-RV4); the owner gate follows and holds no other work (§9, GOV-RG3) |

GOV-RV4 items: gate package complete (VM-06: checklist, install guide, songs, CI build; the builder `scripts/gate-package.sh --run RUN_ID` takes the dispatch artefact); decision bundle drafted (KPI-G31 Q confirmation, latency status OQ-19, desktop-mode fallback ML-A9, recommendation "no release; continue other work"); third-party notices and SBOM (DR-REL-R3, WP-M3-14: part of the artefact, `docs/legal/third-party.md`; R-36 and R-38 stay open for the public-build decision, OB-03.4); public-release preconditions (DR-REL-R2) are not touched: GitHub Releases only (ADR-0037).

## 5. Credits; batch check (ML-R1, ML-R3, GOV-RV3)

Credit = merge of this PR after the independent review (ML-R8). Levels are cumulative. L5 needs ML-E6 for every capability below except ML-C1 (E6 optional) and is not proposed except there.

| Capability | Credit | L2 / L4 evidence | L3 evidence (product, CI) | Technology record |
|---|---|---|---|---|
| ML-C1 | L3 → **L5[P2]** (L4 and L5 together) | L4: TL-K7 and TL-K5 ≥ F under playback, recording and UI load and TL-K8 (§2 rows 1, 5). L5: TL-K5 Q 10.047 h, TL-K7 Q 30 of 30 (§2 row 1). ML-D23: ML-C18 L2 holds | L3 holds | ADR-0028 |
| ML-C2 | L3 → **L4** | TL-K4.S F with playback running, KPI-01 (§2 row 2); ML-D23 | L3 holds | ADR-0031 |
| ML-C3 | L3:classic → **L4:classic** | TL-K6.D ≥ F with playback and recording (0.00 %), KPI-10 F (§2 row 3). L5 also needs ML-C18 L5 (ML-D24) and the owner | L3 holds | ADR-0034 |
| ML-C4 | L3:loop → **L3:full**, then **L4** | L3:full: persisted highscores, pause and abort in the product: KPI-08 flows `highscores`, `pause`, `abort`, `result` (17 of 17), `product/tests/test_gameflow.py`, `test_highscores`. L4: TL-K2.P ≥ F (1.403 s / 1.790 s), TL-K8 (§2 rows 4, 5) | ML-D08 holds | none (own code) |
| ML-C5 | L3 → **L4** | KPI-02 F in RC-SIM, full-corpus import within budget, TL-K8 F (§2 row 6) | L3 holds | ADR-0030 |
| ML-C6 | L3:classic → **L4:classic** | KPI-03 suite and corpus part, corpus-scale import and rescan within budget, KPI-04 ≥ F (§2 rows 6, 7) | L3 holds | ADR-0036 |
| ML-C7 | L2 → **L3 and L4** | L4: KPI-04 SRCH, NAV ≥ F at 5,000 and corpus scale in RC-SIM LC-U, KPI-06 green (§2 row 7). L5 needs the owner | L3: search, filter, list controlled by the controller: KPI-08 flows `search`, `filter`, `library` (17 of 17); ML-D10 (ML-C6 L3:classic) holds | ADR-0036 |
| ML-C17 | L0 → **L3** | L1: game full-screen in nested Gamescope with controller input. L2: every flow controller-operable by a scripted checklist (KPI-08, 17 of 17, both backends). L4 is n/a | L3: input mapping, full-screen, launch entry (`install.sh` desktop file, [install](../../development/install.md)), CI input-mapping tests (`test_controller.py`, `test_kpi08_topics.py`); ML-D25 (ML-C4 L3:loop, ML-C7 L3) holds. L5 is the owner's session in gaming mode | none (own code) |
| ML-C18 | L2 → **L3 and L4** | L3: device selection and latency-offset calibration in the product (`test_devices.py`, `test_calibration.py`; KPI-08 flows `devices`, `calibration`). L4: TL-K5 ≥ F under load (0 events in 10.047 h LC-1 and 72 starts under RC-SIM-STRESS, AT-02). L5 needs real-device latency: not proposed (OQ-18, AT-03) | — | ADR-0028 |
| ML-C19 | L2 → **L3** | every record of the re-measurements carries the profile version, written by `usn-rcsim` ([ac-p2-resources](ac-p2-resources.md) §9) | — | ADR-0018 |
| ML-C21 | L1 → **L2 and L3** | L2: reproducible install procedure ([install](../../development/install.md), `install.sh`); smoke run on a non-Bazzite Linux (Ubuntu 24.04 and 26.04, §2 row 8); SYS-27 review check: OS-specific code sits behind `usn-core/src/platform`, enforced by the source scan `product/tests/tests/contract.rs` (in the gate). L3: CI produces an installable artefact (two builds of `912a376`, installed and played from the download) | — | ADR-0037, ADR-0038 |
| ML-C22 | L3:de (unchanged) | KPI-09 suite green in the gate | — | ADR-0028 |
| ML-C23 | L2 (unchanged) | frozen gate list `gate-c/v1` used by rows 1–5 | — | — |

ML-C21 L4 (footprint within the storage budget): the footprint is reported (artefact 198.5 MB, installed 824.5 MB, about 1.65 GB with one previous version; [kpi-14](kpi-14.md) §4), but the storage budget Q is TH-X (CEO, once the NUC storage is known): **not proposed**.

Required for ML-P2 and still open: L5[P2] of ML-C2, ML-C3 (also ML-D24), ML-C4, ML-C7, ML-C17, ML-C18 (real latency), ML-C21, ML-C22:de. All need row 9 (ML-E6).

### 5.1 Batch check of L1 / L2 / L3 credits since the M2 exit

| Credit | Evidence | Batch check |
|---|---|---|
| ML-C7 L1, L2 | [ac-p2-search](ac-p2-search.md) | holds: KPI-06 green and KPI-04 ≥ F re-run at `912a376` (§2 row 7) |
| ML-C19 L2 | rc-sim reports | holds: profile 0.2, used by every run here |
| ML-C11, ML-C12, ML-C13, ML-C14, ML-C15 | M4 lane | not touched by M3; ML-C11 L2 stays rejected (ADR-0035) |
| ML-C1..C6, ML-C22 L3 (exit-M2) | exit-M2 §4 | hold: no F threshold, method or split changed; their L2 evidence is superseded by the Q evidence above |

Credits lost (ML-R3): none. A regression that the exit found: row 8's KPI-08 job, not a credit (no level rested on it before this PR). KPI-G44 flagged credits: none.

## 6. Verification run of this exit (QA)

| Check | Result |
|---|---|
| Build | `scripts/dev/with-cargo.sh product/build.sh --release` at `912a376`: OK (release library, FFmpeg libraries, bundled preparation environment, models present) |
| `scripts/check.sh` on the merged tree `598dfd4` (main `3fcb917` plus this PR) | `check.sh: OK`: tools 3,485 tests, 87 further tests, product 267 tests (headless Godot, KPI-09 `test_catalogue.py` and `test_settings.py`, KPI-15 `test_kpi15.py`, `test_kpi08_topics.py`), Rust workspace tests, `contract.rs` platform scan; 0 failures in the whole log (the first run on `912a376` was `OK` as well: product 259 tests) |
| Measured runs | §2, all through `usn-rcsim` on the host with the owner corpus wrapper (`with-corpus`), host lock held per chunk, never `distrobox enter` (ADR-0021). The dev PC was shared with other jobs (load 3 – 16): invalid chunks were repeated; where a chunk set ended short (row 3: 6 – 9 of 10 replays per recording at the time budget) the run was resumed to completion |
| Defect: KPI-08 job stale | `product/tests/kpi08.py` at `912a376`: 13 of 17 on both backends; `library`, `settings`, `calibration`, `devices` "focus never reaches folder / locale / calibration / microphone". Cause: #637 grouped the settings rows by topic (topic list, A opens the column, B leaves it) and the job still walked one flat list. The product screen is correct and reachable by the controller ([topic list with the opened column Songs, as the repaired job drives it](../../pr-artifacts/674-exit-m3/settings-topics-1920.png)). Not a product defect, so no `bug` issue: fixed here (`Game.focus_row`, `choose_row`, `leave_settings`; topic table); result 17 of 17 on nested Wayland and headless. Why it escaped: the job needs uinput and Gamescope and is not part of CI; #637 updated the probe-based tests only |
| Added test | `product/tests/test_kpi08_topics.py`: the job's topic table equals `test_settings.TOPICS` and covers every row it uses. It failed at once on a stale copy (#643 and #658 had added the rows `online-lyrics` and `usdb-account`), now green |
| Screenshots | the settings topic list with an open column at 1920 × 1080 (headless KPI-08 run) is in [pr-artifacts/674-exit-m3](../../pr-artifacts/674-exit-m3/settings-topics-1920.png); the stills of the other flows stay in the job output. Web screenshots at 1440 and 390 px do not apply: the product is a Godot game, not a web page; windows below 1280 px are not a product target |
| Limits | synthetic songs and voices (rows 2, 3), controller events injected through uinput, no NUC, no gaming mode, no physical microphone, AT-02 audio path |

## 7. Registers, decisions, debt (GOV-RK1, GOV-TD3, GOV-AD2)

### 7.1 Risks (rows stay as registered; the cto reviews at this PR)

| Risk | Assessment at the ML-P2 candidate |
|---|---|
| R-15 (review at ML-P1/ML-P2 exit) | guard rails hold: song model apart from the disk format, classic scoring baseline, F3 track ran in M2 and M4 |
| R-17 | the exit re-measured rows 2–7 instead of re-using older evidence; credits name their commit |
| R-18, R-28 | partly retired by evidence: nested Gamescope controller operation 17 of 17 on the dev PC; gaming-mode start and a real display remain the owner's OA-02/OA-03. R-28: the KPI-08 job is outside CI; the guard test narrows the gap |
| R-19, R-20 | open, unchanged: RC-SIM is uncalibrated; the margins are large (row 4 64 %, row 5 RAM 12 % of limit) |
| R-23 | the owner gate is one bundle (#673), no other owner task blocks |
| R-25 | no scope escape seen in the runs; every record valid or discarded |
| R-30 | this PR edits maturity-levels.md §4, §7.1 and the plan files; base merged before the final push |
| R-35 | synthetic voice in rows 2 and 3; OA-08..OA-10 at the gate cover real singing |
| R-36, R-38 | open, due before the first public build: OB-03.4 in the bundle |
| R-01, R-02, R-37 | media guard green; no new weights since ADR-0033; no downloader path |
| others | no trigger observed |

### 7.2 Open questions

| OQ | State |
|---|---|
| OQ-10 | Q confirmation is part of the bundle (§5.3 there) |
| OQ-18 | not answered: no electrical loopback; AT-02 fallback marked wherever a latency value is used; bundle §5.4 |
| OQ-19 | in the bundle (default: measured, judged by feel in OA-05/OA-06) |
| OQ-13, OQ-14, OQ-16, OQ-20 | M4 lane; not due |

### 7.3 Technical debt

TD-001, TD-002, TD-004 closed. TD-003 (codec and scoring rules twice, R-27): open, trigger not fired; the conformance suites ran in the gate. No row fired and is unscheduled.

### 7.4 ADR revisit triggers

| ADR | Result |
|---|---|
| 0029 | glow cost on the iGPU: measured in RC-SIM (render engine 41 – 43 % busy, 59.8 – 60.0 fps over 30 songs); the reference NUC itself stays with the owner (OA-02) |
| 0037 | no further channel decided; Flatpak/Flathub trigger not fired |
| 0038 | R-38 patent review before the first distribution: not fired yet, due with OB-03.4 |
| 0018 | RC-SIM-CAL package delivered (WP-M3-12); calibration on the real NUC is optional (OA-19) |
| 0028, 0030, 0031, 0034, 0036 | not fired: no real-singing contradiction, no uncatalogued KPI-02 failure |
| others | no trigger observed |

## 8. Critical path (SR-U1)

| Topic | Assessment |
|---|---|
| ML-P2 | the chain ML-C1 → ML-C18 → ML-C3 held; the late items were TL-K5 stream-start events (#647, #671: three fixes before 0 events over 10 h), TL-K7 isolated late frames (#648, E41) and scoring reproducibility (#625). What remains is only the owner: row 9, real latency (OQ-18, ML-D24), gaming-mode start |
| Process | measured rows went stale within two days because the plan kept merging product changes after the measurements; the exit re-measured six rows (about 9 h of RC-SIM on a shared host). A re-measure queue per row after the last product merge of a milestone would shorten the next exit |
| ML-P3 `[HYPOTHESIS]` | unchanged: transcription and alignment quality (M4) |

## 9. Feedback loop and next inputs

| Item | Content |
|---|---|
| Updates in this PR (GOV-FB2) | maturity-levels.md §4 and §7.1; milestone-03.md and planning/README.md state; owner-bundle-03.md §5.1; `kpi08.py` and its guard test |
| Owner gate (GOV-RG2 steps 3–5), follows and holds no other work (GOV-RG3) | (2) cto sends the bundle as decision issue plus escalation; checklist via `hq send-file`; (3) the owner runs the OA items on the NUC with the package of #672 (about 1 – 2 h); (4) a qa job commits the filled checklist as the lyric-free ML-E6 record and files findings with severity; (5) a failed required item is fixed and only it is re-gated, or the CEO records a deviation (KPI-G31); (6) after the CEO go: release job, CHANGELOG, tag, notices (§3 decision request) |
| For the cto (GOV-FB3, not edited here) | decision request of §3 (candidate tag); send the gate bundle |
| Owner input | nothing blocks an agent. The session on the NUC blocks only the release |
