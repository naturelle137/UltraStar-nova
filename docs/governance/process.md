---
id: process
title: Process – planning cadence, DoR/DoD, acceptance, quality and validation, release gates, risk/change/ADR/debt, knowledge and handover, reports, feedback loop
status: approved
version: 0.8
date: 2026-12-30
depends_on: [governance, src-00, hoshin-top-level, hoshin-song-processing, maturity-levels, metrics, strategic-roadmap, development-roadmap, ADR-0002, ADR-0006, ADR-0009, ADR-0012, ADR-0013, ADR-0014, ADR-0016, ADR-0021, ADR-0022, ADR-0023, ADR-0024, ADR-0025]
traces: [CEO-15, CEO-16, CEO-50, CEO-54, CEO-57, CEO-58, CEO-61, ML-01, ML-07, ML-R1..ML-R9, ML-E1..ML-E7, ML-90, ML-91, KPI-G05..G13, KPI-G31, KPI-G40..G44, KPI-G90, VM-06, VM-10, SR-R0, SR-U1..SR-U6, SR-PR3, SR-PR10, DR-U1..DR-U3, DR-REL-R1..R3, TL-11, TL-12, SP-R1..SP-R6, SP-90, SP-91]
prefix: GOV-
---

# Process

Roles, decision classes (GOV-DR*), escalation (GOV-ES*) and HQ mapping (GOV-HQ*): [governance.md](governance.md). HQ mechanics (cto cycle, issue puller, PR monitor, review, merge) are used as they are; this file adds only project rules.

## 1. Planning cadence and flow

| ID | Level | Trigger (no calendar cadence, ADR-0005) | Who / HQ vehicle | Output | Marker |
|---|---|---|---|---|---|
| GOV-P1 | Strategic review | Event-driven, no calendar cadence: ML milestone exit or loss (SR-U1, ML-R9/ML-R3); horizon activation (SR-U2); failed feasibility proof or ADR-0013 stop (SR-U3); CEO decision/OQ answer (SR-U4); milestone-cut or level-2 trigger (SR-U5) | cto plan cycle decides; enqueues one `docs` job (runs as writer; `--model opus`, governance GOV-HQ7) whose brief names the delegated cto decisions | Doc updates within authority per GOV-FB; CEO proposals into the next bundle (GOV-OB1) | triggers [DERIVED SR-U1..U5]; cadence [DECISION ADR-0024] |
| GOV-P2 | Operational planning | Plan close (current `docs/planning/milestone-NN.md` exit conditions met), or the plan has fewer executable WPs than HQ `issue_buffer` and no further WP can be cut from it | cto plan cycle decides the WP cut and priorities; one `docs` job (as GOV-P1) writes the plan, creates the WP issues (`work-package` + `hq:hold`, governance GOV-HQ9) with "blocked by" links and drafts the owner bundle; the next cto plan cycle adds backlog rows (`agent-hq/org/issue-backlog.json`) and removes `hq:hold` per DoR; a WP whose DoR the plan confirms is created without `hq:hold` (GOV-HQ9, ADR-0026) | Next milestone plan from DR §12/§13 rows (DR-U2) in the milestone-01.md format (PL-1, ADR-0026); WP issues; owner bundle (GOV-OB1b); TD budget (GOV-TD3) | [DERIVED DR-U2, SR-U2]; [DECISION ADR-0024] |
| GOV-P3 | Continuous delivery | Always while the HQ project is `active` | HQ cto cycle (`playbooks/cto-cycle.md`), issue puller, PR monitor | Issue → job → PR → one review → auto-merge on `ci-ok` | [SOURCE ADR-0010, HQ §10/§11] |
| GOV-P4 | HQ weekly strategy | HQ schedule | HQ `strategy` job | Checks the project works on its most valuable item (SR-PR3); no doc output unless a GOV-P1 trigger holds | [SOURCE HQ playbooks/strategy.md] |

| ID | Rule | Marker |
|---|---|---|
| GOV-P5 | Work hierarchy: ML milestone (maturity-levels.md §7) ← operational milestone plan (docs/planning/) ← work package (GitHub issue; ID per the plan, e.g. WP-M1-03) ← HQ job ← PR. A WP is size S (one job, one PR), M or L (several PRs under one goal; it lists its milestone PRs, each delivered by one job). One HQ kind per job. | [DECISION CEO, ADR-0026] |
| GOV-P6 | Iteration = continuous flow inside a milestone plan, no sprints: any order the dependencies allow; WIP limits SR-PR10 (one milestone-critical item per strand) and HQ `issue_buffer`/`issue_min_wip`. The cto re-plans inside a plan at any time by a plan-doc PR (GOV-DR15). | [SOURCE SR-PR10, CEO-54] |
| GOV-P7 | Kind routing: implement/fix/docs/research/qa WPs are delivered by the HQ issue puller (backlog `issue_kind` research/qa for research/qa WPs, governance GOV-HQ9); the PR monitor owns PRs of finished docs/qa/research jobs. F3 research jobs carry the ADR-0013 fields (GOV-DOR2). | [DERIVED hq/issue_pull.py] |
| GOV-P8 | Coordination: no meetings or coordination jobs. The cto plan cycle (`playbooks/cto-cycle.md`) is the coordination point: it integrates PRs, resolves stuck work and supplies WPs; strands synchronise only at the sync points of strategic-roadmap.md §5 (SR-SY-*); WIP per SR-PR10; agent disagreements per governance GOV-ES7. | [SOURCE ADR-0019, SR-PR10, HQ playbooks/cto-cycle.md]; [DECISION ADR-0024] |

## 2. Definition of Ready (WP issue; checked by the cto before removing `hq:hold` and setting the backlog row `planned`, governance GOV-HQ9)

| ID | Criterion | Applies to | Marker |
|---|---|---|---|
| GOV-DOR1 | Goal; traceability IDs (WP, DR row, ML capability/level, AC row or KPI); dependencies entered as GitHub "blocked by" links (the puller suspends blocked issues) or resolved. | all | [SOURCE work_package.yml]; [DERIVED hq/issue_pull.py] |
| GOV-DOR2 | Acceptance criteria verifiable, one per line, referencing KPI/suite/AC IDs without restating values (GOV-AC1); validation method and evidence type (ML-E1..E7) named. F3 experiment/research: ADR-0013 fields (served capability TL-P + BZ criterion, hypothesis, SP-K metric, minimum effect size per iteration, decision rule or procedure, timebox, fallback; SP-R1). | all; research | [SOURCE ADR-0013, SP-R1] |
| GOV-DOR3 | Thresholds the WP will be judged against are recorded in metrics.md, or the WP itself runs the VM-10 procedure first (ML-R5). Held-out use planned within KPI-G41. | evidence WPs | [SOURCE ML-R5, KPI-G41] |
| GOV-DOR4 | Inputs available: third-party candidates pre-screened (DR-TC01) and admitted before use beyond reading docs; corpus available (ADR-0012) or the fixture fallback named (DR-DEP01); product code only after DR-AD01 (DR-DEP11); owner input not needed, or its default stated. | all | [SOURCE docs/legal/third-party.md, DR §11] |
| GOV-DOR5 | Size S/M/L stated (M/L: milestone PRs listed), one HQ kind per job, files/areas named where known (lets the cto choose `bounded` for local models, HQ §8). | all | [DERIVED DR-00, HQ §8] |

## 3. Definition of Done (PR; checked by author and reviewer, GOV-RV1)

| ID | Criterion | Basis | Marker |
|---|---|---|---|
| GOV-DOD1 | `scripts/check.sh` green locally; `ci-ok` green on the final head; every commit signed off (DCO, `git commit -s`). Tests prove behaviour (HQ DoD). | CONTRIBUTING.md, HQ AGENTS.md | [SOURCE] |
| GOV-DOD2 | Copyrighted songs, lyrics, UltraStar song .txt files, audio, video and covers are never committed; only tooling, lyric-free manifests and aggregated metrics; per-song outputs under `USN_WORK_DIR`. Media/model-weight extensions blocked by `.gitignore`/`check.sh`; exceptions need a `!` pattern and a register entry. | ADR-0006, docs/legal/third-party.md | [SOURCE] |
| GOV-DOD3 | Every third-party item in the register scope of ADR-0027 has a complete register row before use; eval-only items marked (ADR-0023); dev/build/test tools are covered by the committed lockfile and the automated licence check in `scripts/check.sh`/CI (licence check delivered by WP-M1-02; until then tool dependencies are limited to those added by WP-M1-02 itself). | docs/legal/third-party.md, ADR-0027 | [SOURCE]; scope [DECISION ADR-0027] |
| GOV-DOD4 | UI code: no hard-coded user-facing strings; catalogue entries; KPI-09 suite green where it exists. | ADR-0002 | [SOURCE] |
| GOV-DOD5 | Evidence-producing work: report under `docs/evidence/reports/` with KPI-G42 stamps and KPI-G12 content; held-out runs in the ledger; credit proposals per GOV-V1/V2. | ADR-0022, KPI-G12, KPI-G40, KPI-G42 | [SOURCE] |
| GOV-DOD6 | Docs: status markers on substantive statements; IDs stable; SSOT respected (reference, not restate); affected docs and registers updated in the same PR; `[DECISION]` ↔ ADR; front-matter version bumped (GOV-FB6). | ADR-0008, CONTRIBUTING.md | [SOURCE] |
| GOV-DOD7 | PR description = handover block GOV-HO1, ending with `Erstellt von: <Provider> <Model>`. `Closes #N` only for full WP scope, otherwise `Refs #N` + `next`. | HQ §11, roles/engineer.md | [SOURCE] |
| GOV-DOD8 | One independent review without an open blocking finding (HQ §11); fix round done if CHANGES. A plan-sync PR (GOV-Q2) needs none. | HQ §11 | [SOURCE] |

## 4. Acceptance criteria handling

| ID | Rule | Marker |
|---|---|---|
| GOV-AC1 | WP criteria reference KPI IDs, VM-01 suites, AC-* rows, tests or demos; thresholds are read from metrics.md at the version stamped in the evidence (KPI-G01). | [SOURCE KPI-G01] |
| GOV-AC2 | Milestone acceptance = AC-* checklist of metrics.md §9 + required levels of maturity-levels.md §7 (ML-R9). Plan exit conditions reference them and add only operational items (e.g. WPs merged). | [SOURCE ML-R9, metrics.md §9] |
| GOV-AC3 | Changing WP criteria: cto, before the job starts; during a job only narrowing, noted in the PR. Changing AC-* rows or thresholds: metrics.md §11 change authority; never after seeing the judged result (ML-R5). | [SOURCE ADR-0016, ML-R5] |
| GOV-AC4 | Unmet criterion at PR time = partial delivery (`Refs #N`, `next`), never a silent scope cut. | [SOURCE roles/engineer.md] |

## 5. Quality management

| ID | Layer | Mechanism | Marker |
|---|---|---|---|
| GOV-Q1 | Automated gate | `scripts/check.sh` = `ci-ok` (REUSE, links, media guard; plus tooling/product tests as they are added, VM-01) | [SOURCE ADR-0010, VM-01] |
| GOV-Q2 | Independent review | One fresh-session review per PR with checklist GOV-RV1 and the scope checklists GOV-RV2..RV4 (HQ §11). Exception: a PR that only brings `docs/planning/` to the current state (label `plan-sync`) merges on green CI without a review (CEO, ADR-0025) | [SOURCE HQ §11]; [DECISION ADR-0025] |
| GOV-Q3 | Evidence validity | Measurement-validity rules are blocking in evidence PRs: KPI-G05 (RC/LC/DS match), KPI-G06..G09 (judgement form, unit, CI), KPI-G12 (reporting), KPI-G40..G42 (held-out discipline, cap, stamps), ML-07 (data set per evidence type), ML-R5 (threshold before evidence), KPI-11 (a) scope membership for ML-E4 (R-25) | [SOURCE metrics.md §1.2, §11; maturity-levels.md §2.3] |
| GOV-Q4 | Defect handling | Defects as `bug` issues; severity labels `severity: blocker`/`severity: critical` (HQ puller ordering); a regression of classic play is fixed before new strand work (SR-PR2) | [SOURCE SR-PR2]; [DERIVED hq/issue_pull.py] |
| GOV-Q5 | Learning | Escaped defects and evidence-validity escapes → `escape` in the fix job result, HQ retro → lessons (`project:ultrastar-nova`); an invalid credit is downgraded per ML-R3 in the fixing PR | [SOURCE HQ AGENTS.md Learning, ML-R3] |

### 5.1 Review checklists (reviewer applies GOV-RV1 always, plus the scope the PR declares in its handover block)

| ID | Scope | Checks (blocking = HQ §11 class "directive violation" per governance GOV-HQ3, unless marked note) | Marker |
|---|---|---|---|
| GOV-RV1 | Every PR | DoD GOV-DOD1..DOD8; scope matches the issue; IDs resolve; no restated KPI values; no silent change of [SOURCE] or accepted ADR (CEO-58); no CEO-class decision taken (GOV-DR1..DR8); legal (DOD2, DOD3); i18n (DOD4). Style, naming, optional refactors: note only. | [DERIVED HQ §11, CEO-58] |
| GOV-RV2 | Credit / evidence PR (L1..L5 proposal or evidence report) | Evidence type meets the level's minimum (maturity-levels.md §2.1); ML-R1 lower levels current; ML-R3 no invalidating change since the evidence; GOV-Q3 rules; for L2 the ML-E7 ADR with admission; ADR-0013 record for F3 work. L2/L4/L5 judged evidence: the threshold was on `main` before the run (the KPI-G42 metrics/KPI-block version stamp points to a `main` commit older than the run record); recompute the judged statistic from the stored run outputs (`USN_WORK_DIR`) with the harness report command (DR-N05) and compare with the report. Preconditions: DR-N05 report command exists and the review job can read `USN_WORK_DIR`; otherwise the reviewer checks the stored aggregate and output hashes, and the recomputation is a deliverable of the producing qa job (recorded in the report). | [DERIVED ML-R8, KPI-G42]; [DECISION ADR-0025] |
| GOV-RV3 | Exit PR (ML milestone exit and/or plan close) | Every AC-* row passes with evidence link; required levels credited (ML-R9); batch check of L1/L3 credits since the last exit; registers reviewed (GOV-RK1); critical-path re-assessment (SR-U1); KPI-G44 flagged credits listed; defaulted decisions listed; exit report complete (GOV-RP2). | [SOURCE ML-R8 batch check, SR-U1]; [DECISION ADR-0025] |
| GOV-RV4 | Gate PR | GOV-RG1 conditions; gate package complete (VM-06); decision bundle drafted (KPI-G31, SR-DP06). | [DECISION ADR-0025] |

## 6. Independent validation points (beyond the one PR review)

Principle: validation happens inside the one review of the PR that carries the claim; no extra review, verification or acceptance jobs (HQ §10). The only additions are review scopes and one pre-run approval. [DECISION ADR-0025]

| ID | Claim | Carrier | Validation | Effect on merge | Replaces |
|---|---|---|---|---|---|
| GOV-V1 | L2, L4, L5 credit | PR with evidence report + maturity-levels.md §4 "Current level" update (any producing role) | GOV-RV2 incl. recomputation | Merge = credit | ML-R8 "reviewer check before the cto updates" |
| GOV-V2 | L1, L3 credit | PR with evidence link + level update | GOV-RV1 + evidence link present | Merge = credit; batch-checked at the next exit (GOV-RV3) | ML-R8 "cto credits with evidence link" |
| GOV-V3 | ML milestone exit; plan close | Exit PR (qa job; DR-N29 pattern) with exit report, §7.1 state update, register review | GOV-RV3 | Merge = milestone reached (ML-R9) | — |
| GOV-V4 | Release-milestone gate | GOV-RG1..RG3 sequence | GOV-RV4 + ML-E6 + CEO gate decision | Credits ML-P*/L5 only; holds no release (GOV-RG4) | SR-R0 |
| GOV-V5 | 3rd held-out evaluation in a milestone (KPI-G41) | Ledger note PR (reason, changes since the last run) before the run | GOV-RV1; reviewer approval = merge | Run allowed after merge | — |

## 7. Release-milestone gates and releases (adopts and replaces SR-R0)

| ID | Rule | Marker |
|---|---|---|
| GOV-RG1 | Gate candidate: a release milestone (ML-P2, ML-P4, ML-V3 content, ML-P5, ML-P6) is a gate candidate when (a) every AC row except the ML-E6 row passes in RC-SIM, (b) all required levels are credited except those needing ML-E6, (c) no open `severity: blocker`/`critical` issue, (d) no credit flagged under an outdated RC-SIM version (KPI-G44), (e) a CI build of the assessed commit by the Artefact workflow exists (DR-REL-R1; `workflow_dispatch`, no tag). | [SOURCE SR-R0 (a)(b)]; (c)–(e) [DECISION ADR-0025] |
| GOV-RG2 | Sequence: (1) gate exit PR (GOV-V3 with GOV-RV4) incl. gate package (VM-06, DR-M14); (2) cto sends the gate bundle (GOV-OB1c) as one decision issue + escalation; checklist file via `hq send-file`; (3) owner runs the OA items of the gate on the real NUC (target effort per VM-06) and fills the checklist; (4) a qa job commits the filled checklist as the lyric-free ML-E6 record under `docs/evidence/reports/` and files findings as issues with severity; (5) required item failed → fix, then only the failed items are re-gated in the next bundle, or the CEO records an accepted deviation (KPI-G31); (6) CEO gate decision recorded (GOV-ES6) → credits and milestone state updated in the same PR. No step holds a version number or a release (GOV-RG4). | [SOURCE VM-06, KPI-G31, SR-DP06]; sequence [DECISION ADR-0025] |
| GOV-RG3 | ML-E6 is collected only at release gates and never blocks L1–L4, ML-T* or ML-P1/ML-P3 (ML-R7). Non-release milestones have no owner gate. "Release milestone" and "release gate" name these maturity milestones and their gates; they hold no release (GOV-RG4). | [SOURCE ML-R7, ADR-0009] |
| GOV-RG4 | Release: independent of the gate; agent authority, no CEO go, no release candidate or other pre-release tag. When `main` holds a change its user notices (SR-R4), a release job (1) runs `scripts/changelog-release.py <version>` (version per SR-R5) for the CHANGELOG section; (2) after merge and green `main` CI, with no open `severity: blocker`/`critical` issue, tags `v<version>` on the checked commit; the Artefact workflow publishes the GitHub release with the artefact, the section as notes and the third-party notices (DR-REL-R1, DR-REL-R3). Each change writes `changelog.d/<issue>.md` ([format](../../changelog.d/README.md)), never `[Unreleased]`. Any further channel (store, Flathub) and any version ≥ 1.0.0 need a CEO decision (DR-REL-R2; GOV-DR4). | [SOURCE DR-REL-R2]; [DECISION ADR-0037] |

## 8. Risk, change, decision records, technical debt

| ID | Rule | Marker |
|---|---|---|
| GOV-RK1 | Registers (docs/registers/): any role adds a row in the PR that discovers the item (next free ID). The cto reviews all open risks at every exit PR and when a row's trigger fires (risks.md rule); OQ "needed by" is checked at each milestone planning and due items go into the bundle; TD per GOV-TD*. | [SOURCE risks.md, open-questions.md rules] |
| GOV-RK2 | Change classes: (a) code/tooling → PR; (b) approved planning doc within agent authority → PR with markers and version bump (GOV-FB6); (c) new decision → ADR; (d) change of an accepted ADR → edit that ADR in place with the authority GOV-DR requires (a CEO ADR only by the CEO); a decision deviating from a [SOURCE] → ADR, the source stays unedited; (e) CEO-class change → `[PROPOSAL]` row + decision request; the row changes after the record (GOV-ES6). | [SOURCE CEO-03, CEO-58]; [DECISION ADR-0024] |
| GOV-AD1 | ADR required for: every `[DECISION]`; technology selection (ML-E7); DR-AD* decisions; CEO decisions (authority CEO, written by the cto from the record). Template docs/decisions/0000-template.md; README index row in the same PR. | [SOURCE decisions/README.md] |
| GOV-AD2 | `authority` per GOV-DR; an agent ADR must not have `reversibility: low` (that is GOV-DR6). Status `accepted` on merge (agent) or after the CEO record (CEO). Changed decisions are edited in place, invalid ADRs deleted (rules: docs/decisions/README.md). Numbers: docs/README.md §New IDs. Revisit triggers in "Consequences" are checked at exit PRs. | [SOURCE decisions/README.md]; [DECISION ADR-0024] |
| GOV-TD1 | Record in technical-debt.md every deliberate shortcut that outlives its PR: missing tests, workarounds, duplicated reference/product logic (R-27), kept spike code, pinned outdated versions. Code under `experiments/` is disposable (ADR-0022) and is debt only if imported or kept as product. Non-blocking review notes become at most one follow-up issue (HQ §11) or a TD row if deliberate. | [DERIVED ADR-0022, HQ §11] |
| GOV-TD2 | Each row has interest and payoff trigger (register columns). | [SOURCE technical-debt.md] |
| GOV-TD3 | Budget per milestone plan: all rows whose payoff trigger has fired are scheduled, plus items the cto chooses; an unscheduled fired row needs a recorded deferral reason in the plan. GOV-RV3 checks it. | [PROPOSAL] basis CEO-56 |

## 9. Knowledge management and handover

| ID | Rule | Marker |
|---|---|---|
| GOV-KM1 | SSOT: docs/README.md map; each fact in one place, referenced by ID (ADR-0008). Reading path per job: AGENTS.md → docs/README.md → current milestone plan and the WP → only the IDs the WP references. | [SOURCE ADR-0008, CEO-41] |
| GOV-KM2 | Placement: project facts, decisions, plans → repo docs and ADRs; evidence → `docs/evidence/` (ADR-0022), raw per-song outputs → `USN_WORK_DIR` (ADR-0021); operational state (jobs, escalations, claims) → HQ DB and GitHub; agent-behaviour lessons → HQ lessons (`project:ultrastar-nova`); nothing that is needed later only in `$HQ_JOB_DIR` (pruned). | [DERIVED ADR-0021, ADR-0022, governance GOV-HQ8] |
| GOV-KM3 | Context handover between milestones = exit report (GOV-RP2) + next milestone plan; between jobs = PR handover block (GOV-HO1) + `result.json` `next`. | [DECISION ADR-0024] |
| GOV-HO1 | PR handover block (PR template): Summary · Traceability IDs · Scope declaration (none / credit / exit / gate → GOV-RV2..RV4) · Evidence (links, stamps) · Credits proposed · Decisions (ADRs) and assumptions · Registers touched · Follow-up (≤ 1 issue) or remaining scope · DoD checklist · `Erstellt von:` line. | [DECISION ADR-0024] basis HQ §11 |

## 10. Progress reports

| ID | Report | Content | Channel / location | Marker |
|---|---|---|---|---|
| GOV-RP1 | Daily | Project line in the HQ daily briefing (shipped, in progress, blockers, decisions taken, open escalations); no project-specific daily or weekly report | Telegram via HQ `briefing` | [SOURCE HQ playbooks/briefing.md, HQ §15] |
| GOV-RP2 | Milestone exit report | Front matter (id `exit-<ML or plan ID>`, date, commit) · AC rows with pass/fail and evidence links · credits changed (incl. ML-R3 losses) · agent decisions taken (ADR list) and defaulted escalations (GOV-ES6) · accepted deviations · risks/OQ/TD changes · feedback-loop updates made (GOV-FB) · critical path and next milestone · owner input needed next (bundle link) | `docs/evidence/reports/exit-<ID>.md` in the exit PR; CEO notice = `notification` (kind result, German ≤ 5 lines + link) in the exit job's `result.json` | [DECISION ADR-0024] basis HQ roles/_protocol.md |
| GOV-RP3 | Gate package | Checklist file, install guide, gate bundle | `hq send-file` + decision issue (GOV-RG2) | [SOURCE VM-06] |

## 11. Feedback loop (experimental findings → roadmaps → Hoshin)

```mermaid
flowchart LR
  E[Finding: DR-EX result, evidence report, ADR-0013 stop, failed ML-F, OA finding, CEO decision] --> L1[FB2 same PR: evidence, DR §5 result link, ADR, registers]
  L1 --> L2[FB3 cto docs job: DR, SR, ML, metrics, Hoshin K/M within authority]
  L2 -->|S/P, release roles, Q acceptance, ML-A1/A5 permanent| L3[FB4 CEO: decision request]
  L3 --> D[FB5 top-down cascade: Hoshin → ML/metrics → SR → DR → plan]
  L2 --> P[Next cto cycle / milestone plan]
  D --> P
```

| ID | Rule | Marker |
|---|---|---|
| GOV-FB1 | Findings: experiment results (positive and negative, SP-R6), evidence reports, ADR-0013 stops, failed or passed ML-F proofs, OA findings, escaped defects, CEO decisions and OQ answers. Agent-behaviour findings go to HQ lessons, not to strategy docs. | [SOURCE SP-R6, CEO-15] |
| GOV-FB2 | Level 1, same PR (producing job): evidence report; DR §5 row result link (DR-U1); selection ADR (ML-E7); new R/OQ/TD rows. A TH-X value set via VM-10 is merged to `main` in its own PR before any run whose evidence is judged against it (GOV-RV2). | [SOURCE DR-U1, VM-10] |
| GOV-FB3 | Level 2, within authority: the cto plan cycle decides and enqueues a `docs` job (writer) whose brief names the decisions: development-roadmap.md (DR-U1, DR-U3), strategic-roadmap.md (SR-U1..U4), maturity-levels.md (ML-90; cuts per ML-91), metrics.md (§11 table, KPI-G90), Hoshin K/M quadrants (TL-11, SP-90, SP-91). Timing: immediately for SR-U3 (branch marked, DP opened) and SR-U4; otherwise batched into the next exit PR or strategic review (GOV-P1). | [SOURCE SR-U1..U4, DR-U3, TL-12, SP-91]; batching [DECISION ADR-0024] |
| GOV-FB4 | Level 3, CEO: changes to S or P of either matrix (TL-11, TL-12, SP-90, SP-91), release roles or cuts that change them (ML-91, SR-U5), Q acceptance (OQ-10), ML-A1, ML-A5 permanent, perspectives. The cto writes the proposal as `[PROPOSAL]` rows and puts it in the next bundle (GOV-OB1); defaults per strategic-roadmap.md §6 apply meanwhile. | [SOURCE TL-12, SP-91, ML-91, CEO-16] |
| GOV-FB5 | Top-down cascade after a CEO record: Hoshin → maturity-levels/metrics → strategic-roadmap → development-roadmap → milestone plan, in one cto `docs` PR where possible (SR-U4). | [DERIVED SR-U4, CEO-41] |
| GOV-FB6 | Versioning: front-matter `version` minor bump for edits within agent authority, major bump when S/P, a milestone cut or a release role changes; `date` updated; metrics.md keeps its change log (KPI-G43); no new change-log sections elsewhere (git history is the log). Docs contain only the valid state: what an edit makes invalid is removed in the same PR. Commit message names the trigger ID (e.g. `docs(strategy): re-assess critical path [SR-U1]`). An edit that changes an ID's meaning updates every referencing doc in the same PR. | [SOURCE KPI-G43]; [DECISION ADR-0024] |

"cto (`docs`)" = the cto plan cycle decides; a `docs` job (writer) edits per the brief.

| Document | Edited by (job) | Trigger IDs | CEO approval needed for |
|---|---|---|---|
| docs/strategy/hoshin-top-level.md | cto (`docs`) | TL-11, TL-12 | S, P (GOV-DR1) |
| docs/strategy/hoshin-song-processing.md | cto (`docs`) | SP-90, SP-91 | SP-S, S/P (GOV-DR1) |
| docs/strategy/maturity-levels.md | producing role (§4 levels, GOV-V1/V2), qa (§7.1 state, GOV-V3), cto (rest) | ML-90, ML-91 | release roles, Q acceptance (GOV-DR2) |
| docs/strategy/metrics.md | cto; qa maintains procedures | KPI-G90, §11 table | CEO rows of the §11 table (GOV-DR2) |
| docs/strategy/strategic-roadmap.md | cto (`docs`) | SR-U1..U5 | per §6 DP authority |
| docs/development/development-roadmap.md | producing role (§5 result links), cto (rest) | DR-U1..U3 | — |
| docs/planning/ | cto (`docs`) | GOV-P2, DR-U2 | — |
| docs/governance/ | cto (`docs`) | GOV-DR20 | widening agent authority (GOV-DR20) |
| docs/registers/ | any role | GOV-RK1 | — |
| docs/decisions/ | author of the decision | GOV-AD1, GOV-AD2 | CEO ADRs |

## 12. Resolved pointers and registers

| Item | Resolution |
|---|---|
| ML-R8 "final process: docs/governance/" | GOV-V1, GOV-V2, GOV-RV2, GOV-RV3 (ADR-0025) |
| SR-R0 "to be adopted or replaced" | Adopted and extended by GOV-RG1..RG4 (ADR-0025) |
| SR-U6, DR-U3, SP-R6 feedback process | GOV-FB1..FB6 |
| strategic-roadmap.md §6 "final escalation process" | governance GOV-ES1..ES7 |
| ADR-0013 consequence (fields in DoR) | GOV-DOR2 (not weakened) |
| ADR-0016 consequence (change table, held-out ledger in DoR/DoD/review) | GOV-DOR3, GOV-DOD5, GOV-Q3, GOV-RV2, GOV-V5 |
| ADR-0019 consequence (SR-U triggers, DP authorities) | GOV-P1, GOV-FB3, governance GOV-DR1/DR2/DR14 |
| TL-R1..TL-R6 role set | governance GOV-R1..GOV-R6 |
| New risks | R-29, R-30, R-31 |
