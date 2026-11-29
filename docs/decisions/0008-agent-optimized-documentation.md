---
id: ADR-0008
title: Agent-optimized project documentation and English source artefact
status: accepted
date: 2026-11-29
authority: CEO
reversibility: high
traces: [CEO-41, CEO-42, CEO-43]
supersedes: []
superseded_by: null
---

## Decision
Human-facing: README.md, CONTRIBUTING.md (human part, SSOT for shared contribution rules), CODE_OF_CONDUCT.md, SECURITY.md, assets/brand/README.md. Everything else in docs/ is written for autonomous agents: English, dense, tables, stable IDs, YAML front matter, SSOT with references instead of copies. Original sources: PDF kept unchanged; its content is captured as English ID-based entries in docs/sources/src-01..07; the CEO brief as src-00. docs/sources/ is read-only.

## Consequences
All planning documents cite source IDs (VIS-, ANA-, SYS-, FLD-, BZ-, HKS-, PRV-, CEO-).
