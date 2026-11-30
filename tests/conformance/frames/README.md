# Live pitch frame stream v0 (DR-IF07)

Language-neutral contract between live pitch detection (DR-SUB02) and scoring/presentation (DR-SUB03, DR-SUB04). `schema-v0.json` is the shape; `example.json` is a text-only example. Reference validator and runner: `usn.frames` (`python -m usn.frames`). No pitch method is implied (DR-AD02); the contract is `[PROPOSAL]`, not a `[DECISION]`.

## Stream

One JSON object: `schema` = `usn.pitch-frames/0`, `frame_rate_hz`, `algorithmic_delay_s` (≥ 0), `frames`. Frame fields, exactly: `t_s` (song time after latency compensation), `voiced`, `f0_hz` (positive number when voiced, `null` when unvoiced), `confidence` ∈ [0, 1], `onset` (bool). Unknown or missing fields are rejected. Frame i has `t_s = (i + 1) / frame_rate_hz - algorithmic_delay_s` within 1 ms (prototype assumptions P-1..P-5 in the `usn.frames` docstring).

## Command contract (offline replay, TL-K6.D, conformance)

`<command...> <input.wav>` writes one stream JSON to stdout and exits 0. Same WAV, same stdout bytes (the runner calls it twice and compares the frames). Any other exit, invalid output, differing runs or exceeding the timeout fails with a named reason code.

```sh
uv run --project tools python -m usn.frames validate tests/conformance/frames/example.json
uv run --project tools python -m usn.frames run --wav IN.wav -- COMMAND [ARGS...]
uv run --project tools python -m usn.frames to-track STREAM.json   # usn.pitch-track/0 for usn-score
```
