---
id: scoring-contour-mode
evidence: ML-E2 (KPI-10 in contour mode, golden vectors) + ML-E4 baseline SP-K6.S:c for the TL-K1 oracle (a); no maturity credit
wp: WP-M4-06 (#722)
traces: ADR-0034, SP-F5, SP-K6.S, TL-K1, KPI-10, RDY-10, DS-SYN, DS-DEV, KPI-G40
date: 2026-12-15
---

# Contour scoring for `:auto` songs (rules v1, contour mode)

Aggregates and counts only; no title, artist, lyric or path. Machine-readable: [scoring-contour-mode.json](scoring-contour-mode.json) (`usn.chainscore report`, rebuilt byte for byte by `recompute`). Decision: [ADR-0040](../../decisions/0040-partial-redirect-contour-scoring.md) item 2; plan: WP-M4-06 in [milestone-04](../../planning/milestone-04.md); rule text: ADR-0034.

## 1. Result

| Check | Result |
|---|---|
| Golden vectors, reference `usn.scoring` and product `usn-scoring`, contour mode | 20 / 20 each (`tests/conformance/scoring/cases-contour/`) |
| Rules-v1 cases (`cases-v1`), notes mode | 26 / 26, unchanged byte for byte |
| KPI-10 in contour mode, DS-SYN families | ok on 10 songs: strictly monotone, silence 0 |
| SP-K6.S:c, DS-DEV n = 275, arm chain | mean 0.525 [0.511, 0.538], median 0.522, p10 0.385, min 0.152; 0 of 275 at or above the 0.9 margin |
| SP-K6.S:c, arm gated | mean 0.545 [0.532, 0.559], median 0.547, p10 0.410; 0 of 275 at or above the margin |
| Contour form minus notes form (chain) | +0.008 [+0.004, +0.011]; rho 0.971; 78 of 275 songs lower than the notes form |
| Unvoiced reference share of generated ticks (false-positive side) | chain 0.010 %, gated 0.159 % of ticks (mean per song) |

SP-K6.S:c is the TL-K1 oracle (a) baseline: the perfect performance of the hand-made chart scored against the generated notes and the arm's reference contour. It is a baseline, not a pass: no threshold is edited, no L2/L3 credit is claimed, ML-A4 is unchanged.

## 2. Real DS-DEV songs against their hand-made charts (KPI-G40: no DS-HO)

Product worker on the original audio, then compared with the hand-made chart. Two songs, one English, one German.

| Check | English | German |
|---|---|---|
| Chart range / generated range (semitones) | 14 / 21 | 17 / 23 |
| Octave jumps (>= 12) chart / generated | 0 / 0 | 7 / 1 |
| Jumps over a fifth chart / generated | 4 / 7 | 19 / 19 |
| Syllables chart / generated | 554 / 471 | 430 / 453 |
| Lines chart / generated | 77 / 77 | 87 / 87 |
| SP-K6.S:c (contour form) | 0.633 | 0.543 |
| SP-K6.S notes form | 0.738 | 0.728 |

The generated song has the same line count as the chart, so the play screen shows the same number of text lines; syllable counts differ (generated text is transcribed, `~` holds appear 14 and 45 times). Generated ranges are wider than the charts' (octave errors of the extractor), which is why the contour form is the honest target for `:auto` songs.

## 3. Player-visible texts (en / de)

- Song list: "%s, scored by contour (reduced)" / "%s, Wertung nach Tonverlauf (reduziert)" (`SONG_AUTO_CONTOUR`).
- Result card chip (`RESULT_MODE_CONTOUR`) and highscore note (`HS_CONTOUR_NOTE`): see `product/godot/i18n/{en,de}.po`.
- Rule: each pitched tick is scored against the reference pitch at its tick centre instead of the note pitch (octave-folded 1.0 semitone, ±40 ms, weights and totals as v1); ticks without voiced reference leave earned and maximum; rap by voicing only.
- Comparability: contour scores are never ranked against note scores. Highscore rule version `1-contour` has its own list; the mode is chosen by song origin (stored prepared song, or the game-written folder txt while its voices equal the stored `song.txt`), never by a setting. An edited song is classic and scored by notes.

## 4. Stamps

Pipeline `usn-prep/8-contour`, contour `usn.contour/1`, rules `1`, split `split-v2` (dev), seeds and models as in the JSON `stamps`.
