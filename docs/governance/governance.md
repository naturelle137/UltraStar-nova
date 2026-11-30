---
id: governance
title: Governance – roles, decision rights, escalation, owner input, decision templates, Agent HQ mapping, scaling
status: approved
version: 0.6
date: 2026-11-30
depends_on: [src-00, hoshin-top-level, hoshin-song-processing, maturity-levels, metrics, strategic-roadmap, development-roadmap, process, ADR-0004, ADR-0009, ADR-0010, ADR-0013, ADR-0014, ADR-0016, ADR-0018, ADR-0019, ADR-0024, ADR-0025]
traces: [CEO-15, CEO-16, CEO-35, CEO-57, CEO-58, CEO-59, CEO-61, CEO-70, C-18, TL-R0..TL-R6, TL-11, TL-12, SP-90, SP-91, ML-91, ML-A1, ML-A5, KPI-G31, KPI-G33, SR-DP01..SR-DP13, SR-PR9, OQ-25, R-23]
prefix: GOV-
---

# Governance

Scope: who decides what in UltraStar nova, how decisions reach the CEO, and how the governance maps onto Agent HQ. Process (cadence, DoR/DoD, quality, validation, release gates, feedback loop): [process.md](process.md). Agent HQ is the execution system; its own rules are referenced, not restated: `agent-hq/AGENTS.md`, `agent-hq/org/ceo-directives.md` (HQ §n below = directive n), `agent-hq/roles/*.md`, `agent-hq/playbooks/*.md`, `agent-hq/config/{hq,portfolio}.toml`.

## 0. Frame

| ID | Statement | Marker |
|---|---|---|
| GOV-00 | Governance = Agent HQ's existing organisation (roles, job kinds, cto cycle, issue puller, PR monitor, one review, auto-merge, escalations, briefing, retro/lessons) plus the project rules in this directory. No parallel organisation, no additional job kinds, no additional review jobs. | [DECISION ADR-0024] basis CEO-15, CEO-70 |
| GOV-01 | The CEO analogy defines decision rights, not a hierarchy: the human owner decides only the classes of CEO-16; agents decide everything else and act without asking (CEO-59, HQ §2). | [SOURCE CEO-16, CEO-59] |
| GOV-02 | Precedence: (1) src-00 and accepted CEO ADRs; (2) HQ directives (`ceo-directives.md`) for execution matters; (3) accepted agent ADRs and approved project docs; (4) HQ AGENTS.md, roles, playbooks. Where an HQ generic rule and a project-specific CEO order differ, the project-specific order prevails for this project (more specific, sources/README.md precedence rule 3); the cases are listed in §6. | [DERIVED sources/README.md precedence, HQ §2] |
| GOV-03 | Lean now: every rule here must be checkable by an agent from repo, GitHub or `hq` state. Additions only via the scaling triggers of §7. | [SOURCE CEO-15, CEO-55]; [DECISION ADR-0024] |

## 1. Roles and responsibilities

Hoshin R quadrant TL-R0..TL-R6 resolve to these roles (C-18). One instance per role; strand planning ownership (SR-S1..SR-S4) lies with the single cto.

| ID | Role | HQ mapping (role file / job kinds) | Responsibilities in UltraStar nova | Produces | Does not |
|---|---|---|---|---|---|
| GOV-R0 | CEO (human owner) | Telegram board; `hq answer`, `/fb`; project status in `portfolio.toml` | Decision classes GOV-DR1..DR8; CEO-ordered owner tasks: corpus provision (CEO-05, CEO-34; OQ-03) and NUC operation (CEO-61: ML-E6 acceptance at release gates, optional RC-SIM-CAL); further owner tasks (OQ-18, OQ-20, OQ-21) only if accepted when asked per GOV-HQ4; own recordings (OQ-16) only under the GOV-HQ4 condition; project go (set HQ status `active`, CEO-35). | CEO decisions (recorded by cto, GOV-ES6); filled OA checklist (qa commits it as the ML-E6 record) | Technical work, reviews, manual tests beyond CEO-61 and accepted owner tasks (HQ §1, C-19) |
| GOV-R1 | cto | `roles/cto.md`; kinds `plan` (cto cycle), `strategy`, `briefing`, `intake`, `retro`, `triage` | Owns Hoshin matrices and strategy docs (TL-11, SP-90, ML-90, KPI-G90, SR-U*, DR-U*) and milestone planning (process.md GOV-P2): the cto plan cycle takes the decisions and enqueues a `docs` job (runs as writer, HQ `ROLE_FOR_KIND`) whose brief names the delegated cto decisions; backlog rows (`agent-hq/org/issue-backlog.json`) and removing `hq:hold` stay with the next cto plan cycle; backlog supply and prioritisation (SR-PR3, SR-PR10, R-16); agent-authority decision points and ADRs (GOV-DR10..DR16); metric change authority (metrics.md §11); catchball proposals and CEO decision bundles; register owner; merge after the fix round (HQ §11). | Decisions, `docs` job briefs, ADRs (via jobs), decision requests, backlog rows | Product code; CEO classes; enqueueing `plan`/`strategy` jobs (HQ AGENTS.md) |
| GOV-R2 | engineer | `roles/engineer.md`; kinds `implement`, `fix` | Product and tooling code, tests, conformance suites (ADR-0020), CI content; ML-E1/ML-E5 evidence; L3 credit proposals in the same PR. | PRs | Merging own PRs; changing CI protection (HQ §11) |
| GOV-R3 | researcher | `roles/researcher.md`; kind `research` | Technology scans and licence pre-screen (DR-N09, DR-TC01); experiments DR-EX* under ADR-0013; ML-E2 dev-subset reports; selection ADR drafts (ML-E7) with third-party admission. Repo deliverables English (CEO-21); the German summary of the HQ role goes only into `result.json`. | Research notes (docs/development/research/), evidence reports, ADR drafts | Admitting components without the checklist (docs/legal/third-party.md) |
| GOV-R4 | qa | `roles/qa.md`; kind `qa` | Measurement and validation: VM-02..VM-05, VM-12 runs, RC-SIM runs (host execution, ADR-0021), ML-E2..ML-E4 reports with KPI-G42 stamps, held-out ledger (KPI-G40), milestone exit pack, release gate package (VM-06); defect issues with severity. | Evidence reports, exit PRs, gate packages, issues | Setting thresholds (cto, VM-10) |
| GOV-R5 | reviewer | `roles/reviewer.md`; kind `review` | Exactly one independent review per PR (HQ §11) using process.md GOV-RV1..RV4; credit and exit validation are review scopes, not extra jobs (ADR-0025). | `VERDICT: APPROVE` / `CHANGES`, merge on APPROVE + `ci-ok` | Re-review after the fix round; more than 3 findings |
| GOV-R6 | writer | `roles/writer.md`; kind `docs` | Human-facing docs (README de/en, install guide, gate-package guide), editorial consistency; executes strategy and planning doc edits exactly as the cto brief decides (all `docs` jobs run as writer). | PRs | Changing [SOURCE]/[DECISION] content |
| GOV-R7 | Stabschef | `roles/stabschef.md`; kind `chat` | Answers CEO questions on the project from docs and `hq status`; turns CEO wishes into jobs; forwards CEO decisions given in chat to the open escalation (GOV-ES6). | Replies, jobs | Deciding CEO classes on the CEO's behalf |
| GOV-R8 | local models | HQ §8; `--profile bounded` / `--provider local` | Bounded jobs with named files and a test command (fixture generators, KAT tests, editorial fixes). Not for edits of SSOT tables in docs/strategy, docs/governance, docs/planning (ID and marker discipline; HQ recommendation GOV-H3). | PRs | — |

Studio is not used by this project. Every producing role may add rows to the registers (docs/registers/); the cto reviews them per process.md GOV-RK1. [DERIVED C-18, TL-R0..R6]

## 2. Decision-rights matrix

Rule: classify every decision by this table before acting. CEO classes are exactly CEO-16 plus HQ §1/§5/§11 board items. Agent classes are taken by the named role without asking; CEO notification is listed where the matrix asks for it. Authority statements of other docs are referenced, not copied; they remain SSOT for their scope. [DECISION ADR-0024] basis CEO-16, HQ §1

### 2.1 CEO classes

| ID | Decision class | Examples (references) | Decides | Escalation trigger (agent action) | Reversibility | Default while unanswered |
|---|---|---|---|---|---|---|
| GOV-DR1 | Strategic direction | Changes to S or P quadrants of either matrix (TL-11, SP-90, SP-91); new level-2 matrix (SR-DP07, ADR-0004); perspective activation (SR-DP13); switch to ML-A1 (SR-DP03); ML-A5 as permanent end state or permanently no live mode (SR-DP09, SR-DP10, OQ-11); 8 GB target class (SR-DP12); change of the reference device (SR-DP02 d) | CEO; cto proposes | Evidence triggers the DP (SR-U3) or a catchball proposal touches S/P | low–medium | DP default of strategic-roadmap.md §6 (always the reversible option, SR-PR9) |
| GOV-DR2 | Fundamental product requirements and release roles | MVP scope (ADR-0015); first-regular-release content (SR-DP08); release roles and milestone cuts that change them (ML-91, SR-U5); Q thresholds marked CEO, Q loosening, accepted Q misses, TH-B-SRC promotion (metrics.md §11 table, KPI-G31, OQ-19); lyrics policy (SR-DP04, OQ-13); release go (SR-DP06) | CEO; cto proposes | Proposal ready, or gate reached (GOV-RG, process.md) | medium | Proposal default (e.g. DR-REL1 option a); no release without go |
| GOV-DR3 | Binding project principles | CEO-50..61, guardrails (C-11), licensing (ADR-0001), language concept (ADR-0002), corpus outside repo (ADR-0006), NUC rule (ADR-0009), first reference system 16 GB NUC (BZ-26; SR-DP02 d), any CEO ADR | CEO | An agent decision would change or weaken one | low | Principle stands |
| GOV-DR4 | Legal, licence, external parties | Product component that is not AGPL-3.0-compatible or of unclear licence, or any change of the project licences (ADR-0001; GPL/AGPL items: admission GOV-DR11); corpus path and permission scope (OQ-03); name/trademark (ADR-0007, R-03); public channel (OQ-26); external/online services and lawful sources (OQ-24); distribution of corpus-trained weights (R-12, ADR-0012); publication under the CEO's name (HQ §1) | CEO | Before the first change that would depend on it | low | Excluded / not published / owner-install only (DR-DEP09) |
| GOV-DR5 | External costs | Paid services, paid compute, hardware purchase, paid datasets/models (HQ §5) | CEO | Before any commitment | low | No cost; free alternative or defer |
| GOV-DR6 | Irreversible consequences | Public release; deletion of owner data or corpus; history rewrite of `main`; change of branch protection, CI bypass or repository access (HQ §11); agent ADR with reversibility `low` | CEO | Before the act | low | Not done |
| GOV-DR7 | Significant risks | Risk with impact H and no mitigation within agent authority (risks.md rule); strategic or irreversible redirect from RC-SIM evidence without RC-SIM-CAL (KPI-G33) | CEO accepts or chooses mitigation; cto proposes | Risk row reaches the condition | — | Mitigation within authority continues; no irreversible redirect |
| GOV-DR8 | Owner time and hardware actions | CEO-ordered: NUC acceptance session (ML-E6, VM-06), corpus provision (OQ-03). Agent-derived, consent needed (C-19): loopback cable (OQ-18), labels/listening (OQ-20), sudo rule (OQ-21). Own recordings (OQ-16): accepted under the GOV-HQ4 condition | CEO accepts/declines | CEO-ordered: bundled per GOV-OB. Agent-derived: only when work is stalled without them (GOV-HQ4) | high | Agent-derived tasks: no (fallbacks of the OQ/DR-DEP rows apply) |

### 2.2 Agent classes

| ID | Decision class | Examples (references) | Decides | Check | Escalation trigger → class | Reversibility | CEO notified |
|---|---|---|---|---|---|---|---|
| GOV-DR10 | Architecture and technology ADRs | DR-AD* decisions at their LRM (development-roadmap.md §3.3); product stack DR-AD01 | cto (researcher/engineer evidence) | PR review | reversibility `low`, licence consequence, principle conflict → DR3/DR4/DR6 | high–medium | DR-AD01 only: notice with veto window (GOV-ES4, OQ-25) |
| GOV-DR11 | Technology selection and third-party admission | ML-E7 selection ADR per strand; register row per admission checklist | cto; researcher prepares | PR review (GOV-RV1 legal row) | item fails checklist item 1–4 for the product → DR4 | high | no |
| GOV-DR12 | Metric changes in agent authority | Rows "cto" of the metrics.md §11 change-authority table (ADR-0016): add/refine KPI, set TH-X F via VM-10, tighten, loosen F with rationale, RC-SIM parameters, new split/gate list; 3rd held-out run (KPI-G41) | cto | reviewer per table | Q of a release milestone, Q loosening, TH-B-SRC → DR2 | high | no (listed in the exit report) |
| GOV-DR13 | Level credits and milestone exits | Credit by merged PR with evidence link (ADR-0025, process.md GOV-V1/V2); ML-R3 downgrades | producing role proposes in the PR; credit = merge after review | GOV-RV2/RV3 | — | high | milestone exit: result notice (GOV-RP2) |
| GOV-DR14 | Decision points in agent authority | SR-DP02 RC-SIM parameters; SR-DP03 per-strand redirects ML-A2..A4 and training fallback ML-A8 (ADR-0011); SR-DP05 data representation; SR-DP09 spike, temporary ML-A5, ML-A6 once KPI-G33 holds; SR-DP10 deferral; SR-DP11 second-platform timing (OQ-22) | cto | PR review of the recording doc change | Option becomes permanent/strategic or affects the H2 critical path (SR-DP11) → DR1/DR7 | high | no (exit report) |
| GOV-DR15 | Planning and prioritisation | Milestone plan, WP cut, issue backlog, capacity per strand (SR-PR3, SR-PR10, R-16), rolling-wave refinement (SR-U2), DR/SR/ML updates within authority, K/M catchball (SP-91) not touching Q acceptance | cto | PR review of plan docs | Change to release roles, S/P, Q acceptance → DR1/DR2 | high | no |
| GOV-DR16 | Experiments | Start, stop, redirect per ADR-0013; one timebox extension | cto; researcher runs | — (recorded in DR §5 and evidence report) | Redirect order exhausted → SR-DP03 (ML-A1 is DR1) | high | no |
| GOV-DR17 | Implementation | Design inside a WP, refactoring, tests, tooling, CI job content (not protection), dependency upgrades of admitted items | engineer | PR review + `ci-ok` | New third-party item → DR11 | high | no |
| GOV-DR18 | Merge | APPROVE + `ci-ok` → auto-merge; after a fix round the cto checks named findings and CI (HQ §11) | reviewer / cto | `ci-ok` | — | high (revert) | no |
| GOV-DR19 | Registers | Add/update OQ, R, TD rows; remove answered OQ rows (register rule) | any role; cto reviews | PR review | R row meets DR7 condition → DR7 | high | no |
| GOV-DR20 | Governance and process | Edits of process.md and of this file that keep or narrow agent authority; HQ usage rules for this project | cto | PR review | Any widening of agent authority, change of a CEO class or of CEO-facing load → CEO (DR3) | high | yes, if CEO-facing (exit report) |
| GOV-DR21 | HQ project settings | Weight, toolbox, gate, disk reserve in `portfolio.toml` (HQ strategy playbook); pause on a real blocker | cto (HQ `strategy`) | HQ deploy flow | Initial activation (`paused` → `active`) is the CEO's go (CEO-35, ADR-0010) | high | activation: CEO acts |

## 3. Escalation rules

| ID | Rule | Marker |
|---|---|---|
| GOV-ES1 | Escalate only GOV-DR1..DR8 items. Everything else is decided by the role named in §2.2; an agent asking the CEO an agent-class question is a process defect (HQ retro signal). | [SOURCE CEO-16, HQ §2] |
| GOV-ES2 | Never block on an escalation: work proceeds on everything else and, for the escalated item, on the stated reversible default. The irreversible option is never taken by default; silence is not approval of it (HQ §2). | [DERIVED SR-PR9, HQ §2] |
| GOV-ES3 | Mechanism: one GitHub issue per request or bundle (English, CEO-21; agents create it with `gh issue create --label decision --label hq:hold --body-file <file>` whose body uses the GOV-T1 headings of `decision_request.yml`) plus one `hq escalate "<German question ≤ 2 lines + issue link>" --recommendation "<reversible default>" --default-after <h>` (German, HQ §15). `--recommendation` is always the reversible default, because HQ applies it on timeout. `hq:hold` keeps the issue puller from treating the request as work. | [DECISION ADR-0024]; HQ mechanism `hq/cli.py escalate` |
| GOV-ES4 | Windows: items with a non-blocking default and agent-notice veto windows (e.g. OQ-25 for DR-AD01): `--default-after 168`. Blocking items (release go, OQ-03): the recommendation is the hold ("no release; continue other work"); on timeout the hold continues and the item is re-raised once in the next bundle, never repeated in between (HQ §15). Urgent significant risk (DR7 with ongoing damage): agents first take the reversible containment within authority (e.g. a committed copyrighted file in the public repo: revert commit removing it, stop the producing job), then `--default-after 4` with "keep the containment" as recommendation; history rewrite or visibility change (GOV-DR6) only on an explicit CEO answer, never by default. | [DECISION ADR-0024] basis HQ §15, R-23 |
| GOV-ES5 | Format: compact decision request GOV-T1 (decision · impact · alternatives · recommendation · default if unanswered · reversibility · deadline/impact of delay · affected IDs). One screen per item; no background prose; link evidence instead. | [SOURCE CEO-16]; [DECISION ADR-0024] |
| GOV-ES6 | Record: the cto transcribes the answer (Telegram `hq answer`, chat via Stabschef, or issue comment) into the issue, closes it, and writes the record: ADR with `authority: CEO` for a decision, the answer in the doc that owns the topic with the OQ row and its references removed, metrics.md CEO decision record for Q items. The cto plan cycle picks up answered and defaulted escalations in cto-cycle step 1 (`hq escalations`). A defaulted escalation is recorded as "defaulted" with the applied default and listed in the next exit report (GOV-RP2) so the CEO can still overturn it. Then SR-U4 updates follow (process.md GOV-FB). | [SOURCE CEO-57]; [DECISION ADR-0024] |
| GOV-ES7 | Disagreement between agents (e.g. reviewer vs author) is settled by HQ §11 (one fix round, cto checks); it never goes to the CEO unless it is a CEO class. | [SOURCE HQ §11] |

## 4. Owner input batching

| ID | Rule | Marker |
|---|---|---|
| GOV-OB1 | Planned bundles: (a) H1 bundle DR-N32 (first, before stack shortlist; includes the GOV-H7 decision, GOV-HQ4); (b) one bundle per milestone planning (items of strategic-roadmap.md §6.1 whose sync point is the next milestone, requested ahead of need); (c) one gate bundle per release gate (KPI-G31 values, SR-DP06 items, ML-E6 package, OQ-26 if public). | [SOURCE DR-N32, KPI-G31, SR §6.1, R-23] |
| GOV-OB2 | Ad-hoc requests outside bundles: only DR7 significant risks, DR6 irreversible acts that cannot wait, or an item whose default would starve the critical path of the next release milestone (SR-PR3). Budget: at most one ad-hoc request per 7 days per project; more needs to be merged into the next bundle. | [DECISION ADR-0024] basis HQ `[learning]` ask budget, R-23 |
| GOV-OB3 | Every bundle item states its non-blocking default (strategic-roadmap.md §6, DR-DEP*); only OQ-03, release go and, if requested, the recordings (SP-K6 only) are blocking (R-23). | [SOURCE R-23, DR §11] |
| GOV-OB4 | Owner effort is stated per item (minutes/hours, from VM-06, VM-07, VM-10, OQ rows) and kept to the CEO-ordered minimum: real NUC only for ML-E6 at release gates and the optional calibration (CEO-61, ML-R7). | [SOURCE CEO-61, ADR-0009] |
| GOV-OB5 | HQ learning asks (`hq ask-feedback`, `[learning]` budget) are separate and governed by HQ; they never carry project decisions. | [SOURCE HQ AGENTS.md Learning] |

## 5. Decision templates

| ID | Template | Fields (in this order) | Where |
|---|---|---|---|
| GOV-T1 | Decision request (single) | Decision needed · Decision class (GOV-DR1..DR8) · Impact (what changes, who/what is affected) · Alternatives (one per line with consequences) · Recommendation and reasoning · Default if unanswered (reversible) · Reversibility · Deadline / impact of delay · Affected docs/IDs · Evidence links | `.github/ISSUE_TEMPLATE/decision_request.yml` (aligned) + `hq escalate` |
| GOV-T2 | Decision bundle | Header: bundle scope (milestone/gate), total owner effort, reply format ("1a 2b 3 ok"). Then items GOV-T1, blocking items first. | one `decision_request` issue, items as numbered sections |
| GOV-T3 | Agent decision notice (veto window) | Decision taken (ADR link) · Why · What a veto would cost now vs later · Window end | `hq escalate` with recommendation "keep the decision"; only where §2.2 says "CEO notified" with veto |
| GOV-T4 | CEO decision record | ADR (`authority: CEO`, decision issue link in Context) or the answer in the doc that owns the topic (OQ row removed); metrics.md CEO record per §11 table | docs/decisions/, owning doc |

## 6. Reconciliation with Agent HQ

| ID | HQ rule | Application in UltraStar nova | Marker |
|---|---|---|---|
| GOV-HQ1 | CEO-70 bootstrap regime (specialist → independent review → fix per planning task, Opus high/medium) | Applies to the initialization order only. It is NOT the steady-state process. Steady state = HQ §10/§11 plus the review scopes of process.md GOV-V1..V4 (no extra jobs). | [SOURCE CEO-70 "binding (for this order)"]; [DECISION ADR-0024] |
| GOV-HQ2 | HQ §10 no continuation, per-step review, inventory or acceptance jobs | Credits, exits and release candidates are validated inside the one review of the PR that carries them (ADR-0025). The milestone exit pack (DR-N29 pattern) and gate package (DR-M14) are deliverables with own outcome, not acceptance jobs. | [DERIVED HQ §10]; [DECISION ADR-0025] |
| GOV-HQ3 | HQ §11 blocking classes (broken function, red CI, security/safety, data loss, directive or vision violation) | "Directive violation" includes binding project rules: accepted ADRs, [SOURCE] rules, docs/legal rules, evidence-validity rules (process.md GOV-RV1/RV2). No new blocking class. | [DERIVED HQ §11, CEO-03, CEO-58] |
| GOV-HQ4 | HQ §1 "never ask the CEO for manual tests or technical work" | Only CEO-ordered owner tasks override HQ §1: NUC operation and acceptance (CEO-61; ML-E6) and corpus provision (CEO-05, CEO-34; OQ-03). Agent-derived owner tasks: the CEO sings own recordings (VM-07) only if SP-K6 cannot be judged without them [DECISION CEO]. Condition: the dataset search (DR-N31) ended with a recorded, reviewed negative finding in OQ-16, and SP-K6 is needed for the next milestone (ML-C15 L2 / ML-P3). Then send one request with the ready VM-07 package (songs, steps, tool, effort, in plain German) in the planning bundle of that milestone; no further consent question. Never request recordings for anything else. Loopback cable (OQ-18), labels/listening (OQ-20) and sudo rule (OQ-21) stay on their fallbacks and are never bundled. Ask for one only when a work package is stalled without it: one short question in plain German that explains what is to be done, what it is for, the effort and what happens without it (GOV-DR8). The first bundle presents GOV-H7 as a CEO decision. Logged as C-19 (docs/sources/README.md). | [SOURCE CEO-05, CEO-34, CEO-61]; [DECISION ADR-0024] |
| GOV-HQ5 | HQ §1 board items vs CEO-16 | Union applies (§2.1): CEO-16 classes plus real money, unrecoverable deletion, licences, publication in the CEO's name, legal claims, repository access. | [DERIVED CEO-16, HQ §1] |
| GOV-HQ6 | HQ §15 Telegram German, no routine messages | CEO receives only: decision requests/bundles (GOV-ES3), milestone-exit result notice (GOV-RP2), release-gate package. The daily HQ briefing carries the project line (process.md GOV-RP1). | [SOURCE HQ §15] |
| GOV-HQ7 | HQ §7 models/effort | Applies unchanged. Milestone planning and strategic reviews are plan work: the cto plan cycle decides and enqueues one `docs` job (runs as writer, `ROLE_FOR_KIND`) with `--model opus`, a `--selection-reason` naming HQ §7 and a brief that names the delegated cto decisions. Backlog rows and removing `hq:hold` stay with the next cto plan cycle. | [DERIVED HQ §7, HQ AGENTS.md] |
| GOV-HQ8 | HQ evidence retention (job dirs are pruned, `[storage]`) | Nothing needed later lives only in `$HQ_JOB_DIR`: evidence reports are committed (ADR-0022), per-song outputs stay in `USN_WORK_DIR` (ADR-0021), handover in the PR (process.md GOV-HO1). | [DERIVED hq.toml storage, ADR-0021, ADR-0022] |
| GOV-HQ9 | HQ issue puller (`hq/issue_pull.py`): kinds implement/fix/docs only; `hq:hold`/`blocked` labels hold; GitHub "blocked by" dependencies suspend; owner-authored issues without a backlog row are eligible | WP issues are created with `gh issue create --label work-package --label hq:hold --body-file <file>` (body with the `work_package.yml` headings; an owner-authored issue without a backlog row is otherwise pulled at once); the cto plan cycle removes the label when DoR holds and sets the row `planned`. WP dependencies are GitHub issue dependencies (process.md GOV-DOR1). Decision issues keep `hq:hold`. research/qa WPs: the issue keeps the `hq:hold` label until the cto enqueues the job (labels hold regardless of the backlog row state, which cto-cycle step 4 may change); the job's PR uses `Refs #N` (a closing reference to a held issue stops the PR monitor); the cto closes the issue after merge. Never set `issue_kind` to research/qa (the puller raises an error for the whole project). PR ownership: the PR monitor owns PRs of implement/fix jobs and the issue puller owns issue-delivery PRs; PRs of directly enqueued research/qa/docs jobs get their one review via cto-cycle step 3. Until GOV-H2/GOV-H8. A backlog row without `issue_kind` runs as `implement` (as `fix` if the issue has a bug/kind:bug or severity: blocker/critical label or a body `Severity:` line); docs WPs set `issue_kind: docs`; never turn a plan's critical flag into a label. A WP whose DoR the milestone plan confirms may be created without `hq:hold` and with backlog state `planned`; GitHub blocked-by links sequence it (ADR-0026). | [DERIVED hq/issue_pull.py, hq/pr_monitor.py] ; issue_kind and gating rule [DECISION ADR-0026] |
| GOV-HQ10 | HQ learning loop (retro, lessons, evolve) | Agent-behaviour lessons → `hq lesson add --scope project:ultrastar-nova`; project knowledge → repo docs (process.md GOV-KM2). Evidence-validity defects found after merge are recorded as `escape` (engineer role) so the retro traces them. | [SOURCE HQ AGENTS.md Learning] |

### 6.1 Recommended Agent HQ changes (not applied; agent-hq is read-only for this task)

| ID | Change | Where | Why | Needed by |
|---|---|---|---|---|
| GOV-H1 | Register project: `status = "paused"`, `issue_pull = true`, `issue_required_check = "ci-ok"`, `merge = "auto"`, `base = "main"`, `gate = "scripts/check.sh"`, `toolbox = ""` until DR-N01 creates `usn-dev`, weight per new-project playbook default; `notes`: "Read AGENTS.md → docs/README.md → current milestone plan (docs/planning/) and the WP → only the IDs it references (GOV-KM1). Corpus outside repo (USN_CORPUS_DIR). Measured runs on host in RC-SIM. research/qa WPs keep label hq:hold until the cto enqueues the job; their PRs use Refs #N (governance GOV-HQ9)." | `config/portfolio.toml` | CEO-35, ADR-0010 | registration |
| GOV-H2 | Allow `issue_kind` research and qa in the issue puller (roles exist); then GOV-HQ9 interim rule is deleted. | `hq/issue_pull.py` | Half the H1 WPs are research/qa (DR-N04..N15) | before many research WPs are queued |
| GOV-H3 | Per-project routing override or cto rule: `docs` jobs touching docs/strategy, docs/governance, docs/planning not local-first. | `config/hq.toml` routing or `roles/cto.md` | ID/marker/SSOT discipline; local docs model is a 9B model. Needed for issue-pulled `docs` WPs touching SSOT docs; planning `docs` jobs already run with `--model opus` (GOV-HQ7) | activation |
| GOV-H5 | Repository setup at registration: labels `hq:hold`, `hq:ready`, `decision`, `work-package`, `bug`, `severity: blocker`, `severity: critical`; branch protection `ci-ok`, 0 approvals, auto-merge, delete-branch-on-merge (ADR-0010); enable GitHub private vulnerability reporting (SECURITY.md). | GitHub (maintainer action, HQ §11) | Puller/monitor semantics | registration |
| GOV-H6 | Optional: `hq escalate --no-default` for blocking items, instead of the reversible-hold recommendation of GOV-ES4. | `hq/cli.py`, `hq/core.py` | Clearer state for blocking items | optional |
| GOV-H7 | CEO decision, presented in the first owner bundle (GOV-OB1 a): HQ §1 exception "owner tasks explicitly assigned or accepted by the CEO for a project". | `org/ceo-directives.md` (CEO) | GOV-HQ4 / C-19 | first owner bundle |
| GOV-H8 | PR-monitor ownership for PRs of research, qa and docs jobs (review → one fix → merge as for implement/fix). | `hq/pr_monitor.py` | Avoids waiting for the next cto cycle (GOV-HQ9) | before many research/qa WPs are queued |

## 7. Scaling: deliberately omitted now, and triggers

| ID | Omitted now | Trigger to add | What is added (smallest form) | Decides |
|---|---|---|---|---|
| GOV-SC1 | Sprints, velocity, time forecasts | An external commitment needs a date | Throughput forecast from HQ job history per milestone | cto |
| GOV-SC2 | Per-strand agent owners | R-16 starvation at two consecutive milestone plannings | Named strand lead per SR-S* in the milestone plan | cto |
| GOV-SC3 | Architecture board / extra ADR review | Two agent ADRs per milestone changed because of a missed cross-cutting effect | Architecture row in GOV-RV1 (interfaces DR-IF*, reversibility) | cto |
| GOV-SC4 | External contribution process (triage, CODEOWNERS, maintainer rights) | First external issue/PR, or a second human contributor | Triage rule (HQ puller already holds external issues), CODEOWNERS for docs/strategy and docs/governance, maintainer decision rights | CEO (repository access, HQ §11) |
| GOV-SC5 | More Hoshin level-2 matrices | SR-DP07 triggers (HKS-32/33/34/36) | New matrix via ADR (ADR-0004) | CEO |
| GOV-SC6 | Release trains, support branches | A second supported release line or a public channel (OQ-26) | Release branch policy and backport rule | cto; channel CEO |
| GOV-SC7 | Separate QA sign-off before releases | Two release gates in a row with a severity-blocker OA finding that CI and review missed | HQ lesson + one added automated check; still no per-step review (HQ §10) | cto via HQ retro |
| GOV-SC8 | Multi-platform governance | SR-DP11 starts the second platform | CI matrix and platform-specific DoD rows | cto |
| GOV-SC9 | Formal risk scoring beyond H/M/L | More than ~40 open risks or two missed risk triggers | Risk exposure ranking in the exit report | cto |

## 8. Registers touched

New: ADR-0024 (governance model), ADR-0025 (validation and release gates); R-29, R-30, R-31. Resolves the governance pointers of ML-R8, SR-R0, SR-U6, DR-U3, TL-R1..R6, ADR-0013/ADR-0016/ADR-0019 consequences (detail in process.md §12).
