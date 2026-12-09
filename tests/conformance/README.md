# tests/conformance/

Language-neutral conformance suites (inputs + expected JSON + reason codes) for the classic codec, scoring rules, song-model invariants and the product-neutral contracts built on them (ADR-0022, ADR-0020). Consumed by `tools/` and the product. Text only; no media.

One command for all suites: `uv run --project tools python -m usn.confall list|reference|run --config FILE` (config, report and exit codes: docstring of `tools/src/usn/confall.py`). `COMMAND` is the product's command; the repo's own adapter passes every suite (`reference`). One line per suite: contract; runner.

- `assembly/`: assembly cases (`README.md`); `python -m usn.asmconf run --impl COMMAND`
- `audio-trace/`: audio engine trace cases (`README.md`); `python -m usn.audioconf run --impl COMMAND`
- `browse/`: library browse cases (`README.md`); `python -m usn.browseconf run --impl COMMAND`
- `codec/`: classic `.txt` codec cases, variant and reason-code catalogues, CLI contract (`README.md`); `python -m usn.conformance codec --impl COMMAND`
- `collections/`: collection cases (`README.md`); `python -m usn.collconf run --impl COMMAND`
- `corrections/`: song correction and re-import cases (`README.md`); `python -m usn.corrconf run --impl COMMAND`
- `eventlog-cases/`: product event log and TL-K2 cases (`README.md`); `python -m usn.eventconf run --impl COMMAND`
- `frames-cases/`: live pitch frame stream cases (`README.md`); `python -m usn.frameconf run --impl COMMAND`
- `highscores/`: highscore store cases (`README.md`); `python -m usn.hsconf run --impl COMMAND`
- `i18n-format/`: locale formatting and lookup cases (`README.md`); `python -m usn.i18nconf run --impl COMMAND`
- `latcal/`: latency calibration cases (`README.md`); `python -m usn.latconf run --impl COMMAND`
- `library/`: DS-LIB-FAULT oracle format (verdict per entry, library state per scan step); the tree is generated under `USN_WORK_DIR`, never committed; needs generated inputs, no reference run (`README.md`); `python -m usn.libsuite --impl COMMAND --library DIR --queries FILE`
- `present-trace/`: presentation timing trace cases (`README.md`); `python -m usn.presentconf run --impl COMMAND`
- `readiness/`: readiness cases (`README.md`); `python -m usn.readyconf run --impl COMMAND`
- `song-model-cases/`: song model validity and invariant cases (`README.md`); `python -m usn.modelconf run --impl COMMAND`
- `scoring/`: scoring rules v0 and v1 spec, golden vectors, CLI contract (`SPEC.md`); `python -m usn.conformance scoring --impl COMMAND`

Schema-only directories (no runner; reasons in `usn.confall.SCHEMA_ONLY`):

- `song-model/schema-v0.json`: song model v0 (DR-IF01) as JSON Schema; its `x-usn-invariants` list the checks the schema cannot express (`usn.songmodel.INVARIANTS`); cases in `song-model-cases/`.
- `eventlog/`: product event log v0 schema, rules and example log (DR-IF10 (a)); cases in `eventlog-cases/`.
- `frames/`: live pitch frame schema and example; cases in `frames-cases/`.
- `i18n/`: message catalogue input of `usn.i18ncheck`.
- `replay/`: DS-REC-R replay manifest schema; the replay needs the host PipeWire stack (`usn-audio replay`).
