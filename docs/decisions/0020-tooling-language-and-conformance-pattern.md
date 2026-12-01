---
id: ADR-0020
title: Evaluation and experiment tooling in Python (uv); shared logic pinned by conformance suites
status: accepted
date: 2026-11-29
authority: agent
reversibility: high
traces: [CEO-14, CEO-55, CEO-56, ANA-111, ML-C23, ML-C19, ML-F4, SR-05, SR-LA1, SR-LA2, DR-TE12, DR-AP11, DR-SUB11, DR-SUB12, R-27]
---

## Context
- The evaluation harness (ML-C23), RC-SIM wrapper (ML-C19), fixture generators and F3 experiments are needed before any product stack exists (ML-T1 critical path, ADR-0015 d). No language is fixed (ANA-111); the product stack is decided later on evidence (development-roadmap.md DR-AD01).
- F3 candidate models and audio-analysis libraries are predominantly published for Python. `uv`/`uvx` exist on the dev-PC host and in CI (`astral-sh/setup-uv`); `scripts/check.sh` already uses `uvx`.
- SR-05 a recommends one classic .txt parser shared by ML-F4 and ML-C5; SR-LA2 needs a scoring module before the ML-T1 exit for VM-08. Both precede the product stack decision, so a reference implementation in tooling can drift from the later product implementation (R-27).

## Decision
Write all evaluation, measurement, fixture and experiment tooling in Python as one uv project under `tools/` (committed lockfile, pinned CPython, wheels only so it runs on the host without system packages). This does not bind the product language. Logic that exists both in tooling and in the product (classic .txt codec, scoring rules, metric oracles that depend on product semantics) is specified by language-neutral conformance suites (input files plus expected JSON outputs and reason codes); the product implementation must pass the same suites, and evidence for product levels is produced with the product implementation or a reference proven conformance-equal. The product codec and scoring are implemented in Rust under ADR-0028 and verified against these shared suites; Python remains the tooling reference.

## Alternatives considered
| Option | Why not |
|---|---|
| Wait for the product stack ADR, then write tooling in the product language | Blocks ML-T1 and the F3 track (ADR-0015 d, SR-PR4); stack decision itself needs RC-SIM tooling (DR-EX01). |
| Shell scripts only | Metrics, statistics (bootstrap, Wilson CI) and model runs need a real language; poor testability. |
| Rust/C++ tooling | Little reuse of model ecosystems; slower iteration for research jobs (CEO-56). |
| Duplicate codec/scoring without conformance suites | Silent drift between evidence and shipped code (R-27, ML-R3). |

## Consequences
- development-roadmap.md DR-N01, N03, N05, N07, N12 start immediately in `tools/`.
- `scripts/check.sh` gains ruff/pytest for `tools/` when it exists; CI job aggregated in `ci-ok`.
- Revisit if the product stack ADR (DR-AD01) chooses Python for the product (then merge references into product code) or if conformance suites prove insufficient to prevent drift (R-27).
