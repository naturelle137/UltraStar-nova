---
id: owner-bundle-01
status: sent
issue: 41
traces: [WP-M1-01, DR-N32, GOV-OB1, GOV-T1, GOV-T2, GOV-OB3, GOV-HQ4, SR-H1, R-23]
---

# Owner bundle OB-01 (H1)

Scope: milestone 1 (H1), bundle GOV-OB1 (a). Items and defaults: milestone-01.md §3 (authoritative). Total owner effort: about 10 min (OB-01.1 plus path provision). Blocking: OB-01.1 only (corpus credits); all other items continue on their default (GOV-OB3). Window: `--default-after 168` (GOV-ES4).
Reply format: `1 <path + scope> 2 ok 3 ok 4 ok 5 ok`; `ok` accepts the default, any other text is the answer. Unanswered items keep their default; item 1 stays on hold and is re-raised once in the next bundle (GOV-ES4).
Not asked (GOV-HQ4): loopback cable (OQ-18), labels/listening (OQ-20), sudo rule (OQ-21), own recordings (OQ-16).

## 1. OB-01.1 – Corpus path and permission scope (BLOCKING)

- Decision needed: path for `USN_CORPUS_DIR` (~500 songs) and permission scope: analysis; training only as ADR-0011 fallback; which subsets.
- Decision class: GOV-DR4/DR8 (CEO-ordered, CEO-05/34).
- Impact: corpus-based evaluation and the first corpus credit (ML-C23 L1). Corpus content never enters the repo (AGENTS.md §Music corpus).
- Alternatives: (a) path + analysis-only scope: corpus WPs run. (b) path + analysis and training fallback: additionally allows ADR-0011 training use. (c) no path: corpus WPs wait.
- Recommendation: (a), widen to (b) later when needed; reasoning: smallest permission that unblocks evaluation.
- Default if unanswered: hold. Corpus WPs wait, fixture work continues; re-raised once in the next bundle.
- Reversibility: easy (scope can be widened or withdrawn).
- Deadline / delay / effort: needed by WP-M1-14 (then 22, 40, 47, 49, 50); delay stalls only corpus credits. Effort: minutes plus path provision.
- Affected: OQ-03, ADR-0006, ML-C23, WP-M1-14, WP-M1-22, WP-M1-40, WP-M1-47, WP-M1-49, WP-M1-50.

## 2. OB-01.4 – Preference on product language / UI framework

- Decision needed: any preference or constraint on product programming language or UI framework (`ok` = none).
- Decision class: CEO preference; cto decides (GOV-DR10).
- Impact: DR-AD01 product stack ADR (WP-M1-28, WP-M1-37).
- Alternatives: (a) no preference: cto decides. (b) stated preference or constraint: enters the DR-TE01/02 criteria.
- Recommendation: (a); reasoning: criteria already weight followability for the owner high (DR-TC05).
- Default if unanswered (non-blocking): cto decides by DR-TE01/02 criteria; GOV-T3 veto window after the ADR.
- Reversibility: costly once product code grows; veto before that.
- Deadline / delay / effort: needed by WP-M1-28, WP-M1-37; no delay, default applies. Effort: minutes.
- Affected: OQ-25, DR-AD01, DR-TE01, DR-TE02, DR-TC05.

## 3. OB-01.5 – Distribution channel (early notice)

- Decision needed: owner-installed CI artefact only, or a public channel (releases page, Flathub)?
- Decision class: GOV-DR4.
- Impact: public release and channel part of DR-AD10.
- Alternatives: (a) owner-installable CI artefact only. (b) public channel.
- Recommendation: (a) until the ML-P2 gate.
- Default if unanswered (non-blocking): owner-installable CI artefact only; no public channel, no store submission.
- Reversibility: easy.
- Deadline / delay / effort: needed by the ML-P2 gate; no delay. Effort: minutes.
- Affected: OQ-26, DR-AD10, DR-REL-R2.

## 4. OB-01.7 – Lyrics policy (early notice, answer optional)

- Decision needed: (a) does user-supplied plain lyrics or an embedded lyrics tag count as manual intervention for BZ-11? (b) is automated lyrics acquisition from external services in scope?
- Decision class: GOV-DR2/DR4.
- Impact: TL-K1 definition, SP-P5 scope, SP-M3.
- Alternatives: (a) report TL-K1 variants V0..V2 without headline claim, no external lyrics service. (b) decide now.
- Recommendation: (a); decide at ML-P3 scope.
- Default if unanswered (non-blocking): report TL-K1 variants V0..V2 without headline claim; no external lyrics service.
- Reversibility: easy.
- Deadline / delay / effort: needed by ML-P3 scope (SP-DP04); no delay. Effort: minutes.
- Affected: OQ-13, TL-K1, SP-P5, SP-M3, R-11.

## 5. OB-01.9 – HQ directive exception for owner tasks (GOV-H7)

- Decision needed: add to `org/ceo-directives.md` the HQ §1 exception "owner tasks explicitly assigned or accepted by the CEO for a project".
- Decision class: CEO decision (GOV-DR3).
- Impact: aligns HQ directive with GOV-HQ4 / C-19; without it the project handles owner tasks per C-19 on its own.
- Alternatives: (a) no directive change. (b) add the exception.
- Recommendation: (a) until an owner task is actually stalled.
- Default if unanswered (non-blocking): no directive change; C-19 project handling stands.
- Reversibility: easy.
- Deadline / delay / effort: none. Effort: minutes.
- Affected: GOV-H7, GOV-HQ4, C-19.
