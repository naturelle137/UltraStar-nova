---
id: ADR-0001
title: Licensing: own code EUPL-1.2, product as a whole AGPL-3.0-or-later, CC BY-SA 4.0 for documentation
status: accepted
date: 2026-11-30
authority: CEO
reversibility: low
traces: [CEO-30, ADR-0023, ADR-0027, GOV-DR4, GOV-DR11, DR-TC01, DR-REL-R3]
---

## Context
- CEO-30: own code EUPL-1.2, documentation CC BY-SA 4.0. CEO: GPL/AGPL third-party sources and code (e.g. UltraStar Deluxe) may be used; own code is always EUPL-1.2 without a licence mix; the whole work is AGPL-3.0-or-later where compatible, else AGPL-3.0-only.
- EUPL-1.2 Art. 5 lets others distribute a work combined from EUPL code and code under a listed licence (GPL v2/v3, AGPL v3) under that listed licence. It names AGPL v3 without "or later", and only the licence of the other work. Code whose rights holder agrees to AGPL-3.0-or-later needs no Art. 5.
- GPL-3.0 §13 and AGPL-3.0 §13 allow combining GPL-3.0 and AGPL-3.0 works. GPL-2.0-or-later code is used under GPL-3.0-or-later.

## Decision
1. Own code, scripts and build/CI configuration: EUPL-1.2, always, every file.
2. The product as a whole (every distributed build: own code plus third-party components) is distributed under AGPL-3.0-or-later. Only a build containing a v3-bound component (list: docs/legal/third-party.md) is AGPL-3.0-only. Own files in it stay available under EUPL-1.2; third-party files keep their licence.
3. Basis for 2: the rights holder of the own code distributes it as part of the product under AGPL-3.0-or-later; contributors permit the same for their contribution (CONTRIBUTING.md). File licences are not affected.
4. GPL/AGPL libraries and predecessor code are admissible in the product; every product component must be AGPL-3.0-compatible. Admission: GOV-DR11, checklist in docs/legal/third-party.md.
5. Project documentation, brand assets, source artefact and other non-code text: CC BY-SA 4.0. Code of Conduct: CC BY 4.0 (Contributor Covenant). Third-party material keeps its own licence.

Scope table and working rules (SSOT): docs/legal/licensing.md. Machine-readable mapping: REUSE.toml.

## Alternatives considered
| Option | Why not |
|---|---|
| Own code dual-licensed EUPL/AGPL | Licence mix on own files; not needed for an AGPL product. |
| Own code AGPL | Own code is to be EUPL; not simpler, because third-party files need the same handling. |
| Product AGPL-3.0-only in general | Only needed with a v3-bound component. |
| Rely on EUPL Art. 5 without contributor permission | Covers neither "or later" nor AGPL where the other code is GPL only. |
| No GPL/AGPL material in the product | Excludes predecessor code and useful libraries. |

## Consequences
- EUPL-compatible but AGPL-incompatible licences (EPL without secondary licence, OSL, CDDL, GPL-2.0-only), Ms-PL and proprietary engines/SDKs are not admissible in the product.
- A port or translation of GPL code is a derivative work and keeps the upstream licence.
- Revisit if a required component is AGPL-incompatible, or a store's terms conflict with AGPL-3.0 (OQ-26, e.g. iOS).
