---
id: exit-M2
evidence: milestone exit report (GOV-V3, GOV-RP2, GOV-RV3); merge of its PR = ML-P1 reached and plan M2 closed
wp: WP-M2-48
traces: GOV-V3, GOV-RV3, GOV-RP2, GOV-RK1, GOV-TD3, GOV-AD2, ML-R1, ML-R3, ML-R8, ML-R9, AC-P1, ML-P1, M2-X1..M2-X4, DR-N29, ADR-0036
date: 2026-12-10
commit: cafa65d (main assessed and measured; later main commit 752eda0 changes only the stem files of song preparation)
---

# Exit report M2: classic play loop on the dev PC (ML-P1)

Lyric-free. Thresholds and values are read in [metrics.md](../../strategy/metrics.md) (version 0.14); level meanings in [maturity-levels.md](../../strategy/maturity-levels.md) §5.

## 1. Verdict

| Item | Result |
|---|---|
| AC-P1 rows 1–7 | pass (§2); limits of rows 2, 3, 4, 5 in §2 and §5 |
| ML-P1 | **reached** with the merge of the exit PR (ML-R9): levels in §4 |
| M2-X1..X4 | X1..X3 met (§3); X4 is met by the merge after GOV-RV3 and the CEO notice of the exit job |
| Live microphone | evidence is from the agent host with a synthetic voice. The owner's test with the real microphone is **pending** (CEO answer 2026-12-10 to HQ escalation E38: do not wait; a bug is opened if it fails). AC-P1 asks for no owner test at ML-P1 (ML-R7) |
| Defect found by this exit | result screen at `cafa65d`: the large score covers its "Punkte" caption (§5). It does not change a score or an AC-P1 row |
| Not claimed | ML-P2 / AC-P2; ML-T2; any L4 or L5; the reference platform |

## 2. AC-P1 (metrics.md §9)

| Row | Check | Result | Evidence |
|---|---|---|---|
| 1 | KPI-02 F on the corpus | pass: 522 of 525 playable, 3 catalogued source defects, 0 uncatalogued; re-run at `cafa65d` (run `job8338-kpi02`) with the same three songs as before | [kpi-02-product](kpi-02-product.md) (method), §5.1 |
| 2 | TL-K7 F; TL-K5 F on DS-GATE-C | pass at `cafa65d`, RC-DEV: TL-K5 0 events in 2.44 h; TL-K7 all markers inside the window and drift inside F on the quiet-host runs | §5.2; [product-audio-sync](product-audio-sync.md) (method) |
| 3 | TL-K4.S F; TL-K3.S and KPI-01 measured | pass: TL-K4.S on DS-SYN and DS-REC-R v1; TL-K3.S and KPI-01 reported | [native-mpm](native-mpm.md) §2, §3 (product `641e0ae`); [product-audio-sync](product-audio-sync.md) §6 (KPI-01.RTL) |
| 4 | TL-K6 F (.D); KPI-10 F; baseline report | pass with scoring rules v1: TL-K6.D on RC-DEV and RC-SIM; KPI-10 with the product binary. TL-K6.L not measured (OQ-18) | [scoring-rules-v1](scoring-rules-v1.md) §9, §10; baseline [scoring-baseline-classic](scoring-baseline-classic.md) |
| 5 | KPI-15, KPI-03 suites green; TL-K2.P F | pass | `scripts/check.sh` (§5); KPI-03 corpus part re-run §5.1; TL-K2.P §5.3 |
| 6 | KPI-09 suite green (de) | pass | `product/tests/test_catalogue.py`, `test_headless.py`, `test_settings.py` in `scripts/check.sh` and CI job `product` |
| 7 | User-flow demo and CI end-to-end test | pass: list, sing, result with points, next song, three times; the live score on screen is above zero and not above the result | demo §5.4; `product/tests/test_gameflow.py::test_controller_only` (CI job `product`), shown to fail with a silent microphone (0 points) |

## 3. Exit conditions (milestone-02.md §2)

| ID | State | Evidence / carry-over |
|---|---|---|
| M2-X1 | met with the merge | §2; credits §4 |
| M2-X2 | met | every P0 WP is merged (WP-M2-34: MS1 and MS4 merged, the MS2 and MS3 quality strands stopped under M2-RP8, a recorded re-plan; #517 closed). Carried over: WP-M2-47 (P1, [#572](https://github.com/naturelle137/UltraStar-nova/issues/572), not exit-gating: stem mix, ML-P2 and later scope; its job was running at this exit) |
| M2-X3 | met | §7 |
| M2-X4 | with merge | this report; exit PR scope `exit`; GOV-RV3 review; CEO notice in the exit job result |

## 4. Credits; batch check (ML-R1, ML-R3, GOV-RV3)

### 4.1 Levels required by ML-P1

All are L0 or L1 before this PR (ML-C23: L2). Credit = merge of this PR after the independent review (GOV-V1, GOV-V2).

| Capability | Credit | L2 evidence | L3 evidence (product flow, CI) | Technology record (ML-E7) |
|---|---|---|---|---|
| ML-C1 | L1 → L3 | TL-K5, TL-K7 over whole gate songs (§5.2) | game flow (§5.4); CI timeline test `test_headless.py::test_sync_song_plays_end_to_end_and_tl_k7_first_value` | ADR-0028 |
| ML-C2 | L1 → L3 | TL-K4.S, KPI-01 ([native-mpm](native-mpm.md)) | live feedback in game; device selection (`test_devices.py`); CI test with an injected recording (`test_headless.py`) | ADR-0031 |
| ML-C3 | L1 → L3:classic | TL-K6.D, KPI-10 under rules v1; score order perfect > deviating > poor ([scoring-rules-v1](scoring-rules-v1.md) §4); baseline report. ML-D07 holds | points and result in game; `test_scoring.py`, `test_gameflow.py` | ADR-0034 |
| ML-C4 | L0 → L3:loop | L1: demo §5.4. L2: TL-K2.P (§5.3), scripted UI test without dead ends (`test_kpi15.py`) | flow with German strings; CI UI tests. ML-D08 holds with this table | none (own code) |
| ML-C5 | L1 → L3 | KPI-02 (§5.1), variant catalogue [ml-f4-coverage-v1](ml-f4-coverage-v1.md) §3, decoder admission ([register](../../legal/third-party.md)) | import through the library; invalid songs listed with reason (`test_songlist.py`, `test_readiness.py`) | ADR-0030 |
| ML-C6 | L0 → L3:classic | L1: folder scan (§5.1, §5.4). L2: KPI-03 suite (`test_library_faults.py`) and corpus part (§5.1) | persistent library, incremental rescan (`test_songlist.py`, `test_library_faults.py`) | [ADR-0036](../../decisions/0036-library-storage.md) (written here; DR-TE14 had no record) |
| ML-C18 | L0 → L2 | L1: concurrent playback and capture, loopback latency (KPI-01.RTL). L2: TL-K5 (§5.2); compensation concept = calibration offset on the Settings screen (`test_calibration.py`, [config-files](../../development/config-files.md) §2) | not required | ADR-0028 |
| ML-C22 | L1 → L3:de | KPI-09 suite | all UI from catalogues; language selectable (`test_settings.py`). Scores are shown without digit grouping in every locale | ADR-0028 |

ML-C23 L2 (≥ L1 required) is unchanged.

Limits that travel with these credits: AT-02 only (OQ-18: no device latency, no TL-K6.L); synthetic voice (R-35); headless display (no scan-out).

### 4.2 Batch check of L1/L3 credits since the M1 exit

| Credit | PR | Batch check |
|---|---|---|
| ML-C14 L1 | #469 | [st3r-l1](st3r-l1.md): holds; scope of L2+ stays with OQ-13 |
| ML-C15 L1 | #460 | [st4-l1](st4-l1.md): holds; debt TD-004 open |

Credits lost (ML-R3): none. KPI-G44 flagged credits: none (no L4/L5 credit).

Evidence measured before later product changes (checked for ML-R3; no method, threshold or split change, no regression seen): native-mpm (`641e0ae`; later capture changes of #565 are covered by `test_live_score.py` on the host and `test_headless.py` in CI), scoring-rules-v1 product (`81cfb26`), KPI-01 (`b169fb9`).

## 5. Verification run of this exit (QA)

| Check | Result |
|---|---|
| `scripts/check.sh` on the dev PC | `OK` on this branch (152 headless product tests passed). It runs the extended end-to-end test |
| Product build measured in §5.1–5.3 | release library of `cafa65d` (`product/build.sh --release` steps: cargo in `usn-dev`, Godot 4.7.2 import on the host; the bundled preparation environment was not built, because its step needs `uv` inside `usn-dev`; preparation is not part of any measured row) |
| Defect | result screen at `cafa65d`: the 132 px score is drawn over the "Punkte" caption (`product/godot/ui/result_view.gd`), seen at 1440×900 and 1920×1080: [result](../../pr-artifacts/573-exit-m2/3-result-1440.png). Filed as [#580](https://github.com/naturelle137/UltraStar-nova/issues/580) |
| Screenshots | [song list](../../pr-artifacts/573-exit-m2/1-song-list-1440.png), [singing](../../pr-artifacts/573-exit-m2/2-singing-1440.png), [result](../../pr-artifacts/573-exit-m2/3-result-1440.png), [next song](../../pr-artifacts/573-exit-m2/4-next-song-1440.png); `-390` variants beside them. At 390 px wide the small texts are not readable; no product target requires that width |
| Limits | synthetic songs and injected voice in demo and CI; no physical microphone; controller events injected; no Gamescope session on a physical display; no NUC |

### 5.1 KPI-02 and corpus part of KPI-03 at `cafa65d` (run `job8338-kpi02`)

| Quantity | Value |
|---|---|
| Manifest songs / listed valid / played, first line shown, window completed | 525 / 523 / 523 |
| KPI-02 playable | 522 / 525; `RC-TXT-NOTE-ORDER` 2, `RC-SCR-DURATION-LONGER` 1 |
| Duplicates, missing files, restart and rescan | match the oracle; rows identical; 0 verdict differences against `usn.libindex`; 0 error lines |
| Method | as [kpi-02-product](kpi-02-product.md) §2 (`product/tests/corpus_smoke.py`, null audio, 8 processes, corpus manifest v2, 0 files changed) |

### 5.2 TL-K5 and TL-K7 at `cafa65d`

Per-pass numbers: [exit-M2-sync.json](exit-M2-sync.json). Method as [product-audio-sync](product-audio-sync.md) §3 (`usn-productrun`, one gate song and the DS-FIX sync song per run, AT-02, nested headless gamescope 1920×1080, realtime recorders, host lock, non-run CPU in 5 s samples), 2026-12-10 00:48–05:27.

| Quantity | Value |
|---|---|
| Runs / busy (mean non-run CPU > 10 %) | 39 / 9 (means 0.37..58.87 %) |
| **TL-K5** counted gate passes / songs / exposure | 39 / 30 / 2.440 h (busy passes 9 count, §2.2 (a)); none excluded; all recorders realtime |
| TL-K5 events (3 sources) / rate / exact 95 % upper bound | 0 / 0 per hour / 1.51 per hour (one-sided 1.23): **pass** F. The exposure shows the rate, not a bound below F |
| Sync song | 39 passes, 0.101 h, 0 events |
| **TL-K7** counted passes (not busy; one per gate song) | 30 gate songs, 30 sync-song passes |
| TL-K7 display markers measured / expected, offset range | gate 12665 / 12665, -20.6..+73.5 ms; sync 300 / 300, -5.8..+25.7 ms; every event inside the F window: **pass** |
| TL-K7 audio↔scoring drift, maximum | gate 9.9 ms; sync 0.01 ms: **pass** F (Q not judged; the display offsets exceed the Q window) |
| Busy passes (not counted for TL-K7, shown) | all 39 gate passes: 17755 / 17755 markers, drift at most 12.8 ms; one busy pass of song `9725fec8` had an offset of +109 ms, outside the window (non-run CPU 14.9 % mean, 96 % peak); the same song passes on a quiet run (maximum +33.9 ms) |
| Not run | KPI-01 (valid evidence on `main`, row 3), RC-SIM-STRESS (RC-DEV only) |

### 5.3 TL-K2.P at `cafa65d`

| Quantity | Value |
|---|---|
| Run | `job8338-tlk2-q2`, host non-run CPU mean 5.21 % (peak 5 s 13.59 %): not busy |
| Sessions / defined | 90 / 90 (30 gate songs × 3), page cache evicted |
| **TL-K2.P** median / p90 | 0.733 s / 0.917 s: **pass** F |
| P-warm median / p90 (diagnostic) | 0.717 s / 0.900 s |
| `t_play` validation at AT-02 | 20 sessions, within the 10 ms tolerance |
| Method | `product/tests/tlk2_product.py --reps 3 --validate 20 --display gamescope`, as [tl-k2-product](tl-k2-product.md) §2; headless compositor (D1 there) |
| Discarded | run `job8338-tlk2` (same code, other jobs loading the host, non-run CPU not recorded): median 0.850 s, p90 1.230 s, not counted |

### 5.4 User-flow demo (ML-E1)

| Item | Content |
|---|---|
| Command | `uv run --project tools python product/tests/demo_mlp1.py --res 1440x900` (also 390x844, 1920x1080); needs gamescope and a built product |
| Inputs | three fixture songs of `test_gameflow.make_library` (synthetic, no corpus content) and their rendered perfect performance as the microphone; `song.txt` hashes in `summary.json` |
| Flow | German UI, controller events only: list → sing → result with name entry → list → next song, three songs |
| Result | each song: live score above zero while singing, result 10,000 points; process ends cleanly |
| Output | `$USN_WORK_DIR/runs/job8338-demo-<res>/`: `summary.json` (versions, inputs, result), `events.jsonl`, `output.log`, screenshots |
| Real capture chain | `product/tests/test_live_score.py` (PipeWire source, not CI) passed in the gate run; HQ job 8335 scored two corpus songs with a synthetic voice through the same chain (7,045 and 8,079 points) |

## 6. Decisions, defaults, deviations

| Kind | Content |
|---|---|
| ADRs since the M1 exit | ADR-0031 live pitch, ADR-0032 song preparation, ADR-0033 weights (CEO), ADR-0034 scoring rules v1, ADR-0035 ST1 selection, ADR-0036 library storage (this PR) |
| Owner decisions | E38 (2026-12-10): no wait for the real-microphone test of #565 |
| Defaulted escalations | none since the M1 exit |
| Accepted deviations (KPI-G31) | none |
| Deviations from procedure | TL-K2 and TL-K7 on a headless compositor: no active display output on the dev PC (the TL-K2 report [tl-k2-product](tl-k2-product.md) §3 D1 calls such a value diagnostic; metrics.md TL-K2 v1 asks for no visible window, and the margin to F is more than 10 times, so the F verdict is taken here; the reviewer should confirm) |
| Shortfalls | M2-S1 (sigma_take only on synthetic voice) and M2-S2 (ML-T2 not reachable with M2) hold |

## 7. Registers and revisit triggers (GOV-RK1, GOV-TD3, GOV-AD2)

### 7.1 Risks (rows stay as registered; the cto reviews at this PR)

| Risk | Assessment at the ML-P1 exit |
|---|---|
| R-15 (due: ML-P1) | guard rails hold: in-memory song model apart from the disk format; classic scoring baseline exists; F3 track ran (preparation in the product, ADR-0032) |
| R-26 (due: ML-P1) | Godot + Rust carried the whole loop; dropouts needed realtime audio threads (#512) and a larger output buffer (#474). No reason to revisit ADR-0028 |
| R-27 (due: ML-P1) | no drift seen: codec and scoring differential and conformance tests are in the gate; rules v1 exists in both (TD-003) |
| R-17 | evidence re-measured here for rows 1, 2, 5 on the assessed commit |
| R-18, R-28 | open: no physical display, microphone or NUC; the real-microphone check is pending (#565) |
| R-19, R-20, R-25 | unchanged; RC-SIM used for TL-K6.D |
| R-35 | applies to TL-K4.S, TL-K6 and the demo: synthetic voice only |
| R-05, R-06 | F3 quality below target; strands stopped under M2-RP8 |
| R-24 | disk 53 % used |
| R-36, R-37 | unchanged; R-36 due before a public build |
| R-01, R-02 | media guard green; new preparation weights admitted by ADR-0033 |
| others | no trigger observed |

### 7.2 Open questions

| OQ | State |
|---|---|
| OQ-18 (needed by ML-C18 L2) | not answered; the registered fallback applies: AT-02, marked as such. Needed before the ML-P2 gate |
| OQ-13 | default stands; gates DR-M04 L2 only |
| others | not due at this exit |

### 7.3 Technical debt

TD-001, TD-002 closed. TD-003 open, trigger not fired. TD-004 open: trigger "before the chain is measured on real songs" **fired** by the WP-M2-34 MS2/MS3 measurements as far as they used `usn.pipeline`; deferred with the stopped quality strand: the cto schedules it with the next F3 chain WP.

### 7.4 ADR revisit triggers

| ADR | Result |
|---|---|
| 0029 | glow cost on the reference iGPU unmeasured (due ML-P2); TL-K5 on the dev PC shows no event |
| 0030 | not fired (0 uncatalogued KPI-02 failures) |
| 0031 | not fired (F met; no real-singing contradiction yet) |
| 0034 | not fired; its note (re-derive SP-K2..K4 values under rules v1 before ML-T2 evidence is judged) is for the cto |
| 0018, 0027, 0032, 0033, 0035, 0036 | not fired |
| 0001, 0011, 0014–0017, 0019–0026, 0028 | no trigger observed |

## 8. Critical path (SR-U1)

| Topic | Assessment |
|---|---|
| ML-P1 | the chain ML-C2 → ML-C3 → ML-C4 held; the late items were the sync measurements and the live-score defect #565 |
| ML-P2 `[HYPOTHESIS]` | critical: TL-K5/K7 Q and TL-K2.P Q in RC-SIM, device latency (OQ-18), controller and Gamescope operation (ML-C17), packaging (ML-C21), owner gate |
| ML-T2 `[HYPOTHESIS]` | unchanged: transcription and alignment quality (SP-K2..K4) far from F |

## 9. Feedback loop and next inputs

| Item | Content |
|---|---|
| Updates in this PR (GOV-FB2) | maturity-levels.md §4 and §7.1; ADR-0036; milestone-02.md plan state |
| For the cto (GOV-FB3, not edited here) | plan M3 / release planning; strategic-roadmap.md critical path (§8); docs/planning/README.md current-milestone pointer; TD-004 scheduling |
| Owner input | nothing blocking. Pending: sing one song with the real microphone on the current build (#565); OQ-18 loopback cable before the ML-P2 gate |
