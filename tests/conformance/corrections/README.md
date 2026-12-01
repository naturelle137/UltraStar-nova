# tests/conformance/corrections/

Language-neutral conformance suite for song corrections and re-import (ML-C15, SP-A4.3, SP-A4.4, KPI-G20; ADR-0020). Any implementation (tooling reference, product) is checked by the same cases. Synthetic text only; no lyrics, titles or media.

## Layout
- `models/<name>.json`: base song models (song-model v0), used byte for byte. `base` (one voice, bpm 120, gap 1 s, notes at 1.0 s and 1.5 s, one segment), `duet` (P1, P2), `no-grid` (no BPM, `auto` origin), `tiny-beat` (beat length 1e-320), `bad-schema`, `no-stamp`.
- `cases/<id>.json`, one op sequence per file, hand-written: `id` (= file name), `group` (`offset`, `gap`, `tempo`, `import`, `undo`, `identity`, `reject`), `basis` (`spec` | `assumption`), `source` (the written rule and the hand computation), `model`, optional `song`, `ops`.
- `ops`: `{"op": ..., <args>, "expect": <value>}` or `{"op": ..., <args>, "error": "<CODE>"}`; neither = `ok null`. `expect` `@model` / `@song` = the base texts, `@any` = any value (setup op pinned elsewhere). `apply` accepts `with_stamp`, `with_song`, `with_format: "compact"` to apply to another prep stamp, song or model bytes.
- `spec` cases rest on SP-A4.3/SP-A4.4/ML-C15 (shift, scale, binding to song and model, exact undo, manual intervention, change counts). `assumption` cases rest on prototype choices of `usn.correct` (segments move, beat positions fixed on tempo, rejections and their `RC-COR-*` codes, import pairing); they are not product requirements and the report counts them separately.

## CLI contract
`<impl>` reads `{"model": "<text>", "song": "<text>", "ops": [...]}` on stdin and prints `{"results": [...]}`, one entry per op: `{"ok": <value>}` or `{"error": "<CODE>"}` (code only). Exit 0. A failed op changes nothing; later ops still run.
- `create {operation: offset|gap|tempo|import, value?, edited?, as}` -> `{manual_intervention, changes, corrected}`; the implementation keeps the correction under `as`. `apply {correction, model?, song?, tamper?}` -> `corrected`. `undo {correction}` -> `{model}` (original bytes). `export` -> `{text}`. `base` -> `{model, song}`.
- `corrected`: `{bpm, beat_s, gap_s, notes: [[voice, start_s, duration_s, pitch, text]], beats: [[voice, start_beat, duration_beat]], segments: [[start_s, end_s]]}`; floats compared within 1e-6.
- Codes: `RC-COR-` `VALUE OPERATION TEMPO NEGATIVE-TIME PAST-END NONFINITE MODEL STAMP GRID EXPORT CODEC IDENTITY`. `RC-COR-OUTPUT-PATH` belongs to the file CLI and is outside this contract. Semantics and assumptions: module docstring of `tools/src/usn/corrconf.py`.

## Run
`uv run --project tools python -m usn.corrconf run --impl "<command>"` (default: the reference adapter over `usn.correct`, no `USN_WORK_DIR` needed). Per-case failure kinds: `crash`, `timeout` (`--timeout`, default 30 s), `invalid-json`, `wrong-output`; exit 1 on any failure. CI: `tools/tests/test_corrconf.py`.
