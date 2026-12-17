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

## Audio-only tree (plain audio files, WP-M4-11)
`usn-fixtures library-fault --audio-only --seed <n> --out <dir>`: same layout (`library/`, `staging/`, `mutations.json`, `oracle.json`, format `usn-lib-fault-audio/1`), no song folder except the case `audio-beside-txt`. A plain audio file is a library entry by itself (PFS-16); the oracle states, per scan state, `songs` (`{path, verdict, reasons}` as above) and `audio_only` (the listed files, NFC paths, sorted).
- Listed: a regular file, or a link that resolves to one, with extension `.mp3 .wav .flac .m4a` (any case), in a folder without a `.txt`. Every file is one entry; the same bytes twice are two entries, never merged and never `LIB-DUPLICATE`. An empty or unreadable file is listed (the scan reads no audio); choosing it fails with readiness `failed` / `DECODE` (`entries[].prepare`, RDY-14). Not listed: another extension (`.ogg .opus .aac .wma .mp3.bak`), a dangling, looping or folder link, any audio in a song folder (a folder holding a `.txt` is that song's; `.txt` added beside plain audio takes the folder, removing it gives the entries back).
- Names: the product lists the on-disk spelling (it must open the file); equality with the oracle is by NFC.
- Readiness: every entry starts `not-prepared`. A prepared state belongs to the file (path, size, change time): kept across rescans, restarts and a stay outside the library, reset when the bytes change (`steps[].changed`), new under another path (`steps[].renamed`).
- Tags: title and artist come from ID3 (v2.3 UTF-16, v2.4 UTF-8), Vorbis comment or MP4 atoms, one line, at most 200 characters; none, damaged or unreadable tags leave the file name (RIFF INFO tags of a WAV file are not read). Checked in the product only (`product/tests/test_library_faults.py`); the reference reads no tags.
- Mutation ops are those above plus `add-file` (copy file `from` to `to`); `remove` takes a file or a folder.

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
