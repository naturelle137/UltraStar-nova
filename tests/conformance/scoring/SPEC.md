# Scoring rules (DR-IF08, DR-N12, DR-AD04)

Language-neutral specification of the scoring rules, golden vectors and the CLI contract (DR-TV02, ADR-0020/0022). Reference: `usn.scoring` (`usn-score`). Rule id and version are stamped on every output (DR-IF08). No per-song parameters: every value below is global and echoed in `params` of each result.

| Version | Id | Status |
|---|---|---|
| `1` | `usn.scoring-rules/1` | decided rules `[DECISION ADR-0034]`; implemented by the reference and, as default, by the product (`usn-scoring`) |
| `0` | `usn.scoring-rules/0` | implemented by the reference and by `usn-scoring --rules 0`; version of the highscores stored with it, which the product keeps and lists separately |

Rules v1 = everything below with the one change of §Rules v1. Values of the table are `[PROPOSAL]` unless marked otherwise; ADR-0034 adopts them for v1.

## Inputs
- Song: song model v0 (`../song-model/schema-v0.json`), one voice scored per call (`--voice ID`, default first voice).
- Pitch track `pitch-track.json`: `{"schema": "usn.pitch-track/0", "frames": [[t_s, f0_hz | null, confidence | null], ...]}`. `t_s` is song time after latency compensation (DR-IF07), non-decreasing; `null` f0 = unvoiced; `null` confidence = 1.

## Rules
| Param | Value | Basis |
|---|---|---|
| `tolerance_semitones` | 1.0 | `[PROPOSAL]` between USDX medium (1) and hard (0) at note level; vibrato ±20 cents (DS-SYN default) stays inside; DS-SYN detune 300 cents is far outside |
| `min_confidence` | 0.5 | `[HYPOTHESIS]` voiced-frame confidence cut; also the cut for a flagged note |
| `max_frame_age_s` | 0.05 | `[PROPOSAL]` a frame older than 50 ms at the tick is not evidence (track dropouts count as unvoiced) |
| `fallback_tick_s` | 0.05 | `[PROPOSAL]` tick length when `timing.beat_s` is null (auto data without grid) |
| `note_points` / `line_bonus_points` / `max_points` | 9000 / 1000 / 10000 | `[PROPOSAL]` USDX convention |

1. **Ticks.** A note of `duration_s` is split into `n = max(1, round(duration_s / tick_s))` equal ticks (`tick_s = beat_s`, so classic notes get one tick per beat; `round` = half to even, vectors avoid .5). Tick centre `c_k = start_s + (k + 0.5) * duration_s / n`.
2. **Frame lookup.** The frame for a tick is the latest frame with `t <= c_k + 1e-9`; none, or `c_k - t > max_frame_age_s` → unvoiced. A frame is voiced iff `f0_hz` is not null and `confidence >= min_confidence`.
3. **Pitch hit.** `midi = 69 + 12 * log2(f0 / 440)`, `d = midi - note.pitch`, `d' = d - 12 * round(d / 12)` (octave folding: singing the target in any octave is a hit; `round` half to even). Hit iff voiced and `|d'| <= tolerance_semitones`. Vectors keep ≥ 5 cents away from the boundary.
4. **Note kinds.** `normal` weight 1; `golden` weight 2; `rap` weight 1, hit iff voiced (pitch ignored); `rap-golden` weight 2 (as rap); `freestyle` weight 0: not scored, never in any maximum, counted in `unscored_notes`.
5. **Declared reduced/flagged handling.** Scoring excludes and reports; there is no reduced scoring mode in v0. A tick whose centre lies in a `segments[]` interval (any `reduction`) is excluded. A note with `confidence` not null and `< min_confidence` is excluded entirely. A note whose ticks are all excluded counts as an excluded note. Excluded ticks leave both earned and maximum weight. Reported: `excluded.notes`, `excluded.ticks`, per-note `status` (`scored`, `excluded`, `unscored`).
6. **Totals.** Per line: `earned = sum(weight * hits)`, `max = sum(weight * scored ticks)`. `E`, `M` = sums over lines. `note_points = round_half_up(9000 * E / M)`. Line bonus: over lines with `max > 0` (count `L`), `line_bonus = round_half_up(1000 * sum(earned_i / max_i) / L)`: every scorable line weighs the same, whatever its length. `total = note_points + line_bonus` (integers, exact rational arithmetic). `M = 0` → `scorable = false`, all points 0.
7. **Determinism.** Same song, voice and track → identical JSON (key order irrelevant). No clock, randomness or environment input.

## Rules v1: timing tolerance
Additional parameters `timing_tolerance_s` = 0.04 and `timing_step_s` = 0.01 `[DECISION ADR-0034]`. Replaces the hit count of a note in steps 2..3; everything else is unchanged.
- Offsets `d_k = k * timing_step_s` for `k = -4 .. 4` (`k_max = round(timing_tolerance_s / timing_step_s)`).
- `hits(note) = max over k of the number of scored ticks whose lookup at c_j + d_k is a hit` (step 2 lookup with `c_j + d_k` in place of `c_j`; step 3 unchanged). One offset per note, chosen independently for every note; no offset is carried to the next note.
- Which ticks are scored (step 5) is decided on the nominal centres `c_j`, never on shifted ones. A shifted lookup may read a frame inside an excluded segment.
- A note's result is final once the pitch track reaches note end + `timing_tolerance_s`.

## Contour mode (`:auto`, SP-F5) `[DECISION ADR-0034]`
The mode of a song the product prepared from plain audio. Rules v1 in every respect (ticks, frame lookup, octave folding, tolerance 1.0 semitone, ±40 ms timing tolerance per note, weights, totals) except the target of a pitched tick. Selected by the origin of the song (a prepared store entry with a persisted contour), never by a setting; a classic song is scored in notes mode and its result is unchanged.
- Reference contour `contour.json`: `{"schema": "usn.contour-ref/0", "frames": [[t_s, f0_hz | null, confidence | null], ...]}`, frames as in a pitch track (song time of the prepared audio, non-decreasing). It is the pitch contour (`usn.contour/1`) of the lead-gated vocal stem of the preparation: a frame is voiced where the lead voice of the stem sings; unvoiced = `null` f0. Voiced frames and the first frame after each voiced run suffice: lookup follows rule 2.
- Target: for a `normal` or `golden` tick the reference frame is looked up at the nominal centre `c_k` as in rule 2 (latest frame at or before, at most `max_frame_age_s` old, voiced iff f0 not null and `confidence >= min_confidence`). The tick is hit iff the performance lookup at `c_k + d` is voiced and `|fold(midi_perf - midi_ref)| <= tolerance_semitones` (rule 3 with the reference pitch for the note pitch). The note pitch is not read. Rap notes (`rap`, `rap-golden`) are hit iff voiced, as before; they need no reference.
- Unvoiced reference: a tick without a voiced reference frame is outside the maximum, like an excluded tick: it leaves earned and maximum weight. It is counted in `contour.unvoiced_reference_ticks`, not in `excluded.ticks`. A note whose ticks are all outside is an excluded note (`excluded.notes`).
- `segments[]` intervals and note `confidence < min_confidence` exclude and are reported exactly as in rules v1 (rule 5); the exclusion is decided on the nominal centres. Offsets, one per note, apply to the performance lookup only.
- Result: as rules v1 plus `mode` = `"contour"` and `contour {unvoiced_reference_ticks}`. `rules {id, version}` stay those of v1; a notes-mode result has neither key. Highscores of the mode are kept apart from notes-mode highscores: `rule_version` `1-contour` (ADR-0034 highscore rule). A contour score is not comparable with a note score and is never ranked against one.
- A perfect performance of the generated contour scores 10000; KPI-10 holds on the DS-SYN families with the perfect performance as reference contour (`usn-conformance kpi10 --mode contour`).

## CLI contract
`<impl> batch --song <song.json|.txt> --perf <pitch-track.json> [--voice ID]`
- stdout: one JSON object: `rules {id, version}`, `params`, `voice`, `scorable`, `total`, `max_total`, `note_points`, `line_bonus`, `earned_weight`, `max_weight`, `excluded {notes, ticks}`, `unscored_notes`, `lines[] {line, earned, max, ratio}`, `notes[] {line, start_s, kind, weight, status, ticks, hits}`.
- Contour mode: `batch ... --mode contour --contour <contour.json>` (default `--mode notes`); `--mode contour` without `--contour`, or the reverse, exits 1.
- exit 0 ok; 1 invalid song/voice/track/contour (message on stderr, nothing on stdout); 2 usage/IO error.
- Rule version: `--rules 0|1` before `batch`; the reference defaults to `0`, the product binary `usn-scoring` to `1`.

## Golden vectors
v0: `cases/`; v1: `cases-v1/` (the v0 inputs plus the timing cases below, outputs under v1).
`cases/<id>/{song.json, pitch-track.json, expected-score.json}`; an implementation passes iff stdout equals `expected-score.json` (numbers within 1e-6, everything else exact). Tracks are rendered from DS-SYN truth (`usn.fixtures.synth`, 20 ms frames); `usn-conformance seed-scoring [--rules 1]` rewrites the vectors, and a test fails on drift. `expected-score.json` is reference output; its anchor values are independently hand-derived in `tools/tests/test_scoring.py` (perfect, silence, all-detuned, golden weighting, line bonus, rap, freestyle).

| Family | Cases |
|---|---|
| perfect | `perfect`, `octave-up`, `octave-down` (10000) |
| silence | `silence` (0), `low-confidence` (0), `confidence-at-threshold` (10000) |
| detune | `detune-30`, `detune-60`, `detune-100` (300 cents high; nested note sets) |
| timing shifts | `shift-1`, `shift-2`, `shift-4` (beats late), `coarse-frames` (200 ms frames) |
| golden notes | `golden-missed`, `normal-missed` |
| freestyle / rap | `freestyle-sung-off-pitch` (10000), `all-freestyle` (not scorable), `rap-voiced`, `rap-silent` |
| reduced/flagged | `flagged-segment` (excluded line and note, reported) |

Contour mode (`cases-contour/<id>/{song.json, pitch-track.json, contour.json, expected-score.json}`, run with `usn-conformance scoring --rules 1 --mode contour`; generated by `usn-conformance seed-scoring --mode contour`; song at BPM 120, timing cases at BPM 300, 10 ms frames):

| Family | Cases |
|---|---|
| perfect, octave | `perfect`, `octave-up`, `octave-down` (10000) |
| silence, detune, shift | `silence`, `detune-30/60/100`, `shift-1/2/4`, `late-40`, `late-80` (the totals of rules v1 on the same performance) |
| contour is the target | `contour-followed` (reference 5 semitones off the notes, sung on it: 10000), `notes-sung-against-contour` (0) |
| unvoiced reference | `reference-gap` (8 ticks leave the maximum, 10000), `reference-gap-silent` (10000), `reference-gap-sung-wrong` (0), `reference-unvoiced` (confidence below the cut everywhere: not scorable, 0) |
| flagged, rap | `flagged-segment` (as v1), `rap-voiced` |

Timing cases (`cases-v1/` only; song at BPM 300, 50 ms beats, 10 ms frames):

| Case | Performance |
|---|---|
| `late-40`, `early-40` | perfect, whole track shifted by ±40 ms |
| `late-80`, `late-100` | 80 / 100 ms late |
| `jitter-40` | notes alternately 40 ms late and early |
| `clipped-60` | every note starts 60 ms late and ends 60 ms early |

## KPI-10 (metrics.md)
`usn-conformance kpi10 [--rules 1]`: 10 synthetic songs, per song detune 0/30/60/100 % and shift 0/1/2/4 beats must score strictly decreasing; silence ≤ 100 points (1 % of 10000). No ties occur in v0 or v1 on these songs. Tolerance equality (v1, KPI-10 tie rule): a shift not larger than `timing_tolerance_s` can score like no shift. Report carries the rule version. CI: `tools/tests/test_scoring.py`.
