---
id: technical-debt
status: living
rule: record debt deliberately taken (e.g. spike code kept, missing tests). Fields: interest = cost of keeping it; payoff trigger = when it must be repaid.
---

# Technical debt register

| ID | Debt | Location | Taken in | Interest | Payoff trigger | State |
|---|---|---|---|---|---|---|
| TD-001 | Placeholder product score instead of the scoring rules | `product/core/crates/usn-core/src/score.rs` | WP-M1-57 | none: the product scores with rules v0 (`usn-scoring`, WP-M2-12); rules v1 are DR-AD04 (M2-C05) | DR-N23 (rules v0/v1 in the product, M2) | closed |
