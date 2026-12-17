---
id: kpi-03-audio-only
evidence: ML-E2 (KPI-03 on plain audio entries: import robustness and rescan correctness of audio-only library entries, RC-DEV); proposes ML-C6 L2:auto
wp: WP-M4-11
traces: DR-M21, ML-C6, ML-C9, KPI-03, KPI-02, DS-LIB-FAULT, DS-LIB-SCALE, PFS-16, ADR-0036, ADR-0032, RDY-20, RDY-35, ML-E2
date: 2026-12-17
---

# KPI-03 on plain audio entries (ML-C6 L2:auto)

Counts and ids only (ids = first 8 characters of the song ids of [corpus-v2](../manifests/corpus-v2.jsonl)); no title, artist, lyric or path. Machine-readable: [kpi-03-audio-only.json](kpi-03-audio-only.json). Per-song records stay under `$USN_WORK_DIR/runs/job9564-audio-only*`.

## 1. Verdict

| Check (issue acceptance criterion) | Result | Verdict |
|---|---|---|
| Every audio-only fault case reaches the oracle verdict in the reference scanner and in the product (listed or not, readiness `not-prepared`, or `failed` / `DECODE` where preparing cannot work) | 12 cases, 40 files, 26 entries listed and 1 song folder at the start; 6 prepare cases; reference, Rust adapter and product agree with the oracle | pass |
| Add / remove / modify / rename + rescan sequences reach the oracle library state | 11 steps (files and folders, a `.txt` appearing and disappearing beside the audio), after each step and after a restart on the persisted index | pass |
| 0 crashes | 0 in the suite; 0 non-zero exits in the corpus run (2 product starts) | pass |
| The cases run in `scripts/check.sh` without the corpus | `tools/tests/test_libfault_audio.py`, `product/tests/test_library_faults.py`, `product/tests/test_measure_import.py` | pass |
| Corpus: links folder, import and rescan list every file once | 523 of 525 manifest songs have an audio file; 523 links, 523 rows, 0 listed twice, 0 without file, 0 missing | pass |
| Corpus: duplicates and missing files match the manifest per song | 2 manifest songs without audio have no row; 4 audio duplicate pairs (same SHA-256) are 8 rows, each once; 0 differences | pass |
| Corpus: the rescan keeps the prepared state of unchanged files | 3 entries prepared; 0 state changes after rescan, restart and rescan after restart; 0 further preparations | pass |

The evidence is complete for ML-C6 L2:auto. No L credit is applied here and no threshold is edited (§6).

## 2. Stamps

| Stamp | Value |
|---|---|
| metrics.md version | 0.17; KPI-03 = VM-01 suite (not versioned, KPI-G13) |
| Split / gate list | none (full corpus) |
| Manifest | corpus-v2, full manifest sha256 `2e906d39…4caa`, 525 songs |
| RC / LC | RC-DEV, no RC-SIM claim (KPI-03 at L2: RC-DEV; LC-U in RC-SIM is the L4 run) |
| Product commit | `b233f36e` (harness, reference scanner, Rust adapter, tag text; the song-list and prepare code is unchanged); debug build, Godot 4.7.2 headless, null audio driver |
| Methods | `usn.libfault` audio-only tree (seed 3), `usn.libindex`, `usn-library`, control interface of the product; `product/tests/measure_import.py --step audio-only` |
| Corpus access | read-only through the owner wrapper (M1-R1); links only, nothing copied (0 bytes), the link folder lies under `USN_WORK_DIR` |
| Preparation | a stub worker through `USN_PREP_CMD` writes a result of the right duration (the product decodes the audio itself); no model, no real preparation quality claim |

## 3. Fault cases

`usn-fixtures library-fault --audio-only`: oracle format in [tests/conformance/library](../../../tests/conformance/library/README.md) §Audio-only.

| Case | Content | Oracle |
|---|---|---|
| `plain-formats`, `root-level`, `nested` | MP3, WAV (capital extension), FLAC, M4A; a file in the library root; four folders deep | every file listed once, `not-prepared` |
| `zero-byte-audio`, `undecodable-audio` | empty WAV and MP3; bytes that are no audio | listed; choosing fails `failed` / `DECODE` |
| `unreadable-audio` | mode 000 | listed (the scan reads no audio) |
| `unsupported-extension` | `.ogg .opus .aac .wma .mp3.bak .txt.bak .pdf` | not listed |
| `audio-beside-txt` | a classic `.txt` of another name, its audio and a stray MP3 | one song folder, no audio entry |
| `same-audio-twice` | identical bytes in two folders and twice in one | four entries, no merge |
| `odd-names` | NFD name, non-Latin name, 200-character name, quotes, `#`, `;`, capital `.MP3` | listed once; equality by NFC |
| `odd-tags` | ID3 with an impossible size, a cut-off ID3 header, a Latin-1 frame, a damaged Vorbis comment | listed, named by file |
| `broken-links` | link to a file, dangling link, self link, link to a folder and to the parent | the link to the file and its target listed, the rest not |
| steps 1–11 | add folder (twice), modify two files, rename a file and a folder, remove a file and two folders, add a `.txt` beside four audio files, remove it | state per step in the oracle |

Tags in every encoding (ID3v2.3 UTF-16, ID3v2.4 UTF-8, Latin-1, Vorbis comment, MP4 atoms) and damaged tags (blank, control characters, invalid UTF-8, cut off, 500 characters) are checked through the product with files that ffmpeg tags at test time (`test_tags_in_every_encoding_and_damaged_tags_list_each_file_once`).

## 4. Defects found and fixed

| Finding | Where | Fix |
|---|---|---|
| The reference scanner listed a dangling link as an audio entry, and a looping link raised `OSError` (ELOOP) and ended the scan; the product lists neither | `usn.libindex` | an entry is a regular file or a link that resolves to one; ELOOP is no entry |
| The reference scanner did not list `.m4a` (the product does; 7 corpus songs) | `usn.libindex` | `.m4a` added |
| The reference scanner forgot a prepared state when the file left the library (a `.txt` beside it) while the product keeps the stored result for an unchanged file | `usn.libindex` | `kept` records; the state belongs to the file (path, signature) |
| A tag title with a control character or a line break inside reached the song list as it was (only the ends were trimmed) | `usn-core` `tags.rs` | one line: control characters and runs of white space become one space; unit test and product test |
| The Rust library adapter did not report audio-only entries, so reference and Rust could not be compared on them | `usn-library` | `audio_only` in the response |

## 5. Corpus part (RC-DEV)

| Quantity | Value |
|---|---|
| Manifest songs / links built / rows | 525 / 523 / 523 (284 MP3, 232 FLAC, 7 M4A) |
| Not listed | 2 (`0ea9edfd`, `592d0378`): manifest audio missing |
| Audio duplicate pairs in the manifest | 4: (`4219ea10`, `c9051023`), (`49f39a32`, `ccf19beb`), (`749516b4`, `9ce3b304`), (`9b0d267e`, `ccb71130`); every file one row |
| Reference scanner on the same folder | 523 entries, 0 differences, 0 errors |
| Failures by class (missing row, listed twice, row without file, audio row with a reason) | 0 / 0 / 0 / 0 |
| Named by tag / by file name | 523 / 0 |
| Prepared (3), after rescan, restart, rescan after restart | `playable-reduced` ×3, no change; 3 worker runs in total |
| Product exits | 0, 0 |

Import 1.3 s, rescan 1.7 s, restart 1.7 s on RC-DEV (headless, warm cache); informative, no threshold is judged and no RC-SIM claim is made. One corpus audio file (`d0c772d3`) differs from the manifest hash: the local corpus copy is newer than the manifest; the listing does not depend on it.

## 6. Proposed credit and what L3:auto still needs

| Level | Proposal | Basis |
|---|---|---|
| ML-C6 L2:auto | propose (cto decides) | §1, §3, §5: import robustness on the corpus (duplicates, missing files, encodings) and rescan correctness of audio-only entries, KPI-03 suite green |

L3:auto needs, not done here: ML-C9 L3:auto behind ML-C15 L2 (ML-D11), the readiness carried by audio-only entries in the library at L3 (WP-M4-07 delivered the entry; its credit is M4-C08), and the L3 credits of M4-C08. L4:auto needs the corpus-scale run in RC-SIM LC-U with audio-only entries (KPI-04, TL-K8). No level is credited and no threshold is edited by this report.

## 7. Limits

- A stub worker prepares the 3 entries: the stored result and the state are real, the preparation quality is not measured (SP-K7 belongs to ML-C9 L3:auto).
- The corpus step runs with the product writing no song files (`write-song-files off`). With it on, a prepared file alone in its folder becomes the classic song folder the product writes (PFS-45, WP-M4-08). In two earlier runs of the step with writing on (stub worker, before the setting was switched off), one showed two of three prepared entries prepared again after restart and rescan, the other none; the cause is not diagnosed and the effect did not occur in the 4 runs with writing off.
- RIFF INFO tags of a WAV file are not read (the entry is named by its file name); the product test records this as the present behaviour.
- The reference scanner reads no tags; titles are checked in the product only.
- Video containers are product-only entries (`LIB-VIDEO-UNSUPPORTED`, PFS-30) and not part of the oracle.
- Null audio driver, no timing statement; the corpus copy was read-only and unchanged by the run (hashes of the audio files re-checked: 1 differs from the manifest before the run, §5).
