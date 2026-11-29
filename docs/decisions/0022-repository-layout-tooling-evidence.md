---
id: ADR-0022
title: Repository layout for tooling, experiments, fixtures and evidence
status: accepted
date: 2026-11-29
authority: agent
reversibility: high
traces: [ADR-0006, ADR-0012, ADR-0016, KPI-G40, KPI-G42, VM-02, ML-E1..ML-E4, DS-FIX, DR-IF13, DR-IF14, DR-DX06, DR-DX10]
supersedes: []
superseded_by: null
---

## Context
- metrics.md VM-02 leaves the location of committed aggregated reports to the development roadmap; ADR-0016 requires a committed held-out ledger; ADR-0012 requires committed lyric-free frozen splits; ADR-0006 forbids media/lyrics in git.
- `.gitignore` and `scripts/check.sh` block media, weights and the root directories `corpus/`, `data/`, `runs/`. REUSE.toml licenses `docs/**` as CC BY-SA 4.0 and everything else as EUPL-1.2. Product source layout depends on the product stack (not yet decided).

## Decision
| Path | Content |
|---|---|
| `tools/` | Python uv project (ADR-0020): harness, RC-SIM wrapper, fixture generators, corpus tooling, reference codec/scoring. |
| `tests/conformance/` | Language-neutral conformance suites (inputs + expected JSON + reason codes) for the classic codec, scoring rules and song-model invariants; consumed by `tools/` and by the product. |
| `experiments/DR-EXnn-<slug>/` | Disposable spike code per experiment with an ADR-0013 README; never imported by product or tools. |
| `tests/fixtures/` | Committed text fixtures only (generated .txt, conformance JSON); audio fixtures are generated at test time or fetched by hash into a cache. |
| `docs/evidence/reports/` | Aggregated, lyric-free evidence reports (ML-E1..E4) with KPI-G42 stamps. |
| `docs/evidence/ledger/` | Held-out ledger (KPI-G40). |
| `docs/evidence/manifests/`, `docs/evidence/splits/` | Lyric-free corpus manifests, frozen split and gate-list versions. |
| `docs/development/research/` | Agent-optimized research notes (e.g. technology shortlists). |
| (product code) | Location and internal layout decided by the product stack ADR (development-roadmap.md DR-AD01). |
No root directory named `corpus/`, `data/` or `runs/` is used.

## Alternatives considered
| Option | Why not |
|---|---|
| Top-level `evidence/` | Would fall under the EUPL default glob; reports are generated documentation (licensing.md rule → CC BY-SA). |
| Reports outside the repo only | Credits need reviewable, versioned evidence (ML-R8). |
| Spike code inside `tools/` | Mixes disposable and maintained code; technical-debt risk. |

## Consequences
- The first PR adding committed text fixtures adds a REUSE.toml annotation for `tests/fixtures/**` matching the licensing.md rule for generated content.
- metrics.md VM-02 "location per Task 5" resolves to `docs/evidence/reports/`.
- Revisit when the product stack ADR defines its own layout conventions.
