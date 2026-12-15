---
id: readiness-semantics
title: Readiness contract v1 and failure scenarios
status: living
traces: [WP-M2-05, DR-IF03, DR-AD09, SP-I2, ML-C9, ML-F15, KPI-07, VM-12, OQ-12, ADR-0041]
prefix: RDY-
---

# Readiness semantics

Contract v1 of the state-transition part: [DECISION ADR-0041] (DR-AD09). The rows below state the decided contract; the false-ready part (SP-K7) is not decided and keeps OQ-12 open (RDY-41). The suite that checks the rows: `tests/conformance/readiness` (reference `usn.readiness`, state machine `usn-readiness`) and [kpi-07-product](../../evidence/reports/kpi-07-product.md) (product). No row credits a maturity level by itself.

## Scope and evidence

| ID | Finding |
|---|---|
| RDY-01 | DR-IF03 supplies the enum, event triggers and invariants; SP-I2 supplies the library/pipeline seam; SP-F1..F10 supply candidate fallbacks. TL-K1 oracle (c) requires accompaniment present and decodable and data covering the whole song. These project sources govern the draft. |
| RDY-02 | [SQLite atomic commit](https://www.sqlite.org/atomiccommit.html) describes all-or-nothing transaction recovery under stated filesystem assumptions. Inference: persist the state and its generation together; publishing external artefacts needs its own crash-safe protocol. This is not a database choice. |
| RDY-03 | [systemd service documentation](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html) distinguishes crash, timeout and explicit stop and notes restart rate limits. Inference: process restart alone cannot define song recovery; persist intent and cancellation. This is not a systemd dependency. |

## State and offers

| ID | DR-IF03 state | Meaning / payload |
|---|---|---|
| RDY-04 | `classic-valid` | Classic data and audio validated for play. |
| RDY-05 | `classic-invalid(reason)` | Classic validation failed; reason and offer required. |
| RDY-06 | `not-prepared` | No current automatic result; reason and offer retained after cancellation or invalidation. |
| RDY-07 | `queued` | Durable preparation intent waiting for a worker. |
| RDY-08 | `preparing(progress, stage)` | One current attempt; progress is advisory, stage identified. |
| RDY-09 | `playable` | Complete, validated current-generation artefacts; full mode. |
| RDY-10 | `playable-reduced(flags)` | Same completeness gate as `playable`, with explicitly identified accepted reduced capabilities; no reduced mode relaxes the gate (RDY-20, RDY-36). The flags of v1 are exactly `lyrics-free` (RDY-38; reason `MISSING_LYRICS`) and `SCORING_CONTOUR` (every song prepared from plain audio is scored in contour mode, ADR-0034, ADR-0040 item 2; no reason); both may be set together; `playable` is reserved for note scoring. Offers `CLASSIC`, `RETRY`. |
| RDY-11 | `fallback-offered(options)` | No current playable verdict; reason and at least one applicable offer. |
| RDY-12 | `failed(reason)` | No usable current result; reason and at least one applicable offer. |

RDY-13: Offers are conditional, never claims that a missing artefact or unsupported mode works, and are published only if a capability behind them exists (ADR-0041 item 1). Contract v1 publishes `CLASSIC`, `RETRY` in this order (`INVALID_CLASSIC`: `CLASSIC`); the other offer names are reserved and a capability adds its offers after `RETRY` in the order listed here by a versioned enum extension. Meaning: `CLASSIC` (SP-F1) means choose another valid classic song if this song lacks one; `RETRY` means retry preparation; `SUPPLY_INSTRUMENTAL` (SP-F2), `REDUCED_MIX` (SP-F3), `STORED_INSTRUMENTAL` (SP-F4), `CONTOUR` (SP-F5), `SUPPLY_LYRICS` (SP-F6), `LYRICS_FREE` (SP-F7), `EDIT_REIMPORT` (SP-F8), `PRECOMPUTE` (SP-F9/F10) require their inputs and supported capability. Offer `CLASSIC` universally as product-level alternative; do not imply the current song is playable. SP-F11 is a governed research/training fallback, not a per-song UI offer. Manual input and correction follow KPI-G20..G22; lyrics counting remains OQ-13.

RDY-14: The 12 reason codes are the closed set of v1 (ADR-0041 item 6). Reason codes `INVALID_CLASSIC`, `DECODE`, `STAGE_CRASH`, `TIMEOUT`, `WORKER_OOM`, `MISSING_LYRICS`, `LOW_CONFIDENCE`, `CANCELLED`, `INTERRUPTED`, `CACHE_CORRUPT`, `INVALIDATED`, `INCOMPLETE` describe the triggering condition, not raw diagnostic text. `flags` identify reduced modes; a failure-triggered reduced verdict retains its reason and applicable offers alongside flags. Details may be logged separately.

## Transitions

| ID | From → to | Event and guard |
|---|---|---|
| RDY-15 | discovery/change → `classic-valid` / `classic-invalid` | Validate classic entry; invalid gets `INVALID_CLASSIC` and `CLASSIC`. A changed entry is revalidated. |
| RDY-16 | discovery → `not-prepared` | Audio-only source indexed. |
| RDY-17 | `not-prepared`, `failed`, `fallback-offered`, `playable`, `playable-reduced` → `preparing` | On-demand start or explicit retry, after recording new attempt; retain previous result only if still valid and never publish it as the new attempt. |
| RDY-18 | same sources → `queued` → `preparing` | Enqueue background, then worker claims current attempt. Duplicate requests do not create concurrent current attempts. |
| RDY-19 | `preparing` → `preparing` | Stage/progress update for current attempt only. |
| RDY-20 | `preparing` → `playable` / `playable-reduced` | Successful assembly and validation of current generation, whole-song coverage and decodable accompaniment; reduced only if its mode is supported and flags set. |
| RDY-21 | `preparing` → `fallback-offered` / `failed` | Failure with reason and offers; use fallback-offered when a conditional same-song recovery is available (v1 has none, so only for the reason `CACHE_CORRUPT`, RDY-35), otherwise failed. If an independently validated reduced result exists, RDY-20 may publish it with reason and offers. |
| RDY-22 | `queued` / `preparing` → `not-prepared` | Cancel commits `CANCELLED` and `RETRY`, `CLASSIC`; reject late worker outputs. |
| RDY-23 | any auto state → `not-prepared` | Invalidate on source or pipeline version change; record `INVALIDATED`, `RETRY`, `CLASSIC`, advance generation and reject old results. Revalidation is required before play. A queued/preparing request is an intent and stands across a restart with a version change (RDY-37). |
| RDY-24 | persisted `queued` / `preparing` → `queued` → `preparing` | Restart: deterministically restart the interrupted attempt from the beginning with `INTERRUPTED`, `RETRY`, `CLASSIC`; no partial output is published. If restart cannot proceed, RDY-21 applies. Persisted cancellation wins over stale completion. A result already published wins over a later cancel. No automatic retry and no retry limit (ADR-0041 items 3, 4). |
| RDY-25 | `fallback-offered` / `failed` → `queued` / `preparing` | Explicit offer selection with required inputs triggers a new attempt; supplying inputs alone is not a playable verdict. |

RDY-26: Commit the current generation, attempt, state, reason and offers consistently; expose a result only after artefacts are durably published and validated. Recovery must reconcile incomplete publication conservatively. Cancellation, invalidation and newer attempts fence stale completions. Every failure path, including classic invalidity and recovery failure, ends in a defined state, reason and applicable offer; no process crash reaches the user. A playable/reduced verdict requires oracle (c); that necessary condition alone does not establish oracle (a), (b), actual playability or TL-K1 eligibility. Classic validation remains distinct from automatic readiness. Enum extensions must be versioned and unknown states treated as non-playable.

## VM-12 draft: KPI-07 / ML-F15

Each row injects the condition into an otherwise valid synthetic case; assert end state, reason, offer, no application crash and no stale playable result. Offers are published per RDY-13. All rows trace to KPI-07 and ML-F15; they run in `tests/conformance/readiness` (reference, state machine) and in the KPI-07 product suite.

| ID | Injection / precondition | Expected end state; reason; offers |
|---|---|---|
| RDY-27 | Source decode failure | `failed`; `DECODE`; `CLASSIC`, `RETRY`. |
| RDY-28 | Separation stage crash | `failed`; `STAGE_CRASH`; `CLASSIC`, `RETRY` (ML-F15 fallback; `SUPPLY_INSTRUMENTAL`, `REDUCED_MIX`, `STORED_INSTRUMENTAL` reserved). |
| RDY-29 | Stage timeout | `failed`; `TIMEOUT`; `CLASSIC`, `RETRY` (`PRECOMPUTE` reserved). |
| RDY-30 | Worker OOM | `failed`; `WORKER_OOM`; `CLASSIC`, `RETRY` (`PRECOMPUTE` reserved). |
| RDY-31 | Required lyrics absent; no supported reduced output | `failed`; `MISSING_LYRICS`; `CLASSIC`, `RETRY` (ML-F15 fallback; `SUPPLY_LYRICS`, `LYRICS_FREE` reserved). |
| RDY-32 | Low confidence; no accepted reduced output | `failed`; `LOW_CONFIDENCE`; `CLASSIC`, `RETRY` (ML-F15 fallback; `CONTOUR`, `EDIT_REIMPORT` reserved). |
| RDY-33 | Cancel queued and preparing attempts; inject late completion | `not-prepared`; `CANCELLED`; `CLASSIC`, `RETRY`; stale output rejected. |
| RDY-34 | Restart during preparation; worker subsequently succeeds | `playable`; `INTERRUPTED` recorded in attempt history; `CLASSIC`, `RETRY` offered during recovery; full validation before publication. Repeat restart deterministically; if recovery fails apply RDY-21. |
| RDY-35 | Corrupt cached accompaniment or result | `fallback-offered`; `CACHE_CORRUPT`; `CLASSIC`, `RETRY` (`STORED_INSTRUMENTAL` only with a capability and if separately valid). |
| RDY-36 | Missing or truncated whole-song data at publish | `failed`; `INCOMPLETE`; `CLASSIC`, `RETRY`; no playable verdict. Repeat with undecodable accompaniment. |
| RDY-37 | Pipeline version changes during preparation; late completion | `not-prepared`; `INVALIDATED`; `CLASSIC`, `RETRY`; old generation rejected. Across a restart the stored attempt is invalidated and fenced and the request stands: `preparing` (or `queued`), no reason, history `INVALIDATED`; a stored result becomes `not-prepared(INVALIDATED)`. |
| RDY-38 | Missing lyrics with validated lyrics-free mode and complete data | `playable-reduced`; `MISSING_LYRICS`, lyrics-free flag; `CLASSIC`, `RETRY` (`SUPPLY_LYRICS` reserved). |
| RDY-39 | Invalid classic data | `classic-invalid`; `INVALID_CLASSIC`; `CLASSIC`; no auto verdict. |

RDY-40: Coverage argument: RDY-04..12 cover every DR-IF03 state; RDY-15..25 cover all named triggers and recovery. RDY-27..39 exercise failure reason/offer, no-crash and restart, stale-output fencing and oracle (c). The suite proves the states, reasons, flags and offers; it does not prove the false-ready rate (SP-K7), actual UX or race handling beyond commit order; the UX review at the ML-P4 gate (OA-15) remains.

## DR-AD09 decision

RDY-41: the points are decided in [ADR-0041](../../decisions/0041-readiness-contract-v1.md): offer eligibility and order, reduced modes and the whole-song contract, retry limits and recovery persistence, cancellation and event precedence, unknown-version migration, reason and flag granularity. ML-F15 fallback (playable / not playable plus reason) applies to RDY-28..32 and to the offers of RDY-38. Not decided: the false-ready rate (SP-K7, OQ-12), which needs ML-C15 L2 (M4-C06).
