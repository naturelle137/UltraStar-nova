---
id: ADR-0024
title: Governance model mapped onto Agent HQ – decision rights, escalation, owner input bundles, feedback loop
status: accepted
date: 2026-11-29
authority: agent
reversibility: high
traces: [CEO-15, CEO-16, CEO-35, CEO-57, CEO-59, CEO-61, CEO-70, C-18, TL-R0..TL-R6, TL-11, TL-12, SP-91, ML-91, KPI-G31, SR-DP01..SR-DP13, SR-U1..SR-U6, DR-U1..DR-U3, R-23, GOV-00, GOV-DR1..GOV-DR21, GOV-ES1..GOV-ES7, GOV-OB1..GOV-OB5, GOV-FB1..GOV-FB6]
---

## Context
CEO-15 orders lean governance for autonomous agent development; CEO-16 limits human input to strategic direction, fundamental product requirements, binding principles, significant risks, external costs and irreversible consequences, with compact escalations. Development is executed by Agent HQ, which already has roles (cto, engineer, reviewer, researcher, writer, qa, Stabschef), job kinds, cto cycles, an issue puller, a PR monitor with one review and auto-merge, `hq escalate` with a default-after timeout, a German Telegram board, a daily briefing and a retro/lesson loop (agent-hq AGENTS.md, ceo-directives §1–§17). Earlier docs left authority statements and pointers to governance: ADR-0016 change table, SR-DP authorities, KPI-G31, KPI-G33, ML-A1/A5, TL-R1..R6, SR-U6, DR-U3. R-23 names the owner-input bottleneck. The CEO-70 per-task review regime applies to the bootstrap order only.

## Decision
Use Agent HQ's organisation unchanged and add only project rules in docs/governance/ (governance.md, process.md). Decision rights: one matrix GOV-DR1..DR8 (CEO classes = CEO-16 plus HQ §1/§5/§11 board items) and GOV-DR10..DR21 (agent classes), referencing the existing authority statements as SSOT. Escalation: only CEO classes; never blocking; one `decision_request` issue (English, labels `decision`, `hq:hold`) plus one `hq escalate` (German) whose recommendation is always the reversible default; 168 h default window for non-blocking items; blocking items default to a hold; urgent risks get the reversible in-authority containment first, irreversible acts only on an explicit CEO answer; answers recorded as CEO ADR, answer in the owning doc with the OQ row removed or metrics record; defaulted items listed in the next exit report. Owner input is batched: H1 bundle, one bundle per milestone planning, one per release gate, at most one ad-hoc request per week. Only CEO-ordered owner tasks (CEO-05/CEO-34 corpus, CEO-61 NUC) override HQ §1; agent-derived owner tasks default to no: own recordings are requested only if SP-K6 cannot be judged without them (GOV-HQ4), and cable, labelling/listening and sudo rule (OQ-18, OQ-20, OQ-21) are never bundled and asked only when work is stalled without them (C-19). Strategy and planning doc edits: the cto plan cycle decides and enqueues a `docs` job (writer) whose brief names the decisions. Planning has no calendar cadence: strategic review on SR-U triggers, operational planning at plan close, continuous HQ delivery in between. Findings flow back in three levels (same PR → cto docs job within authority → CEO proposal) with a top-down cascade after CEO records; versions bump in front matter, git is the log. The CEO-70 regime is not the steady state.

## Alternatives considered
| Option | Why not |
|---|---|
| Own project organisation (boards, per-strand agents, sprint cadence) | Parallel to HQ; overhead without decision value (CEO-15 "without big-company overhead", CEO-55). |
| Keep CEO-70 per-task review regime | Contradicts HQ §10/§11; multiplies jobs and reviews. |
| Escalate per decision as it arises | R-23 bottleneck; contradicts HQ §15 (no routine messages). |
| Telegram-only decisions without a repo/GitHub record | Not traceable (CEO-57); Telegram history is not project SSOT. |
| HQ default recommendation = the agent's preferred (possibly irreversible) option | HQ applies it on timeout; silence would approve irreversible acts (HQ §2, SR-PR9). |

## Consequences
AGENTS.md "Decision authority and escalation" points to docs/governance/. `.github/ISSUE_TEMPLATE/decision_request.yml`, `work_package.yml` and the PR template are aligned. HQ changes are recommendations GOV-H1..H3 and GOV-H5..H8 (governance.md §6.1; GOV-H7 is a CEO decision in the first bundle), applied in agent-hq by its own flow. Revisit when a scaling trigger GOV-SC* fires, when the CEO overturns two defaulted decisions in one milestone (window or bundling too loose), or when HQ mechanics change (issue puller kinds, escalation defaults).
