---
id: st3a-iter2
evidence: ML-E1 (scripted run) + ML-E2 (DS-DEV sample, RC-DEV)
wp: WP-M2-25 (DR-M03 separable part, DR-EX09 iteration 2)
kpis: SP-K4 v2 (metrics.md 0.12); no threshold judged
tool: experiments/DR-EX09-st3a (iter2.py, variants.py; spike, ADR-0022) + usn.metrics, usn.syllabify, usn.contour, usn.corpus, usn.gt
host: dev PC (i9-10900K, 20 CPUs), host execution (M1-R2), CPU only, shared host; no time or resource value is reported
stamps: split v2 (manifest sha256 2e906d39…); gate list n/a; RC-DEV; RC-SIM and LC n/a; run id st3a-iter2, run commit f9ea845; models and versions experiments/DR-EX09-st3a/models.yaml and requirements-ctc.txt; bootstrap seed 20261206 (paired), usn.metrics default (macro)
data: DS-DEV only (M1-R5); corpus read-only through the owner wrapper
---

# DR-EX09 iteration 2: note-informed placement, offset check and plain lyrics for ST3-A (WP-M2-25)

Aggregates: [st3a-iter2.json](st3a-iter2.json). Per-song rows (onset times, no text) and newly computed notes: `$USN_WORK_DIR/runs/st3a-iter2/`; stems of `runs/st1-l1-dev60` and `runs/st3a-l1`, ST2 notes of `runs/st2-l1-dev`. Run 2026-12-05/06. Variants, constants and rules committed before the sample was scored: [experiment README](../../../experiments/DR-EX09-st3a/README.md#iteration-2-wp-m2-25-note-informed-placement-global-offset-plain-lyrics). No F judgement, no ML-C13 L2 claim, no admission of weights.

## 1. Verdict

**Incomplete sample: 39 of the 97 English and German songs are scored** (en 18 of 47, de 21 of 50; §2). Values and decisions below hold for these songs only.

| Question | Result |
|---|---|
| Hypothesis: note-informed placement or an offset check raises the syllable share for at least one of en, de | Met by the letter of the rule for `note-fill` in de only, by a **negligible** amount (+0.0004; 3 songs better, 0 worse, 18 equal). No practically relevant gain in either language. |
| Kept for the L2 run (rule 3) | de: `note-fill`. en: none. |
| `note-snap`, `note-snapfill` | Not kept. Worse in en (−0.005); no difference shown in de. |
| `offset` | Not kept. The check applied a shift to **0 of 39** songs, so it equals the L1 candidate; whether a shifted song would gain is not shown. |
| `plain` (SP-F6 input) | Costs syllable share against the L1 candidate: en −0.057, de −0.024, worse on every song. Line share unchanged by construction. |
| Candidate for the next level | Unchanged L1 candidate `[PROPOSAL]`; `note-fill` adds no measurable value in en and little in de. |

## 2. Sample and deviation

- Selection: all English and German songs of the [st3a-l1](st3a-l1.md) sample (47 + 50), including the three German songs that run did not reach.
- **Not scored, 67 of the 106 selected songs:** en 29 and de 29 not run; other languages 9 (no L1 candidate, SP-F7).
- Cause: the background run reached the 2 h command limit of the job harness, mostly while waiting for the host measurement lock held by other jobs, and was not restarted.
- The scored songs are 39 of the first 40 in the run order (id = content hash, languages mixed); the missing one of the 40 was in progress at the stop. They are not selected by result. On these songs the L1 candidate is somewhat higher than on the L1 report sample (en 0.866 against 0.831, de 0.937 against 0.923).
- Errors: 0. The L1 candidate recomputed here equals the stored L1 onsets on 39 of 39 songs (maximum difference 0 s).
- ST2 notes (`voiced`): 22 songs from WP-M1-49, 17 computed with the same chain (a check on one stored song reproduced its 509 notes exactly).

## 3. SP-K4 per language and variant (mean over songs [95 % CI], song-level bootstrap)

| Language, n | variant | syllable share (±0.3 s) | median | line share (±0.5 s) | text syllables only (diag.) |
|---|---|---|---|---|---|
| en, 18 | L1 candidate | 0.866 [0.836, 0.893] | 0.873 | 0.870 [0.826, 0.912] | 0.884 [0.856, 0.910] |
| en, 18 | `note-snap` | 0.860 [0.831, 0.887] | 0.852 | 0.872 [0.827, 0.914] | 0.879 [0.851, 0.905] |
| en, 18 | `note-fill` | 0.866 [0.836, 0.893] | 0.873 | 0.870 [0.826, 0.912] | 0.884 [0.856, 0.910] |
| en, 18 | `note-snapfill` | 0.860 [0.831, 0.887] | 0.860 | 0.872 [0.827, 0.914] | 0.879 [0.851, 0.905] |
| en, 18 | `offset` | 0.866 [0.836, 0.893] | 0.873 | 0.870 [0.826, 0.912] | 0.884 [0.856, 0.910] |
| en, 18 | `plain` | 0.809 [0.780, 0.836] | 0.818 | 0.870 [0.826, 0.912] | 0.847 [0.820, 0.873] |
| de, 21 | L1 candidate | 0.937 [0.902, 0.966] | 0.964 | 0.926 [0.886, 0.958] | 0.938 [0.902, 0.967] |
| de, 21 | `note-snap` | 0.937 [0.902, 0.965] | 0.964 | 0.926 [0.887, 0.958] | 0.938 [0.903, 0.966] |
| de, 21 | `note-fill` | 0.938 [0.902, 0.967] | 0.964 | 0.926 [0.886, 0.958] | 0.938 [0.902, 0.967] |
| de, 21 | `note-snapfill` | 0.937 [0.903, 0.965] | 0.964 | 0.926 [0.887, 0.958] | 0.938 [0.903, 0.966] |
| de, 21 | `offset` | 0.937 [0.902, 0.966] | 0.964 | 0.926 [0.886, 0.958] | 0.938 [0.902, 0.967] |
| de, 21 | `plain` | 0.914 [0.877, 0.943] | 0.940 | 0.926 [0.886, 0.958] | 0.917 [0.881, 0.947] |

### 3.1 Paired differences to the L1 candidate (variant − L1)

| Language | variant | syllable share: mean [95 % CI] | one-sided 95 % lower bound | songs better / worse | text syllables: mean [95 % CI] | line share: mean [95 % CI] | kept |
|---|---|---|---|---|---|---|---|
| en | `note-snap` | −0.0052 [−0.0087, −0.0026] | −0.0081 | 2 / 15 | −0.0054 [−0.0090, −0.0027] | +0.0016 [0.0000, 0.0044] | no |
| en | `note-fill` | +0.0005 [−0.0039, 0.0047] | −0.0030 | 6 / 8 | 0 | 0 | no |
| en | `note-snapfill` | −0.0054 [−0.0099, −0.0010] | −0.0092 | 4 / 14 | −0.0054 [−0.0090, −0.0027] | +0.0016 [0.0000, 0.0044] | no |
| en | `offset` | 0 | 0 | 0 / 0 | 0 | 0 | no |
| en | `plain` | −0.0568 [−0.0674, −0.0472] | −0.0655 | 0 / 18 | −0.0366 [−0.0445, −0.0290] | 0 | no |
| de | `note-snap` | −0.0004 [−0.0021, 0.0014] | −0.0019 | 4 / 7 | −0.0004 [−0.0021, 0.0014] | −0.0000 [−0.0018, 0.0016] | no |
| de | `note-fill` | +0.0004 [0.0000, 0.0010] | +0.0001 | 3 / 0 | 0 | 0 | **yes** |
| de | `note-snapfill` | −0.0001 [−0.0019, 0.0019] | −0.0017 | 5 / 7 | −0.0004 [−0.0021, 0.0014] | −0.0000 [−0.0018, 0.0016] | no |
| de | `offset` | 0 | 0 | 0 / 0 | 0 | 0 | no |
| de | `plain` | −0.0239 [−0.0314, −0.0167] | −0.0300 | 0 / 21 | −0.0210 [−0.0274, −0.0146] | 0 | no |

### 3.2 Where the variants act (pooled hit share, ±0.3 s)

| Language | syllables | without characters (`~`) | `~` hit share: L1 → `note-fill` | text hit share: L1 → `note-snap` | `~` moved by `note-fill` | syllables moved by `note-snap` |
|---|---|---|---|---|---|---|
| en | 7375 | 341 (4.6 %) | 0.490 → 0.516 | 0.887 → 0.882 | 290 | 4873 |
| de | 8164 | 36 (0.4 %) | 0.750 → 0.861 | 0.942 → 0.941 | 31 | 5881 |

- `note-fill` can gain at most the missed share of the characterless syllables, which are few (OQ-30). It moves most of them and gains little in en.
- `note-snap` moves most text syllables, by at most 0.15 s, and slightly lowers the hit share: on these songs the ST2 note onsets are not a better onset estimate than the aligner.

### 3.3 Offset check

No song passed the gate (shift of at least 0.10 s with 1.25 times as many matches). The gate was not loosened after seeing this. The check compares two audio-derived estimates and cannot see a wrong `#GAP` in the `.txt`.

### 3.4 Plain lyrics

| Language | reference syllables with a counterpart at the same character: all / text | hit share among those |
|---|---|---|
| en | 0.905 / 0.948 | 0.894 |
| de | 0.972 / 0.976 | 0.940 |

- At every counterpart (14 597 syllables) the plain-lyrics onset equals the L1 onset: the aligner sees the same character sequence. The whole difference is reference syllables that the `usn.syllabify` split does not produce: the `~` continuations (all misses) and split points that differ from the author's.
- For SP-F6 on these songs: line sync is as good as with the `.txt`; syllable highlighting loses the share above. The loss is a mismatch against the author's split, not a timing error.
- The words and line breaks still come from the `.txt`. User text with other wording, missing repeats or other line breaks is not measured.

## 4. Residual bias (R-07) and uncertainties

- Small sample (en 18, de 21), less than half of the planned songs; DS-DEV comes from the structurally screened DS-CUR of one owner's corpus.
- The `note-fill` de result rests on 3 songs with 31 moved syllables; with differences that are zero or positive the bootstrap bound is above zero almost by construction. Four variants per language were compared against one reference without a multiplicity correction.
- ST2 `voiced` notes were chosen from DS-DEV results; their own onset quality is limited ([st2-l1](st2-l1.md) §3.2). The constants of the variants are untuned proposals; this does not show that note information cannot help.
- Reference onsets are community `.txt` timing, not annotated acoustic onsets.
- DS-DEV selection bias; only a held-out run confirms (KPI-G40).

## 5. Recommendations `[PROPOSAL]`

1. Score the remaining 58 songs (resumable run) before the cto relies on the keep decisions.
2. Do not add `note-snap`, `note-snapfill` or the offset check to the L2 run on this evidence. If rule 3 keeps `note-fill` for de on the full sample, weigh its size (below 0.001) against the added dependency of ST3 on ST2.
3. Plan SP-F6 plain lyrics with line-level sync as the dependable part; measure real user-style text before promising syllable sync.
4. OQ-30: counting text syllables only would remove the `~` part of the plain-lyrics loss (en −0.037 instead of −0.057).

## 6. Licences and admission

No new component or weight. The ST3-A weights stay eval-only as registered ([third-party.md](../../legal/third-party.md)); `MMS_FA` was not run.

## 7. Reproduce

Commands: [experiment README](../../../experiments/DR-EX09-st3a/README.md#reproduce-iteration-2). No weights, audio, lyrics or per-song rows are committed.
