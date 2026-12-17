# Presentation timing trace (DR-IF09, DR-TV03; TL-K7)

Language-neutral cases for two operations on a presentation timing trace v0: **validation** (PC codes) and the **TL-K7 display offset and drift** from the trace plus caller-supplied audio onsets. Trace format and prototype assumptions: module docstrings of `tools/src/usn/presentcontract.py` and `tools/src/usn/presentconf.py`. A product implements the CLI below in any language; `usn.presentconf` checks it against hand-derived expectations. Text only: indices and times, no lyrics, titles or audio.

## Cases

`cases/<id>.json`:

| field | meaning |
|---|---|
| `kind` | `spec`: follows from DR-IF09 / metrics.md TL-K7 alone. `assumption`: rests on a prototype choice (reported separately, not a product requirement) |
| `source` | the spec text or prototype assumption the expectation is derived from |
| `op` | `validate` or `tl_k7` |
| `trace_lines` | trace lines; an object is written compactly, a string verbatim (malformed lines); joined with `\n`, final newline unless `final_newline` is `false` |
| `tolerance_ms`, `audio_onsets_s`, `level` | optional request fields (frame tolerance, `tl_k7` audio onsets in s, `F`/`Q`) |
| `expect` | expected answer, hand-derived from `source`, never copied from reference output |

Coverage: every PC code (`PC-JSON`, `PC-KIND`, `PC-CLOCK`, `PC-NOTE-MISSING`, `PC-NOTE-DUP`, `PC-END`, `PC-FRAME`) with accepting and rejecting cases; frame tolerance 0.5 ms accepted at ±0.499 and rejected at ±0.501, plus custom `tolerance_ms`; TL-K7 zero, constant late and early offset, both edges of the F (+90/-185 ms) and Q (+45/-125 ms) windows, positive and negative drift, missing marker, no audio, a note shown 460 ms late (offset, not missing), invalid trace. Traces at 60 Hz (frame origin 5.0 ms, song origin 1005.02 ms) and 50 Hz (7.0 ms, 507.0 ms).

## CLI contract

`python -m usn.presentconf run --impl "<command>" [--cases DIR] [--timeout S]` starts `<command>` once per case, writes one JSON request to stdin and reads one JSON answer from stdout.

```json
{"op": "validate", "trace": "<text>", "tolerance_ms": 0.5}
{"valid": false, "violations": [{"line": 5, "code": "PC-FRAME"}]}

{"op": "tl_k7", "trace": "<text>", "audio_onsets_s": [1.00502], "level": "F"}
{"verdict": "pass", "offsets_ms": [0.0], "missing": [], "max_abs_offset_ms": 0.0,
 "slope_ms_per_min": null, "accumulated_drift_ms": null, "uncertainty_ms": 16.667}
```

`validate`: verdict and the set of `(line, code)` pairs must equal the case (wording and duplicates free). `tl_k7`: `verdict` is `pass`, `fail`, `incomplete` or `invalid` (then `violations` as above and nothing else is compared); offsets are display minus audio in ms (+ = audio ahead of picture), `missing` lists note indices without an audio match; numbers match within 0.01; keys the case's `expect` omits are not compared. A case fails as exactly one of `crash` (cannot start or nonzero exit), `timeout`, `invalid-json`, `wrong-output`. Exit 0 all pass, 1 any fails, 2 unusable arguments or cases. The report is deterministic JSON with `spec` and `assumption` counted separately. Reference adapter: `python -m usn.presentconf reference` (stdin to stdout).

## What a trace cannot prove

That a frame was really presented at the logged time (vblank provenance), that audio onsets come from a loopback capture, events the product never logged, or that a product honours the timing it reports. A pass shows agreement with the hand-derived values, not that a renderer is correct (no maturity credit).
