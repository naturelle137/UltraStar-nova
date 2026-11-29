---
id: src-00
title: CEO brief and decisions of 2026-11-29 (strategic planning and project initialization order)
source: project owner (CEO) order "UltraStar nova – Strategic Planning and Project Initialization" + clarifications in the same session
date: 2026-11-29
language: en (condensed from de)
status: source  # do not edit; supersede only via ADR
precedence: newer than src-01..src-07; where it conflicts with them, this brief prevails (see docs/sources/README.md contradiction log)
---

# CEO brief 2026-11-29

## Intent

| ID | Statement | Kind | Binding |
|---|---|---|---|
| CEO-01 | Goal is working software. This is a development project, not a large research project; some research is necessary. | intent | binding |
| CEO-02 | Develop strategic, tactical, technical and organisational planning on the basis of the project sources and prepare the repository for largely autonomous software development by AI agents. | intent | binding |
| CEO-03 | Project sources are binding where not marked provisional/open. Distinguish: existing project decisions, derived consequences, new decisions, proposals, working hypotheses, open decisions. Do not replace existing decisions on your own; document contradictions and their handling. | rule | binding |
| CEO-04 | The four strategic fields (F1 Karaoke and player experience, F2 Music access and song library, F3 Automatic song preparation, F4 Technical accessibility) are "already defined"; the two top-level breakthrough goals (BZ1, BZ2) are "existing"; the subordinate Hoshin X-matrix for automatic song preparation is "already intended". These recommendations of src-04/05/06 are thereby adopted. | adoption | binding |
| CEO-05 | ~500 complete UltraStar songs (audio, video, cover, UltraStar .txt; playable in UltraStar Deluxe) can be provided by the owner for analysis and training. | resource | binding |

## Task order (sequential; results of a task are binding context for later ones)

| ID | Statement | Kind | Binding |
|---|---|---|---|
| CEO-10 | Task 1: subordinate Hoshin X-matrix for automatic song preparation, linked to both breakthrough goals. Strands: vocal separation & instrumental generation; musical transcription; lyrics recognition & synchronisation; integration into playable song data; transition offline → live. Define strategic goals, development paths, solution alternatives, dependencies, success criteria, risks, fallbacks; Hoshin Kanri relations goal↔measure↔criterion. No choice of concrete AI models, languages, libraries, frameworks. Not an isolated AI research project. | task | binding |
| CEO-11 | Task 2: verifiable strategic intermediate goals using technological and product maturity levels instead of rigid calendar annual goals. Examine building product capabilities, technology maturity, functional dependencies, parallel capabilities, required feasibility proofs, alternative paths, integrated product milestones. Maturity verified by actually achieved capabilities. No forced linear order. | task | binding |
| CEO-12 | Task 3: measurable target values and success criteria (KPIs, targets & tolerances, measurement procedures, reference conditions, test/validation methods, acceptance criteria). Distinguish mandatory requirements, aspired targets, provisional hypotheses, experimentally-to-be-determined thresholds. No pseudo-precise values without basis; otherwise describe the procedure to determine them. Distinguish proof of technical feasibility from proof of sufficient product quality. | task | binding |
| CEO-13 | Task 4: one integrated strategic roadmap over the four fields as coordinated strands synchronised by shared product milestones (explicitly not four independent roadmaps). Contents: intermediate goals/target states, priorities, product capabilities, technology maturity, dependencies, measurable criteria, decision points, alternative paths, cross-cutting milestones. Horizons short/mid/long with decreasing detail. Largely implementation-independent (what/why/dependencies). | task | binding |
| CEO-14 | Task 5: development roadmap derived from the strategic roadmap; may be structured by components/subsystems. Covers feasibility studies/experiments, technology evaluation & selection, architecture, dev environment/toolchain/DX, interfaces, prototypes/PoCs, implementation steps, integration, test & validation programmes, hardware/performance optimisation, MVP and later releases. Identify technical/organisational dependencies; which experiments must precede which architecture/technology decisions. No premature long-term binding technology decisions; consider reversibility and cost of change. Short term concrete enough to derive work packages directly. | task | binding |
| CEO-15 | Task 6: lean project management & governance for autonomous agent development. Owner = CEO-like role; agent system does strategic concretisation, technical leadership, operational planning and execution (analogy for authority, not a hierarchy simulation). Define roles/responsibilities/authority, coordination, strategic & operational planning, agile iterative process, next-milestone planning, DoR/DoD, acceptance criteria, quality management, technical reviews & independent validation, release gates, risk & change management, architecture & decision records, technical debt, knowledge management & context handover, escalation rules, progress reports & decision templates; feedback of experimental findings into development roadmap / strategic roadmap / Hoshin strategy. Scales with project size without big-company overhead. | task | binding |
| CEO-16 | Human input limited to: strategic direction, fundamental product requirements, binding project principles, significant risks, external costs, essential irreversible consequences. Routine/reversible technical decisions and operational measures are taken by agents. Escalations: decision, impact, alternatives, reasoned recommendation — compact. | rule | binding |
| CEO-17 | Task 7: first operational development plan: first milestone, work packages, prioritised tasks, dependencies, responsibilities, expected results, acceptance criteria, required experiments, validation, milestone exit conditions. Concrete enough for agents to start immediately; near-term detailed, later coarse. Actual product implementation is not part of this order. | task | binding |
| CEO-18 | After all tasks: independent cross-cutting consistency review; fix findings within delegated authority; compact management report (results, new decisions, assumptions, risks, open decisions needing human input, file overview, recommended first operational step). | task | binding |

## Language concept

| ID | Statement | Kind | Binding |
|---|---|---|---|
| CEO-20 | Product: MVP German as first UI language; first regular release adds English; internationalisation considered early in architecture and implementation. | requirement | binding |
| CEO-21 | Development language English: source code, identifiers, comments, technical documentation, strategic/organisational documentation, issues, PRs, commit messages. README: German primary, English secondary. | requirement | binding |

## Repository and licensing

| ID | Statement | Kind | Binding |
|---|---|---|---|
| CEO-30 | Software/source code: EUPL v1.2. Project documentation: CC BY-SA 4.0. Official licence texts; scopes documented unambiguously; third-party licences respected and never overwritten by project licences. | decision | binding |
| CEO-31 | Repository files: README.md (DE primary, EN secondary), CONTRIBUTING.md, CODE_OF_CONDUCT.md, AGENTS.md, CLAUDE.md, further basic files where justified. Orient on AeroDash / Grand Coach or established standards. | requirement | binding |
| CEO-32 | AGENTS.md and CLAUDE.md: no redundant or contradictory instructions; one central tool-agnostic source; tool-specific files reference it and add only necessary specifics; respect the real loading mechanisms of the agent tools. | requirement | binding |
| CEO-33 | Brand kit "Neon Brand Kit v0.3" goes into assets/brand/ under CC BY-SA 4.0 (session decision). Trademark clearance of the name remains open. | decision | binding |
| CEO-34 | The ~500-song corpus stays outside the public repository (local path, configured; path supplied by owner when milestone 1 starts). | decision | binding |
| CEO-35 | Deliver directly to main for this initialization; afterwards register the project in Agent HQ with status paused (start after owner's go); then PR flow with required check. | decision | binding |

## Documentation and knowledge management

| ID | Statement | Kind | Binding |
|---|---|---|---|
| CEO-40 | Consistent, traceable, extensible documentation structure covering: vision & mission, strategic fields, top-level and subordinate Hoshin strategy, intermediate goals & maturity levels, KPIs & success criteria, strategic roadmap, development roadmap, governance, operational plan, decision records, open questions & risks. | requirement | binding |
| CEO-41 | Preserve original sources traceably and distinguish them from new/consolidated documents. One authoritative source per binding decision (SSOT); others reference it. Traceability vision/mission → strategic goals → roadmaps → operational measures. Open, versionable, agent-friendly formats (Markdown, optionally Mermaid). | requirement | binding |
| CEO-42 | Human-facing: README, the human part of CONTRIBUTING, CODE_OF_CONDUCT, SECURITY. All other project documentation is optimised entirely for autonomous agents; human readability is not a criterion. No duplication between human contribution rules, AGENTS.md and CLAUDE.md; agent rules are additive; good established practice over special solutions. | decision | binding |
| CEO-43 | Original sources are stored as an English, agent-suited artefact (one or more files), not necessarily human-readable; the original PDF is kept. | decision | binding |

## Principles (apply to planning and later development)

| ID | Statement | Kind | Binding |
|---|---|---|---|
| CEO-50 | Planning serves development and is not an end in itself. | principle | binding |
| CEO-51 | Product value takes precedence over technological self-realisation (guideline for product development). | principle | binding |
| CEO-52 | Technological feasibility must be proven, not presumed. | principle | binding |
| CEO-53 | Long-term visions must not block sensible short-term steps. | principle | binding |
| CEO-54 | Prefer evolutionary, iterative, insight-driven development. | principle | binding |
| CEO-55 | Avoid premature architecture commitments and over-engineering. | principle | binding |
| CEO-56 | Respect the documented resource constraints of the project. | principle | binding |
| CEO-57 | Decisions and assumptions must be traceable. | principle | binding |
| CEO-58 | Existing project decisions must not be changed silently. | principle | binding |
| CEO-59 | Agents act autonomously within their authority. | principle | binding |

## Measurement and test environment

| ID | Statement | Kind | Binding |
|---|---|---|---|
| CEO-60 | Performance/resource measurements are done autonomously on the development PC (i9-10900K, 32 GB, RX 6900 XT, Bazzite-DX) with restricted resources (available cores, RAM, CPU clock where possible, iGPU where possible) as a simulation of the reference hardware. | decision | binding |
| CEO-61 | The ASUS NUC must be operated by the owner personally (install and run the game manually). It must never block development unless strictly technically necessary and not replaceable by simulation on the development PC. | decision | binding |

## Agent system usage for this order

| ID | Statement | Kind | Binding |
|---|---|---|---|
| CEO-70 | Use the existing agent system; coordinating agent orchestrates, distributes, assures quality, integrates. Specialist planning on Claude Opus effort high; review agents Claude Opus effort medium. Per task: read sources → specialist → independent review → fix → consolidate → hand over. Parallel only inside a step; avoid unnecessary agent activity and organisational overhead. | rule | binding (for this order) |
