---
id: online-lyrics-prep
status: evidence
evidence: ML-E2 (DS-DEV, the 7 plain songs, live lrclib.net, real worker `usn-prep --online-lyrics`); no maturity, exit or release credit
traces: PFS-53, PFS-57, SP-K4, issue 852, issue 814, issue 823
---

# Preparation with online lyrics: cleaned identity, and what is left of the WER

Question (issue 852): does the preparation find the LRCLIB text as reliably as the sing-at-once lookup, and do the shown words match the hand-made chart? Data: the 7 plain DS-DEV songs of `product/tests/measure_online_lyrics.py` (4 English, 3 German; IDs are the first 8 characters of the corpus id). Lead-line WER = chart lines overlapping a sung note of the generated song against all words shown (as in issue 823); all-line WER = all chart lines. Baseline = the same script before this change (`online.find` asked LRCLIB with the uncleaned names).

## 1. Result

| Song | lang | LRCLIB taken before → after | lead WER before → after | all-line WER after | lead errors after: missing / wrong / extra | recognised words (offline) lead WER |
|---|---|---|---|---|---|---|
| 015157e5 | en | yes → yes | 0.129 → 0.129 | 0.141 | 25 / 7 / 4 | 0.581 |
| 019f3e3f | en | yes → yes | 0.298 → 0.298 | 0.222 | 35 / 36 / 62 | 0.758 |
| 0625b25d | en | yes → yes | 0.198 → 0.198 | 0.198 | 37 / 31 / 0 | 0.515 |
| 070f6d94 | en | no → yes | 0.591 → 0.021 | 0.021 | 0 / 5 / 0 | 0.591 |
| 018d13ad | de | no → yes | 0.753 → 0.086 | 0.086 | 2 / 8 / 23 | 0.753 |
| 0563b2a8 | de | no → yes | 0.851 → 0.272 | 0.272 | 24 / 59 / 5 | 0.851 |
| 1c6500e3 | de | yes → yes | 0.139 → 0.139 | 0.139 | 13 / 29 / 7 | 0.394 |

- Acceptance 1: LRCLIB text taken on 7 of 7 (before 4 of 7); the three new hits were missed only because of the uncleaned names ("(Album Version)", typographic apostrophe). A rejected or missing text still falls back to recognition (unit tests).
- Acceptance 2: lead WER ≤ 0.10 on **2 of 7** (before 0 of 7). **Not met.** Where the text is taken, the remaining error is text against chart, not lookup: spelling and contraction variants ("should have" / "should've"), chart syllables split inside a word, ad-lib words the text lacks, lines the chart sings twice. Of the 5 songs above 0.10, wrong+missing words dominate (0.13–0.30) and extra words appear for 019f3e3f/018d13ad (text lines the chart does not have).
- Acceptance 3 (spans the text lacks): `usn_prep.online` O-5 repeats the block of the text that the recognised words of an uncovered span match, only on sung notes of our audio and only where the recognised words agree with the text to a sung share ≥ 0.75. On the 7 songs it fired **0 times** (sung share 0.45–0.94, 3 songs ≥ 0.75, no ≥ 3-word uncovered span matching a block). Before/after identical.
- Rejected variants (measured on the same recognised words and notes, text-level WER of lead words): showing the recognised words for an uncovered span added 13 lines to 019f3e3f (extra words 32 → 119, WER 0.22 → 0.41); repeating text blocks over every mismatch region (not only spans the text lacks) added 8–18 lines to 015157e5 and 070f6d94 (WER 0.13 → 0.19 and 0.02 → 0.46). Both are false positives against the chart (recogniser noise on backing vocals and instrumentals), so they are not in the product.
- Not measured here: playing a prepared hit in the game window; the shown text is the generated `song.txt`, which is what the game loads.

## 2. Reproduction

`ultrastar-nova-data/with-corpus uv run --project product/prep --locked python -I product/tests/measure_online_lyrics.py RUN` (live network, host, never part of `check.sh`; output under `USN_WORK_DIR/runs/RUN`). Runs: `wp-852-b` (after), `wp-823-lyrics` (before).
