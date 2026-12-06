<!--
SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
SPDX-License-Identifier: CC-BY-SA-4.0
-->
# DR-EX09 L1: ST3-A known-lyrics alignment on L1 stems (WP-M1-50)

Disposable spike (ADR-0022): not imported by product or tools. Results: [docs/evidence/reports/st3a-l1.md](../../docs/evidence/reports/st3a-l1.md).

| Field | Content |
|---|---|
| served capability | TL-P4/TL-P1 + BZ-11 (ML-C13) |
| hypothesis | DR-EX09 / ML-F8 (L1 part): on the WP-M1-47 vocal stem, an admissible pretrained aligner places more syllable onsets within the SP-K4 tolerance than the training-free baseline, for each prioritised language (en, de) |
| metric | SP-K4 v2 per language (syllable share; line share) |
| decision rule | below (written and committed before any song was scored) |
| timebox | 1 research job (size S); at most one extension by the cto (ADR-0013) |
| stop | language without admissible model -> line-level for that language; ADR-0013: resource demand above the budget with no reduction path (KPI-G32); no admissible candidate |
| fallback | ML-A3 (SP-F7 line-level / lyrics-free) |

## Decision rules

1. Candidate per language: CTC forced alignment of the whole `.txt` text (timing stripped) against the whole song with the admissible-conditional model of the language (f3-shortlist F3S-05 rank 1: en `wav2vec2-base-960h`, de `wav2vec2-large-xlsr-53-german`), on the Spleeter vocal stem (WP-M1-47 recommendation 3).
2. "Beats the training-free baseline" (`usn.contour` + `usn.align`): paired syllable share difference on the same stem, one-sided 95 % lower bound > 0 (KPI-G07 form, margin 0), per language.
3. Stem: `mask` is the control, the mix the lower anchor (both only on the WP-M1-47 sample songs, for compute time on a shared host); paired differences are reported, no choice is changed at L1.
4. Other languages (every other manifest label, incl. mixed ones): no admitted model -> line-level only (SP-F7); training-free values reported. `MMS_FA` (CC BY-NC, eval-only, ADR-0023) is a diagnostic upper reference in all languages and never enters a recommendation for the product.
5. No SP-K4 threshold is judged (ML-C13 L2). No constant of the method is tuned on the sample.

## Method

- Sample (DS-DEV only, split v2, single-voice songs): the English songs of the WP-M1-47 sample (n = 60 draw) plus **every** German and other-language DS-DEV song. Run order: WP-M1-47 sample, other German, other languages (id order inside each), so a run cut short stays unbiased within a group.
- Reference: all notes of the curated `.txt` (as the WP-M1-47 downstream values), onsets from `usn.gt`.
- Aligner: `ctc_align.py` (30 s emission windows with 2 s context, `torchaudio.functional.forced_align`; no VAD, ASR or line timing; not the WhisperX code, only its aligner model class).
- UltraStar continuation notes (`~`) and other syllables without a vocabulary character are SP-K4 reference entries but carry no acoustic evidence: placed by the fixed rule in the `ctc_align.py` docstring. SP-K4 version 3 (`usn.metrics.sp_k4_song`) counts text syllables only and reports `n_uncounted`.
- Diagnostics (not KPIs): median signed / absolute onset error; `offset_oracle_share` (one constant offset per song taken from the reference).
- Resource profile: indicative, RC-SIM LC-0, 3 songs per model, one Spleeter stem each (separation cost: st1-l1.md §4).

## Deviations (during the run, compute time on a shared host; no method constant changed)

- `MMS_FA` (eval-only diagnostic, rule 4) is not run on the German songs outside the WP-M1-47 sample. Rows scored before the cut keep their values; the report states the n per method.
- A bulk run on the dev PC GPU (ROCm) was tried and dropped after `amdgpu` page faults when a second model was loaded; every counted value is from CPU.

## Reproduce (host, not usn-dev; ADR-0021)

```
# model files per models.yaml (+ DR-EX07-st1/models.yaml for Spleeter) below $USN_MODEL_DIR/<dir>/
V=<dir outside the repo>
uv venv --python 3.10 $V/spleeter && VIRTUAL_ENV=$V/spleeter uv pip install -r ../DR-EX07-st1/requirements-spleeter.txt
uv venv --python 3.11 $V/ctc && VIRTUAL_ENV=$V/ctc uv pip install -r requirements-ctc.txt \
  --extra-index-url https://download.pytorch.org/whl/cpu --index-strategy unsafe-best-match
# from the repository root, through the owner's read-only corpus wrapper; needs the run st1-l1-dev60:
D="with-corpus uv run --project tools python experiments/DR-EX09-st3a/st3a.py"
$D run st3a-l1 --venvs $V           # resumable; holds the RC-SIM host lock per batch of songs
$D rcsim st3a-rcsim --venvs $V      # RC-SIM LC-0, waits for a quiet host
$D report st3a-l1 st3a-rcsim
$D recompute st3a-l1                # SP-K4 version 3 from the stored onsets; reproduces oq28-30-kpi-versions §4.1 (ctc/spleeter en 0.851, de 0.928)
```

In a new tools environment run the baseline once in a single process before `run`: parallel first-time numba compilation of librosa corrupted its cache here (segfault).

Per-song outputs (stems, per-song rows with onset times, no text) stay under `$USN_WORK_DIR/runs/`.

## Iteration 2 (WP-M2-25): note-informed placement, global offset, plain lyrics

Results: [docs/evidence/reports/st3a-iter2.md](../../docs/evidence/reports/st3a-iter2.md). No F judgement, no ML-C13 L2 claim, no admission of weights.

| Field | Content |
|---|---|
| served capability | TL-P4/TL-P1 + BZ-11 (ML-C13) |
| hypothesis | note-informed placement (SP-A3.4) or an offset check raises the SP-K4 syllable share over the L1 candidate for at least one prioritised language (en, de) |
| metric | SP-K4 per language (syllable share; line share and text-syllable share as diagnostics) |
| decision rule | below (written and committed before the sample was scored) |
| timebox | 1 research job (size S); at most one extension by the cto (ADR-0013) |
| stop | ADR-0013 stop criteria |
| fallback | the L1 candidate unchanged; line-level SP-F7 |

### Decision rules of iteration 2

1. Sample: every English and German song of the WP-M1-50 sample (DS-DEV, 47 + 50, including those the L1 run did not reach). Other languages have no L1 candidate; they are counted as not scored.
2. Reference of every pair: the L1 candidate (rule 1 above), recomputed in the same run on the same Spleeter stem; its onsets are compared with the stored L1 rows.
3. A variant is kept for the L2 run, per language, when its paired syllable share difference to the L1 candidate has a one-sided 95 % lower bound above zero (song-level bootstrap). Nothing else is chosen; no constant is tuned on the sample; no SP-K4 threshold is judged.
4. Inputs of a variant never include reference timing.

### Variants (`variants.py`; all constants [PROPOSAL])

| Key | Definition |
|---|---|
| `note-snap` | SP-A3.4. Each text syllable onset moves to the nearest ST2 note onset within 0.15 s, if the order of the syllables stays strict. |
| `note-fill` | SP-A3.4. Syllables without any model character (`~` and the like) take the following ST2 note onsets in order: at least 0.05 s after the previous syllable and before the next text syllable, at most 2.0 s per step; the rest keeps the L1 spacing rule. |
| `note-snapfill` | `note-snap`, then `note-fill`. |
| `offset` | One shift per song for all onsets, from CTC onsets against ST2 note onsets only: the shift in -1.0..+1.0 s (step 0.01) with most text onsets within 0.05 s of a note onset (then the closest fit); applied only if it is at least 0.10 s and matches at least 1.25 times as many onsets as no shift. It cannot see an error that audio-derived onsets share, e.g. a wrong `#GAP` in the `.txt`. |
| `plain` | SP-F6. Input without the author's syllable split and without `~`: words and line breaks of the `.txt`, split by `usn.syllabify` for the language, then the L1 aligner. SP-K4 stays per reference syllable: it counts the onset of the plain syllable that starts at the same character of the same word; a reference syllable without one is unplaced (a miss). Diagnostics: share of reference syllables with such a counterpart, hit share among those. |

ST2 notes: variant `voiced` of WP-M1-49 on the Spleeter stem (its recommendation 1), read from run `st2-l1-dev`; for sample songs that run did not cover, the same `usn.contour` chain is run by `iter2.py`. `voiced` was picked from DS-DEV results (selection bias, R-07).

### Reproduce iteration 2

Environment as above (only `$V/ctc`); needs the runs `st1-l1-dev60`, `st3a-l1`, `st2-l1-dev`.

```
D="with-corpus uv run --project tools python experiments/DR-EX09-st3a/iter2.py"
$D run st3a-iter2 --venvs $V        # resumable; holds the RC-SIM host lock per batch of songs
$D report st3a-iter2                # > docs/evidence/reports/st3a-iter2.json
uv run --project tools pytest experiments/DR-EX09-st3a/test_variants.py
```
