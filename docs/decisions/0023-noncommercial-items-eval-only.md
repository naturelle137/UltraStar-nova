---
id: ADR-0023
title: Non-commercial / research-only datasets and weights only for local evaluation and experiments
status: accepted
date: 2026-11-30
authority: agent
reversibility: high
traces: [ADR-0001, ADR-0006, ADR-0011, ADR-0012, R-02, R-14, DR-TC01, DR-DS01, DR-DS03, docs/legal/third-party.md]
supersedes: []
superseded_by: null
---

## Context
- docs/legal/third-party.md item 1 admits only OSI/FSF-free licences "or explicitly allowed by an ADR"; item 4 bars NC, ND and research-only weights/data from the shipped product and lets eval-only use be recorded.
- Useful evaluation items carry non-commercial or research-only terms, for example MUSDB18 and MoisesDB (multitrack stems for SP-K1 diagnostics, R-14), MedleyDB (NC-SA), torchaudio MMS_FA weights (CC BY-NC) and madmom models (CC BY-NC-SA). As comparison baselines they help method selection.
- Without an ADR, item 1 excludes them even for local evaluation.

## Decision
Non-commercial or research-only datasets and model weights may be used for local evaluation and experiments on the dev PC only, if their terms allow that use. They never enter the product and are never distributed: not in a repository, not in a release, not in CI or CI artefacts. They are never used to train or fine-tune weights intended for the product, and a product technology choice must not depend on them at runtime. Each such item still needs a third-party register row with use = eval-only and distribution = not distributed, and it must pass every other checklist item. Committed reports may contain only aggregated metrics derived from them (ADR-0006).

## Alternatives considered
| Option | Why not |
|---|---|
| Exclude all NC/research-only items | Loses the only objective separation metrics (R-14) and established baselines; weaker selection evidence (CEO-52). |
| One ADR per item | Overhead without decision value (CEO-55); the conditions are identical for every item. |
| Allow NC items in CI | CI runs on third-party infrastructure and creates artefacts; conflicts with "never distributed". |

## Consequences
- docs/legal/third-party.md item 1 cites this ADR. development-roadmap.md DR-TC01 and DR-DS01/DR-DS03 apply it.
- A candidate with NC weights can serve as a reference but fails the DR-TC01 gate for product selection.
- CEO-visible: the owner may object at any time; the item is then removed from local caches and the register row is closed.
- Revisit if an item's terms forbid even evaluation use (that item is then excluded), or on CEO objection.
