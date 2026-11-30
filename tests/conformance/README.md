# tests/conformance/

Language-neutral conformance suites (inputs + expected JSON + reason codes) for the classic codec, scoring rules and song-model invariants (ADR-0022). Consumed by `tools/` and the product. Text only; no media.

- `song-model/schema-v0.json`: song model v0 (DR-IF01) as JSON Schema; its `x-usn-invariants` list the checks the schema cannot express (`usn.songmodel.INVARIANTS`).
- `codec/`: classic `.txt` codec cases, variant and reason-code catalogues, CLI contract (README there).
- `scoring/`: scoring rules v0 spec, golden vectors, CLI contract (`scoring/SPEC.md`).
- `eventlog/`: product event log v0 schema, rules and example log (DR-IF10 (a)).
- `library/`: DS-LIB-FAULT oracle format (verdict per entry, library state per scan step); the tree itself is generated under `USN_WORK_DIR`, never committed.
