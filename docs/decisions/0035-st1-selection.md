---
id: ADR-0035
title: "ST1 selection (DR-AD05): Spleeter 2stems, baseline centre as fallback"
status: accepted
date: 2026-12-09
authority: cto
reversibility: high
traces: [DR-AD05, DR-M01, M2-C14, ML-C11, ML-D12, ML-D13, ML-F6, DR-EX07, SP-K1, SP-K2, SP-K3, SP-K4, HKS-16, ADR-0013, ADR-0033, WP-M2-30, WP-M2-42]
---

## Context

DR-AD05 asks for the ST1 selection ADR. [st1-l2](../evidence/reports/st1-l2.md) showed on full DS-DEV that Spleeter 2stems beats the SP-A1.3 `centre` baseline on SP-K1 (a) version 3 components (1) and (2). Component (3), downstream SP-K2..K4 with the stem, was open. ADR-0033 admits the weights for the product. [st1-downstream-l2](../evidence/reports/st1-downstream-l2.md) judges the downstream part with the product chain under rules committed before scoring (experiments/DR-EX07-st1/README.md).

## Decision

ST1 uses **Spleeter 2stems** (v1.4.0 weights, ONNX in the product, ADR-0033). The classical `centre` stem stays the fallback of the product (readiness flag, no model) and the SP-K1 baseline; it is not a selected stem.

Measured on all 275 single-voice DS-DEV songs (4 duets excluded by rule; no held-out song):

| Metric | `spleeter` | `centre` | paired difference, one-sided 95 % lower bound |
|---|---|---|---|
| SP-K2 match | 0.702 | 0.236 | +0.452 |
| SP-K3 onset F (diagnostic) | 0.365 | 0.211 | +0.141 |
| SP-K4 syllable share | en 0.082, de 0.117 | en 0.018, de 0.026 | +0.060 (all languages pooled) |
| SP-K3 (i) / (ii) median | 61.1 / 37.3 ms | 4666 / 4666 ms | — |

Rule 7 (non-inferior within −0.02 on all three, components (1) and (2) holding) is met; `spleeter` is superior on all three.

Component (3) is **not held**: the `spleeter` arm misses F on SP-K2 (0.702 against 0.90), SP-K3 (61.1 ms against 36 ms; 37.3 ms against 25 ms) and SP-K4 (en 0.082, de 0.117 against 0.80). **ML-C11 L2 is not credited.** The misses come from the shared chain (pYIN contour, product pairing), not from the stem: the baseline stem is worse on every metric. ML-C12 and ML-C13 L2 are not credited and not judged here; their judgements and selection ADRs (DR-M02, DR-M03) follow the chain changes they need, with ML-C11 L2 credited as ML-D12/ML-D13 require.

## Alternatives considered

| Option | Why not |
|---|---|
| `centre` baseline as ST1 stem | Worse on all three downstream metrics by a wide margin (SP-K2 0.236 against 0.702; median onset error 4.7 s). |
| Wait for a quality-oriented model (htdemucs, umxhq) | Eval-only (ADR-0023), no admitted weights; on the 60-song L1 sample they do not beat Spleeter beyond the CIs ([st1-l2](../evidence/reports/st1-l2.md) §3). |

## Consequences

- The legal row of Spleeter in docs/legal/third-party.md states the selection; admission is ADR-0033 (CEO), training-data risk accepted there.
- Residual risks: the 11 kHz band limit of the 2stems configuration; no listening test (VM-05) and no SDR; one owner's English-heavy corpus (216 of 275 songs English); no held-out confirmation (KPI-G40).
- ML-C11 L2 stays open until downstream F holds on a run with new rules after the chain improved; the next levers sit in ST2/ST3 (octave errors, syllable-to-note assignment, acoustic anchoring, MS3 recommendation 1), not in ST1.
- Reversible: a better admitted separation model replaces this selection by a new decision on the same rules.
