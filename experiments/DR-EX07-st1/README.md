<!--
SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
SPDX-License-Identifier: CC-BY-SA-4.0
-->
# DR-EX07 L1: ST1 separation baseline and pretrained candidates (WP-M1-47)

Disposable spike (ADR-0022): not imported by product or tools. Results: [docs/evidence/reports/st1-l1.md](../../docs/evidence/reports/st1-l1.md).

| Field | Content |
|---|---|
| served capability | TL-P3/TL-P4 + BZ-10, BZ-14 (ML-C11) |
| hypothesis | DR-EX07 / ML-F6 (L1 part): at least one admissible pretrained candidate beats the classical SP-A1.3 baseline on SP-K1 (a) VLI, and its CPU profile in RC-SIM is plausible for MD2 (SP-K8 F: p90 RTF <= 15) |
| metric | SP-K1 (a) VLI (paired by song, KPI-G07); SP-K8/SP-K9 indicative in RC-SIM LC-0 |
| decision rule | below (written after a one-song smoke test, committed before the sample was scored) |
| timebox | 1 research job (size M); at most one extension by the cto (ADR-0013) |
| stop | ADR-0013: resource demand above the budget with no reduction path (KPI-G32); two iterations without improvement beyond noise; no admissible candidate |
| fallback | SP-A1.3 baseline as stem source; SP-F2/F3/F4; ML-A2 if no candidate passes DR-TC01 |

## Decision rules

1. SP-K1 baseline method (input to WP-M1-41): of the two SP-A1.3 variants of `usn.vocalcut` (`centre`, `mask`), the one with the lower (better) mean VLI on the sample, i.e. the stricter anchor.
2. Candidate "beats the baseline": paired VLI difference against that variant, margin 0 (SP-K1 F form, KPI-G07), one-sided 95 % bound.
3. Stem source for WP-M1-49/50: among candidates that are admissible (not eval-only, ADR-0023) and pass rule 2, the one with the lowest mean VLI. If none, the baseline of rule 1.
4. Downstream first values (ML-C11 L1: SP-K2..K4 measured, no threshold) come from `downstream.py` with the training-free chain `usn.contour` + `usn.align` on every vocal stem and on the mix. They are not judged (ML-C11 L2) and do not enter rules 1..3.

## Contents

| Path | Purpose |
|---|---|
| `st1.py` | harness: `run` (sample, separate, score SP-K1 (a) version 3: VLI, ΔL, VLI-L, vectorised equivalent of `usn.metrics.sp_k1_vli`), `rcsim`, `report`, `recompute` (SP-K1 version 3 from the stored stems) |
| `downstream.py` | SP-K2..K4 first values per vocal source (first 20 single-voice songs of the sample in id order) |
| `separate.py` | one-song preparation worker (decode, separate, FLAC stems), CPU only |
| `models.yaml`, `yaml_lite.py` | model manifest (DR-DX07), verified before every run |
| `requirements-*.txt` | pinned per-method environments (not part of `tools/uv.lock`) |

Methods: `centre`, `mask` (SP-A1.3, numpy via tools environment); `spleeter` (2stems, F3S-03 rank 1); `htdemucs` (rank 2, eval-only); `umxhq` (rank 3, eval-only; vocals model plus residual accompaniment, one Wiener iteration).

Sample: n = 60 of the 279 DS-DEV songs of split v2, balanced over all KPI-G16 strata with `usn.corpus.balanced_draw`, seed `st1:20261204`. Per voice-merged reference notes (normal and golden) of the curated .txt.

## Reproduce (host, not usn-dev; ADR-0021)

```
# model files per models.yaml below $USN_MODEL_DIR/<dir>/ (the spleeter archive is unpacked there plus an empty .probe file)
V=<dir outside the repo>
uv venv --python 3.10 $V/spleeter && VIRTUAL_ENV=$V/spleeter uv pip install -r requirements-spleeter.txt
for m in htdemucs umxhq; do uv venv --python 3.11 $V/$m && VIRTUAL_ENV=$V/$m uv pip install -r requirements-$m.txt \
  --extra-index-url https://download.pytorch.org/whl/cpu --index-strategy unsafe-best-match; done
# from the repository root, through the owner's read-only corpus wrapper:
R="with-corpus uv run --project tools python experiments/DR-EX07-st1/st1.py"
$R rcsim st1-rcsim --venvs $V          # RC-SIM LC-0, 3 songs x 5 methods, waits for a quiet host
$R run st1-l1-dev60 --venvs $V         # DS-DEV sample; resumable; holds the RC-SIM host lock per song
$R report st1-l1-dev60 st1-rcsim
$R recompute st1-l1-dev60              # SP-K1 version 3 from the stored stems; reproduces oq28-30-kpi-versions §2.1 (VLI deviation < 0.01 dB)
D="with-corpus uv run --project tools python experiments/DR-EX07-st1/downstream.py"
$D run st1-l1-dev60 && $D report st1-l1-dev60
```

Per-song outputs (stems as FLAC, per-song rows) stay under `$USN_WORK_DIR/runs/`; nothing per-song is committed (M1-R1).
