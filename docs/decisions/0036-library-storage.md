---
id: ADR-0036
title: Library storage and search DR-TE14: own file index, search in memory, no database
status: accepted
date: 2026-12-10
authority: agent
reversibility: medium
traces: [DR-TE14, DR-N25, DR-M15, ML-C6, ML-C7, ML-P1, KPI-03, KPI-04, KPI-06]
---

## Context
DR-TE14 (inside DR-N25 / DR-M15) is due at ML-C6 L3. The product already persists the scan (`product/core/crates/library/src/index.rs`) and searches it (`search.rs`). Measured with this implementation: KPI-03 corpus part ([kpi-02-product](../evidence/reports/kpi-02-product.md) §4), KPI-06 and KPI-04 on DS-LIB-SCALE 5,000 and the corpus at RC-DEV ([kpi-06-04-product](../evidence/reports/kpi-06-04-product.md)).

## Decision
[DECISION] Keep the library in the product's own code (Rust std only, ADR-0028): one index file per library root, written outside the song folder and stamped with the parser that wrote it, so other parsing rules rescan; filter and search run in memory over the loaded entries. No database and no third-party storage component.

## Alternatives considered
| Option | Why not |
|---|---|
| Embedded SQL database with full-text search | A shipped dependency and schema migrations without a measured need: search and navigation take one frame at 5,000 entries |
| Embedded key-value store | A dependency for data that is rebuilt from the song folder at any time |
| In-memory index rebuilt on every start | Startup would parse every song; the persisted index parses none on restart (kpi-02-product §4) |

## Consequences
- Register: no third-party row (own code).
- KPI-04 in RC-SIM LC-U: search and navigation in [ac-p2-search](../evidence/reports/ac-p2-search.md); the corpus import part is due with ML-C6 L4.
- User collections and singing-evening lists (ML-C8) are data the song folder cannot rebuild. They live in a second file, `collections.json` in the config directory ([config-files](../development/config-files.md) CFG-30..CFG-36), written only by the game; the song index stays rebuildable and is never the home of user data. The decision above stands.
- Revisit when KPI-04 misses at DS-LIB-SCALE 5,000 in RC-SIM, or when the song index itself holds data the song folder cannot rebuild.
