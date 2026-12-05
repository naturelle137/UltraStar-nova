<!--
SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
SPDX-License-Identifier: CC-BY-SA-4.0
-->
# DR-EX08 L1: ST2 transcription baseline on L1 stems (WP-M1-49)

Disposable spike (ADR-0022): not imported by product or tools. Results: [docs/evidence/reports/st2-l1.md](../../docs/evidence/reports/st2-l1.md).

| Field | Content |
|---|---|
| served capability | TL-P4/TL-P2 + BZ-11, BZ-16 (ML-C12) |
| hypothesis | DR-EX08 L1 part: the baseline pipeline (pYIN-class f0, rule segmentation, beat grid) yields note events on stems with measurable SP-K2/SP-K3 |
| metric | SP-K2, SP-K3 (`usn.metrics`, WP-M1-17) |
| decision rule | no threshold at L1; rules below (written before the sample was scored) |
| timebox | 1 research job (size S); at most one extension by the cto (ADR-0013) |
| stop | ADR-0013 generic; method gains without SP-K6.S transfer (relevant from ML-T2) |
| fallback | ML-A4 contour scoring (SP-F5); classic .txt (SP-F1) |

## Decision rules

1. Sample: every single-voice song of the DS-DEV sample for which DR-EX07 stored stems (run `st1-l1-dev60`). Reference: pitched (normal, golden) notes of the curated .txt.
2. Sources: Spleeter vocal stem (primary), `mask` vocal stem (control), mix (lower anchor), as recommended by st1-l1.md §7.3.
3. Headline (the ML-C12 L1 values): variant `base` = `usn.contour` with its unchanged default parameters on the Spleeter stem, notes without grid quantisation.
4. Diagnostics, fixed here, all reported: `voiced` (`min_probability` 0: pYIN's own voicing decision plus the RMS gate); `+grid` and `+lgrid` (onsets/offsets snapped to a quarter-beat grid on the mix: `usn.beatgrid`, and a constant-tempo line through `librosa.beat.beat_track`); `basicpitch` (pretrained note model, `bp_notes.py`, eval-only); frame-level contour shares.
5. A diagnostic that beats the headline is a candidate for DR-M02, not a selection: no method or parameter is chosen for L2 here (selection ADR and thresholds belong to ML-C12 L2).

One-song smoke test before this file was committed (run `st2-smoke`, first song by id), values seen: SP-K2 match on the Spleeter stem `base` 0.57, `voiced` 0.86, `basicpitch` 0.72; `usn.beatgrid` returned no grid. Consequence: `+lgrid` was added after it; the headline (rule 3) was not changed.

## Contents

| Path | Purpose |
|---|---|
| `st2.py` | harness: `run`, `basicpitch`, `report` (recompute from stored notes) |
| `bp_notes.py`, `requirements-basicpitch.txt`, `models.sha256` | diagnostic note model in its own environment, model file pinned by hash |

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
