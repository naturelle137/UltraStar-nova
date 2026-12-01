# tests/conformance/frames-cases/

Language-neutral conformance suite for the live pitch frame stream (DR-IF07, DR-TV03, TL-K4.S, ML-C2, ADR-0020). Any implementation of the stream rules (validation, stream to pitch track) is checked by the same cases over stdin/stdout JSON. Schema and example: `../frames/`. Text only, synthetic data (no lyrics, titles or media). Runner and reference adapter: `tools/src/usn/frameconf.py`; rules and prototype assumptions P-1..P-6: docstring of `tools/src/usn/frames.py`, suite assumptions S-1..S-5: docstring of `frameconf.py`.

## Run
`uv run --project tools python -m usn.frameconf run --impl "<command>" [--cases DIR] [--timeout S]`. Exit 0 only if every case passes and no testable code is uncovered. The JSON report counts `spec` and `assumption` cases separately and lists failures by case id. CI: `tools/tests/test_frameconf.py`. Reference: `--impl "uv run --project tools python -m usn.frameconf reference"`.

## CLI contract
`<command>` is started once per case; stdin is one JSON object `{"op": ..., "input": {...}}`, stdout one JSON object, exit code 0.

| op | input | result |
|---|---|---|
| `validate` | `stream` (any JSON value), optional `wav_duration_s` | `{"reasons": [{"code": "RC-FR-..."}, ...]}`; empty list = valid. Order and detail text are free; only the set of codes is compared |
| `to-track` | `stream` | valid stream: `{"track": <usn.pitch-track/0>}` with frames `[t_s, f0_hz or null, confidence]` (`voiced` and `onset` dropped); invalid: `{"error": "<code of its first reason>"}` |

## Cases
`cases/<id>.json`: `id` (= file name), `title`, `kind`, `group`, `source`, `op`, `input`, `expect`.
- `kind`: `spec` rests on a rule of `../frames/schema-v0.json`; `assumption` rests on a prototype assumption (named in `source`), not a product requirement. Expected values are hand-derived from `source`, never copied from reference output.
- `group`: valid, fields, schema, rate, delay, type, confidence, voicing, time-order, jitter, dropped, count, multiple, conversion.
- `expect`: `validate` -> `{"codes": [sorted codes]}`; `to-track` -> `{"track": ...}` or `{"error": code}`. Numbers compare by value, booleans and null by type; track objects must match exactly.
- Boundaries: jitter 0.9/1.1 ms around the 1 ms tolerance (also for the first frame = delay compensation); gap 29.9/30.1 ms around 1.5 periods; frame count 4/5/6/7/8 against floor(0.13 s x 50 Hz) = 6, +-1. A dropped frame also leaves the grid, so those cases expect `RC-FR-DROPPED` and `RC-FR-JITTER`.

## Codes
Covered: every RC-FR code decidable from a stream (and optionally the WAV duration): SCHEMA, FIELDS, TYPE, RATE, DELAY, TIME-ORDER, CONFIDENCE, UNVOICED-F0, VOICED-NO-F0, JITTER, DROPPED, COUNT. A test fails if `usn.frames` documents a code that is neither covered nor listed below.

Left to the replay runner (`python -m usn.frames run`), because they describe the behaviour of a pitch command, not stream content:
- `RC-FR-CRASH`: exit status or start failure of the command.
- `RC-FR-TIMEOUT`: run time of the command.
- `RC-FR-OUTPUT`: stdout of the command is not JSON.
- `RC-FR-NONDETERMINISTIC`: needs two runs of the same command on the same WAV.

## Findings of the runner
`crash` (exit code != 0 or not startable), `timeout`, `malformed-output` (stdout not JSON or not the result shape of the op), `wrong-result` (well-formed, differs from `expect`).
