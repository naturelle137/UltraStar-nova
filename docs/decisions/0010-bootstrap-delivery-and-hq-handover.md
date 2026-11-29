---
id: ADR-0010
title: Bootstrap directly on main, then Agent HQ PR flow
status: accepted
date: 2026-11-29
authority: CEO
reversibility: high
traces: [CEO-35]
supersedes: []
superseded_by: null
---

## Decision
The initialization is committed directly to main. Afterwards: project registered in Agent HQ (config/portfolio.toml) with status paused; milestone-1 work packages as GitHub issues; branch protection on main requiring the aggregate check ci-ok; all further changes via PR, one independent review, auto-merge. The owner starts development by setting the HQ status to active.
