<!-- SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors -->
<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Locale formatting and lookup conformance

ML-C22, DR-IF15, KPI-09, ADR-0002 and DR-TC04. Tooling only; passing does not prove product conformance or credit maturity. Expectations are hand-derived from the prototype rules in the `usn.i18nconf` module docstring, not from its output. The catalogue and data are synthetic. These choices do not establish product requirements.

`cases.json` is an array of unique IDs, `input` requests and `expected` responses. Each request specifies `op` and `locale` (`de` or `en`). Decimal and percent values are decimal strings; percent is a fraction. Duration values are whole seconds; dates use ISO 8601. Lookup requests contain `id`, `args` and `catalogues` mapping locale to entries with `id` and either `text` or `plural` (`one`, `other`). Placeholders are named braces. The response is `{"code":"ok","value":"..."}` or a lookup code documented in the module; error responses have no value. `fallback` includes the German value.

Run `python -m usn.i18nconf run --impl "python -m usn.i18nconf reference"`. The command is split as shell words without a shell and invoked once per case, with one JSON request on stdin and one JSON response on stdout. `--cases PATH` and `--timeout SECONDS` override defaults. Findings are `crash` (including nonzero exit), `timeout`, `invalid-json` (including invalid UTF-8), or `wrong-output`. The JSON report lists failures by case ID; exit codes are 0 for pass, 1 for findings, 2 for invalid arguments or cases. Stderr is ignored.
