---
id: kpi-07-product
evidence: ML-E5 (KPI-07 failure scenarios of VM-12 run against the product's preparation path); no credit granted, ML-C9 L2:auto proposed for the state-transition part only
wp: WP-M4-03, WP-M4-09
traces: KPI-07, VM-12, ML-C9, ML-F15, DR-EX13, DR-IF03, DR-AD09, RDY-27..RDY-41, ADR-0032, ADR-0041, OQ-12, ML-E5
date: 2026-12-15
---

# KPI-07: readiness under failure injection on the product's preparation path

Synthetic audio only; no corpus, no lyrics, no model. States are measured, not timing; no RC-SIM run (WP-M4-03, WP-M4-09). Contract v1 ([ADR-0041](../../decisions/0041-readiness-contract-v1.md)) decides the points that WP-M4-03 left open; the rows below are the decided rows.

## 1. Method

| Item | Value |
|---|---|
| Suite | `product/tests/test_readiness_failure.py`, part of `scripts/check.sh` (stub workers, no models) |
| System under test | the running app (Godot 4.7.2 headless, `product/build.sh` debug build, product commit `606277a` plus this change), driven through its control interface (DR-IF10: `folder`, `select`, `cancel`, `state`) |
| Injection | the worker launcher (`USN_PREP_CMD`): shell stubs speaking `usn.prep-event/0`, or the installed launcher `bin/usn-prep` wrapped to be SIGKILLed; damage to the audio file, to the store `<config>/prepared/` and to `queue.json` between two app runs |
| Expected verdict | the last observation of the conformance case of the same RDY row (`tests/conformance/readiness/cases/`, hand-derived from [readiness-semantics](../../development/research/readiness-semantics.md)), read from the case file when the test runs; never the product's output |
| Product verdict | `songs.readiness` of the control state: state, reason, offers, flags |
| Pinning | a differing verdict (a defect) is pinned in `DIFFS` of the suite until fixed; `DIFFS` is empty |
| Host run | the suite ran on the host through the owner wrapper (`with-corpus`, installed worker `bin/usn-prep` for RDY-30-installed): 22 passed (`test_readiness_failure.py`, `test_readiness.py`); states only, no resource figure, no RC-SIM claim (WP-M4-09) |
| Reference | the state machine of the product (`usn-readiness`) passes the conformance suite by itself (`cargo test`); every difference below comes from the layer between worker and machine (`usn-core` `prepare.rs`, `queue.rs`), not from the machine |

## 2. Scenarios through the control interface

Status: `conforms` = end state, reason, offers and flags as specified (ADR-0041); `DEFECT #n` = differs, issue open. Every scenario also asserts: no crash (the app quits with exit 0, no `ERROR` on stderr), no job directory left, no stale playable result.

| RDY row | Injection | Specified (state; reason; offers) | Product | Status |
|---|---|---|---|---|
| RDY-27 | audio file that does not decode | `failed`; `DECODE`; CLASSIC, RETRY | same | conforms |
| RDY-28 | worker ends without verdict after the separation stage started | `failed`; `STAGE_CRASH`; CLASSIC, RETRY | same | conforms |
| RDY-30 | worker killed by SIGKILL (stub) | `failed`; `WORKER_OOM`; CLASSIC, RETRY | same | conforms |
| RDY-30-installed | the installed worker killed by SIGKILL 0.5 s after start | as RDY-30 | as RDY-30 | conforms |
| RDY-31 | worker reports `failed` with `MISSING_LYRICS` | `failed`; `MISSING_LYRICS`; CLASSIC, RETRY | same | conforms |
| RDY-32 | worker reports `failed` with `LOW_CONFIDENCE` | `failed`; `LOW_CONFIDENCE`; CLASSIC, RETRY | same | conforms |
| RDY-33 | cancel while preparing; the worker would publish a complete song 2 s later | `not-prepared`; `CANCELLED`; CLASSIC, RETRY; late output rejected | `not-prepared`; `CANCELLED`; CLASSIC, RETRY; no late output (worker ended, store empty, queue empty) | conforms |
| RDY-33-queued | cancel of a song waiting behind a running one | as RDY-33 | `not-prepared`; `CANCELLED`; CLASSIC, RETRY; the running song unaffected | conforms |
| RDY-34-restart | app killed while preparing; restarted | `preparing`; `INTERRUPTED`; CLASSIC, RETRY | same | conforms |
| RDY-34 | as above; the worker then succeeds | `playable` | `playable`; no job directory left; result stored | conforms |
| RDY-35-json | stored `prep.json` truncated | `failed`; `CACHE_CORRUPT`; CLASSIC, RETRY | `failed`; `CACHE_CORRUPT`; CLASSIC, RETRY | conforms |
| RDY-35-txt-missing | stored `song.txt` removed | as RDY-35-json | `failed`; `CACHE_CORRUPT`; CLASSIC, RETRY | conforms |
| RDY-35-txt-empty | stored `song.txt` emptied | as RDY-35-json | `failed`; `CACHE_CORRUPT`; CLASSIC, RETRY | conforms |
| RDY-36-no-txt | worker says `done` but wrote no `song.txt` | `failed`; `INCOMPLETE`; CLASSIC, RETRY | same | conforms |
| RDY-36-short | worker publishes a duration of 0.5 s for a 7.5 s file | `failed`; `INCOMPLETE`; CLASSIC, RETRY | same | conforms |
| RDY-36-accompaniment | result names an instrumental stem that is garbage | `failed`; `INCOMPLETE`; CLASSIC, RETRY | same | conforms |
| RDY-37 | queued/preparing attempt of another pipeline version after a restart | `preparing`; no reason; the stored attempt of the old version is invalidated (history `INVALIDATED`) and the request stands | same | conforms |
| RDY-38 | worker without lyrics (lyrics-free output) | `playable-reduced`; `MISSING_LYRICS`; `lyrics-free`; CLASSIC, RETRY | same | conforms |

## 3. Rows covered elsewhere

| RDY row | Where | Result |
|---|---|---|
| RDY-29 (timeout) | `usn-core` `prepare.rs` and `queue.rs` unit tests with an injected time floor; the floor of the app is 600 s, so no control-interface test runs in the gate | `failed`; `TIMEOUT`; CLASSIC, RETRY; the queue goes on. Conforms to the row as decided (no PRECOMPUTE offer in v1, as RDY-30). Not run through the control interface |
| RDY-39 (invalid classic data) | `product/tests/test_readiness.py` compares the verdict with the reference adapter of `usn.readyconf` | conforms |

## 4. Differences per RDY row, and the points of RDY-41

Defects: none open. Differences: none; the six rows that differed from the draft (RDY-28, 30, 30-installed, 31, 32, 37) and the offers of RDY-38 are changed in the contract, not in the product, except RDY-37 (state machine: a request survives a version change across a restart as a new attempt; the product already did this, the machine now does it too).

Points of RDY-41 and where [ADR-0041](../../decisions/0041-readiness-contract-v1.md) decides them:

| RDY-41 point | Decision (item) | Evidence here |
|---|---|---|
| Eligibility and order of conditional offers | 1: only `CLASSIC`, `RETRY`; ML-F15 fallback (`failed` plus reason) for RDY-28..32 and the offers of RDY-38 | RDY-28, 30, 31, 32, 38 |
| Failure/retry limits and recovery persistence | 3: no automatic retry, no limit; repeat of an interrupted attempt once per restart; queue file and atomic publication | RDY-34, RDY-35; case `rdy25-retry-without-limit` |
| Cancellation and concurrent-event precedence | 4: cancel final for the attempt; published result wins over a later cancel; persisted cancel wins over stale completion | RDY-33; case `rdy22-cancel-after-completion` |
| Unknown-version migration | 5: results invalidated, the request stands as a new attempt | RDY-37 |
| Reason/flag granularity | 6 and 2: 12 reasons, flags `lyrics-free`, `SCORING_CONTOUR` | RDY-38; `test_readiness.py` (flag `SCORING_CONTOUR`, case `rdy10-scoring-contour-reduced`) |
| Reduced modes and the whole-song contract | 2: no reduced mode relaxes the completeness gate | RDY-36, RDY-38; cases `rdy38-lyrics-free-incomplete-data`, `rdy20-unsupported-reduced-flag-incomplete` |

## 5. Proposal

ML-C9 L2:auto is proposed for the state-transition part only: the states, reasons, flags and offers of ADR-0041, the table in §2 (all rows conform) and the machine's own conformance. The suite is green without a defect row. The SP-K7 part (false-ready rate) waits for ML-C15 L2 (M4-C06) and keeps OQ-12 open in that narrowed form. Nothing here credits a level; no held-out song, no threshold edited.

## 6. Limits

- Stub workers stand in for failures the installed worker does not produce on synthetic input; the installed worker is exercised for the SIGKILL case only. A failure of the installed worker with a real model is not covered.
- No real out-of-memory condition: a memory limit around the worker's imports fails inside the numeric library before the worker's own handler (not reproducible between hosts), so the OOM killer's signal is injected.
- RDY-29 is not run through the control interface (§3).
- What the player sees for each state (catalogue texts, layout) is not part of this report; `test_readiness.py` and `test_prepare.py` cover the list.
