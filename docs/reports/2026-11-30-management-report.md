---
id: report-2026-11-30-bootstrap
title: Management report – strategic planning and project initialization (CEO order 2026-11-29)
status: final
date: 2026-11-30
traces: [CEO-18]
---

# Management report – strategic planning and project initialization

## 1. Results (all on `main`, each independently reviewed, CI `ci-ok` green)

| # | Deliverable | SSOT |
|---|---|---|
| 0 | Repository foundation: EUPL-1.2 (code) / CC BY-SA 4.0 (docs, brand) / CC BY 4.0 (CoC), REUSE-compliant; README DE/EN; CONTRIBUTING; CoC (Contributor Covenant 2.1); SECURITY; AGENTS.md (central) + CLAUDE.md (`@AGENTS.md`); issue/PR templates; gate `scripts/check.sh` (REUSE, links, media/weights/song-file guard) + CI aggregate `ci-ok`; brand kit | README.md, docs/legal/licensing.md |
| 0 | Project sources: original PDF preserved; English, ID-based source artefact (≈500 entries; the six requested topics: vision & mission, analysis, target systems & platform priorities, four fields, breakthrough goals, matrix structure); CEO brief as source; contradiction log C-01..C-19 | docs/sources/ |
| 1 | Top-level Hoshin X-matrix (BZ1, BZ2) + subordinate X-matrix for automatic song preparation (5 strands, goals, paths, alternatives, risks, fallbacks, corpus use, anti-research guardrail); vision trace | docs/strategy/hoshin-top-level.md, hoshin-song-processing.md |
| 2 | Capability maturity model (L0–L5), 23 capabilities, dependency graph, milestones ML-T1/T2, ML-P1..P6, classic-first path, feasibility proofs, alternative paths | docs/strategy/maturity-levels.md |
| 3 | KPI SSOT: definitions, threshold classes (binding / aspired / hypothesis / experimental with procedure), F vs Q proof, reference conditions incl. rootless NUC simulation profile, data sets, validation methods, owner checklist, milestone acceptance checklists | docs/strategy/metrics.md |
| 4 | One integrated strategic roadmap over F1–F4, synchronised via milestones, 3 horizons, decision points with defaults, branch roadmaps | docs/strategy/strategic-roadmap.md |
| 5 | Development roadmap: subsystems, interface contracts, architecture decision sequence, technology evaluation plan, experiments, dev environment, releases (MVP German UI; first regular release + English) | docs/development/development-roadmap.md |
| 6 | Governance mapped onto Agent HQ: decision rights, escalation, owner-input bundles, DoR/DoD, validation inside the single PR review, release gates, feedback loop experiment → roadmaps → Hoshin | docs/governance/ |
| 7 | Milestone M1 "Evidence baseline and walking skeleton": 37 work packages, created as GitHub issues #1–#37 with blocked-by links; Agent HQ registration (paused) + backlog rows | docs/planning/ |
| 9 | Cross-cutting consistency review: APPROVE; all findings applied | this report |

## 2. New decisions

CEO decisions of this session: ADR-0001..0010 (licensing, language, AGENTS.md, two matrices, maturity levels instead of annual goals, corpus outside repo, brand kit CC BY-SA, agent-optimized docs, NUC simulation profile / NUC never blocks, bootstrap on main + HQ handover).

Agent decisions (authority agent, all reversibility high) — worth your visibility:

| ADR | Decision | Why it matters to you |
|---|---|---|
| 0015 | Classic-first: first product milestone plays existing UltraStar songs; auto-preparation joins at ML-P3; F3 evidence track runs in parallel from day 1 | product direction |
| 0017 | Operational readings of BZ success criteria (e.g. TL-K2 headline excludes song intro; "manual intervention" defined) | interprets your BZ1/BZ2; residual confirmation in OQ-10 |
| 0011 / 0012 | Reuse existing models first; training only as triggered fallback; corpus = evaluation ground truth; corpus-trained weights stay local | how your ~500 songs are used |
| 0023 | Non-commercial / research-only datasets and weights only for local evaluation, never shipped | licence policy |
| 0027 | Third-party register scope: shipped components, weights, datasets, assets; dev tools via lockfile + licence check | licence bureaucracy kept low |
| 0024 / 0025 | Governance on Agent HQ; validation inside the one PR review; release gates end with your NUC acceptance and go | agents defined their own authority boundary |
| 0026 | M1 scope = ML-T1 + product-stack decision + walking skeleton | first milestone cut |
| 0018 | NUC simulation profile v0.1 (rootless: taskset + user scope + ballast) | all performance judgements until calibrated |
| 0013, 0014, 0016, 0019, 0020–0022 | F3 experiment guardrail; maturity model; metric governance; roadmap structure; Python/uv tooling; distrobox `usn-dev` + host execution for measurements; repo layout | technical/organisational routine |

## 3. Key assumptions

- The reference NUC "RNUC14MLK2500002" is not in public listings; the nearest model is a NUC 14 Essential with Intel N250 (4 small cores). The simulation profile assumes this weaker class [HYPOTHESIS] until OQ-01 is answered.
- Existing pretrained components (separation, pitch, alignment) reach usable quality without own training; owner corpus suffices as reference after screening.
- Agent HQ capacity as configured; research/qa work packages run via the cto cycle until HQ supports them in the issue puller (GOV-H2/H8).
- No product language/framework is chosen yet; decided by DR-AD01 after two stack slices (your veto window, OQ-25).

## 4. Main risks (full register: docs/registers/risks.md, R-01..R-35)

| Risk | Mitigation |
|---|---|
| R-20 NUC much weaker than assumed → auto-preparation/live modes hard on target hardware | OQ-01 (one `lscpu`); conservative profile; no strategic redirect on uncalibrated evidence (KPI-G33) |
| R-04/R-05/R-06 separation, transcription, lyrics quality insufficient for scoring | classic-first product value; fallbacks (stored instrumental, user lyrics, reduced scoring); judged by scoring fit, not isolated AI metrics |
| R-01 copyrighted material committed to the public repo | .gitignore + check.sh media/weights/song-file guard; corpus outside repo |
| R-02 non-free model licences | third-party admission checklist; licence is a selection criterion |
| R-34 research/qa latency via cto cycle | apply HQ changes GOV-H2/H8 |
| R-24 dev-PC disk (80 % used) | disk-headroom check in WP-M1-03; outputs only in USN_WORK_DIR |
| R-19 simulation fidelity limits | ballast load, PID-in-scope check, optional calibration |

## 5. Open decisions requiring your input

Bundled: WP-M1-01 sends you one owner bundle (OB-01) after activation; each item has a reversible default; only the corpus path blocks.

| # | Decision | Default if unanswered | When |
|---|---|---|---|
| 1 | **Go: set Agent HQ project status `active`** (config/portfolio.toml) | stays paused | now |
| 2 | OQ-03 corpus path (USN_CORPUS_DIR) and permitted use (analysis / training) | corpus WPs wait; fixture work continues | OB-01 (blocking for ML-T1) |
| 3 | OQ-01 run `lscpu; free -m` on the NUC | N250 hypothesis stays | OB-01 (5 min, high value) |
| 4 | OQ-25 preference product language/UI framework | cto decides after stack slices; veto window | OB-01 |
| 5 | OQ-27 GPL/AGPL libraries or predecessor code (USDX/Performous) in the product | answered 2026-11-30: allowed, combined work AGPL-3.0 (ADR-0028) | done |
| 6 | OQ-17 MVP = classic play on the NUC, German UI, one singer at a time | yes | OB-01 / by ML-P1 exit |
| 7 | Consent to optional owner tasks: own singing recordings (~3 h, OQ-16), loopback cable (OQ-18), labelling/listening (~1.5 h, OQ-20), sudo clock-cap rule (OQ-21) | no; fallbacks apply (synthetic voice; OQ-16 later blocks one ML-P3 KPI) | OB-01 |
| 8 | GOV-H7 HQ directive exception for owner tasks you ordered | no change | OB-01 |
| 9 | OQ-13 lyrics policy (user-supplied lyrics vs recognition; no external lyrics services) | report variants, recognition not required | before ML-P3 |
| 10 | OQ-26 distribution channel; OQ-19 audio latency as binding requirement | CI artefact; measurement only | ML-P2 gate |
| 11 | OQ-02 trademark / final name ("UltraStar") | no public release branding | before first public release |
| 12 | Later gates: Q-threshold confirmations (OQ-10), release go, offline-only end state (OQ-11), 8 GB class (OQ-23), video/online sources (OQ-24) | defaults per SR-DP | at the respective gates |

Recommended Agent HQ changes (agent-side via deploy-hq, no CEO decision needed): GOV-H2 issue puller supports research/qa kinds; GOV-H8 PR monitor owns research/qa/docs PRs; GOV-H3 SSOT docs jobs not local-first. Without them M1 runs, but research/qa work packages are slower (~3 cto cycles each).

## 6. Repository files

Created/changed by this order (192 tracked files):
- Root: README.md, CONTRIBUTING.md, CODE_OF_CONDUCT.md, SECURITY.md, AGENTS.md, CLAUDE.md, LICENSE, LICENSE-CC-BY-SA-4.0, LICENSES/ (3), REUSE.toml, .gitignore, .gitattributes, .editorconfig
- .github/: ISSUE_TEMPLATE/ (config, bug_report, work_package, decision_request), pull_request_template.md, workflows/ci.yml
- scripts/: check.sh, check_links.py
- assets/brand/: 111 PNG/ICO + README.md
- docs/: README.md (map, ID lookup, glossary); sources/ (PDF, src-00..07, README with contradiction log); strategy/ (5 docs); development/ (roadmap + research/technology-candidates.md); governance/ (2); planning/ (README, milestone-01 plan, issues YAML, issue map); decisions/ (README, template, ADR-0001..0027); registers/ (open questions, risks, technical debt); legal/ (licensing, third-party); reports/ (this report)
- Outside the repo: agent-hq config/portfolio.toml (project `ultrastar-nova`, paused) and org/issue-backlog.json (37 rows); GitHub: labels, issues #1–#37, 73 blocked-by links, branch protection on `main` (ci-ok, 0 approvals, auto-merge, delete branch on merge).

## 7. Recommended first operational step

1. Set `status = "active"` for `ultrastar-nova` in agent-hq `config/portfolio.toml` (your go).
2. Agent HQ then starts the P0 set: WP-M1-01 (your owner bundle, #1), WP-M1-02 (tools bootstrap + licence check, #2), and via the cto WP-M1-28/29 (licence pre-screen of stack and model candidates).
3. Answer the owner bundle when it arrives — above all the corpus path (OQ-03) and `lscpu` on the NUC (OQ-01).
