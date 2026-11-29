---
id: ADR-0002
title: Language concept for product and development
status: accepted
date: 2026-11-29
authority: CEO
reversibility: medium
traces: [CEO-20, CEO-21]
supersedes: []
superseded_by: null
---

## Decision
Product UI: German in the MVP, English added in the first regular release; i18n (externalised strings, locale-aware formatting) from the first UI code. Development artefacts (code, identifiers, comments, docs, issues, PRs, commits): English. README: German primary, English secondary.

## Consequences
UI string externalisation is part of the Definition of Done for any UI work. Song lyrics are content, not UI, and are language-agnostic.
