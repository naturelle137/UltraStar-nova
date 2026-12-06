<!--
SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
SPDX-License-Identifier: CC-BY-SA-4.0
-->
# DR-EX08: ST2 transcription on L1 stems

Disposable spike (ADR-0022): not imported by product or tools. Results: [st2-l1](../../docs/evidence/reports/st2-l1.md) (baseline, WP-M1-49), [st2-iter2](../../docs/evidence/reports/st2-iter2.md) (iteration 2, WP-M2-24).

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

## Contents

| Path | Purpose |
|---|---|
| `st2.py` | harness: `run`, `basicpitch`, `report` (recompute from stored notes) |
| `bp_notes.py`, `requirements-basicpitch.txt` | diagnostic note model in its own environment |
| `iter2.py` | iteration-2 harness: `selftest`, `run`, `report`; imports `st2.py` |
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
