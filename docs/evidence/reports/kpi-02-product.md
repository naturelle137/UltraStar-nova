---
id: kpi-02-product
evidence: ML-E2 (KPI-02 measured with the product; corpus part of KPI-03); no credit proposed
wp: WP-M2-10
traces: DR-N20, DR-N25, KPI-02, KPI-03, AC-P1 rows 1 and 5, ML-C5 L2, ML-C6 L2, DR-AD03, VM-02, ML-F4
date: 2026-12-04
---

# KPI-02 and the corpus part of KPI-03, measured with the product

Counts and ids only (ids = song ids of [corpus-v2](../manifests/corpus-v2.jsonl)); no title, artist, lyric or path. Per-song records stay under `$USN_WORK_DIR/runs/job7567-kpi02/`.

## 1. Stamps (KPI-G42)

| Stamp | Value |
|---|---|
| metrics.md version | 0.7 |
| KPI block versions | KPI-02 v1; KPI-03 = VM-01 suite (not versioned, KPI-G13) |
| Split / gate list | none (full corpus) |
| Manifest | corpus-v2, full manifest sha256 `2e906d39…4caa` (`full_manifest_sha256` of the committed copy); all pinned `.txt` and audio hashes re-checked at run start: 525 songs, 0 changed |
| RC / LC | RC-DEV (dev PC, host, no RC-SIM; calibration not applicable); no LC: no timing or latency claim; other jobs loaded the host |
| Product commit | `product/core` and `product/godot` as at `72dec47`; harness `a8c6f2b` (import, restart, rescan, playback of the 523 listed-valid songs) and `eeab056` (records of the 2 invalid songs and the aggregation redone: only fatal codes count as failure reasons) |
| Methods | `product/tests/corpus_smoke.py` through the control interface (DR-IF10); Godot 4.7.2 headless, product build `product/build.sh` (Cargo dev profile), **null audio driver**; decoder Symphonia 0.6.1; reference codec `usn.codec` and reference scanner `usn.libindex`; declared duration = manifest `audio_duration_s` (host `ffprobe`) |
| Seeds | none |
| Corpus access | read-only through the owner wrapper (M1-R1) |

## 2. Procedure as run

1. Fresh configuration: the product imports `USN_CORPUS_DIR`; then restart on the persisted index and rescan on request.
2. Per song: focus it in the song list, `select`, for duets choose P1, play from the start until the audio clock is 10 s past the first note of the first line of the sung voice (latest first note in the corpus: 175.4 s), `abort`. 8 processes in parallel.
3. Playable iff: listed valid; loads without error; decoded length at most 1 s below the declared duration; last note ends at most 0.25 s after the decoded audio (rule of `screen-v1.toml` `[duration]`, as in [ml-f4-coverage-v1](ml-f4-coverage-v1.md)); playback reaches the end of the window; the presentation trace (DR-IF09) shows line 1 at its nominal song time.
4. Harness known answers on a synthetic library (broken audio, missing audio, notes past the audio, duplicate, missing video): `product/tests/test_corpus_smoke.py`, part of `scripts/check.sh`.

## 3. KPI-02

| Quantity | Value |
|---|---|
| Denominator (every manifest song) | 525; listed by the product: 525; `.txt` files in the corpus: 525 |
| Listed valid / invalid | 523 / 2 |
| Played; first line presented; window completed | 523; 523 / 523; 523 / 523 |
| Load errors, crashes, retries, stalled clocks | 0 |
| Decoded minus declared duration | 0.000 to +0.001 s (n = 523); decoded 61.7 s to 572.0 s |
| **KPI-02** playable share | **522 / 525 = 0.9943** (Wilson 95 % CI 0.983..0.998) |
| Same without the notes-within-audio rule (product behaviour alone) | 523 / 525 = 0.9962 |
| Failures with a catalogued reason | 3 / 3; uncatalogued: 0 |
| Against KPI-02 v1 F (metrics.md) | **met**, on both readings. Q is not judged here |

| Reason code | Catalogue | Songs | Ids (prefix) | Shown by the product |
|---|---|---|---|---|
| RC-TXT-NOTE-ORDER | `tests/conformance/codec/reason-codes.yaml` | 2 | `0ea9edfd`, `592d0378` | yes: listed invalid with the reason, not selectable |
| RC-SCR-DURATION-LONGER | screen reasons (`usn.screen`) | 1 | `b85e77c0` (duet) | no: the product lists and plays it; only the structural rule fails it |

Same three songs and codes as the structural measurement of [ml-f4-coverage-v1](ml-f4-coverage-v1.md) §2, which classifies the two fatal ones as source defects. No new reason code, no defect issue.

| Stratum | Playable / songs |
|---|---|
| mp3 | 284 / 284 |
| flac | 231 / 232 |
| m4a | 7 / 7 |
| no audio in the manifest (the 2 fatal songs) | 0 / 2 |
| solo | 515 / 515 |
| duet (played as P1) | 7 / 8 |
| unparsed (the 2 fatal songs) | 0 / 2 |

Variant catalogue (format versions, encodings, duets): [ml-f4-coverage-v1](ml-f4-coverage-v1.md) §3; the corpus files are unchanged since (manifest hashes).

## 4. KPI-03, corpus part

The manifest records hashes, durations and codec reasons, not artist, title or optional references. Expected duplicates and missing files are therefore derived at run time from the files it pins, independently of the product code.

| Check | Expected | Product | Result |
|---|---|---|---|
| Songs of the manifest in the library | 525 | 525 song rows, 0 without a manifest song, 0 plain-audio entries | match |
| Duplicates by the oracle rule (same folded artist and title; later path flagged) | 2 | 2 `LIB-DUPLICATE`, same ids (`846566a0`, `9ed262aa`) | match |
| Manifest content duplicates: same id / same `.txt` hash | 0 / 0 | — | none exist |
| Manifest pairs sharing one audio file hash | 4 pairs (`9b0d267e`+`ccb71130`, `4219ea10`+`c9051023`, `49f39a32`+`ccf19beb`, `749516b4`+`9ce3b304`) | not flagged | correct under the rule: each pair is a solo and a duet version of one recording with different titles (manual comparison of the parsed headers and voices) |
| Missing audio (`#AUDIO`/`#MP3`, 525 references; manifest `RC-MAN-AUDIO-MISSING` = 0) | 0 | 0 `LIB-AUDIO-MISSING`, `-EMPTY`, `LIB-FILE-UNREADABLE` | match |
| Missing optional files (`#COVER` 525, `#VIDEO` 493, `#INSTRUMENTAL` 1 references) | 4 songs (1 cover, 3 video) | 4 `LIB-REF-MISSING`: `1aaafa80`, `3ff77ae5`, `5818e4c2`, `fd37c742` | match per song |
| Verdict and reason codes per song against `usn.libindex` (without `LIB-DUPLICATE`, see §6) | — | 525 / 525 identical | match |
| Restart on the index; rescan on request | rows unchanged | identical rows; `.txt` files parsed: 525 on import, 0 on restart, 0 on rescan | match |
| Crashes, error or warning lines on stderr | 0 | 0 | pass |

Corpus part of KPI-03: **pass** (duplicate and missing-file detection matches, 0 crashes). The DS-LIB-FAULT part is the CI suite `product/tests/test_library_faults.py`.

Further product reason counts (warnings, songs stay valid): `LIB-EXTRA-FILE` 292.

## 5. Credits

None proposed; no level changes.

| Level | State |
|---|---|
| ML-C5 L2 | Not proposed by this report; a credit is a separate PR (GOV-V1). Met by this report or on `main`: KPI-02 ≥ F, variant catalogue, decoder admission ([third-party register](../../legal/third-party.md)), codec scope ([ADR-0030](../../decisions/0030-classic-codec-scope.md)) |
| ML-C6 L2 | Not proposed: ML-C6 is credited at L0, so L1 is outstanding (ML-R1), and no ML-E7 record exists for the library storage choice (DR-TE14). This report supplies the corpus part of KPI-03 at RC-DEV |

## 6. Limits and residual bias

- Null audio driver, headless: no sound device, display, dropout, sync or latency statement (TL-K5, TL-K7, KPI-01: WP-M2-08). 5 of 523 runs counted 1 to 3 xruns with 8 parallel processes on a loaded host; diagnostic only.
- The smoke window covers the first line and 10 s from its first note, not the rest of the song. Whole-song decoding is covered by the load of every song; presentation of later notes is not.
- Duets: only P1 was sung.
- One corpus of one owner (R-07). The corpus drive is case-insensitive (exFAT): 0 header references resolve only through case folding, so the missing-file result does not depend on it.
- The duplicate and reference oracles use the header reading and folding of the reference tooling, which the product mirrors; a shared misreading would not show.
- `usn.libindex` keys duplicates by the bytes of the `.txt` (stated prototype assumption), the product and the DS-LIB-FAULT oracle by song identity; on this corpus the byte rule would find none.

## 7. Recompute (GOV-RV2)

```
# host; W = owner corpus wrapper (read-only mount), after product/build.sh
W uv run --project tools --locked python -I product/tests/corpus_smoke.py --run-id NEW_ID --workers 8
# result: $USN_WORK_DIR/runs/NEW_ID/summary.json (counts, ids, reason codes)
```
