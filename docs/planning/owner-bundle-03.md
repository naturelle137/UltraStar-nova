---
id: owner-bundle-03
status: draft
traces: [milestone-03, GOV-OB1, GOV-T2, GOV-ES6, GOV-HQ4, KPI-G31, SR-DP06, SR-DP02]
---

# Owner bundle OB-03 (M3)

Items of strategic-roadmap.md §6.1 whose sync point is the ML-P2 gate (GOV-OB1 (b)). Not sent: nothing blocks agent work; the cto decides when to send. Ask the owner in plain German. The gate decision itself is a separate bundle (GOV-OB1 (c), milestone-03.md M3-C01). The distribution channel is decided (ADR-0037) and is not asked. Not asked (GOV-HQ4): loopback cable (OQ-18), listening or labels (OQ-20).

## 1. OB-03.1 – Quality targets before the long measurements

- Decision needed: confirm the Q values marked CEO in metrics.md §5 that AC-P2 uses (dropouts, synchronicity, pitch and timing accuracy, start time, search response, feedback delay).
- Decision class: CEO (KPI-G31).
- Impact: WP-M3-02..07 judge against them; a later tightening needs a new measurement.
- Alternatives: (a) keep the values. (b) change named values.
- Recommendation: (a).
- Accepted default: measure against the values in metrics.md; confirmation happens in the gate bundle.
- Reversibility: easy.
- Deadline / delay / effort: before the gate bundle; no delay. Effort: minutes.
- Affected: OQ-10, AC-P2, M3-C01.

## 2. OB-03.2 – Latency as a product requirement

- Decision needed: should an audio-latency value become binding (OQ-19)?
- Decision class: CEO.
- Impact: classification of KPI-01 and TL-K3.S at the gate.
- Alternatives: (a) measured and judged by feel in the owner test. (b) binding value.
- Recommendation: (a).
- Accepted default: (a).
- Reversibility: easy.
- Deadline / delay / effort: ML-P2 gate; no delay. Effort: minutes.
- Affected: OQ-19, OA-05, OA-06.

## 3. OB-03.3 – Owner session on the NUC (early notice)

- Decision needed: none now. The release needs one session of about 1–2 h on the NUC with the usual karaoke microphone (VM-06). Optional before that: one calibration command (OA-19, WP-M3-12), which also gives the NUC storage size.
- Decision class: CEO task (GOV-HQ4).
- Impact: without the session there is no release; all other work continues. Without calibration RC-SIM stays uncalibrated (R-19, R-20).
- Alternatives: (a) session at the gate, calibration with it. (b) calibration earlier.
- Recommendation: (a).
- Accepted default: (a).
- Reversibility: easy.
- Deadline / delay / effort: at the gate; delays the release only. Effort: 1–2 h.
- Affected: AC-P2 row 9, DR-DEP17, OA-19.

## 4. OB-03.4 – AAC patents before a public build (early notice)

- Decision needed: before the first GitHub release (v0.1.0 tag), accept the unscreened AAC patent exposure, drop M4A/AAC playback, or have it checked (R-36).
- Decision class: GOV-DR4 (legal).
- Impact: every GitHub release is a public download; the tag v0.1.0 waits for this decision.
- Alternatives: (a) decide before the v0.1.0 tag. (b) drop AAC now (7 corpus songs stop playing).
- Recommendation: (a).
- Accepted default: (a); no tag before the decision.
- Reversibility: easy.
- Deadline / delay / effort: before the v0.1.0 tag; no delay. Effort: minutes.
- Affected: R-36, DR-REL-R2, DR-REL-R3, SR-R5.
