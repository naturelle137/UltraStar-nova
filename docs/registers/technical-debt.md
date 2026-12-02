---
id: technical-debt
status: living
rule: record debt deliberately taken (e.g. spike code kept, missing tests). Fields: interest = cost of keeping it; payoff trigger = when it must be repaid.
---

# Technical debt register

| ID | Debt | Location | Taken in | Interest | Payoff trigger | State |
|---|---|---|---|---|---|---|
| TD-001 | Naive score `naive-0` (pitch hit ratio + on-time first hit, no calibration, no octave folding) instead of scoring rules v0/v1 | `product/core/crates/usn-core/src/score.rs` | WP-M1-57 | Product points differ from the reference `usn.scoring` rules; result screen values are placeholders | DR-N23 (rules v0/v1 in the product, M2) | open |
