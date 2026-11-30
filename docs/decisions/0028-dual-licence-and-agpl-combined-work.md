---
id: ADR-0028
title: Own code EUPL-1.2 OR AGPL-3.0-only; combined work AGPL-3.0 once GPL/AGPL material is in it
status: accepted
date: 2026-11-30
authority: CEO
reversibility: low
traces: [CEO-30, OQ-27, ADR-0001, ADR-0023, ADR-0027, GOV-DR4, GOV-DR11, DR-TC01, DR-DEP10]
supersedes: [ADR-0001]
superseded_by: null
---

## Context
- CEO answer to OQ-27 (2026-11-30, chat): GPL/AGPL third-party sources and code (e.g. UltraStar Deluxe) may be used. Own code stays under EUPL; the whole work is then published under AGPL. Own code may also fall under AGPL if that is simpler.
- EUPL-1.2 Art. 5 alone does not deliver this. It allows distribution under the compatible licence *of the other work*: with GPL code that is the GPL, not the AGPL. An AGPL combined work that contains only GPL third-party code (the USDX case) would have no AGPL grant for EUPL-only code of outside contributors.
- GPL-3.0 §13 and AGPL-3.0 §13 allow combining GPL-3.0 and AGPL-3.0 works. GPL-2.0-only is incompatible with both.
- Upstream licences checked 2026-11-30 at the source (file headers / licence notice, default branch): UltraStar Deluxe GPL-2.0-or-later, Performous GPL-2.0-or-later (parts differ, see its docs/license), Vocaluxe GPL-3.0-or-later, aubio GPL-3.0-or-later, essentia AGPL-3.0-or-later. GitHub's licence label ("GPL-2.0" for USDX) does not show "or later"; per-file check stays required.

## Decision
1. Own code, scripts and build/CI configuration: `EUPL-1.2 OR AGPL-3.0-only` (recipient's choice, per file). EUPL-1.2 stays the primary licence; the AGPL grant is direct and does not depend on EUPL Art. 5.
2. Combined work: as soon as a distributed build contains GPL or AGPL material (copied, ported, vendored, linked or otherwise one program), that build as a whole is distributed under AGPL-3.0. Own files in it keep their dual licence and stay reusable under EUPL-1.2; third-party files keep their licence. Without such material a build is distributed under `EUPL-1.2 OR AGPL-3.0-only`.
3. GPL/AGPL libraries and predecessor code are admissible in the product. Everything in the product must be AGPL-3.0-compatible from now on, also before the first GPL/AGPL item is admitted. Admission is an agent decision (GOV-DR11) under the checklist in docs/legal/third-party.md.
4. Unchanged from ADR-0001: project documentation, brand assets, source artefact and other non-code text CC BY-SA 4.0; Code of Conduct CC BY 4.0; third-party material keeps its own licence.

Scope table and working rules (SSOT): docs/legal/licensing.md. Machine-readable mapping: REUSE.toml.

## Alternatives considered
| Option | Why not |
|---|---|
| EUPL-1.2 only, rely on Art. 5 | Gap above: no AGPL path with GPL-only third-party code; not clean for outside contributions. |
| AGPL-3.0 only for own code | Allowed by the CEO, but gives up EUPL without being simpler: third-party files need the same handling. |
| `AGPL-3.0-or-later` | Not needed for compatibility; grants unknown future versions. `-only` can be widened later, the reverse cannot. |
| Keep GPL/AGPL out of the product (OQ-27 default) | CEO decided otherwise. |

## Consequences
- Inbound = outbound: contributors grant both licences for code (CONTRIBUTING.md).
- EUPL-compatible but AGPL-incompatible licences (e.g. EPL without secondary licence, OSL, CDDL, GPL-2.0-only) and Ms-PL, proprietary engines/SDKs drop out of the product.
- A port or translation of GPL code into another language is a derivative work and keeps the upstream licence. It is never relabelled as own code.
- Versions published before this ADR remain available under EUPL-1.2 to whoever received them.
- Closes OQ-27. Revisit if a required component is AGPL-incompatible, or a store's terms conflict with AGPL-3.0 (OQ-26, e.g. iOS).
