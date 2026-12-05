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
| metric | SP-K4 v1 per language (syllable share; line share) |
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
- UltraStar continuation notes (`~`) and other syllables without a vocabulary character are SP-K4 reference entries but carry no acoustic evidence: placed by the fixed rule in the `ctc_align.py` docstring. Diagnostic `text_syllable_share` leaves them out.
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
```

In a new tools environment run the baseline once in a single process before `run`: parallel first-time numba compilation of librosa corrupted its cache here (segfault).

Per-song outputs (stems, per-song rows with onset times, no text) stay under `$USN_WORK_DIR/runs/`.
