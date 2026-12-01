<!-- SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors -->
<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# Assembly conformance

`cases.json` contains synthetic, hand-derived `usn.strands/0` inputs and expected results. Each case names its source and is classified as `spec` or `assumption`; assumptions are prototype behavior, not product requirements. A model is song-model v0; `txt` is its exact UTF-8 export represented as a JSON string (including LF); failures have null model and txt. Reasons are sorted unique code strings. No corpus or generated media is used.

## Implementation contract

`python -m usn.asmconf run --impl "COMMAND"` runs each case in a fresh process. COMMAND receives one input JSON object on stdin and must return exactly one JSON object on stdout, exit 0, within five seconds:

```json
{"model": null, "txt": null, "reasons": ["RC-ASM-INPUT-INVALID"]}
```

Success returns the full model, the UTF-8 text string and an empty reasons array. The runner reports spec and assumption case counts separately and identifies crash, timeout, invalid JSON and wrong output. Exit 0 means every case passed; exit 1 means a case failed or there are no cases. Comparison is exact, including numbers, strings and ordering. The reference adapter is `python -m usn.asmconf reference`.

Run from the repository root: `uv run --project tools python -m usn.asmconf run --impl "uv run --project tools python -m usn.asmconf reference"`. Cases are data, never paths provided to the implementation. No files are created by the runner.
