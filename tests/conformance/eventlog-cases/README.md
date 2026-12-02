# tests/conformance/eventlog-cases/

Language-neutral conformance suite for the product event log v0 and TL-K2 (DR-IF10 (a), DR-AP09, TL-K2 of metrics.md, DR-TV03, ADR-0020). Any implementation (tooling reference, product) is checked by the same cases over stdin/stdout JSON. Text only; synthetic ids (`DS-A`, `DS-B`); no lyrics, titles, media or corpus data. Format and rules of the log: [../eventlog/README.md](../eventlog/README.md) and `../eventlog/schema-v0.json`. Runner and reference adapter: `tools/src/usn/eventconf.py`.

## Run
`uv run --project tools python -m usn.eventconf run --impl "<command>" [--cases DIR] [--timeout S]`. Exit 0 only if every case passes, else 1. The JSON report counts `spec` and `assumption` cases separately and lists failures by case id with a distinct kind. Reference: `--impl "python -m usn.eventconf reference"`. CI: `tools/tests/test_eventconf.py`. Nothing is written to disk.

## Contract
`<command>` is started once per case; one request object on stdin, one JSON object on stdout, exit code 0. Extra keys in the answer are ignored.

| op | request | answer |
|---|---|---|
| `validate` | `log`: the log as text (lines joined by `\n`) | `valid` (bool), `lines`: sorted 1-based numbers of the violating lines |
| `tl_k2` | `log` | invalid log: `{"valid": false}`. Valid log: `valid: true`, `sessions`: one object per `t_sel` in order with `song`, `rep`, `tl_k2_ms`, `tl_k2_raw_ms` (integers, `null` if undefined; optionally `reason`), plus the aggregate keys below over those sessions |
| `aggregate` | `sessions`: objects with `tl_k2_ms`, `tl_k2_raw_ms` (`null` allowed) | `n_sessions`, `n_defined` (sessions with a defined TL-K2), `tl_k2` and `tl_k2_raw`: `{"median_s", "p90_s", "p90_is_max"}` over the defined values in seconds, or `null` if none |

## Cases
`cases/<id>.json`: `id` (= file name), `title`, `kind`, `group`, `source`, `op`, `covers`, input, `expect`.
- `kind`: `spec` rests on a spec text; `assumption` rests on a prototype assumption C-1..C-7 (docstring of `usn.eventconf`) or E-1..E-8 (`tools/README.md`), not a product requirement. `source` names the text; expected values are hand-derived from it, never copied from reference output.
- `group`: `kind-accept`, `kind-reject`, `rule-accept`, `rule-reject`, `tl-k2`, `tl-k2-undefined`, `aggregate`.
- `covers`: event kinds and rule ids (`EL-MONOTONIC`, `EL-LOG-START`, `EL-NEWLINE`, `EL-NO-TEXT`, `EL-SCHEMA` for kind/field violations) a `validate` case exercises; `TL-K2`, `TL-K2.raw` for `tl_k2` cases; `aggregate`. The test suite fails on an event kind or rule without an accepting or rejecting case.
- `lines` (validate, tl_k2): objects are written as compact JSON lines, strings as raw lines; `final_newline: false` omits the newline after the last line. `input` (aggregate): the request body.
- `expect`: every key must equal the actual value (lists exactly, same length; objects by the expected keys; numbers within 1e-9).

## Case failures
`crash` (exit code != 0 or command not startable), `timeout`, `malformed-output` (stdout is no JSON object or lacks `valid`/`lines` (validate), `valid` and, for a valid log, `sessions` (tl_k2), `n_sessions`/`n_defined` (aggregate)), `wrong-result` (a value differs).
