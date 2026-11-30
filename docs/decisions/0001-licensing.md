---
id: ADR-0001
title: Licensing: EUPL-1.2 for code, CC BY-SA 4.0 for documentation
status: superseded by ADR-0028
date: 2026-11-29
authority: CEO
reversibility: low
traces: [CEO-30, ANA-118]
supersedes: []
superseded_by: ADR-0028
---

## Context
ANA-118 (src-02) lists "no licence decision among free open-source licences" as not specified. CEO-30 decides it.

## Decision
Code, scripts and build/CI configuration: EUPL-1.2. Project documentation, brand assets, source artefact and other non-code text: CC BY-SA 4.0. Code of Conduct: CC BY 4.0 (Contributor Covenant). Third-party material keeps its own licence. The scope table SSOT is docs/legal/licensing.md; the machine-readable mapping is REUSE.toml.

## Alternatives considered
| Option | Why not |
|---|---|
| GPL-3.0 / MPL-2.0 for code | CEO chose EUPL-1.2 (EU, multilingual, compatible list incl. GPL/MPL/LGPL). |

## Consequences
Third-party dependencies and model weights must be EUPL-compatible for distribution (docs/legal/third-party.md checklist). Supersedes the 'open' status in src-02.
