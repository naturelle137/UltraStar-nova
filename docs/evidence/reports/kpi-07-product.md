---
id: kpi-07-product
evidence: ML-E5 (KPI-07 failure scenarios of VM-12 run against the product's preparation path); no credit granted, ML-C9 L2:auto proposed for the state-transition part only
wp: WP-M4-03
traces: KPI-07, VM-12, ML-C9, ML-F15, DR-EX13, DR-IF03, DR-AD09, RDY-27..RDY-41, ADR-0032, OQ-12, ML-E5
date: 2026-12-14
---

# KPI-07: readiness under failure injection on the product's preparation path

Synthetic audio only; no corpus, no lyrics, no model. States are measured, not timing; no RC-SIM run (WP-M4-03).

## 1. Method

| Item | Value |
|---|---|
| Suite | `product/tests/test_readiness_failure.py`, part of `scripts/check.sh` (stub workers, no models) |
| System under test | the running app (Godot 4.7.2 headless, `product/build.sh` debug build, product commit `606277a` plus this change), driven through its control interface (DR-IF10: `folder`, `select`, `cancel`, `state`) |
| Injection | the worker launcher (`USN_PREP_CMD`): shell stubs speaking `usn.prep-event/0`, or the installed launcher `bin/usn-prep` wrapped to be SIGKILLed; damage to the audio file, to the store `<config>/prepared/` and to `queue.json` between two app runs |
| Expected verdict | the last observation of the conformance case of the same RDY row (`tests/conformance/readiness/cases/`, hand-derived from [readiness-semantics](../../development/research/readiness-semantics.md)), read from the case file when the test runs; never the product's output |
| Product verdict | `songs.readiness` of the control state: state, reason, offers, flags |
| Pinning | a differing verdict is pinned in `DIFFS` of the suite: a fix or another change of the product fails the test until the table and this report are updated |
| Reference | the state machine of the product (`usn-readiness`) passes the conformance suite by itself (`cargo test`); every difference below comes from the layer between worker and machine (`usn-core` `prepare.rs`, `queue.rs`), not from the machine |

## 2. Scenarios through the control interface

Status: `conforms` = end state, reason, offers and flags as specified; `DEFECT #n` = differs, issue open; `OPEN` = differs, the draft leaves the choice to DR-AD09 (RDY-41), no defect. Every scenario also asserts: no crash (the app quits with exit 0, no `ERROR` on stderr), no job directory left, no stale playable result.

| RDY row | Injection | Specified (state; reason; offers) | Product | Status |
|---|---|---|---|---|
| RDY-27 | audio file that does not decode | `failed`; `DECODE`; CLASSIC, RETRY | `failed`; `INPUT_INVALID`; CLASSIC, RETRY | DEFECT #699 |
| RDY-28 | worker ends without verdict after the separation stage started | `fallback-offered`; `STAGE_CRASH`; CLASSIC, RETRY, SUPPLY_INSTRUMENTAL, REDUCED_MIX, STORED_INSTRUMENTAL | `failed`; `STAGE_CRASH`; CLASSIC, RETRY | OPEN |
| RDY-30 | worker killed by SIGKILL (stub) | `failed`; `WORKER_OOM`; CLASSIC, RETRY, PRECOMPUTE | `failed`; `WORKER_OOM`; CLASSIC, RETRY | OPEN |
| RDY-30-installed | the installed worker killed by SIGKILL 0.5 s after start | as RDY-30 | as RDY-30 | OPEN |
| RDY-31 | worker reports `failed` with `MISSING_LYRICS` | `fallback-offered`; `MISSING_LYRICS`; CLASSIC, RETRY, SUPPLY_LYRICS, LYRICS_FREE | `failed`; `STAGE_CRASH`; CLASSIC, RETRY | DEFECT #699 |
| RDY-32 | worker reports `failed` with `LOW_CONFIDENCE` | `fallback-offered`; `LOW_CONFIDENCE`; CLASSIC, RETRY, CONTOUR, EDIT_REIMPORT | `failed`; `STAGE_CRASH`; CLASSIC, RETRY | DEFECT #699 |
| RDY-33 | cancel while preparing; the worker would publish a complete song 2 s later | `not-prepared`; `CANCELLED`; CLASSIC, RETRY; late output rejected | `not-prepared`; no reason; no offers; no late output (worker ended, store empty, queue empty) | DEFECT #696 |
| RDY-33-queued | cancel of a song waiting behind a running one | as RDY-33 | `not-prepared`; no reason; no offers; the running song unaffected | DEFECT #696 |
| RDY-34-restart | app killed while preparing; restarted | `preparing`; `INTERRUPTED`; CLASSIC, RETRY | same | conforms |
| RDY-34 | as above; the worker then succeeds | `playable` | `playable`; no job directory left; result stored | conforms |
| RDY-35-json | stored `prep.json` truncated | `failed`; `CACHE_CORRUPT`; CLASSIC, RETRY | `not-prepared`; no reason | DEFECT #697 |
| RDY-35-txt-missing | stored `song.txt` removed | as RDY-35-json | `not-prepared`; no reason | DEFECT #697 |
| RDY-35-txt-empty | stored `song.txt` emptied | as RDY-35-json | `playable` | DEFECT #697 |
| RDY-36-no-txt | worker says `done` but wrote no `song.txt` | `failed`; `INCOMPLETE`; CLASSIC, RETRY | `failed`; `STAGE_CRASH`; CLASSIC, RETRY | DEFECT #699 |
| RDY-36-short | worker publishes a duration of 0.5 s for a 7.5 s file | `failed`; `INCOMPLETE`; CLASSIC, RETRY | `playable` | DEFECT #698 |
| RDY-36-accompaniment | result names an instrumental stem that is garbage | `failed`; `INCOMPLETE`; CLASSIC, RETRY | `playable` | DEFECT #698 |
| RDY-37 | queued/preparing attempt of another pipeline version after a restart | `not-prepared`; `INVALIDATED`; CLASSIC, RETRY | `preparing`; no reason (the request is kept and runs under the current version) | OPEN |
| RDY-38 | worker without lyrics (lyrics-free output) | `playable-reduced`; `MISSING_LYRICS`; `lyrics-free`; CLASSIC, RETRY, SUPPLY_LYRICS | same | conforms |

## 3. Rows covered elsewhere

| RDY row | Where | Result |
|---|---|---|
| RDY-29 (timeout) | `usn-core` `prepare.rs` and `queue.rs` unit tests with an injected time floor; the floor of the app is 600 s, so no control-interface test runs in the gate | `failed`; `TIMEOUT`; CLASSIC, RETRY; the queue goes on. Differs from the row by the missing PRECOMPUTE offer (OPEN, as RDY-30). Not run through the control interface |
| RDY-39 (invalid classic data) | `product/tests/test_readiness.py` compares the verdict with the reference adapter of `usn.readyconf` | conforms |

## 4. Differences per RDY row, and the open points of RDY-41

Defects (each has an issue; severity as in the issue):

| Issue | Rows | Severity | Difference |
|---|---|---|---|
| [#696](https://github.com/naturelle137/UltraStar-nova/issues/696) | RDY-22, RDY-33 | low | the cancelled song loses `CANCELLED` and its offers |
| [#697](https://github.com/naturelle137/UltraStar-nova/issues/697) | RDY-35 | medium | a damaged store entry is silently prepared again; an emptied `song.txt` counts as playable |
| [#698](https://github.com/naturelle137/UltraStar-nova/issues/698) | RDY-20, RDY-36 | high | coverage, duration and accompaniment are not validated: the worker's own claim is the verdict (oracle (c) of TL-K1 is not enforced) |
| [#699](https://github.com/naturelle137/UltraStar-nova/issues/699) | RDY-27, 31, 32, 36 | low | reason ids differ from RDY-14 (`INPUT_INVALID`); worker reasons other than `INPUT_INVALID` and `WORKER_OOM` become `STAGE_CRASH`; no low-confidence path |

Open points of RDY-41 that the scenarios touch (decided by none of this work; input to DR-AD09):

| RDY-41 point | Observed |
|---|---|
| Eligibility and order of conditional offers | the product offers only CLASSIC and RETRY after every failure, because it has no same-song recovery (SP-F2..F5, F9 are not implemented); with that, RDY-21 gives `failed` where the row says `fallback-offered` (RDY-28, 31, 32) and RDY-13 forbids offers it cannot honour (PRECOMPUTE in RDY-29, 30). The rows assume capabilities the product does not have |
| Failure/retry limits and recovery persistence | `queue.json` keeps queue order, the running attempt and failure verdicts; a restart repeats the interrupted attempt from the beginning (RDY-34 conforms); a restart that cannot proceed ends `failed(INTERRUPTED)` (unit test, assumption A-3) |
| Cancellation and concurrent-event precedence | a cancel is final for the attempt: the worker process is ended before it can publish (RDY-33); a result already published wins over a later cancel (`nothing-to-cancel`) |
| Unknown-version migration | a pipeline version change keeps the request and runs it again; the draft says the song becomes `not-prepared(INVALIDATED)` first (RDY-37). Which is right is the open point |
| Reason/flag granularity | the product reports `INPUT_INVALID` for decode failures and loses reasons the worker does not know (#699) |
| Reduced modes and the whole-song contract | the product publishes lyrics-free results as `playable-reduced` (RDY-38 conforms); it does not check that reduced results cover the whole song (#698) |

## 5. Proposal

ML-C9 L2:auto is proposed for the state-transition part only: the states, reasons and offers of the table in §2 and the machine's own conformance. It is not met today, because RDY-33, 35, 36 differ (#696, #697, #698); it is met when those issues are closed and this suite is green without a defect row. The SP-K7 part waits for ML-C15 L2 (M4-C06). Nothing here closes OQ-12 or credits a level; DR-AD09 decides the open points of §4.

## 6. Limits

- Stub workers stand in for failures the installed worker does not produce on synthetic input; the installed worker is exercised for the SIGKILL case only. A failure of the installed worker with a real model is not covered.
- No real out-of-memory condition: a memory limit around the worker's imports fails inside the numeric library before the worker's own handler (not reproducible between hosts), so the OOM killer's signal is injected.
- RDY-29 is not run through the control interface (§3).
- What the player sees for each state (catalogue texts, layout) is not part of this report; `test_readiness.py` and `test_prepare.py` cover the list.
