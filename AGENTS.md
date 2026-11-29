Follow CONTRIBUTING.md (shared rules). This file adds agent-specific rules only. CLAUDE.md imports this file.

## Orientation
Reading path: [docs/README.md](docs/README.md) → strategy → roadmaps → governance → current milestone (all under docs/, created by the coordinator).

## Status markers (all project docs)
- [SOURCE] existing project decision
- [DERIVED] consequence of a [SOURCE]/[DECISION]
- [DECISION] new decision; requires an ADR in docs/decisions/
- [PROPOSAL] suggested, not decided
- [HYPOTHESIS] assumption to be validated
- [OPEN] unresolved question

Never silently change a [SOURCE] or [DECISION]; supersede it via a new ADR.
docs/sources/ is read-only.

## Documentation style
Project docs (everything except README.md, CONTRIBUTING.md, CODE_OF_CONDUCT.md, SECURITY.md, assets/brand/README.md) are agent-optimized: English, dense, structured, stable IDs, single source of truth. Reference, do not copy.

## Music corpus
- Path comes from env var `USN_CORPUS_DIR`.
- Never copy corpus content into the repo.
- Outputs containing lyrics or audio stay outside the repo.
- Rules for what may be committed: docs/legal/third-party.md.

## Measurement rule
Measure performance autonomously on the development PC using the NUC simulation profile (limited cores/RAM/clock, iGPU if available). Real NUC hardware is never a blocker; use it only for checks that cannot be simulated, bundled as manual owner acceptance at release gates.

## Decision authority and escalation
See docs/governance/ (to be created).

## Delivery (Agent HQ)
- HQ owns agent scheduling; do not enable competing GitHub automation workers.
- Exactly one independent fresh-session review per change; at most one fix round.
- PR description ends with `Erstellt von: <Provider> <Model>`.
- Run `scripts/check.sh` before pushing.
