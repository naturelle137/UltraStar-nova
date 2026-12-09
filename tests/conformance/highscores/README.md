# tests/conformance/highscores/

Language-neutral conformance suite for the highscore store (DR-IF08 "highscores keep the rule version", ML-C4, DR-M12 tooling part, DR-TV02, ADR-0020, R-27). Any implementation (tooling reference, product) is checked by the same cases over stdin/stdout JSON. Text only; no media. Runner and reference adapter: `tools/src/usn/hsconf.py`.

## Run
`uv run --project tools python -m usn.hsconf run --impl "<command>" [--cases DIR] [--timeout S]`. Exit 0 only if every case passes, else 1. The JSON report counts `spec` and `assumption` cases separately and lists failures by case id with a distinct kind. CI: `tools/tests/test_hsconf.py`.

## CLI contract
`<command> <store-path>` is run once per case in a fresh directory under `USN_WORK_DIR`; the store file is `<store-path>` (a temporary file is `<store-path>.tmp`). No other file is touched.
- stdin: `{"ops": [op, ...]}`; stdout: `{"results": [result, ...]}`, exactly one result per op in order; exit code 0.
- The implementation opens the store at `<store-path>` before the first op with known rule versions `["0"]`.

| op | fields | result |
|---|---|---|
| `open` | `known_rules` (list of rule version strings, default `["0"]`) | `{"ok": true}`; reopens the store from its file (restart) with these known versions |
| `submit` | `fields` (`performance_id`, `song_hash`, `player`, `score`, `rule_version`, `excluded_share`, `timestamp`; values may be of any JSON type or absent), `aborted` (bool, default false) | `{"ok": bool, "code": <reason code>}` |
| `ranking` | `song_hash`, `rule_version` | `{"ranking": [{"performance_id", "score", "partial"}, ...]}` best first, or `{"error": "STORE_DAMAGED"}` |
| `personal_best` | `song_hash`, `player`, `rule_version` | `{"best": <performance_id> \| null}`, or `{"error": "STORE_DAMAGED"}` |

Submissions never raise: every input yields a result. Reason codes: `STORED`, `DUPLICATE` (both `ok`), `ABORTED`, `UNKNOWN_RULE_VERSION`, `INVALID_SCORE`, `INVALID_FIELD`, `ID_CONFLICT`, `STORE_DAMAGED`, `WRITE_FAILED` (not `ok`, nothing stored). Extra keys in results are ignored.

## Cases
`cases/<id>.json`: `id` (= file name), `title`, `kind`, `group`, `source`, optional `setup`, `ops`, `expect` (one object per op), optional `file_after`.
- `kind`: `spec` rests on a spec text (DR-IF08 invariant); `assumption` rests on a prototype assumption H-1..H-7 (module docstring of `usn.highscores`), not a product requirement. `source` names the text; expected values are hand-derived from it, never copied from reference output.
- `group`: reason-codes, aborted, idempotency, rule-versions, order, personal-best, partial, persistence, damaged-store.
- `setup` (files written before the run): `store_file` (text content of the store file), `tmp_file` (text content of a stray `<store-path>.tmp`), `tmp_blocked` (a directory is created at `<store-path>.tmp`, so no temporary file can be created: the commit fails).
- `expect`: every key of an expected result must equal the actual value (lists exactly, same length); extra actual keys are ignored.
- `file_after`: `unchanged` (default; if a store file existed before the run its bytes are identical after), `absent` (no store file exists after the run), `null` (not checked).

## Case failures
`crash` (exit code != 0 or command not startable), `timeout`, `invalid-json` (stdout is not a JSON object with a `results` list), `wrong-output` (result count, a result or the store file after the run differs).

## Store file (assumption H-6/H-7)
One JSON document `{"schema": "usn.highscores/0", "entries": [<entry>, ...]}`; an entry holds the seven submit fields. Unreadable, not JSON, unknown schema, invalid or duplicate entries: damaged; the file is never modified. The product store writes `usn.highscores/1` (PFS-31): each entry also holds a `seal` (keyed SHA-256 tag); on load an entry with a missing or wrong seal is dropped, `/0` files are read unsealed and sealed once by the product. The cases use `/0` and are independent of the seal.
