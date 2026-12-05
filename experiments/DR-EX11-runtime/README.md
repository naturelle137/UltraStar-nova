<!--
SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
SPDX-License-Identifier: CC-BY-SA-4.0
-->
# DR-EX11 runtime L1: pretrained ST1 models on an ONNX-class CPU runtime (WP-M2-20)

Disposable spike (ADR-0022): not imported by product or tools. Results: [docs/evidence/reports/dr-ex11-l1.md](../../docs/evidence/reports/dr-ex11-l1.md). No runtime choice (DR-AD06).

| Field | Content |
|---|---|
| served capability | TL-P5, TL-P4 + BZ-15 (ML-C20) |
| hypothesis | DR-EX11 L1 part: >= 1 of htdemucs and umxhq exports to a vendor-neutral CPU runtime and is equivalent to its framework run |
| metric | SP-K1 (a) VLI per song (equivalence); RC-DEV time and peak RSS (diagnostic) |
| decision rule | below (written after export and a parity check on synthetic audio, committed before any runtime stem of a corpus song was scored) |
| timebox | 1 research job (size S); at most one extension by the cto (ADR-0013) |
| stop | ADR-0013 stop criteria; no export path for either model within the timebox: report it |
| fallback | reference framework in a worker process (DR-ARC-B) or another model (DR-EX11); the cto decides |

## Decision rules (equivalence)

1. Songs: 5 drawn with seed `ex11:20261205` from the n=60 DS-DEV sample of WP-M1-47 (`st1.sample(60)`, id order, `random.Random.sample`).
2. Per song and model: framework run (`../DR-EX07-st1/separate.py`) and runtime run (`separate_onnx.py`) on the same host, 8 threads, CPU; SP-K1 (a) VLI of each accompaniment stem (16-bit FLAC) against the mix, reference notes as in DR-EX07.
3. CI [PROPOSAL]: percentile bootstrap of the median over the reference-note frames of the **framework** run of that song (`sp_k1_vli` `diffs_db`), 2000 resamples, seed 20261205, 95 %.
4. A song is within when lower bound <= runtime VLI <= upper bound. A failed runtime run is not within.
5. A model is equivalent when all 5 songs are within. L1 (ML-C20) is proposed when >= 1 model runs and is equivalent.
6. Counts within the CI, the spread of runtime-minus-framework VLI and the sample difference of the stems are reported; the last two are diagnostics and enter no rule.

Runs: `ex11-l1` scored the runtime with the Wiener filter in float32 (commit 069caf3) and showed a numerically broken umxhq residual on a near-mono song. `ex11-l1b` repeats the whole spot check with the filter in float64 under the unchanged rule; it is the reported run, both are in the report.

Timings [PROPOSAL], diagnostic only (no SP-K8 or SP-K9 judgement, no RC-SIM run): the median-duration song of the five; thread caps 1, 2, 4, 8 (`ST1_THREADS`: torch threads, or ONNX Runtime intra-op threads with 1 inter-op thread); 3 repetitions in interleaved order; CPU time per wall time and host load stated per cell.

## Contents

| Path | Purpose |
|---|---|
| `export.py` | exports both models from the pinned files of DR-EX07 to ONNX |
| `separate_onnx.py` | one-song CPU worker on ONNX Runtime; decode and stem encoding imported from DR-EX07 |
| `dsp.py` | numpy STFT/iSTFT |
| `demucs_np.py`, `openunmix_np.py` | steps outside the graphs, ported from Demucs and Open-Unmix (MIT, file headers) |
| `ex11.py` | harness: `run` (spot check), `time` (thread-cap sweep), `diag`, `report` |
| `wiener_diag.py` | umxhq Wiener filter of one song against torch float64 |
| `models.yaml` | exported files with SHA-256, verified before every run |
| `requirements-export.txt`, `requirements-onnx.txt` | pinned environments (not part of `tools/uv.lock`) |

## Reproduce (host, not usn-dev; ADR-0021)

```
# source model files per ../DR-EX07-st1/models.yaml below $USN_MODEL_DIR
V=<dir outside the repo>
for e in export onnx; do uv venv --python 3.11 $V/$e && VIRTUAL_ENV=$V/$e uv pip install -r requirements-$e.txt \
  --extra-index-url https://download.pytorch.org/whl/cpu --index-strategy unsafe-best-match; done
for m in htdemucs umxhq; do uv venv --python 3.11 $V/$m && VIRTUAL_ENV=$V/$m uv pip install -r ../DR-EX07-st1/requirements-$m.txt \
  --extra-index-url https://download.pytorch.org/whl/cpu --index-strategy unsafe-best-match; done
$V/export/bin/python export.py          # writes $USN_MODEL_DIR/ex11-onnx/, prints the hashes
# from the repository root, through the owner's read-only corpus wrapper:
E="with-corpus uv run --project tools python experiments/DR-EX11-runtime/ex11.py"
$E run ex11-l1b --venvs $V && $E time ex11-l1b --venvs $V && $E diag ex11-l1b --venvs $V && $E report ex11-l1b
```

Per-song stems and rows stay under `$USN_WORK_DIR/runs/ex11-l1b/`; nothing per-song is committed (M1-R1).
