---
id: technical-debt
status: living
rule: record debt deliberately taken (e.g. spike code kept, missing tests). Fields: interest = cost of keeping it; payoff trigger = when it must be repaid.
---

# Technical debt register

| ID | Debt | Location | Taken in | Interest | Payoff trigger | State |
|---|---|---|---|---|---|---|
| TD-001 | Placeholder product score instead of the scoring rules | `product/core/crates/usn-core/src/score.rs` | WP-M1-57 | none: the product scores with rules v1 (`usn-scoring`, ADR-0034, WP-M2-37) | DR-N23 (rules v0/v1 in the product, M2) | closed |
| TD-002 | KPI-15 suite step set a key outside the settings contract | `tools/src/usn/flow.py`, `product/tests/test_kpi15.py` | WP-M2-15 | none: the suite sets `language` (usn.settings) and `product/tests/test_kpi15.py` requires every case to pass | WP-M2-15 | closed |
| TD-003 | Classic codec and scoring rules exist twice: Python reference and Rust product code (R-27) | `tools/src/usn/codec.py`, `tools/src/usn/scoring.py`; `product/core/crates/codec`, `scoring` | WP-M1-54, WP-M2-12 | every rule or variant change is made twice and pinned by the conformance and differential tests (ADR-0020) | ADR-0020 revisit: the conformance suites prove insufficient to prevent drift | open |
| TD-004 | The auto-prep chain pinned the former voicing gate instead of the `usn.contour` default | `tools/src/usn/pipeline.py` (`ContourStage`), `tools/src/usn/assemble.py` | WP-M2-24 | none: `ContourStage` uses the `usn.contour` default; assembly quantises note ends like starts, so notes disjoint in seconds stay disjoint in beats (WP-M3-13) | DR-M05 assembly work (ML-C15); before the chain is measured on real songs | closed |
