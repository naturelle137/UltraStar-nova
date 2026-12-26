Follow CONTRIBUTING.md (shared rules). This file adds agent-specific rules only. CLAUDE.md imports this file.

## Orientation
Reading path per job (GOV-KM1): this file → [docs/README.md](docs/README.md) → current milestone plan (docs/planning/) and your work package → only the IDs they reference.

## Status markers (all project docs)
Definitions: [docs/README.md](docs/README.md) §Status markers. A [DECISION] requires an ADR in docs/decisions/; an [OPEN] requires a register row.
Never silently change a [SOURCE] or [DECISION]. Change a decision by editing its existing ADR in place, with the authority GOV-DR requires; never write a second ADR about it.
Project docs state only the currently valid state: in the same PR, remove everything the change makes invalid (text, rows, ADRs, references). No history, no "superseded"/"formerly" notes; git is the history.
docs/sources/ is read-only.

## Documentation style
Project docs (everything except README.md, CONTRIBUTING.md, CODE_OF_CONDUCT.md, SECURITY.md, assets/brand/README.md) are agent-optimized: English, dense, structured, stable IDs, single source of truth. Reference, do not copy.

## Music corpus
- Path comes from env var `USN_CORPUS_DIR`.
- Never copy corpus content into the repo.
- Outputs containing lyrics or audio stay outside the repo: per-song outputs only under `USN_WORK_DIR`, model weights under `USN_MODEL_DIR` (ADR-0021).
- Rules for what may be committed: docs/legal/third-party.md.

## Measurement rule
Measure performance autonomously on the development PC using the NUC simulation profile (limited cores/RAM/clock, iGPU if available). Real NUC hardware is never a blocker; use it only for checks that cannot be simulated, bundled as manual owner acceptance at release gates. Measured runs execute on the host inside the RC-SIM scope wrapper (ADR-0018), never via `distrobox enter` (ADR-0021).

## Shared lists
Changelog, translation keys, catalogue test lists and new IDs: CONTRIBUTING.md §Pull requests.

## Third-party and GPL/AGPL code
GPL/AGPL libraries and predecessor code (e.g. UltraStar Deluxe) may be used (ADR-0001). Own code is always EUPL-1.2, the product as a whole AGPL-3.0-or-later. Code you copy, adapt, port or translate keeps the upstream licence, also in another programming language: never label it as own code. Follow docs/legal/licensing.md §Third-party code in the same PR.

## Decision authority and escalation
Roles, decision rights, escalation: [docs/governance/governance.md](docs/governance/governance.md). DoR/DoD, validation, release gates, feedback loop: [docs/governance/process.md](docs/governance/process.md).
- Classify each decision (GOV-DR). Decide agent classes yourself. For CEO classes open a decision request (GOV-ES3) and keep working on the reversible default; never take the irreversible option by default.
- A PR that credits a maturity level, exits a milestone or prepares a release declares that scope in its description; reviewers then apply GOV-RV2..RV4. Evidence-validity breaches block the merge.
- Put the handover (IDs, evidence links, assumptions, follow-up) in the PR description (GOV-HO1). Job-directory notes are not kept.

## Delivery (Agent HQ)
- HQ owns agent scheduling; do not enable competing GitHub automation workers.
- Exactly one independent fresh-session review per change; at most one fix round.
- PR description ends with `Erstellt von: <Provider> <Model>`.
- Sign off every commit: `git commit -s` (DCO).
