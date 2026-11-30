# Product event log v0 (DR-IF10 (a))

Language-neutral, append-only event log of the product; `schema-v0.json` is the contract (JSON Schema, one `$defs` entry per event kind). Consumed by `usn.eventlog` (reader, validator, TL-K2 / TL-K2.raw per metrics.md TL-K2) and by the product skeleton (DR-SUB15).

- Format: JSON Lines, UTF-8, one object per line, every line ends with `\n`. A last line without `\n`, or a line that is not a complete JSON object, is truncation and invalid.
- `t_ms`: integer milliseconds of one monotonic clock per log, never decreasing from line to line (equal values allowed). The origin is arbitrary; only differences count.
- First line: `log_start` with `schema: "usn.eventlog/0"`.
- No free text: no lyrics, titles or file names. Ids (`song`, `state`) match `^[A-Za-z0-9._-]{1,64}$`; unknown properties are rejected.

| kind | extra fields | meaning |
|---|---|---|
| `log_start` | `schema` | format marker |
| `t_sel` | `song`, `rep` (≥ 1) | first input that commits to the song in the song list; starts a measurement session that lasts until the next `t_sel` |
| `t_play` | – | first song audio frame rendered to the output device |
| `line_shown` | `line` (≥ 1), `first_note_ms` | line with notes, syllables and accompaniment is on screen; `first_note_ms` = song time of its first note |
| `note_shown` | `line`, `note` | note presentation |
| `onset_detected` | `pos_ms` | detected onset at song position |
| `xrun` | `source`: `capture`\|`playback` | audio under-/overrun |
| `readiness` | `state` | readiness transition |
| `prep_chunk_done` | `chunk` | preparation chunk completed |
| `ui_presented` | `input_t_ms` | UI reaction presented; `input_t_ms` = time of the input (input-to-presentation = `t_ms − input_t_ms`) |

`example-prompt.jsonl`: `t_sel` 2000, `t_play` 2600, line 1 shown at 2650 with `first_note_ms` 6000 → `t_line1` = 2600 + 6000 = 8600, TL-K2 = 600 ms, TL-K2.raw = 6600 ms. Validate and compute: `uv run --project tools usn-eventlog tl-k2 tests/conformance/eventlog/example-prompt.jsonl`.
