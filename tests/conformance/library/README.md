# tests/conformance/library/

Oracle format of the DS-LIB-FAULT fault-injection library (metrics.md DS-LIB-FAULT, KPI-03, VM-12, DR-N02/DR-N25). Language-neutral: the product library (scan, import, rescan) is checked against the same oracle. No generated tree is committed (audio stubs, unreadable files, symlink loops): it is produced on demand under `USN_WORK_DIR` (M1-R1).

## Generate
`usn-fixtures library-fault --seed <n> --out <dir>`: `<dir>` must lie inside `$USN_WORK_DIR` and be absent or empty. Same seed → identical tree and oracle. Remove with `usn.libfault.cleanup(dir)` (restores modes, never follows symlinks); the unreadable-file and symlink-loop entries never leave `<dir>`.

Layout of `<dir>`: `library/` (scan root), `staging/` (sources of add/modify steps), `mutations.json`, `oracle.json`.

## oracle.json
- `format`: `usn-lib-fault/1`; `seed`.
- `reason_severity`: library-level reason codes `LIB-*` → `fatal`|`warning`. `.txt`-level reasons are the codes of `../codec/reason-codes.yaml` (`RC-TXT-*`).
- `catalogue`: DS-LIB-FAULT item → entry ids (or `step-<n>` for the scan-change items `scan-add|remove|modify|rename`). Every item has ≥ 1.
- `entries[]`: `id`, `path` (song folder, relative to `library/`, posix, NFC), `catalogue` (items), `txt` (relative to `library/`, or null), `txt_expect` (`{"status","reasons"}` that a codec must return for that file; null where the file cannot be read), `verdict` (`valid`|`invalid`), `reasons` (codes; for `valid` entries these are warnings), `duplicate_key` (entries with equal key are the same song).
- Verdict rule: `invalid` iff the codec status is `fatal` or a fatal `LIB-*` code applies; `valid` otherwise (warnings stay in `reasons`).
- Duplicates: within a group of equal `duplicate_key`, the entry with the smallest `path` (code-point order) is canonical; every other one additionally carries `LIB-DUPLICATE`. This is applied in every state below.
- `initial_state`, `steps[].state`: the expected library after a scan, one row per song folder `{path, verdict, reasons}` sorted by `path` (code-point order). `steps[]` is cumulative: state after applying `mutations.json` steps 1..n to the initial tree and rescanning.

## mutations.json
`{"format", "steps": [{"step", "op", ...}]}`, applied in order. Paths relative to `library/` except `from` of `add`/`modify`, relative to `<dir>`.
- `add`: copy dir `from` to `to`. `remove`: delete dir `path`. `modify`: replace file `path` with file `from`. `rename`: rename dir `from` → `to`.
Reference implementation: `usn.libfault.apply_step`.

## Library-level reason codes
| Code | Severity | Case |
|---|---|---|
| LIB-AUDIO-MISSING | fatal | referenced audio file absent |
| LIB-AUDIO-EMPTY | fatal | audio file of 0 bytes |
| LIB-FILE-UNREADABLE | fatal | `.txt` or audio without read permission (mode 000; as root the mode still defines the case) |
| LIB-SYMLINK-LOOP | fatal | the `.txt` is a symlink that resolves to itself |
| LIB-SYMLINK-LOOP-SKIPPED | warning | loop symlink in the song folder (`loop -> .`, `up -> ..`); song stays `valid` |
| LIB-REF-MISSING | warning | optional referenced file (`#VIDEO`, `#COVER`) absent |
| LIB-EXTRA-FILE | warning | unreferenced extra files in the song folder |
| LIB-VIDEO-UNSUPPORTED | warning | bare video file in a container without a product demuxer (`.avi/.mkv/.webm/…`); listed, never prepared (PFS-30). Only the product emits it; the oracle has none |
| LIB-DUPLICATE | warning | song duplicates the canonical entry |

## Prototype adapter contract

Run `usn-libsuite --impl 'COMMAND ...' --library SCALE_DIR --queries QUERIES.json` with `USN_WORK_DIR` set. The runner creates and removes a private fault fixture there; SCALE_DIR and queries are the matching DS-LIB-SCALE and DS-Q outputs. Each request starts a fresh adapter process, passes one UTF-8 JSON object on stdin and expects one JSON object on stdout and exit 0. The adapter must persist its own index across invocations, keyed by absolute `root`.

- `{"op":"scan"|"rescan", "root":"..."}` → `{"entries":[{"path":"...", "verdict":"valid"|"invalid", "reasons":["CODE", ...]}, ...]}`. Paths are relative to root. Include every song folder, including invalid entries; no duplicate paths. Reason order is immaterial. Rescan reflects all changes since the last scan.
- `{"op":"search", "root":"...", "query":"..."}` → `{"ids":["S00000", ...]}` in ranked order, using the scale fixture IDs. At least one oracle ID must occur in the first ten.

A crash, nonzero exit, timeout, malformed or invalid response fails the case; execution continues. Reports contain case IDs and fault paths only, never adapter output or lyrics. Fuzzy results are reported separately and do not affect KPI-06. This fixture runner does not establish corpus coverage or maturity credit.
