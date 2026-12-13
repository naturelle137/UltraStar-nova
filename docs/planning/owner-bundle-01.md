---
id: owner-bundle-01
status: sent
issue: 41
traces: [WP-M1-01, DR-N32, GOV-OB1, GOV-T1, GOV-T2, GOV-OB3, GOV-HQ4, SR-H1, R-23]
---

# Owner bundle OB-01 (H1)

Scope: milestone 1 (H1), bundle GOV-OB1 (a). Corpus permission is recorded below. OQ-25 is answered by ADR-0028; the distribution channel is decided in ADR-0037; OQ-13 and GOV-H7 defaults are accepted.
Not asked (GOV-HQ4): loopback cable (OQ-18), labels/listening (OQ-20), sudo rule (OQ-21), own recordings (OQ-16).

## 1. OB-01.1 – Corpus path and permission scope

Owner permits analysis, evaluation and training on all 525 songs; path in HQ owner config. ADR-0011 and frozen held-out and gate-list exclusions apply; copyright and distribution rights remain open (ADR-0012, R-12).

## 2. OB-01.4 – Product stack

CEO answer: [ADR-0028](../decisions/0028-product-stack.md); no further veto notice.

## 3. OB-01.5 – Distribution channel (early notice)

- Decision needed: owner-installed CI artefact only, or a public channel (releases page, Flathub)?
- Decision class: GOV-DR4.
- Impact: public release and channel part of DR-AD10.
- Alternatives: (a) owner-installable CI artefact only. (b) public channel.
- Recommendation: (a) until the ML-P2 gate.
- Accepted default: owner-installable CI artefact only; no public channel, no store submission.
- Reversibility: easy.
- Deadline / delay / effort: needed by the ML-P2 gate; no delay. Effort: minutes.
- Affected: DR-AD10, DR-REL-R2.

## 4. OB-01.7 – Lyrics policy (early notice, answer optional)

- Decision needed: (a) does user-supplied plain lyrics or an embedded lyrics tag count as manual intervention for BZ-11? (b) is automated lyrics acquisition from external services in scope?
- Decision class: GOV-DR2/DR4.
- Impact: TL-K1 definition, SP-P5 scope, SP-M3.
- Alternatives: (a) report TL-K1 variants V0..V2 without headline claim, no external lyrics service. (b) decide now.
- Recommendation: (a); decide at ML-P3 scope.
- Accepted default: report TL-K1 variants V0..V2 without headline claim; no external lyrics service.
- Reversibility: easy.
- Deadline / delay / effort: needed by ML-P3 scope (SP-DP04); no delay. Effort: minutes.
- Affected: OQ-13, TL-K1, SP-P5, SP-M3, R-11.

## 5. OB-01.9 – HQ directive exception for owner tasks (GOV-H7)

- Decision needed: add to `org/ceo-directives.md` the HQ §1 exception "owner tasks explicitly assigned or accepted by the CEO for a project".
- Decision class: CEO decision (GOV-DR3).
- Impact: aligns HQ directive with GOV-HQ4 / C-19; without it the project handles owner tasks per C-19 on its own.
- Alternatives: (a) no directive change. (b) add the exception.
- Recommendation: (a) until an owner task is actually stalled.
- Accepted default: no directive change; C-19 project handling stands.
- Reversibility: easy.
- Deadline / delay / effort: none. Effort: minutes.
- Affected: GOV-H7, GOV-HQ4, C-19.
