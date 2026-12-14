---
id: ADR-0033
title: Admission of Spleeter 2stems, Whisper and Silero VAD weights for the product
status: accepted
date: 2026-12-07
authority: CEO
reversibility: medium
traces: [GOV-DR4, GOV-DR11, ADR-0023, ADR-0027, ADR-0032, F3S-03, F3S-06, F3S-10, WP-M2-34]
---

## Context
The third-party register lists Spleeter 2stems (MIT), Whisper tiny/base/small (MIT) and Silero VAD (MIT) as eval-only: their training data is not itemised by the publishers (F3S-10), which fails admission checklist item 1–4 and makes product use a CEO decision (GOV-DR4). ADR-0023 keeps non-commercial or research-only items eval-only; these licences are permissive.

## Decision
The CEO admits Spleeter 2stems, Whisper and Silero VAD weights for use by the product's song preparation (ADR-0032), accepting the unitemised-training-data risk. They are installed into the model directory (`USN_MODEL_DIR` or `<data dir>/models`), pinned by SHA-256, never committed or fetched in CI. Spleeter runs as an ONNX export of the published checkpoint (`product/prep/export/spleeter_onnx.py`). Other weights still need their own admission; ADR-0023 is unchanged for every other item.

## Alternatives considered
| Option | Why not |
|---|---|
| Keep eval-only, ship without separation/ASR | No song preparation in the product; the CEO goal fails. |
| Train own models | ADR-0011 makes training a triggered fallback; no data or budget for it. |

## Consequences
Register rows of the three weights and of onnxruntime/tf2onnx state product use. Distribution of the weights with a release (notices, download path) is decided with WP-M2-34 MS4 packaging under ADR-0027.

The CEO does not admit the Mel-Band RoFormer Duality KARA2 student weights (lead/backing split, third-party register): mixed gain, worse on live recordings with a singing crowd (crowd notes 5 % → 22 % of note time, `wp-m2-34-lead-gate.md`), and a second unitemised-training-data risk. Crowd and instrument notes on live recordings stay a known limit of song preparation. Re-checked only when a lead/backing model with disclosed training data exists.
