# Audio engine contract traces (DR-IF06, DR-TV03; TL-K5, TL-K7)

Language-neutral cases for a **trace validator** of the audio engine contract v0 (trace format and prototype assumptions: module docstring of `tools/src/usn/audiocontract.py`). A product implements the CLI below in any language; `usn.audioconf` proves it equal to the reference. Text only: timestamps, no audio.

## Cases

`cases/<id>/trace.jsonl` (JSON Lines, UTF-8, read byte-exact: a missing final newline is part of the case) and `cases/<id>/expect.json`:

| field | meaning |
|---|---|
| `kind` | `spec`: follows from DR-IF06 text alone. `assumption`: rests on a prototype choice (reported separately, not a product requirement) |
| `source` | the spec text or docstring assumption the expectation is derived from |
| `valid` | expected verdict |
| `violations` | expected `{line, rule}` set, hand-derived from `source` (never copied from reference output) |
| `rule` | rule group the case exercises, `null` for valid traces |

All current cases are `assumption`: DR-IF06 does not define the trace representation or the prototype clock and event mappings used to derive complete verdicts.

Rule groups: `format`, `clock`, `pause-resume`, `discontinuity`, `xrun`, `offset`. Valid cases cover playing, pause/resume, offset change, logged xrun, logged discontinuity, latency observations and tolerance; every group has at least one faulty trace.

## CLI contract

`python -m usn.audioconf run --impl "<command>" [--cases DIR] [--timeout S]` starts `<command>` once per case, writes the trace to its stdin and reads one JSON object from stdout:

```json
{"valid": false, "violations": [{"line": 5, "rule": "xrun"}]}
```

`rule` is a group above; `line` is the 1-based trace line. Verdict and the set of `(line, rule)` pairs must equal `expect.json` (wording and duplicates are free). A case fails as exactly one of `crash` (cannot start or nonzero exit), `timeout`, `invalid-json` (including non-UTF-8 stdout), `wrong-output`. Stderr is diagnostic and does not affect a zero-exit verdict. Exit 0 all pass, 1 any case fails, 2 unusable arguments or cases. The report is deterministic JSON with `spec` and `assumption` counted separately. Reference adapter: `python -m usn.audioconf reference` (stdin to stdout).

## What a trace cannot prove

Real-time callbacks avoid disk, non-real-time locks and inference; real clock provenance (one shared origin is assumed); events the engine never logged; audio content. A pass shows the validator matches the hand-derived verdicts, not that an engine is correct (no maturity credit).
