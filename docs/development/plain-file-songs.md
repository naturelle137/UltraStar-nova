---
id: plain-file-songs
status: approved
date: 2026-12-09
traces: [PVR-01..PVR-61, VIS-14..VIS-26, ADR-0032, DR-SUB04, DR-SUB05, DR-SUB06, DR-TE04, DR-TE14, ML-C6, ML-C7, ML-C8, ML-C10, OQ-14, OQ-24, OQ-31, OQ-32]
prefix: PFS-
---

# Plain-file songs: product target, state, now and later (src-08)

SSOT for how the CEO refinement src-08 (PVR-) maps onto the product. Per item: target, state on main (2026-12-09), what is delivered now (HQ jobs, §3), what follows later and its gate (§4). Milestone cut stays in planning/ (GOV-P2); this doc names no WP numbers.

## 1. Target picture

| ID | Target | Source | Marker |
|---|---|---|---|
| PFS-01 | Input levels, simplest first: (a) a video file alone, (b) an audio file alone, (c) audio + video, (d) a classic song with .txt. Each is a song in the list; (a)–(c) are prepared on demand (ADR-0032). | PVR-02, PVR-05, VIS-16 | [SOURCE] |
| PFS-02 | Audio from a video container is decoded live where the product decoder can demux the container; only containers it cannot demux get a one-time extracted audio file at the first play. | PVR-03 | [SOURCE] |
| PFS-03 | Generated artifacts (audio track, instrumental, vocals, UltraStar .txt) are kept for reuse and for compatibility with other UltraStar games; stems also drive in-game volume control (song vocals down, player voice up). | PVR-10..13 | [SOURCE] |
| PFS-04 | Every song (classic, bare, prepared) is in one search index with genre, edition, language, year, tags and mood descriptors; filters work on all of them. | PVR-30..33, VIS-24 | [SOURCE] |
| PFS-05 | Settings: plain-text file, editable in the UI and by hand. Highscores: only the game writes them; a hand edit is detected and rejected; protection is obfuscation-grade, not cryptographic. | PVR-40..42 | [SOURCE] |
| PFS-06 | Every external source (e.g. usdb.animux.de) is optional; the game is fully playable offline and without accounts. | PVR-50, PVR-51 | [SOURCE] |

## 2. State on main and gap

| ID | Item | State (main 2026-12-09) | Gap |
|---|---|---|---|
| PFS-10 | Video-only folder | `.mp4/.m4v/.mov` that is the folder's only media is a bare entry (as audio-only); its default AAC track decodes live through Symphonia `isomp4`+`aac`, nothing is written. `.avi/.mkv/.webm/…` are listed with `LIB-VIDEO-UNSUPPORTED` and not prepared. No AVI/MKV/WebM demuxer, no Opus/Vorbis. | AVI/MKV/WebM later (PFS-41) |
| PFS-11 | Audio-only | Listed as bare entry, prepared via ADR-0032 (MP3, FLAC, M4A, WAV). | — |
| PFS-12 | Video playback | None (only `#VIDEO` parse/write); research VID-, DR-TE04. | later (PFS-42) |
| PFS-13 | Stems | Worker separates (Spleeter 2stems, else spectral mask) and keeps both stems (PFS-43); nothing is played from stems; no volume control, no mic monitoring. | PFS-43, PFS-44 |
| PFS-14 | .txt writing | Prepared result is `<data>/prepared/<key>/song.txt` written by the Python reference codec with `#VERSION:1.1.0` and `#AUDIO`; the core copies it as `<Artist> - <Title>.txt` into the song folder with `#PROVIDEDBY:UltraStar nova` and `#USNOVA-GENERATED:<pipeline>` (PFS-45). Rust and Python codecs read and write `#INSTRUMENTAL`, `#VOCALS`, `#EDITION`, `#TAGS`, `#CREATOR`, `#PROVIDEDBY` (song model v0 keys `metadata.edition/tags/creator/provided_by`, `media.vocals`, omitted when absent). | extracted audio (PFS-41) |
| PFS-15 | Covers | Local chain: `#COVER`, then `<name> [CO].*` / `cover.*` / the only image of the folder, then the picture embedded in the audio or video file (ID3 `APIC`, FLAC picture, MP4 `covr`, MP4 attached-picture stream; written once to `<config dir>/library-index/covers/`, never to the song folder), then the placeholder. No network code (contract test forbids sockets). | online later (OQ-31) |
| PFS-16 | Index and filters | Tab-separated index per library root (path, artist, title, cover, readiness); title/artist search; genre, edition, tags, language, year are in the index (`usn-library-index/4`; an index of another schema is rebuilt) and `usn_library::filter::Filter` filters the song list (control command `filter`); no filter UI; `collections` crate (facets genre/language/decade) not wired in. | filter UI, DB choice, mood later |
| PFS-17 | Settings | `settings.json`, `song-folder.json`, `audio-devices.json` under the config dir: plain JSON, validated, atomic, unknown keys kept; Settings screen for locale, song folder, song-folder writes (PFS-45), difficulty, devices, calibration. | PVR-40 met |
| PFS-18 | Highscores | `highscores.json` plain JSON, no integrity check: editable with any text editor. | seal now (PFS-31) |

## 3. Delivered now (HQ implement jobs of 2026-12-09)

Each job: own branch and PR, project gate, one independent review (AGENTS.md §Delivery). Builds are scheduled by HQ (quiet-host rule for running measurements).

| ID | Job content | Acceptance | Marker |
|---|---|---|---|
| PFS-30 | **delivered.** Video file as song: the scan lists a folder or loose file whose only media is `.mp4/.m4v/.mov` as a bare entry (readiness as audio-only); playback and preparation decode its default audio track live through Symphonia; no audio file is written for these containers. Unsupported video containers (`.avi/.mkv/.webm/…`) are listed with a catalogued reason (not silently dropped). | product test with a generated mp4 (AAC stereo) fixture: listed, prepared, played; an `.avi` fixture shows the reason; manual run on `ultrastar-nova-data/dev-songs/video-only` with screenshots in the PR | [DERIVED PVR-02, PVR-03, ADR-0030] |
| PFS-31 | Highscore seal: each entry carries a keyed SHA-256 tag (key compiled into the game, domain-separated per schema version) over its canonical fields; on load an entry with a missing or wrong tag is dropped and counted in the event log; the file stays JSON (readable, PVR-42). Existing unsealed files are sealed once on first load (migration). | unit tests: edited score → entry dropped, others kept; migration; round trip | [DERIVED PVR-41, PVR-42] |
| PFS-32 | Library metadata: Rust codec and Python reference codec read `#VOCALS`, `#EDITION`, `#TAGS`, `#CREATOR`, `#PROVIDEDBY` (comma lists split and trimmed) and write `#VERSION:1.1.0` with `#AUDIO` (no `#MP3`); conformance files updated. The product index stores genre, edition, tags, language, year (index schema bump, rebuild on version change); the core offers filters by genre, edition, tag, language, decade (case- and accent-folded, multi-value) used by the song list API. | conformance suite and KPI-16 round trip green; index rebuild test; filter unit tests on DS-FIX songs | [DERIVED PVR-10, PVR-30..32; format 1.1.0 = newest released UltraStar spec]; delivered |
| PFS-33 | **delivered.** Local cover fallback: `#COVER` → `<name> [CO].*` / `cover.*` / the only image in the folder → embedded picture of the audio or video file (ID3 APIC, MP4 `covr`/attached picture) → placeholder. Offline only. | unit tests per rung; bare video-only dev song shows its embedded cover | [DERIVED PVR-20, PVR-50] |

## 4. Later (with gate)

| ID | Item | Gate / prerequisite | Marker |
|---|---|---|---|
| PFS-40 | Audio quality policy for extracted audio (PVR-04): never re-encode a codec the product decodes – copy the stream unchanged (AAC → `.m4a`, MP3 → `.mp3`, FLAC/ALAC → `.flac`); PCM or lossless-only codecs → FLAC; an undecodable lossy codec (Opus, Vorbis, AC-3, …) → decode once and store FLAC at source rate and channel count (no generation loss; size accepted until a lossy encoder is admitted). Channels and sample rate are always kept (stereo stays stereo). | applies when PFS-41 lands | [PROPOSAL] |
| PFS-41 | Containers without a Symphonia demuxer (AVI, MKV/WebM, MPEG-TS) and codecs Opus/Vorbis/AC-3: extraction at first play into the song folder (PFS-45) with PFS-40. Candidates: Symphonia `mkv`+`vorbis` features (same project, admission row) and an FFmpeg LGPL path shared with video playback (VID-, DR-TE04). | third-party admission (GOV-DR11, legal/third-party.md); measured share of such files in user libraries | [OPEN → DR-TE04] |
| PFS-42 | Background video playback synchronised to the song clock (`#VIDEO`, `#VIDEOGAP`). | DR-TE04 decision on research VID- | [OPEN → DR-TE04] |
| PFS-43 | Keep stems: the worker writes instrumental and vocals (stereo, source rate) next to the song as `<name> [INSTR].flac` / `<name> [VOC].flac` and references them via `#INSTRUMENTAL`/`#VOCALS`; real-time separation replaces stored stems only if it fits the RC-SIM budget (SP-K8, OQ-09). FLAC until a lossy encoder is admitted. Implemented (WP-M2-45): the worker writes them with `soundfile` (libsndfile, already locked through librosa) at the rate of the source file (the core passes it; separation runs on the 44.1 kHz job WAV, so a stem of a higher-rate source carries no content above 22.05 kHz) into the result and names them in `prep.json` `stems`; the stored `.txt` references them; the core keeps them in the store and copies them with the `.txt` into the song folder (PFS-45 rules); without a separation model (mask, or the whole mix as vocals for mono sources) the stems are the fallback's. | WP-M2-38 merged (worker packaging); ADR-0032 store rule (C-21) | [DERIVED PVR-12, PVR-13] |
| PFS-44 | In-game mix: song plays instrumental + vocals with a "song vocals" level (0–100 %, default per mode) and optional mic monitoring with a "player voice" level; latency budget checked against TL-K5/KPI-01. | PFS-43; audio engine mixing two decoded streams; monitoring latency measured (AT-02) | [DERIVED PVR-11] |
| PFS-45 | Write generated files into the song folder (UltraStar 1.1.0 names, `#PROVIDEDBY` and an application header `#USNOVA-GENERATED:<pipeline>`), never overwrite a file the game did not write, fall back to the data-dir store when the folder is not writable; settings key `library.write_song_files` (default on). Implemented for the `.txt` (WP-M2-43, `usn-core::folderwrite`): only a folder that is not the library root and holds no other media file (a second `.txt` would hide it from the list); a `.txt` without the header is never touched (event `songs.folder-file-foreign`); the stems (PFS-43) follow the `.txt`: written only beside a `.txt` of ours, a file under a stem name that the game did not write keeps the folder shared (nothing written), a stem that cannot be kept is left out together with its `#INSTRUMENTAL`/`#VOCALS` line; extracted audio follows with PFS-41. | ADR-0032 (C-21); WP-M2-38 merged | [DERIVED C-21] |
| PFS-46 | Own song-file version ("UltraStar nova" text file) only if a needed field cannot be carried by 1.1.0 plus `#USNOVA-…` application headers (convention of the unpublished UltraStar format v2 draft). | OQ-14 | [DERIVED PVR-13, OQ-14] |
| PFS-47 | Settings: UI for every key in `settings.json` (difficulty, song folder writes, volumes of PFS-44, optional online sources); hand edits stay valid; [reference with an example per file](config-files.md). | with PFS-44/PFS-45; difficulty and `library.write_song_files` have Settings items (WP-M2-46), volumes (PFS-44) and online sources (PFS-51) follow | [DERIVED PVR-40] |
| PFS-48 | Filter UI in the song list (genre, edition, tag, language, decade; delivered: filter choice opened by R3 or F6, facet values from the index, active filters shown, clear all, together with search and sort; `product/godot/ui/filter_panel.gd`; tests `product/tests/test_filter.py`) and, open, the mood facet and wiring of `collections` (singing-evening lists). Storage technology (embedded SQL with full-text search vs in-memory index) decided in DR-TE14 against KPI-04 at DS-LIB-SCALE. | PFS-32; DR-TE14; ui-direction UID- | [DERIVED PVR-30, VIS-24]; filter UI delivered, rest open |
| PFS-49 | Mood descriptors ("energetic", "powerful", "rebellious") across genres. | OQ-32 | [OPEN] |
| PFS-50 | Edition catalogue: map known edition track lists (e.g. "SingStar Anthems") onto the library by artist/title match when the .txt has no `#EDITION`. | OQ-31 (source and licence of the lists) | [OPEN] |
| PFS-51 | Optional online covers and metadata from usdb.animux.de, opt-in with user-stored credentials (PVR-52): strictly background, lowest priority, no start-up wait, no effect on menus or play; every song stays playable without a cover (PVR-53). Credentials never in plaintext (PVR-56): OS secret store (Secret Service/libsecret on Linux, Keychain, Windows Credential Manager); without a secret store the user is asked per session and nothing is persisted; never in settings.json, logs or event logs. Low priority until the game is playable (PVR-55). | OQ-31 research part (terms, rate limits, credential storage); the network-socket contract test is relaxed only for this opt-in path | [SOURCE PVR-52, PVR-53, PVR-56] |
| PFS-52 | Stand-alone cover/metadata downloader outside the game. | idea only (PVR-54), no requirement | [PROPOSAL] |
