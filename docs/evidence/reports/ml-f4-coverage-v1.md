---
id: ml-f4-coverage-v1
evidence: ML-E2 (KPI-02 measured, no threshold at ML-T1; AC-T1 row 5)
wp: WP-M1-14
traces: DR-N04, DR-EX05, ML-F4, KPI-02, AC-T1 row 5, ML-D29, DR-AD03, DR-AD07, SR-LA1, SR-SY-T1
date: 2026-12-03
---

# ML-F4 classic corpus coverage v1

Lyric-free: counts only, no title, artist, lyric or per-song text in this report. Manifest: [corpus-v1.jsonl](../manifests/corpus-v1.jsonl) (hashes, durations, header metadata, codec reason codes). The committed copy omits the relative `txt`/`audio` paths because they are folder names carrying artist and title; the full manifest stays at `$USN_WORK_DIR/manifests/corpus.jsonl`. Frozen list: [gate-c-v1.json](../splits/gate-c-v1.json).

## 1. Stamps (KPI-G42)

| Stamp | Value |
|---|---|
| metrics.md version | 0.6 |
| KPI block versions | KPI-02 v1 |
| Split / gate list | none used for the measurement (full corpus); gate list frozen here: `gate-c/v1` (procedure `gate-c/1`, seed 20261202); reference screen `refscreen-v2` (procedure `refscreen/2`, config sha256 `88c829d4…b8cd`) |
| Manifest sha256 | `69c49262b8a0cfd43a66e3a31d70c45a6186a8587ec18666c1f032d9b1ae6259` is the full manifest (equals `manifest_sha256` of refscreen-v2 and gate-c-v1 and `full_manifest_sha256` in the committed header); tools that read songs need the full file |
| RC | RC-DEV (full corpus, no RC-SIM, per WP-M1-14); calibration: not applicable (no timing or latency claim) |
| LC | none (no product running; LC-0 not applicable) |
| Product commit | `61513fe` (tools/codec at that commit; no product binary used) |
| Methods | `usn-corpus manifest` (reference codec `usn.codec`, schema `usn.corpus-manifest/0`); duration of mp3/flac/m4a by host `ffprobe` 9.0.2; full audio decode by host `ffmpeg -v error -i FILE -map 0:a:0 -f null -` (read-only, nothing written); notes-within-audio rule and tolerance of `screen-v1.toml` `[duration]` (0.25 s); `usn-corpus gate-c`; `usn-refscreen` v2 |
| Seeds | gate-c/v1: 20261202; the manifest and counts are deterministic |

## 2. KPI-02 (measured)

Corpus: 525 song folders and 525 `.txt` files under `USN_CORPUS_DIR`; every folder and every `.txt` is in the manifest, 525 unique ids, no file at corpus root.

| Quantity | Value |
|---|---|
| Songs | 525 |
| Parse ok (`status` ok or warning) | 523 (warning: 0) |
| Fatal | 2 |
| Audio of parsed songs: full decode without error, decoded length not more than 1 s below the container duration | 523 / 523 |
| Parsed songs whose notes end > 0.25 s after the decoded audio | 1 (by 0.82 s) |
| Parse ok and audio decodes | 523 / 525 = 0.9962 |
| **KPI-02, structural** (parse ok, audio decodes, notes within audio), n = 525 | **522 / 525 = 0.9943** |
| Failures with a catalogued reason | 3 / 3 |

The 10 s automated playback smoke check of the KPI-02 procedure is replaced by decode + structural checks until a product exists (DR-EX05). The value says nothing about product playback; no threshold applies at ML-T1 (KPI-02 F ≥ 0.95 applies at ML-C5 L2).

### Failures by reason

| Reason code | Catalogue | Songs |
|---|---|---|
| RC-TXT-NOTE-ORDER (fatal) | `tests/conformance/codec/reason-codes.yaml` | 2 |
| RC-SCR-DURATION-LONGER | screen reason catalogue (`usn.screen`, [tools/README.md](../../../tools/README.md)) | 1 |

No new reason; no follow-up issue needed. The RC-SCR-DURATION-LONGER song parses ok and stays in the manifest as `ok`; it is not in gate-c/v1 (refscreen `unknown`).

### RC-TXT-NOTE-ORDER, both cases (classified, corpus untouched)

| Case | Observation (numbers only) | Class |
|---|---|---|
| A (duet, 2 voices) | within voice P1 the notes of one block run to beat 1852, the next block starts at beat 1616 (234 beats back) and runs to 3166; the P1→P2 reset at the P2 marker is legal; no note is shared between the two P1 blocks | source defect: overlapping, out-of-order blocks inside one voice |
| B (solo) | the notes run to beat 3478 (340 notes), then a second block of 340 notes restarts at beat 64 and runs to 3478 again; the blocks are not identical (durations or pitches differ) | source defect: whole note body present twice (concatenated or duplicated) |

Both are true positives of the codec rule (a repair would need a human decision which block is valid); they stay fatal and excluded. Corpus files are not edited. Neither is a codec gap, so DR-AD03 scope needs no change.

## 3. Variant catalogue, observed frequencies

Counts of the 525 songs showing each variant (tag and line scan; counts also stored as `corpus_n` in `tests/conformance/codec/variants.yaml`). A song can show several.

| Variant | Songs |
|---|---|
| version-modern (`#VERSION` 1.x) | 288 |
| header-legacy-mp3 (no `#VERSION`, `#MP3`, no `#AUDIO`; a further 7 songs have `#VERSION` and `#MP3` without `#AUDIO`) | 237 |
| line-endings-crlf | 518 |
| encoding-utf8-bom | 0 |
| encoding-legacy-8bit (not strict UTF-8) | 0 |
| bpm-decimal-comma | 1 |
| relative-mode | 0 |
| duet | 9 (8 parse ok, 1 fatal) |
| note-kinds other than normal | 495 (golden 488, freestyle 153, rap 11, rap-golden 3) |
| timing-tags (any of `#START`, `#END`, `#VIDEO`, `#VIDEOGAP`) | 493 |
| medley-preview | 38 |
| bpm-change (flagged) | 0 |
| version-unsupported (flagged) | 0 |

Encoding: 525 of 525 decode as strict UTF-8; the 2 fatal songs carry no model. Audio containers: mp3 284, flac 232, m4a 7 (decoder scope input for DR-TE04), 2 without audio in the manifest (the two fatal songs, no model). Audio duration 61.7 s to 572.0 s. Language tag: English 407, German 97, others 19, absent 2. Decade of `#YEAR`: 1950s 1, 1960s 14, 1970s 61, 1980s 114, 1990s 96, 2000s 97, 2010s 114, 2020s 26, absent 2.

## 4. gate-c/v1

Frozen with `usn-corpus gate-c --version v1 --seed 20261202 --refscreen refscreen-v2.json` after #269, #270 and #271 merged. 30 songs, proportional over duration × decade × tempo cells. Eligible pool 400 of 525. Excluded: 3 `flagged` (`RC-REF-GAP`) and 122 `unknown` refscreen-v2 verdicts, pending independent resolution; none is resolved to ok. The 122 are 120 `RC-REF-NO-EVIDENCE` and the 2 fatal songs (`RC-REF-NOTES-FEW`). File is created exclusively and is not overwritten; a change is a new version.

## 5. Limits

- Structural, not playback: no product plays the songs; host `ffprobe`/`ffmpeg` (RC-DEV) stand in for the product decoder, which may support fewer formats.
- Variant counts are text scans, not codec output; the manifest records only `status` and reason codes, so a variant the codec silently repairs is counted by its tag.
- 120 parsed songs (23 % of 525) have no audio evidence in refscreen-v2 and cannot enter gate-c/v1 until resolved; the gate list is therefore drawn from the 400 songs with positive GAP/BPM evidence (selection bias residual, R-07: songs with mixes the vocal-chroma screen cannot read are under-represented).
