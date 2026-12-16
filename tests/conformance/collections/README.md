# tests/conformance/collections/

Language-neutral conformance suite for collections and singing-evening lists (ML-C8, DR-M23, DR-SUB06 tooling part; FLD-33/34/36, VIS-24; DR-TV02, ADR-0020). Any implementation (tooling reference, product) is checked by the same cases. Synthetic text only; no media.

## Layout
`cases/<id>.json`, one operation sequence per file, hand-written:
- `id` (= file name), `group` (`lists`, `order`, `rescan`, `filter`, `persist`, `reasons`), `basis` (`spec` | `assumption`), `source` (what the expectations were derived from), `ops`.
- `ops`: list of `{"op": ..., <args>, "expect": <value>}` or `{"op": ..., <args>, "error": "<REASON>"}`; neither = `ok null`.
- `spec` cases rest on FLD-33/34/36 and ML-C8. `assumption` cases rest on the prototype choices C-1..C-6 of `usn.collect` (reason codes, name folding, repeats, missing values, rescan); they are not product requirements and the report counts them separately.

## CLI contract
`<impl>` reads one JSON object on stdin, `{"ops": [...]}` (the cases' ops without `expect`/`error`), starts from an empty persistent store, runs the ops in order and prints `{"results": [...]}`, one entry per op: `{"ok": <value>}` or `{"error": "<REASON>"}`. Exit 0. A failed op changes nothing; later ops still run.
- `rescan {songs}`: each song `{id, title, artist, genre, language, year}` (fields may be absent, null, blank, or a non-integer year). Result `ok null`.
- `create {kind: collection|evening, name, as}`: binds the alias `as` to the new list. `rename {list, name}`, `delete {list}`, `add {list, song, pos?}`, `remove {list, song}`, `remove_at {list, pos}`, `reorder {list, src, dst}`: `ok null`. `list` is an alias; the implementation keeps the alias table, also across `reopen`; an unbound or deleted alias is `NO_SUCH_LIST`.
- `members {list}`: `[{"id", "missing"}]`. `lists`: `[{"name", "kind", "count"}]` in creation order. `filter {facets}`: sorted song ids. `group {by}`: `[{"key", "ids"}]` by ascending key, the missing value `null` last. `reopen`: restart on the same persistent state.
- Reason codes: `BAD_KIND NAME_EMPTY NAME_TAKEN NO_SUCH_LIST NO_SUCH_SONG ALREADY_MEMBER NOT_MEMBER BAD_POSITION KIND_MISMATCH BAD_FACET`; check order list, kind, song, membership/position. Semantics: module docstring of `tools/src/usn/collconf.py`.

## Run
`uv run --project tools python -m usn.collconf run --impl "<command>"` (default: the reference adapter over `usn.collect`, needs `USN_WORK_DIR`). Per-case failure kinds: `crash`, `timeout` (`--timeout`, default 30 s), `invalid-json`, `wrong-output`; exit 1 on any failure. Product: `product/tests/collconf_adapter.py` maps the contract to the control interface of a headless product (song folders on disk, `list-*` commands; mapping in its docstring), run by `product/tests/test_collections.py`. CI: `tools/tests/test_collconf.py`.
