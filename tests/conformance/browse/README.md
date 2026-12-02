# tests/conformance/browse/

Language-neutral cases for sorting and controller browsing of the product list (ML-C7, DR-M15, ML-C17, KPI-08; shared by tooling reference and product, ADR-0020, R-27). Text only; no corpus, no media. Tooling, no maturity credit.

## Run
`python -m usn.browseconf run --impl "<command>" [--cases DIR] [--timeout S] [--assumptions-advisory]`. Exit 0: all cases pass; 1: a case failed; 2: unusable input. The reference adapter (`--impl "python -m usn.browseconf adapter"`, over `usn.libbrowse`) passes every case. `--assumptions-advisory`: failed `assumption` cases do not change the exit code.

## Adapter contract
One process per case: one UTF-8 JSON object on stdin (`input` of the case file), one JSON object on stdout, exit 0.
- `input`: `entries` (`path` unique id, `title`, `artist`, `year` integer, `language`; any may be null), `field` (`title|artist|year|language`), `desc`, `page`, `ops`.
- ops: `{"op":"up|down|page_up|page_down"}`, `{"op":"jump","letter":"x"}`, `{"op":"sort","field":F,"desc":B}`, `{"op":"update","entries":[...]}` (rescan with the new full entry list).
- output: `{"states":[S0, S1, ...]}`, S0 after construction, one more per op. State: `{"view":[path, ...],"selected":path|null}` (view = all entries in display order).
- Result per case: `pass`, `crash` (spawn error or nonzero exit), `timeout`, `invalid-json`, `wrong-output`. The report names case IDs, rules and the first differing state only.

## Case files (`cases/<id>.json`)
`id` (= file name), `rule` (`sort|wrap|page|jump|empty|selection`), `kind`, `source`, `input`, `expected`. `expected` is a list of states, one per state of the output; a state may omit `view` or `selected` (not checked). Expected values are derived by hand from `source`, not from the reference output.
- `spec`: rests on ML-C7/DR-M15 (browse/sort of the four fields, numeric years).
- `assumption`: the specs are silent; the case pins a prototype choice (listed in the `usn.libbrowse` docstring): case/diacritics folding, stable equal keys, missing values last, articles not stripped, wrap on up/down, clamp on page moves, `#` group and neighbour choice of `jump`, initial selection, selection by path, neighbour choice after a rescan. These are not product requirements; a product may differ and say so. Reported separately.

Known gap: year-field letter jump (digits as groups) is not covered; the reference does not implement it as documented.
