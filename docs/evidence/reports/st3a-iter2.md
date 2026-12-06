---
id: st3a-iter2
evidence: ML-E1 (scripted run) + ML-E2 (DS-DEV sample, RC-DEV)
wp: WP-M2-25 (DR-M03 separable part, DR-EX09 iteration 2)
kpis: SP-K4 v2 (metrics.md 0.12); no threshold judged
tool: experiments/DR-EX09-st3a (iter2.py, variants.py; spike, ADR-0022) + usn.metrics, usn.syllabify, usn.contour, usn.corpus, usn.gt
host: dev PC (i9-10900K, 20 CPUs), host execution (M1-R2), CPU only, shared host; no time or resource value is reported
stamps: split v2 (manifest sha256 2e906d39…); gate list n/a; RC-DEV; RC-SIM and LC n/a; run id st3a-iter2, run commit f9ea845 (second stage at 279bdb9, experiment code and tools/ identical); models and versions experiments/DR-EX09-st3a/models.yaml and requirements-ctc.txt; bootstrap seed 20261206 (paired), usn.metrics default (macro)
data: DS-DEV only (M1-R5); corpus read-only through the owner wrapper
---

# DR-EX09 iteration 2: note-informed placement, offset check and plain lyrics for ST3-A (WP-M2-25)

Aggregates: [st3a-iter2.json](st3a-iter2.json). Per-song rows (onset times, no text) and newly computed notes: `$USN_WORK_DIR/runs/st3a-iter2/`; stems of `runs/st1-l1-dev60` and `runs/st3a-l1`, ST2 notes of `runs/st2-l1-dev`. Run 2026-12-05/06 in two stages of the same resumable run. Variants, constants and rules committed before the sample was scored: [experiment README](../../../experiments/DR-EX09-st3a/README.md#iteration-2-wp-m2-25-note-informed-placement-global-offset-plain-lyrics). No F judgement, no ML-C13 L2 claim, no admission of weights.

## 1. Verdict

All 97 English and German songs of the sample are scored (en 47, de 50; §2).

| Question | Result |
|---|---|
| Hypothesis: note-informed placement or an offset check raises the syllable share for at least one of en, de | **Not met.** No variant has a one-sided 95 % lower bound above zero in either language. |
| Kept for the L2 run (rule 3) | none (en, de) |
| `note-fill` | Not kept. Mean gain en +0.0024 (lower bound −0.0001; 18 songs better, 14 worse, 15 equal), de +0.0002 (lower bound −0.0007; 5 / 5 / 40). |
| `note-snap`, `note-snapfill` | Not kept. `note-snap` is worse in both languages (en −0.0035, de −0.0011); no difference shown for `note-snapfill`. |
| `offset` | Not kept. The check applied a shift to **0 of 97** songs, so it equals the L1 candidate; whether a shifted song would gain is not shown. |
| `plain` (SP-F6 input) | Costs syllable share against the L1 candidate: en −0.076, de −0.036; no song better. Line share unchanged except one line in one en song (§3.4). |
| Candidate for the next level | Unchanged L1 candidate `[PROPOSAL]`. |

## 2. Sample

- Selection: all English and German songs of the [st3a-l1](st3a-l1.md) sample (47 + 50), including the three German songs that run did not reach.
- **Not scored, 9 of the 106 selected songs:** other languages (no L1 candidate, SP-F7).
- Errors: 0. The L1 candidate recomputed here equals the stored L1 onsets on 94 of 94 songs with a stored row (maximum difference 0 s); its means match the L1 report (en 0.831; de 0.923 on the 47 songs of that report, 0.924 on 50).
- ST2 notes (`voiced`): 58 songs from WP-M1-49, 39 computed with the same chain (a check on one stored song reproduced its 509 notes exactly).

## 3. SP-K4 per language and variant (mean over songs [95 % CI], song-level bootstrap)

| Language, n | variant | syllable share (±0.3 s) | median | line share (±0.5 s) | text syllables only (diag.) |
|---|---|---|---|---|---|
| en, 47 | L1 candidate | 0.831 [0.785, 0.868] | 0.851 | 0.845 [0.814, 0.875] | 0.851 [0.806, 0.886] |
| en, 47 | `note-snap` | 0.827 [0.781, 0.865] | 0.849 | 0.842 [0.809, 0.875] | 0.847 [0.801, 0.883] |
| en, 47 | `note-fill` | 0.833 [0.789, 0.870] | 0.857 | 0.845 [0.814, 0.875] | 0.851 [0.806, 0.886] |
| en, 47 | `note-snapfill` | 0.830 [0.785, 0.867] | 0.849 | 0.842 [0.809, 0.875] | 0.847 [0.801, 0.883] |
| en, 47 | `offset` | 0.831 [0.785, 0.868] | 0.851 | 0.845 [0.814, 0.875] | 0.851 [0.806, 0.886] |
| en, 47 | `plain` | 0.755 [0.706, 0.797] | 0.794 | 0.844 [0.814, 0.875] | 0.801 [0.754, 0.838] |
| de, 50 | L1 candidate | 0.924 [0.892, 0.949] | 0.962 | 0.915 [0.879, 0.944] | 0.929 [0.900, 0.953] |
| de, 50 | `note-snap` | 0.923 [0.891, 0.948] | 0.962 | 0.915 [0.879, 0.944] | 0.928 [0.898, 0.952] |
| de, 50 | `note-fill` | 0.925 [0.893, 0.949] | 0.962 | 0.915 [0.879, 0.944] | 0.929 [0.900, 0.953] |
| de, 50 | `note-snapfill` | 0.924 [0.892, 0.948] | 0.962 | 0.915 [0.879, 0.944] | 0.928 [0.898, 0.952] |
| de, 50 | `offset` | 0.924 [0.892, 0.949] | 0.962 | 0.915 [0.879, 0.944] | 0.929 [0.900, 0.953] |
| de, 50 | `plain` | 0.888 [0.857, 0.913] | 0.918 | 0.915 [0.879, 0.944] | 0.902 [0.872, 0.925] |

### 3.1 Paired differences to the L1 candidate (variant − L1)

| Language | variant | syllable share: mean [95 % CI] | one-sided 95 % lower bound | songs better / worse | text syllables: mean [95 % CI] | line share: mean [95 % CI] | kept |
|---|---|---|---|---|---|---|---|
| en | `note-snap` | −0.0035 [−0.0052, −0.0020] | −0.0049 | 9 / 30 | −0.0037 [−0.0054, −0.0021] | −0.0026 [−0.0091, 0.0016] | no |
| en | `note-fill` | +0.0024 [−0.0004, 0.0052] | −0.00007 | 18 / 14 | 0 | 0 | no |
| en | `note-snapfill` | −0.0008 [−0.0041, 0.0026] | −0.0036 | 19 / 26 | −0.0037 [−0.0054, −0.0021] | −0.0026 [−0.0091, 0.0016] | no |
| en | `offset` | 0 | 0 | 0 / 0 | 0 | 0 | no |
| en | `plain` | −0.0756 [−0.0950, −0.0589] | −0.0916 | 0 / 46 | −0.0504 [−0.0632, −0.0388] | −0.0003 [−0.0008, 0.0000] | no |
| de | `note-snap` | −0.0011 [−0.0022, −0.0001] | −0.0020 | 8 / 22 | −0.0011 [−0.0023, −0.0001] | −0.0001 [−0.0016, 0.0011] | no |
| de | `note-fill` | +0.0002 [−0.0009, 0.0014] | −0.0007 | 5 / 5 | 0 | 0 | no |
| de | `note-snapfill` | −0.0007 [−0.0023, 0.0012] | −0.0021 | 8 / 23 | −0.0011 [−0.0023, −0.0001] | −0.0001 [−0.0016, 0.0011] | no |
| de | `offset` | 0 | 0 | 0 / 0 | 0 | 0 | no |
| de | `plain` | −0.0361 [−0.0457, −0.0275] | −0.0440 | 0 / 49 | −0.0277 [−0.0343, −0.0216] | 0 | no |

### 3.2 Where the variants act (pooled hit share, ±0.3 s)

| Language | syllables | without characters (`~`) | `~` hit share: L1 → `note-fill` | text hit share: L1 → `note-snap` | `~` moved by `note-fill` | syllables moved by `note-snap` |
|---|---|---|---|---|---|---|
| en | 19780 | 1284 (6.5 %) | 0.512 → 0.551 | 0.860 → 0.856 | 1045 | 12505 |
| de | 19430 | 337 (1.7 %) | 0.620 → 0.638 | 0.938 → 0.937 | 261 | 14095 |

- `note-fill` can gain at most the missed share of the characterless syllables, which are few (OQ-30). It moves most of them: the pooled `~` hit share rises by 0.039 (en) and 0.018 (de), but songs lose as well as gain.
- `note-snap` moves most text syllables, by at most 0.15 s, and slightly lowers the hit share: on these songs the ST2 note onsets are not a better onset estimate than the aligner.

### 3.3 Offset check

No song passed the gate (shift of at least 0.10 s with 1.25 times as many matches). The gate was not loosened after seeing this. The check compares two audio-derived estimates and cannot see a wrong `#GAP` in the `.txt`.

### 3.4 Plain lyrics

| Language | reference syllables with a counterpart at the same character: all / text | hit share among those |
|---|---|---|
| en | 0.876 / 0.930 | 0.859 |
| de | 0.954 / 0.969 | 0.931 |

- At 35 580 of 35 584 counterparts the plain-lyrics onset equals the L1 onset: the aligner sees the same character sequence. The other 4 lie in two songs whose `.txt` holds two words in one note (an extra word delimiter, or a counterpart that covers only the first part); one of them costs one line in one en song.
- The rest of the difference is reference syllables without a counterpart in the `usn.syllabify` split (all misses): the `~` continuations and split points that differ from the author's.
- For SP-F6 on these songs: line sync is as good as with the `.txt`; syllable highlighting loses the share above. The loss is a mismatch against the author's split, not a timing error.
- The words and line breaks still come from the `.txt`. User text with other wording, missing repeats or other line breaks is not measured.

## 4. Residual bias (R-07) and uncertainties

- DS-DEV comes from the structurally screened DS-CUR of one owner's corpus.
- `note-fill` acts on few syllables: en 1045 moved in 42 songs (18 better, 14 worse), de 261 moved in 28 songs (5 better, 5 worse). The en lower bound is close to zero; the rule was not loosened. Four variants per language were compared against one reference without a multiplicity correction.
- ST2 `voiced` notes were chosen from DS-DEV results; their own onset quality is limited ([st2-l1](st2-l1.md) §3.2). The constants of the variants are untuned proposals; this does not show that note information cannot help.
- Reference onsets are community `.txt` timing, not annotated acoustic onsets.
- DS-DEV selection bias; only a held-out run confirms (KPI-G40).

## 5. Recommendations `[PROPOSAL]`

1. Take the unchanged L1 candidate to the L2 run: no placement variant and no offset check (rule 3).
2. Plan SP-F6 plain lyrics with line-level sync as the dependable part; measure real user-style text before promising syllable sync.
3. OQ-30: counting text syllables only would remove the `~` part of the plain-lyrics loss (en −0.050 instead of −0.076).

## 6. Licences and admission

No new component or weight. The ST3-A weights stay eval-only as registered ([third-party.md](../../legal/third-party.md)); `MMS_FA` was not run.

## 7. Reproduce

Commands: [experiment README](../../../experiments/DR-EX09-st3a/README.md#reproduce-iteration-2). No weights, audio, lyrics or per-song rows are committed.
