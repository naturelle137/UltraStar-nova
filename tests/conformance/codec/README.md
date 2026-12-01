# tests/conformance/codec/

Classic UltraStar `.txt` codec conformance suite (DR-IF02, DR-TV02, ADR-0020/0022). Language-neutral: any implementation (tooling reference, product) is checked by the same cases. Synthetic text only.

## Layout
- `cases/<id>/input.txt` plus exactly one of
  - `expected.json`: song model v0 (`../song-model/schema-v0.json`), for inputs that must parse without reasons;
  - `expected-reasons.json`: `{"status": "fatal"|"warning", "reasons": ["RC-..."]}` for defect inputs.
- `variants.yaml`: variant catalogue (every DR-IF02 variant class; support or reason).
- `reason-codes.yaml`: reason-code catalogue with severity and the case that exercises each code.
- Cases are seeded from DS-FIX (`usn-conformance seed`, seed 1); a test fails on drift. Catalogues are hand-maintained; their YAML is a subset (list of flat mappings, scalars or `[a, b]` lists) so no YAML library is needed.

## CLI contract
`<impl> parse <path-to-input.txt>`
- stdout: one JSON object `{"status": "ok"|"warning"|"fatal", "reasons": [{"code", "severity", "line", "message"}], "model": <song model v0> | null}`; `model` is null iff status is `fatal`.
- exit code 0 for ok/warning, 1 for fatal, anything else (2) = usage/IO error (case fails).
- Input bytes are the file as is: the implementation detects encoding (BOM; UTF-8 for `#VERSION` >= 1; else `#ENCODING`; if undeclared, strict UTF-8 first, then strict cp1252 only on UTF-8 failure), strips line endings, and NFC-normalises all text.
- Unsupported or defective input yields a catalogued code; nothing is misparsed silently.

`<impl> write <path-to-model.json>` (round trip, KPI-16)
- stdout: the classic `.txt` bytes (UTF-8, `#VERSION:1.0.0`, absolute beats, LF); exit 0. Invalid model: nothing on stdout, exit 1; usage/IO error 2.

## Round trip (KPI-16)
Every case with `expected.json` (all supported variants): `m1 = parse(input)`, `t1 = write(m1)`, `parse(t1)` has status `ok` and equals `m1` (ignoring `provenance.source`, which the writer normalises), and `write(parse(t1)) == t1` byte for byte. Cases with `expected-reasons.json` are excluded and reported with their reason codes. Run: `usn-conformance roundtrip --impl "uv run --project tools usn-codec"`; CI via `tools/tests/test_conformance.py`.

## Comparison rules
- `ok`: status `ok`, no reasons, model equals `expected.json` (numbers within 1e-6, everything else exact).
- defect: status equal, set of reason codes equal; a `warning` verdict still carries a model, and every returned model must satisfy the schema and invariants.
- Times: `start_s = gap_s + start_beat * beat_s`, `beat_s = 15 / bpm`, seconds rounded to 1 µs; relative mode and per-voice offsets are resolved to absolute beats; model pitch = 60 + classic pitch.

## Run
`uv run --project tools usn-conformance codec --impl "uv run --project tools usn-codec"` (any command implementing the contract). CI runs it via pytest (`tools/tests/test_conformance.py`).
