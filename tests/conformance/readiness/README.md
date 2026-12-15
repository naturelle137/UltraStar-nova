# tests/conformance/readiness/

Language-neutral conformance suite for the readiness contract v1 ([readiness-semantics](../../../docs/development/research/readiness-semantics.md): transitions RDY-15..25, fencing RDY-26, failure rows RDY-27..39; DR-IF03, KPI-07, ML-C9, DR-TV02, ADR-0020, R-27). Text only; no media. Contract v1: [ADR-0041](../../../docs/decisions/0041-readiness-contract-v1.md); the cases are the decided rows. A conditional offer (RDY-13) needs a capability that the contract does not publish in v1: cases that model one pass it as `applicable`.

Tooling check, no maturity credit. Implementations: the reference adapter and the state machine `usn-readiness` (`cargo test`), the product through `product/tests/test_readiness_failure.py`. Runner and reference adapter over `usn.readiness`: `tools/src/usn/readyconf.py` (module docstring: commands, failure kinds, assumptions A-1..A-3).

## Cases
`cases/<id>.json` (`id` = file name), hand-written; expectations are derived from the spec rows, not from the reference output.

```json
{"id": "rdy28-separation-crash", "title": "...", "rdy": ["RDY-28"],
 "kind": "spec" | "assumption", "assumption": "A-n (assumption cases only)",
 "source": "which spec row or documented assumption the expectation comes from",
 "pipeline": "p1 (optional initial pipeline version)",
 "events": [{"op": "request", "ticket": "t1", "expect": {"state": "preparing"}}, ...]}
```

`spec`: the expectation follows the draft. `assumption`: the case rests on an assumption (A-1..A-3 of `usn.readyconf`) that ADR-0041 confirms; it is reported separately.

## CLI contract
`<impl>` reads one request on stdin, writes one response on stdout, exit 0; one process per case, 30 s timeout. A case has one song `s`; events run in order.

Request: `{"schema": "usn.readyconf/0", "case": "<id>", "pipeline": "p1", "events": [...]}` (events without `expect`).

Events (`op` plus fields); `ticket` is a case-local label that names an attempt:
- `discover_classic {valid}`, `discover_audio`: discovery (RDY-15, 16).
- `request {background?, ticket?}`: on-demand start/retry (preparing) or background (queued); `ticket` names the new attempt if one starts (RDY-17, 18).
- `claim {ticket}`: worker claims the queued attempt (RDY-18).
- `progress {ticket, stage, fraction}` (RDY-19).
- `complete {ticket, duration_s, covered_s, accompaniment_decodable?, flags?, reason?}`: worker publishes artefacts; `reason` is the triggering condition of a reduced verdict (RDY-20, 38).
- `fail {ticket, reason, applicable?}`: stage failure; `applicable` lists the conditional offers a capability supplies (RDY-13), omitted = none (v1, RDY-21).
- `cancel`, `set_pipeline {version}`, `invalidate_source` (RDY-22, 23).
- `restart {resume?, pipeline?, ticket?}`: process restart over the persisted state; `resume` false = restart cannot proceed; `pipeline` = version after the restart; `ticket` names the attempt a resumed worker now owns (RDY-24).
- `select_offer {offer, background?, ticket?}` (RDY-25).

Response: `{"observations": [obs, ...]}`, exactly one per event, taken after the event:
`obs = {"accepted": bool, "state": str|null, "reason": str|null, "offers": [str], "flags": [str], "playable": bool, "history": [str]}`
- `accepted` false: the event had no effect (stale or fenced ticket, transition outside RDY-15..25, duplicate request, nothing to cancel, unknown ticket label); state is observed unchanged.
- `state`/`reason`/`offers`/`flags`: current verdict of the song (`null` state before discovery). `playable` is true only in `playable` and `playable-reduced`; unknown states are non-playable (RDY-26). `history`: reasons of recorded attempt outcomes (RDY-34).

Expectation (`expect` on an event) may contain `accepted`, `state`, `reason`, `offers`, `flags`, `playable`, `history` (equal) and `history_contains` (subset). Only listed keys are compared; `offers` and `flags` compare as sets (the order of offers is decided in ADR-0041 item 1 and checked by the unit tests of the implementations).

## Run
`uv run --project tools python -m usn.readyconf run --impl "<command>"` (default: reference adapter; `--strict` also fails on assumption disagreements). Failure kinds, one per case: `crash`, `timeout`, `invalid-json`, `wrong-output`. Exit 1 on any spec failure, crash, timeout or invalid-json. `python -m usn.readyconf coverage` lists RDY ID -> case IDs. CI: `tools/tests/test_readyconf.py`. The reference adapter writes its restart state under `USN_WORK_DIR` only.
