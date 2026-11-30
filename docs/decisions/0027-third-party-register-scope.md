---
id: ADR-0027
title: Third-party register scope – which items need a register row and how the rest is covered
status: accepted
date: 2026-11-29
authority: agent
reversibility: high
traces: [ADR-0001, ADR-0006, ADR-0011, ADR-0023, DR-TC01, DR-DX07, DR-REL-R3, GOV-DOD3, R-02, docs/legal/third-party.md, WP-M1-02, WP-M1-26, WP-M1-37]
supersedes: []
superseded_by: null
---

## Context
- docs/legal/third-party.md asks for a complete register row "before an item is used"; process.md GOV-DOD3 repeats this for every PR. Read literally, every development tool and every transitive Python package (linters, test runners, their dependencies, CI actions) would need a hand-written row.
- The licence risks the register guards against (R-02, ADR-0001, ADR-0023, ADR-0006) arise where third-party material is distributed with or downloaded by the product, enters evidence or training, or carries NC/ND/strong-copyleft terms. Dev/build/test tooling is not distributed and is pinned by committed lockfiles.
- Hand-maintained rows for hundreds of transitive tooling packages add review load without decision value (CEO-55, CEO-56) and drift from the lockfile.

## Decision
Register rows (docs/legal/third-party.md, all columns, before use) are required for: (a) components shipped with or downloaded at runtime by the product — direct dependencies as rows; transitive runtime dependencies are covered by generated notices/SBOM, checked at the product-stack ADR (DR-AD01) and at every release gate (DR-REL-R3); (b) model weights, including the terms of their training data; (c) datasets, songs and other media used for fixtures, calibration, evaluation or training, including eval-only items (ADR-0023); (d) assets (images, fonts, sounds); (e) external programs whose output enters evidence, if their licence is strong copyleft, non-commercial or unknown. Not row-required: development, build, test and lint tools, their transitive dependencies and CI actions; they are covered by the committed lockfile plus an automated licence check in `scripts/check.sh`/CI that fails on NC, ND, unknown or proprietary licences (exceptions only via a committed allowlist entry with reason, reviewed under GOV-RV1).

## Alternatives considered
| Option | Why not |
|---|---|
| Row for every package incl. tooling and transitive deps | Large manual effort, drifts from lockfiles, no extra protection for undistributed tools. |
| No rows; lockfiles only | Loses weights/training-data and media terms, eval-only marking and attribution duties (checklist items 3–5). |
| Rows only at release time | Licence problems found late; evidence built on inadmissible items (R-02, SR-PR1). |

## Consequences
- docs/legal/third-party.md and process.md GOV-DOD3 point to this scope. WP-M1-02 adds the automated licence check; WP-M1-37 checks transitive runtime dependencies via notices/SBOM; release gates keep DR-REL-R3.
- Revisit if a tooling dependency's output becomes part of the shipped product (it then falls under (a)), if the licence check misses an NC/unknown item, or if a release-gate SBOM check finds a gap.
