---
id: docs-index
status: living
audience: autonomous agents (human readability not a criterion, ADR-0008)
---

# UltraStar nova – documentation map

## Reading path (agents)
1. `sources/README.md` → source register, ID prefixes, contradiction log. `sources/src-*.md` = facts (read-only).
2. `strategy/` → Hoshin matrices → maturity levels → metrics → strategic roadmap.
3. `development/development-roadmap.md` → subsystems, experiments, decision points, releases.
4. `governance/` → roles, decision authority, process, gates.
5. `planning/` → current milestone and work packages (start here when executing work).
6. `decisions/` (ADRs), `registers/` (open questions, risks, technical debt), `legal/` (licensing, third-party).

## Document map (SSOT per topic)

| Topic | SSOT | State |
|---|---|---|
| Vision, mission, guiding idea | sources/src-01-vision-mission.md | source |
| Analysis of vision and mission | sources/src-02-vision-analysis.md | source |
| Target systems, platform priorities | sources/src-03-target-systems.md (+ src-02 §platforms) | source |
| Four strategic fields F1–F4 | sources/src-04-strategic-fields.md | source (adopted, CEO-04) |
| Breakthrough goals BZ1, BZ2 | sources/src-05-breakthrough-goals.md | source (adopted, CEO-04) |
| Hoshin matrix structure decision | sources/src-06-hoshin-structure.md, decisions/0004 | source + ADR |
| Top-level Hoshin X-matrix (BZ1, BZ2) | strategy/hoshin-top-level.md (TL-) | approved |
| Song-preparation Hoshin X-matrix (F3) | strategy/hoshin-song-processing.md (SP-) | approved |
| Maturity levels / intermediate goals | strategy/maturity-levels.md (ML-) | approved |
| KPIs, targets, measurement, acceptance | strategy/metrics.md (KPI-, TL-K, SP-K SSOT) | approved |
| Integrated strategic roadmap | strategy/strategic-roadmap.md (SR-) | approved |
| Development roadmap | development/development-roadmap.md (DR-) | approved |
| UI direction Komet: look, player identity, views and their release staging | development/ui-direction.md (UID-) | draft |
| Technology candidates under evaluation (research note) | development/research/technology-candidates.md (TCN-) | draft |
| Song video playback options and corpus distribution | development/research/video-playback.md (VID-) | draft |
| Spotify and YouTube as song sources: options, legal and policy blockers (OQ-24) | development/research/streaming-sources.md (STS-) | draft |
| Stack slice comparison and runtime SBOM check (DR-AD01 evidence) | development/research/stack-comparison.md (SCP-) | draft |
| F3, live-pitch and runtime shortlists, B-CAL v0 designation | development/research/f3-shortlist.md | draft |
| Free vocal songs, multitrack and singing-dataset findings (OQ-16) | development/research/free-songs-shortlist.md (FSS-) | draft |
| Governance and process | governance/governance.md, governance/process.md (GOV-) | approved |
| Operational plan (current milestone M3, partial cut; WP-M3-) | planning/README.md → planning/milestone-03.md (+ milestone-03-issues.yaml) | approved |
| Operational plan M4 (current milestone; ML-P3; WP-M4-) | planning/milestone-04.md (+ milestone-04-issues.yaml) | approved |
| Operational plan M5 (parallel to M4; ML-V3/ML-P4 groundwork; WP-M5-) | planning/milestone-05.md (+ milestone-05-issues.yaml) | approved |
| Operational plan M2 (closed; cut rules M2-R1 referenced by M3; WP-M2-) | planning/milestone-02.md (+ milestone-02-issues.yaml) | approved |
| Operational plan M1 (closed; rules M1-R1..R6 referenced by M2; WP-M1-) | planning/milestone-01.md (+ milestone-01-issues.yaml) | approved |
| Management report of the bootstrap order | reports/2026-11-30-management-report.md | final |
| CEO brief, language, licensing, principles | sources/src-00-ceo-brief.md | source |
| CEO product-vision refinement (songs from plain files, artifacts, index, settings, highscores) | sources/src-08-ceo-product-vision-refinement.md (PVR-) | source |
| Plain-file songs: target, state, now and later (src-08 mapping) | development/plain-file-songs.md (PFS-) | approved |
| Vocal input: microphone restoration for scoring and player voice; functional, non-functional, performance requirements | development/vocal-input.md (VIN-) | approved |
| Hand-editable config files: keys, values, defaults, error behaviour, one example per file | development/config-files.md (CFG-) | approved |
| Install, update, remove and gaming-mode start of the artefact | development/install.md (INS-) | approved |
| Gate package for the owner session ML-P2 (German: README, checklist; builder `scripts/gate-package.sh`) | gate/ml-p2/README.md (GPK-), gate/ml-p2/checklist.md (GCL-) | draft |
| Owner recording package for DS-REC-I (German: steps, effort, consent text; tool `usn-dsreci`) | gate/ds-rec-i/README.md (DRI-) | draft |
| Source conflicts and their handling | sources/README.md | living |
| Licence scopes | legal/licensing.md | living |
| Third-party components and admission | legal/third-party.md | living |
| Decisions | decisions/README.md | living |
| Open questions, risks, technical debt | registers/ | living |

## Status markers
`[SOURCE]` existing project decision (cite ID) · `[DERIVED]` consequence of SOURCE/DECISION · `[DECISION]` new decision (ADR required) · `[PROPOSAL]` suggestion · `[HYPOTHESIS]` assumption to validate · `[OPEN]` unresolved (register row required).

## ID scheme
Sources: CEO-, VIS-, ANA-, SYS-, FLD-, BZ-, HKS-, PRV-, PVR- (see sources/README.md). Labels: F1–F4, BZ1, BZ2. Decisions: ADR-NNNN. Registers: OQ-, R-, TD-. Contradictions: C-NN.

### New IDs (PFS-, CFG-, ADR-)
Parallel branches must not take the same ID or edit the same line (#909):
- A new `PFS-` or `CFG-` row or ADR takes the number of the GitHub issue it delivers, never the next free number: `PFS-909`, `CFG-909`, `ADR-0909` (four digits, file `0909-kebab-title.md`). Further ones of the same issue and prefix append a letter: `PFS-909b`. Existing IDs stay.
- Its table row (ADR: the index row) stands directly after the existing row it extends or cites most closely, never after the last row of the table.

### ID prefix → defining file

| Prefix | Defining file |
|---|---|
| CEO-, VIS-, ANA-, SYS-, FLD-, BZ-, HKS-, PRV-, PVR- | sources/src-00 … src-08 (register: sources/README.md) |
| C-NN | sources/README.md (contradiction log) |
| TL- (except TL-K*) | strategy/hoshin-top-level.md |
| SP- (except SP-K*) | strategy/hoshin-song-processing.md |
| ML- | strategy/maturity-levels.md |
| KPI-, TL-K*, SP-K* (definitions, thresholds), AC-, VM-, OA-, DS-, RC-, LC-, AT-, TH- | strategy/metrics.md |
| SR- | strategy/strategic-roadmap.md |
| DR- | development/development-roadmap.md |
| TCN- | development/research/technology-candidates.md |
| SCP- | development/research/stack-comparison.md |
| F3S- | development/research/f3-shortlist.md |
| VID- | development/research/video-playback.md |
| STS- | development/research/streaming-sources.md |
| FSS- | development/research/free-songs-shortlist.md |
| RDY- | development/research/readiness-semantics.md |
| UID- | development/ui-direction.md |
| PFS- | development/plain-file-songs.md |
| VIN- | development/vocal-input.md |
| CFG- | development/config-files.md |
| INS- | development/install.md |
| GPK-, GCL- | gate/ml-p2/README.md, gate/ml-p2/checklist.md |
| DRI- | gate/ds-rec-i/README.md |
| GOV- | governance/governance.md (roles, decision rights, escalation, HQ mapping) and governance/process.md (planning, DoR/DoD, validation, reviews, gates) |
| M1-, WP-M1-, OB-, RP- | planning/milestone-01.md |
| M2- (except M2-O*), WP-M2- | planning/milestone-02.md |
| M3-, WP-M3- | planning/milestone-03.md |
| M4-, WP-M4- | planning/milestone-04.md |
| M5-, WP-M5- | planning/milestone-05.md |
| PL- | planning/README.md |
| ADR-NNNN | decisions/NNNN-*.md (index: decisions/README.md) |
| OQ-, R-, TD- | registers/open-questions.md, registers/risks.md, registers/technical-debt.md |

## Glossary

| Term | Meaning |
|---|---|
| Development platform / dev PC | Linux Bazzite-DX, i9-10900K, 32 GB, RX 6900 XT (SYS-02..06). Runs all autonomous work and measurements. |
| Reference platform | ASUS NUC RNUC14MLK2500002 class, 16 GB, Intel iGPU, Bazzite + Gamescope (SYS-08..13, SYS-30). Product goals are judged against it. CPU Intel N250 (ADR-0018); RC-SIM uncalibrated (R-19, R-20). |
| NUC simulation profile | Resource-restricted execution profile on the dev PC that approximates the reference platform (ADR-0009). |
| Corpus | ~500 owner-provided UltraStar songs outside the repo (`USN_CORPUS_DIR`, ADR-0006). |
| Classic song | Song with a manually authored UltraStar .txt (existing format). |
| Song data | Everything the game needs to play and score a song (accompaniment, notes/pitch, timing, lyrics), in whatever format is chosen. |
