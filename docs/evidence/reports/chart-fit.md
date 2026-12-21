---
id: chart-fit
evidence: KPI-G40 (thresholds of the chart fit check set on DS-DEV before any held-out song is read); offline acceptance of issue #826
wp: none (issue 826, part of 815)
traces: PFS-53, PFS-55, ADR-0032, KPI-G40
date: 2026-12-21
commit: branch of issue 826 (`usn_prep.chartfit`, `usn_prep.chartfit_eval`)
---

# Fit check of a hand-made chart against our own audio (#826)

Rules: [PFS-55](../../development/plain-file-songs.md) and the module text of `product/prep/src/usn_prep/chartfit.py` (F-1..F-5). Aggregates and song ids (first 8 hex digits of the [split-v2](../splits/split-v2.json) id) only; no title, artist, lyric or path: [chart-fit.json](chart-fit.json). Development PC only; no maturity credit, no KPI verdict.

## 1. Data and rule (KPI-G40)

The seven DS-DEV songs that have a hand-made reference chart and a plain copy of their audio (`dev-songs/`, all `dev_ids` of split-v2; `usn_prep.chartfit_eval` refuses a song that is not in `dev_ids` or is in `ho_ids`). The reference charts are USDB charts. **No held-out (DS-HO) song was read.** All thresholds and constants below were chosen on these seven songs; the held-out check stays with the KPI-G40 procedure of the owner of that gate.

The audio side is what the worker computes: Spleeter 2stems vocal stem, pYIN pitch frames (`usn.contour`), loudness rise of the stem (5 ms steps). The chart side is the reference chart of the song, moved and stretched in time (`usn_prep.chartfit_eval.moved`, `.part_moved`, `.transposed`).

## 2. Constants and thresholds

| Constant | Value | Basis on the seven songs |
|---|---|---|
| `PITCH_TOL` | 1 semitone, on the circle of pitch classes | octaves are folded as in scoring (ADR-0034); a chart a whole octave or two apart still fits |
| `MIN_PITCH_AGREEMENT` | 0.60 | right charts 0.632..0.891 in every perturbed case; charts of another song 0.117..0.244; a chart with the second part shifted 0.43..0.62; tempo ±8 % 0.23..0.35 |
| `MIN_ONSET_AGREEMENT` | 0.60 | right charts 0.688..0.883 (share of note starts with a loudness rise within 60 ms); other songs up to 0.713 (pitch rejects those) |
| `MIN_SECTION_AGREEMENT` / `MIN_SECTION_SHARE` | 0.30 / 0.80 | sections of about 15 s of sung chart time, local shift up to 0.3 s allowed; right charts 0.856..1.0 of the sung time in passing sections (single weak sections of 0.288, 0.299 occur in right charts: an instrumental break, a changed voice) |
| `OFFSET_RANGE_S`, `TEMPO_RANGE` | ±20 s, ±4 % | covers the offsets of the acceptance (±5 s) with room; tempo errors of 8 % are rejected (§3) |
| `ONSET_BIAS_S` | +10 ms | calibration constant of the loudness fit (a hand-made chart starts a note a little after the rise of the syllable); chosen so that six of the seven charts lie within ±30 ms |
| `MIN_NOTES` | 20 | fewer pitched notes cannot carry the check |

Why the loudness rise: the fit on pitch alone places a chart to ±60 ms (the plateau of equally good offsets is that wide); a note start of a hand-made chart is a syllable start, and the rise of the vocal stem's loudness at the note starts places six of the seven charts to −26..+28 ms and one to −86 ms (§3). The tempo of the pitch fit is kept (its error on the perturbed charts is 0.0001..0.0002; the loudness fit moved it by 0.0005 and cost 40 ms at the start of the song).

## 3. Results (DS-DEV, `python -m usn_prep.chartfit_eval eval`)

| Case | Cases | Accepted / rejected |
|---|---|---|
| Reference chart with a wrong offset (−5, −3.5, −2, −1, −0.5, 0.5, 1, 2, 3.5, 5 s) | 70 | **70 accepted** |
| Reference chart with a tempo error (−2, −1, +1, +2 %) and an offset | 28 | **28 accepted** |
| Reference chart an octave higher | 7 | 7 accepted |
| Chart of another song (every pair of the seven, audio ≠ chart) | 42 | **42 rejected** (`pitch_disagrees`, pitch agreement ≤ 0.244) |
| Other version: tempo ±8 % | 14 | 14 rejected (`pitch_disagrees`) |
| Other version: second part of the chart (from 45 % on) 8 s later | 7 | 7 rejected (`pitch_disagrees` 6, `section_disagrees` 1) |
| Other version: second part 2 s later | 7 | 6 rejected, **1 accepted** (song `82482d87`: pitch 0.614, sections 0.897) |

Refitted `#GAP` against the reference, measured as the start of the first note of the refitted chart minus that of the reference (a `#GAP` that was clamped to 0 has its beats moved, so this is the value that matters): over the 14 perturbed cases of a song (10 offsets, 4 tempo errors) the worst error is

| Song (id8) | `82482d87` | `9c3b4dd4` | `9cab2d1b` | `2c2eb37c` | `eafdb61b` | `a7a4b59f` | `8a016a79` |
|---|---|---|---|---|---|---|---|
| Worst `#GAP` error, ms | 29 | **88** | 30 | 26 | 15 | 18 | 11 |

**Six of seven songs are accepted in all 14 perturbed cases with the refitted `#GAP` within ±30 ms of the reference** (acceptance item 3: at least 6 of 7). The seventh (`9c3b4dd4`) is accepted in all cases but its refit lies 82..88 ms before its reference: the loudness rise and the pitch of our audio both put the hand-made chart's notes about 85 ms late, which is how that chart was made (the same 80 ms shows on the unperturbed chart). Largest note time error over the whole song in any perturbed case (a tempo error of 0.0002 is 20 ms at the end): 27..64 ms for the six, 88 ms for the seventh.

Per case numbers: [chart-fit.json](chart-fit.json).

## 4. What this does not show

- No held-out song was read; the thresholds are fitted to seven songs (KPI-G40 asks for their check on DS-HO, not done here).
- The "other version" cases are synthetic (a shifted or stretched copy of the same chart), not real live recordings or radio edits. One of 28 is accepted: with a second part shifted by 2 s, a song whose parts repeat (`82482d87`) keeps 0.897 of its sung time in passing sections. A chart that is accepted wrongly plays with a second part 2 s off; such a pairing needs a different measure (see PFS-55) if it shows up in practice.
- The pitch tracks hold a vocal stem and stay under `$USN_WORK_DIR/chartfit/`; the USDB lookup and download are not part of this work and not checked (no account).
- Timing: a fit takes about 5..10 s per song on the development PC while other jobs run (grid over offset and tempo).

## 5. Reproduce

```
with-corpus uv run --project product/prep python -m usn_prep.chartfit_eval prepare   # once: the pitch tracks
with-corpus uv run --project product/prep python -m usn_prep.chartfit_eval eval      # report under $USN_WORK_DIR/chartfit/report.json
```
