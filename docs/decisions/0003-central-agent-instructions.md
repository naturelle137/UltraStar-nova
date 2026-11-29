---
id: ADR-0003
title: AGENTS.md as the single agent instruction source
status: accepted
date: 2026-11-29
authority: CEO
reversibility: high
traces: [CEO-32, CEO-42]
supersedes: []
superseded_by: null
---

## Context
Codex and most agent tools load AGENTS.md natively; Claude Code loads CLAUDE.md and resolves @-imports.

## Decision
AGENTS.md holds all agent-specific rules and starts by deferring to CONTRIBUTING.md (shared human+agent rules, SSOT). CLAUDE.md only imports AGENTS.md (@AGENTS.md) plus strictly Claude-specific additions, currently none.

## Alternatives considered
| Option | Why not |
|---|---|
| Separate full CLAUDE.md and AGENTS.md | Duplication and drift (CEO-32). |
| Symlink CLAUDE.md → AGENTS.md | Breaks on some platforms/tools; import is the documented mechanism. |
