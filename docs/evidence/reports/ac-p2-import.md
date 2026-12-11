---
id: ac-p2-import
evidence: ML-E4 (AC-P2 row 6, corpus-scale import and rescan in RC-SIM LC-U); proposes ML-C5 L4 and ML-C6 L4:classic
wp: WP-M3-06
traces: DR-M11, AC-P2 row 6, KPI-02, KPI-03, KPI-04, TL-K8, ML-C5, ML-C6, LC-U, VM-03, VM-02
date: 2026-12-11
---

# AC-P2 row 6: corpus-scale import and rescan in RC-SIM

Counts, ids and numbers only (ids = song ids of [corpus-v2](../manifests/corpus-v2.jsonl)); no title, artist, lyric or path. Per-song records stay under `$USN_WORK_DIR/runs/job8438-import*`.

## 1. Verdict

| AC-P2 row 6 check | Result in RC-SIM LC-U | Verdict |
|---|---|---|
| KPI-02 F (≥ 0.95, all failures catalogued) | 522 / 525 = 0.9943; 3 / 3 catalogued | pass |
| KPI-03 suite | 3 / 3 cases pass (`test_library_faults.py`) | pass |
| KPI-03 corpus part | duplicates and missing files match per song; 0 verdict or reason differences; 0 crashes | pass |
| KPI-04.IMP completes | 525 songs in 0.54 s (file data evicted from the page cache) | pass |
| TL-K8 F (no OOM kill, `memory.peak` ≤ MemoryMax 12 GiB) | 0 OOM kills; max peak 3.49 GiB (29.1 %) | pass |

Row 6 is **met**. No failure issue is opened.

## 2. Stamps (KPI-G42)

| Stamp | Value |
|---|---|
| metrics.md version | 0.14 |
| KPI block versions | KPI-02 v1; KPI-04 v1; TL-K8 v1; KPI-03 = VM-01 suite (not versioned, KPI-G13) |
| Split / gate list | none (full corpus) |
| Manifest | corpus-v2, full manifest sha256 `2e906d39…4caa`; 525 `.txt` files, all pinned `.txt` and audio hashes re-checked after the runs: 0 changed |
| RC / LC | RC-SIM `rc-sim/0.2-uncalibrated` (R-19, R-20: no reference-platform claim beyond RC-SIM); LC-U |
| Product commit | `product/core`, `product/godot` as at `4b416b8`; release build (gdext library and bundled preparation environment), Godot 4.7.2; harness commits on this PR up to `b8b972d`, for `kpi04-5000` up to `4905d70` (they change no product code) |
| Methods | `product/tests/measure_import.py` (steps, one `usn-rcsim run` each) with `corpus_smoke.py`, `measure_search.py`, `test_library_faults.py`; null audio driver; reference codec `usn.codec`, reference scanner `usn.libindex` |
| Seeds | DS-LIB-SCALE and DS-Q 7; input order and pauses 8, 9, 10 (KPI-04 runs 1–3) |
| Corpus access | read-only through the owner wrapper (M1-R1) |

## 3. Runs

Every value comes from a run RC-SIM accepted (ADR-0018); 15 runs counted. Records: `runs/job8438-import/runs.jsonl` and, for the replaced 5,000 runs, `runs.jsonl.replaced`.

| Run not used | Reason |
|---|---|
| `smoke-6` attempt 0, `kpi04-corpus` attempt 1 | invalid: host load outside the scope (11.6 % and 26.1 %); repeated |
| `smoke-9` attempt 0 | no record: the calling command reached its time limit; repeated |
| `kpi04-corpus` attempt 0 | valid run, harness defect: two inputs in one frame in the new BG sample; fixed, repeated |
| `kpi04-5000` attempt 0 | valid run, replaced: its BG sample held navigation only. Idle p95: SRCH 26 ms, NAV 20 ms |
| `kpi04-5000` attempt 1 | valid run, replaced: no file was added, so KPI-04.LIST was not measured. p95: SRCH 28 ms, NAV 20 ms, BG.SRCH 27 ms, BG.NAV 20 ms |
| `kpi03` attempt 0 | valid run, build defect: the release build had no preparation worker (`bundle-prep.sh` had not run), so the undecodable-audio case ended `PREP_UNAVAILABLE` instead of `INPUT_INVALID`; the other 2 cases passed. Bundle built, repeated |

| Step | Display | What runs in the scope |
|---|---|---|
| `library` | nested headless Gamescope 1080p60, iGPU (Mesa UHD 630) | initial import on a fresh configuration, restart on the index, rescan on request |
| `smoke-0..10` | headless | KPI-02 playback of 48 songs each (last: 45), 4 products in parallel |
| `kpi04-corpus`, `kpi04-5000` | nested headless Gamescope 1080p60, iGPU | `measure_search.py` KPI-04, 3 repetitions |
| `kpi03` | headless | `test_library_faults.py` |

The Python harness runs inside the scope too: its CPU time and memory count against the product's budget (pessimistic).

## 4. Import, restart, rescan (corpus, 525 songs)

| Step | `songs` screen → `songs.ready` | `.txt` files parsed | Rows |
|---|---|---|---|
| Initial import | 0.54 s (2.1 s from the folder command, including menu navigation) | 525 | 525 song rows, 523 valid |
| Restart on the index | 0.11 s | 0 | identical |
| Rescan on request | 0.10 s | 0 | identical |

Window: 60.1 frames/s. Library index and configuration on disk: 262 KB. Import throughput: about 58,000 songs/min. KPI-04.IMP Q is TH-X (OA-16), not judged. "Cold" covers file data only (`POSIX_FADV_DONTNEED` on every corpus file); directory metadata may be cached.

## 5. KPI-02 (smoke playback of every song)

Method and playable rule: [kpi-02-product](kpi-02-product.md) §2.

| Quantity | Value |
|---|---|
| Denominator / measured / playable | 525 / 525 / **522 = 0.9943** (Wilson 95 % CI 0.983..0.998) |
| Played; duets (as P1) | 523; 8 |
| `RC-TXT-NOTE-ORDER` | 2: `0ea9edfd`, `592d0378` (listed invalid with the reason) |
| `RC-SCR-DURATION-LONGER` | 1: `b85e77c0` (structural rule only) |
| Retries, crashes, load errors, stderr error or warning lines | 0 |
| Songs with xruns (null audio, 4 products in parallel) | 2; diagnostic only |
| Decoded minus declared duration | 0.000 to +0.001 s; decoded 61.7 s to 572.0 s |

Same songs and codes as RC-DEV ([kpi-02-product](kpi-02-product.md), [exit-M2](exit-M2.md) §5.1).

## 6. KPI-03, corpus part

| Check | Expected | Product |
|---|---|---|
| Manifest songs in the library | 525 | 525; 0 without a manifest song |
| Duplicates (folded artist and title) | 2 | 2, same ids (`846566a0`, `9ed262aa`) |
| Missing audio | 0 | 0 |
| Missing optional files | 4 songs (1 cover, 3 video) | 4 `LIB-REF-MISSING`, same songs |
| Verdict and reason codes against `usn.libindex` (without `LIB-DUPLICATE`) | — | 525 / 525 identical |
| Restart and rescan | rows unchanged | identical |

## 7. KPI-04

`measure_search.py`, 3 repetitions each, pooled p95 in ms (n); window 59.9–60.1 frames/s on the iGPU. BG = inputs while a requested rescan runs, per repetition.

| Data | SRCH | NAV | BG.SRCH | BG.NAV | IMP s (3 runs, warm cache) |
|---|---|---|---|---|---|
| DS-LIB-SCALE 5,000 | 23 (920) | 20 (900) | 22 (100 each) | 20 (100 each) | 1.17–1.23 |
| corpus 525 | 21 (946) | 21 (900) | not sampled | 39–210 (≥ 100 each) | 0.27 |

KPI-04.LIST at 5,000: one song folder per repetition is moved into the running library and no rescan is requested. The product listed it by itself in 3 / 3 repetitions, after 5.0, 5.2 and 5.6 s (it rescans every 5 s; time from the harness, product state polled every 0.2 s, not from the event log). No p90 is computed from 3 samples. LIST at the corpus size was not measured.

| Check | Result |
|---|---|
| KPI-04 F at 5,000 (SRCH, NAV, BG p95 ≤ 1.0 s; IMP completes; LIST completes and is reported) | pass, every repetition |
| KPI-04 Q at 5,000 (SRCH, NAV, BG p95 ≤ 0.1 s) | met in these runs; credited by AC-P2 row 7 (WP-M3-07), not here |
| KPI-04.LIST Q (p90 ≤ 10 s, provisional) | not judged (n = 3) |

The corpus has no KPI-04 threshold at its size. The corpus runs were sampled before search was added to BG.

## 8. TL-K8

| Quantity | Value |
|---|---|
| OOM kills, all runs | 0 |
| Max `memory.peak` | 3.49 GiB = 29.1 % of 12 GiB (a smoke run: 4 products in parallel) |
| `memory.peak`, import, restart, rescan (1 product) | 0.98 GiB |
| TL-K8 F | pass |
| TL-K8 Q (≤ 0.85 × MemoryMax) | below the limit; not judged here (row 5, WP-M3-05) |

CPU and iGPU are diagnostic at TL-K8 and not sampled beyond the scope's `cpu.stat`. `memory.peak` includes page cache of the files read in the scope.

## 9. Proposed credits (GOV-V1; independent check per ML-R8)

| Level | Proposal | Basis |
|---|---|---|
| ML-C5 L4 | propose | KPI-02 F in RC-SIM (§5); full-corpus import within budget: completes, TL-K8 F (§4, §8) |
| ML-C6 L4:classic | propose | KPI-03 suite and corpus part pass (§1, §6); corpus-scale import and rescan within budget (§4, §8); KPI-04 F (§7) |

Prerequisites: ML-C5 L3 and ML-C6 L3:classic are credited ([exit-M2](exit-M2.md) §4), ML-C19 L2 (ML-D01). No L5 claim.

## 10. Limits

- Null audio driver: no sound device, dropout, sync or latency statement.
- Smoke playback and the KPI-03 suite run headless; only the library step and KPI-04 draw a window.
- Import time on a collection of 525 songs; no time budget exists (TH-X).
- Storage I/O is not limited by the profile; the corpus is on an external drive of the dev PC, so import time says nothing about the NUC's storage.
- One corpus of one owner (R-07). Product input is a control command, not a hardware event.
- [#593](https://github.com/naturelle137/UltraStar-nova/pull/593) merged during the measurement. It changes song preparation (and a per-row preparation-queue lookup in `songlist.rs`), not the classic scan, index or rescan; the rows are not re-measured (ML-R3, M3-R5).
- [#618](https://github.com/naturelle137/UltraStar-nova/pull/618) (song preview on the song list), [#619](https://github.com/naturelle137/UltraStar-nova/pull/619) (missing recognition model) and [#616](https://github.com/naturelle137/UltraStar-nova/pull/616) (play screen) merged after the measurement. #618 and #619 change code behind the song list; KPI-04 and the library step are not re-measured with them.

## 11. Recompute (GOV-RV2)

```
# host; W = owner corpus wrapper (read-only mount, sets USN_WORK_DIR); release gdext library built (product/build.sh --release)
W bwrap --dev-bind / / --tmpfs /tmp/.X11-unix --die-with-parent -- \
  uv run --project tools --locked python -I product/tests/measure_import.py --run-id NEW_ID
# about 2 h of runs, plus host-lock waits; resumable with the same --run-id; --max-runs N bounds one call (exit 5 = more to do)
# result: $USN_WORK_DIR/runs/NEW_ID/summary.json; RC-SIM records: runs/NEW_ID/runs.jsonl
```
