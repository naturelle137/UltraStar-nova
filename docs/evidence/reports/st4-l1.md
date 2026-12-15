---
id: st4-l1
evidence: ML-E1 (scripted run, tests) + ML-E2 (DS-DEV sample, RC-DEV)
wp: WP-M2-23 (DR-M05, AC-T2 row 5)
kpis: KPI-16 (VM-01); no SP-K6, no SP-K7, no other threshold judged
tool: usn.strandrun, usn.assemble, usn.codec (reference codec), product/tests/spotcheck_export.py
host: dev PC (i9-10900K), host execution (M1-R2), CPU assembly; spot-check product process in a nested headless gamescope window (see §5)
stamps: split v2 (manifest sha256 2e906d39…); RC-DEV; RC-SIM and LC n/a; seed 20261205 (draw); pairing rule committed at 7b962e7 before the first corpus run; counted assembly run st4-l1-v3 and spot-check run st4-spot-v3 at 1c703ca; strand inputs st1-l1-dev60 (Spleeter stems), st2-l1-dev (variant voiced, grid lgrid), st3a-l1 (ctc/spleeter)
data: DS-DEV only (M1-R5); corpus read-only through the owner wrapper
---

# ST4 L1: classic .txt from the L1 strand outputs, spot-check play (WP-M2-23)

Stems, lyrics, exports, strand files and per-song rows: `$USN_WORK_DIR/runs/st4-l1-v3/` and `st4-spot-v3/`. Nothing of them is committed.

## 1. Verdict

| Question | Result |
|---|---|
| ML-C15 L1 | **Proposed: met** `[PROPOSAL]`. The L1 strand outputs of 8 of 8 drawn DS-DEV songs assemble into a classic .txt that passes KPI-16, and all 8 played in the product from the start to the song end with their accompaniment stem. No threshold applies at L1. Credit applies with the merge (GOV-V2). Deviation: the spot-check window was rendered off screen (§5). |
| Experiment hypothesis (ADR-0013) | Supported: 8 of 8 drawn songs assemble into a .txt that passes KPI-16; all 8 play (decision rule: at least 1). No stop criterion met. |
| What it does not show | That the exports are singable or fair: the strands are L1 baselines far from their F values ([st2-l1](st2-l1.md), [st3a-l1](st3a-l1.md)), and about a quarter of the syllables is dropped by pairing (§4). |

## 2. Method

- **Pool and draw.** 58 DS-DEV songs have all strand outputs (ST1 Spleeter accompaniment stem, ST2 notes, ST3-A CTC onsets; English and German, single voice). Seeded draw of 8 (`usn.strandrun.draw`, seed 20261205): 7 English, 1 German. The draw is not stratified.
- **Inputs per song.** ST2 notes of variant `voiced` on the Spleeter vocal stem; beat grid `lgrid` (constant-tempo line through `librosa.beat.beat_track` on the mix, [st2-l1](st2-l1.md) §7; tempo octave as the tracker gives it); ST3-A syllable onsets; from the curated .txt only syllable text and the header fields title, artist, language, year, genre.
- **Pairing rule** P-1..P-7: docstring of [strandrun.py](../../../tools/src/usn/strandrun.py), unchanged since 7b962e7. In short: each syllable owns the time from its onset to the next syllable's onset; it takes the one note of that window that starts nearest to its onset; everything else is dropped and counted. Pitch and timing come from the strand note only, snapped to the grid.
- **Export.** `usn.assemble` (assumptions A-1..A-5) → reference writer; `#AUDIO` names the accompaniment stem copied next to the .txt.
- **KPI-16.** Re-parse with the reference codec: song-model invariants hold, same notes, pitches and syllables, timing within beat quantisation (`usn.pipeline.reimport`).

## 3. Outcome per song

| Song id | Outcome | Reason codes | KPI-16 | Spot-check play |
|---|---|---|---|---|
| `128a2ac64205` | export | none | pass | pass: 409 notes presented, ended normally at 195 s of 199 s stem |
| `12f670dbfd56` | export | none | pass | pass: 245 notes presented, ended normally at 136 s of 170 s stem |
| `2209ba8ef24d` | export | none | pass | pass: 122 notes presented, ended normally at 60 s of 62 s stem |
| `7db1d3520923` | export | none | pass | pass: 462 notes presented, ended normally at 243 s of 249 s stem |
| `b65e241ef6b4` | export | none | pass | pass: 445 notes presented, ended normally at 258 s of 263 s stem |
| `e5e26ce2151b` | export | none | pass | pass: 384 notes presented, ended normally at 213 s of 215 s stem |
| `e6492b0f0953` | export | none | pass | pass: 302 notes presented, ended normally at 172 s of 195 s stem |
| `e74e85e4c824` | export | none | pass | pass: 142 notes presented, ended normally at 149 s of 163 s stem |

Export count per reason code: none (8 exports, 0 reason outcomes). The catalogue is `strandrun.REASONS` plus `assemble.REASONS`.

## 4. Unpaired notes and syllables (sums over the 8 songs; per-song spread)

| Count | sum | share | min / median / max per song |
|---|---|---|---|
| ST2 notes | 3624 | 100 % | 159 / 503.5 / 697 |
| .txt syllables | 3438 | 100 % | 145 / 447 / 734 |
| **pairs exported** | **2511** | 69.3 % of notes, 73.0 % of syllables | 122 / 343 / 462 |
| notes unpaired: surplus in a syllable window (P-4) | 1090 | 30.1 % of notes | 36 / 117 / 256 |
| notes unpaired: outside every window (P-3) | 23 | 0.6 % of notes | 0 / 1 / 10 |
| syllables unpaired: no note in the window (P-5) | 926 | 26.9 % of syllables | 23 / 93 / 271 |
| syllables unpaired: empty window (P-2) | 1 | < 0.1 % | 0 / 0 / 1 |
| syllables unpaired: no ST3-A onset (P-1) | 0 | 0 % | — |
| exported notes started later than their nearest grid step (P-7) | 18 | 0.7 % of pairs | 0 / 0.5 / 8 |

## 5. Spot-check play

Run st4-spot-v3, all 8 exports, whole songs, through the control interface (choose in the song list, play, wait for the normal end).

| Check | Result |
|---|---|
| Listed as valid and selectable; stem loaded | 8 of 8; load 0.3–1.1 s |
| Decoded length equals the stem's `ffprobe` duration | 8 of 8 |
| Normal song end (`song.end`), no load error, no crash | 8 of 8; process exit 0 |
| First line presented; notes presented | 8 of 8; 2511 of 2511 exported notes |
| Audio underruns counted by the product (diagnostic, shared host, no threshold; TL-K5 not judged) | 22 in 4 songs (2, 3, 7, 10); 0 in the other 4. An earlier run of the same exports (st4-spot-full) counted 0 in all 8 |

The exports have no `#END`, so the product ends a song at its last note; up to 34 s of the stem's outro were not played.

**Window (deviation from the WP's host line).** The dev PC session advertised no output (`wayland-info`: no `wl_output`), so no visible window was possible. The product ran with its window in a nested headless gamescope (1280×720, 60 Hz, RX 6900 XT, X11 display driver): it renders, but nobody saw it. A look at an export on a real screen is not part of this evidence.

## 6. Defect found and fixed in this work package

The first spot-check (run st4-spot-smoke) was refused by the product with `model-invalid`, although the reference codec had parsed the export with status `ok` and the KPI-16 re-import had passed. Cause: the codec (reference and product) rounds `start_s`, `duration_s` and the next `start_s` to 1 µs each, so notes touching in beats can read as overlapping by 1 µs plus floating-point noise (1.000000005 µs), above the former INV-NO-OVERLAP tolerance of 1 µs; the rounding bound is 1.5 µs. 5 of the 8 exports were affected. The 523 parsable corpus songs have no such case (checked with `songmodel.verify_model`; 8 of them have touching notes); a fractional tempo as a beat tracker gives it triggers it. Fix: INV-NO-OVERLAP tolerance 2 µs (schema-v0, reference and product); parse results are unchanged. KPI-16 re-import now also checks the invariants. Regression tests: `tools/tests/test_codec.py`, `product/tests/test_spotcheck_export.py`.

## 7. KPI-16

| Check | Result |
|---|---|
| Exports of the draw against the reference codec | 8 of 8 pass |
| KPI-16 round-trip suite and `usn.pipeline` / `usn.strandrun` re-import tests | in `scripts/check.sh` |

## 8. Limits

- Eight songs of one owner's screened corpus, English-heavy; no accuracy of the exported notes against the curated .txt was measured (no SP-K6, ML-C15 L2).
- Not a user-lyrics path: syllable split and continuation notes come from the curated .txt (SP-F6 optimism, [st3a-l1](st3a-l1.md) §7). Duets and other languages are outside the pool.
- Dropped syllables lose their text: words in the export can be incomplete. Nothing is merged or invented to hide that.
- Line breaks follow the note gap rule A-2 on a beat-tracker grid, not the lyric lines.
- The spot-check shows loading, the stem's full decoding and presentation of the notes on the audio clock. It used the null audio driver: nothing was heard, no synchrony was judged by a person and no microphone was sung into.
- Inputs are eval-only (Spleeter and CTC weights, [third-party.md](../../legal/third-party.md)): the exports stay under `$USN_WORK_DIR`.
- No readiness verdict, no confidence display, no data-model decision (ADR-0039 decides it; this report is its ST4 L1 evidence).

## 9. Reproduce

```
# repository root; needs the three strand runs under $USN_WORK_DIR/runs
with-corpus uv run --project tools --locked python -m usn.strandrun st4-l1-v3
scripts/dev/with-cargo.sh product/build.sh
uv run --project tools --locked python -I product/tests/spotcheck_export.py \
  "$USN_WORK_DIR/runs/st4-l1-v3/export" --run-id st4-spot-v3 --gamescope --seconds 1000
```
