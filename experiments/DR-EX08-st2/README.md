<!--
SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
SPDX-License-Identifier: CC-BY-SA-4.0
-->
# DR-EX08: ST2 transcription on L1 stems

Disposable spike (ADR-0022): not imported by product or tools. Results: [st2-l1](../../docs/evidence/reports/st2-l1.md) (baseline, WP-M1-49), [st2-iter2](../../docs/evidence/reports/st2-iter2.md) (iteration 2, WP-M2-24), [st2-iter3](../../docs/evidence/reports/st2-iter3.md) (iteration 3, WP-M2-33).

## Baseline (WP-M1-49)

| Field | Content |
|---|---|
| served capability | TL-P4/TL-P2 + BZ-11, BZ-16 (ML-C12) |
| hypothesis | DR-EX08 L1 part: the baseline pipeline (pYIN-class f0, rule segmentation, beat grid) yields note events on stems with measurable SP-K2/SP-K3 |
| metric | SP-K2, SP-K3 (`usn.metrics`, WP-M1-17) |
| decision rule | no threshold at L1; rules below (written before the sample was scored) |
| timebox | 1 research job (size S); at most one extension by the cto (ADR-0013) |
| stop | ADR-0013 generic; method gains without SP-K6.S transfer (relevant from ML-T2) |
| fallback | ML-A4 contour scoring (SP-F5); classic .txt (SP-F1) |

### Decision rules

1. Sample: every single-voice song of the DS-DEV sample for which DR-EX07 stored stems (run `st1-l1-dev60`). Reference: pitched (normal, golden) notes of the curated .txt.
2. Sources: Spleeter vocal stem (primary), `mask` vocal stem (control), mix (lower anchor), as recommended by st1-l1.md §7.3.
3. Headline (the ML-C12 L1 values): variant `base` = `usn.contour` with `min_probability` 0.5 (its default at WP-M1-49; `st2.py` pins it) and otherwise default parameters on the Spleeter stem, notes without grid quantisation.
4. Diagnostics, fixed here, all reported: `voiced` (`min_probability` 0: pYIN's own voicing decision plus the RMS gate); `+grid` and `+lgrid` (onsets/offsets snapped to a quarter-beat grid on the mix: `usn.beatgrid`, and a constant-tempo line through `librosa.beat.beat_track`); `basicpitch` (pretrained note model, `bp_notes.py`, eval-only); frame-level contour shares.
5. A diagnostic that beats the headline is a candidate for DR-M02, not a selection: no method or parameter is chosen for L2 here (selection ADR and thresholds belong to ML-C12 L2).

One-song smoke test before this file was committed (run `st2-smoke`, first song by id), values seen: SP-K2 match on the Spleeter stem `base` 0.57, `voiced` 0.86, `basicpitch` 0.72; `usn.beatgrid` returned no grid. Consequence: `+lgrid` was added after it; the headline (rule 3) was not changed.

## Iteration 2 (WP-M2-24)

| Field | Content |
|---|---|
| served capability | TL-P4/TL-P2 + BZ-11, BZ-16 (ML-C12) |
| hypothesis | a second admissible f0 estimator or an added onset cue improves SP-K2 or the onset F over variant `voiced` beyond the paired CI |
| metric | SP-K2 (v3), SP-K3 (v3) |
| decision rule | a variant is a DR-M02 candidate when its paired difference to `voiced` has a 95 % CI above zero (reading: rules 5 and 6) |
| timebox | 1 research job (size S); at most one extension by the cto (ADR-0013) |
| stop | ADR-0013 stop criteria, including two consecutive iterations below noise |
| fallback | ML-A4 contour scoring (SP-F5) |

### Rules (committed before the sample was scored)

Before the commit of these rules the harness ran on synthetic audio only (`selftest`).

1. Sample: the st2-l1 sample (single-voice DS-DEV songs with stored DR-EX07 stems). No other data (M1-R5).
2. Reference variant: `spleeter/pyin` = `voiced` of st2-l1 (the `usn.contour` default since this iteration), recomputed in this run.
3. f0 estimators, each replacing pYIN in the unchanged `usn.contour` note formation (own voicing decision plus the RMS gate; library defaults except range C2..C6 and the 256/22 050 s step): `praat` (Praat autocorrelation through Parselmouth, admissible), `harvest` (WORLD Harvest through pyworld, admissible), `swiftf0` (SwiftF0, eval-only: training data CC BY-NC-SA).
4. Segmentations on the Spleeter stem, for every estimator: plain; `+med` (9-frame running f0 median inside voiced runs before note formation); `+onset` (split notes at `librosa.onset.onset_detect` onsets of the stem, defaults); `+dip` (split at RMS dips below half of the smaller neighbouring maximum); `+syl` (split at ST3-A syllable onsets of run st3a-l1, `ctc/spleeter`); `=syl` (one note per syllable onset, voiced frames up to the next one). A part lasts at least `min_note_s`. A song without a syllable cue keeps its plain notes.
5. Reported per variant: SP-K2 match with CI and its diagnostics; SP-K3 (i) and (ii) as median over songs with CI, onset F, precision, recall; frame diagnostic per estimator and stem. Paired against the reference: SP-K2 match and onset F as mean per-song difference, SP-K3 (i) and (ii) as median per-song difference (songs defined in both), each with a song-bootstrap 95 % CI.
6. DR-M02 candidate: an admissible variant whose CI lies wholly on the better side for SP-K2 match or onset F (SP-K3 (i)/(ii) improvements are reported with it, and any metric it makes worse is named). Variants using `swiftf0`, the `htdemucs`/`umxhq` stems (plain segmentation only, upper reference) or a syllable cue are not admissible candidates here: the first two are eval-only (ADR-0023), the syllable cue needs the lyrics and eval-only-for-now alignment weights and takes the syllable split of the reference .txt, so it is an optimistic bound.
7. No correction for multiple comparisons, no selection, no F judgement, no L2 claim: all variants are compared on DS-DEV (selection bias, KPI-G40).

## Iteration 3 (WP-M2-33)

| Field | Content |
|---|---|
| served capability | TL-P4/TL-P2 + BZ-11, BZ-16 (ML-C12) |
| hypothesis | a segmentation variant improves SP-K2 or the onset F over the st2-iter2 best beyond the paired CI |
| metric | SP-K2 (v3); SP-K3 (v3); VM-09 ground-truth ceiling (frame share and duplicate pairs) |
| decision rule | a variant is a DR-M02 candidate when its paired difference to the st2-iter2 best has a 95 % CI above zero (rules 4 and 5) |
| timebox | 1 research job (size S); at most one extension by the cto (ADR-0013) |
| stop | ADR-0013 stop criteria, including two consecutive iterations below noise |
| fallback | ML-A4 contour scoring (SP-F5) |

### Rules (committed before the sample was scored)

Before the commit of these rules the harness (`iter3.py`) ran on synthetic data only (`selftest`).

1. Sample: the st2-l1 sample (59 single-voice DS-DEV songs with stored DR-EX07 stems). DS-DEV only (M1-R5). Reference notes: pitched notes of the curated .txt.
2. Variants, all on pYIN with the `usn.contour` default on the Spleeter stem (iteration-2 definitions of `+med`, `+onset`, the part length and the splitting unchanged; no constant is tuned):
   - recomputed from iteration 2: `pyin` (= `voiced`), `pyin+med`, `pyin+onset`;
   - new, admissible: `pyin+med+onset` (notes of `+med`, split at the `librosa.onset.onset_detect` onsets; part pitch from the smoothed f0);
   - new, realistic syllabification †: `pyin+rsyl` (split plain notes at the cues below), `pyin=rsyl` (one note per cue, as `=syl` of iteration 2), `pyin+med+onset+rsyl` (`+med+onset` split further at the cues). Cues: the word list comes from the .txt text (timing stripped, letters only); the number of syllables per word comes from `usn.syllabify.syllabify_word` (German and English, other languages one syllable per word; never the .txt split); the onset of a word is the aligned onset of its first note in run st3a-l1 (`ctc/spleeter`, the DR-EX09 alignment of the .txt syllables); syllable onsets inside a word split the voiced time up to the next word's onset into equal parts; a word without an aligned onset, or whose next word has none, gets no inner cue; a song whose onset list does not match its note count keeps its plain notes. † = uses lyrics and the eval-only alignment weights: never an admissible candidate here; the .txt word boundaries and the aligned word onsets make it an optimistic bound.
3. st2-iter2 best (fixed here from st2-iter2.md §4, admissible variants of pYIN only): `pyin+med` for SP-K2 match (largest SP-K2 gain beyond the CI), `pyin+onset` for onset F, SP-K3 (i) and SP-K3 (ii) (largest SP-K3 (i) gain beyond the CI at no SP-K2 loss).
4. Reported per variant: SP-K2 match with CI and diagnostics; SP-K3 (i) and (ii) as median over songs with CI, onset F, precision, recall, generated ÷ reference notes. Paired differences (iteration-2 definition, song bootstrap 95 % CI, seed 20261205) of every variant to `pyin` (`voiced`), `pyin+med` and `pyin+onset`.
5. DR-M02 candidate: an admissible variant whose paired CI against the st2-iter2 best of rule 3 lies wholly on the better side for SP-K2 match (against `pyin+med`) or onset F (against `pyin+onset`); SP-K3 improvements against `pyin+onset` are reported with it and any metric it makes worse beyond the CI is named. Variants marked † are not candidates. No selection, no F judgement, no L2 claim (selection bias, KPI-G40).
6. VM-09 ground-truth ceiling, two parts, neither a threshold. (a) Frame share on the sample: share of reference pitched-note frames matched within ±1 semitone (octave-folded) by `pyin`, `praat`, `harvest`, `swiftf0` on the Spleeter stem and by `pyin` on the htdemucs and umxhq stems (eval-only), and by the union of sources: a frame counts when any source matches it (`reliable`: only frames the source calls voiced; `any`: whatever the voicing decision). The union is an oracle upper bound of choosing among these sources per frame; its complement is the share no source reaches. Mean over songs with song-bootstrap 95 % CI, and the paired difference of each union to `pyin` reliable. (b) Between two independent .txt versions: duplicate pairs inside DS-DEV (same audio hash, or the same normalised folder name with audio durations within 2 s), SP-K2/SP-K3 of each version against the other in both directions. Under VM-09 this part is skipped with a note when fewer than 5 pairs exist; pairs with a song of the held-out split are not read. SP-K2 match is a share of reference note time, so (a) is the ceiling reading of the pYIN SP-K2 match of the same sample.
7. All variants are compared on DS-DEV: no correction for multiple comparisons, no selection, no F judgement, no L2 claim.

## Contents

| Path | Purpose |
|---|---|
| `st2.py` | harness: `run`, `basicpitch`, `report` (recompute from stored notes) |
| `bp_notes.py`, `requirements-basicpitch.txt` | diagnostic note model in its own environment |
| `iter2.py` | iteration-2 harness: `selftest`, `run`, `report`; imports `st2.py` |
| `iter3.py` | iteration-3 harness: `selftest`, `run`, `pairs`, `report`; imports `iter2.py` and `st2.py` |
| `f0_worker.py`, `requirements-f0.txt` | further f0 estimators in their own environment |
| `models.sha256` | model files pinned by hash |

## Reproduce (host, not usn-dev; ADR-0021)

```
V=<dir outside the repo>
uv venv --python 3.10 $V && VIRTUAL_ENV=$V uv pip install -r experiments/DR-EX08-st2/requirements-basicpitch.txt
# from the repository root, through the owner's read-only corpus wrapper; needs the DR-EX07 stems
R="with-corpus uv run --project tools python experiments/DR-EX08-st2/st2.py"
$R run st2-l1-dev --workers 6      # resumable; holds the RC-SIM host lock per batch
$R basicpitch st2-l1-dev --venv $V
$R report st2-l1-dev               # > docs/evidence/reports/st2-l1.json
```

Generated notes and per-song rows stay under `$USN_WORK_DIR/runs/`; nothing per-song is committed (M1-R1).

Iteration 2 (needs the DR-EX07 stems and the DR-EX09 run st3a-l1 for the syllable cue):

```
F=<dir outside the repo>
uv venv --python 3.13 $F && VIRTUAL_ENV=$F uv pip install -r experiments/DR-EX08-st2/requirements-f0.txt
uv run --project tools python experiments/DR-EX08-st2/iter2.py selftest --venv $F
I="with-corpus uv run --project tools python experiments/DR-EX08-st2/iter2.py"
$I run st2-iter2 --venv $F --workers 6   # resumable; holds the RC-SIM host lock per batch
$I report st2-iter2                      # > docs/evidence/reports/st2-iter2.json
```

Iteration 3 (needs the DR-EX07 stems and the DR-EX09 run st3a-l1; `F` as above):

```
uv run --project tools python experiments/DR-EX08-st2/iter3.py selftest --venv $F
J="with-corpus uv run --project tools python experiments/DR-EX08-st2/iter3.py"
$J run st2-iter3 --venv $F --workers 6   # resumable; holds the RC-SIM host lock per batch
$J pairs st2-iter3                       # VM-09 (b): duplicate pairs inside DS-DEV
$J report st2-iter3                      # > docs/evidence/reports/st2-iter3.json
```
