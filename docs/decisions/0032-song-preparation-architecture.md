---
id: ADR-0032
title: Song preparation in the product – worker process, pipeline stages, readiness UI, store, fallbacks
status: accepted
date: 2026-12-07
authority: agent
reversibility: high
traces: [ADR-0028, ADR-0033, PVR-10, PVR-13, C-21, DR-ARC-B, DR-AD06, DR-AD11, DR-IF03, DR-IF04, DR-IF15, DR-IF16, SP-K2, SP-K4, KPI-07, KPI-16, VM-12, ML-P1, WP-M2-34]
---

## Context
CEO goal: a bare audio file becomes a playable, scored song inside the product. ADR-0028 fixes Godot + Rust core with Python song preparation as a separate process. The strand building blocks exist as tooling (`usn.contour`, `usn.syllabify`, `usn.align`, `usn.assemble`, `usn.codec`, `usn.pipeline`); the readiness machine DR-IF03 exists in the Rust core. ADR-0033 admits Spleeter 2stems, Whisper and Silero VAD weights for the product. DR-AD11 (preparation mode) and DR-AD06 (runtime) are open; this ADR settles them for M2.

## Decision
The Rust core prepares one song at a time on request (DR-AD11: on demand from the song list; background queue in WP-M2-34 MS4). It decodes the file with the product decoder to a 44.1 kHz WAV in a job directory (same start alignment as playback) and starts the worker `usn-prep` (`product/prep`, Python, EUPL-1.2) through `platform::spawn_background` at lowest priority and without `fork` (a fork of the game process stalls its audio threads, #749); on Linux it dies with the game, which the worker arranges itself. The worker runs CPU-only with onnxruntime and numpy/librosa (DR-AD06 for M2); models load only from the model directory, SHA-256 checked, never from git or CI. Stages, each stamped in `prep.json` (DR-IF04): separate (Spleeter 2stems U-Net exported to ONNX, STFT in numpy; fallback spectral mask) → pitch (`usn.contour`, then the lead-voice gate `usn_prep.lead`: only notes with lead-voice evidence in the two stems stay; singing pYIN misses is added from the vocal stem, then `usn_prep.clean`: glides merged into their neighbour, octaves chosen over the whole song, range two octaves) → lyrics (embedded tag, else sidecar `.lrc` with line times, else (opt-in `--online-lyrics`) LRCLIB text aligned to our audio and rejected when the recognised words do not agree (plain-file-songs.md PFS-53), else recognised words: Whisper small through faster-whisper on the vocals stem, no voice-activity filter, language detected on the sung stretches among common song languages, words placed on notes by their times, a word nobody sang dropped; else none) → pair (every syllable kept: missing note → join or split, extra note → `~`) → assemble (`usn.assemble`, classic writer, KPI-16 re-import). Progress and verdict travel as JSON lines `usn.prep-event/0` on stdout; the readiness ticket fences them; cancel ends the process and removes the job directory. The result is stored in `<data dir>/prepared/<key>/` (`song.txt`, `prep.json`, `contour.json` (the reference contour of the lead-gated vocal stem, scored against in contour mode, ADR-0034), the stems `<name> [INSTR].flac`/`<name> [VOC].flac` that `song.txt` references; key from path, size and change time); playing loads the stored `.txt` with the original audio. Generated files that serve compatibility and reuse (UltraStar 1.1.0 `.txt`, stems, extracted audio) are additionally written into the song folder when it is writable (CEO src-08 PVR-10..13, C-21): UltraStar 1.1.0 file names, `#USNOVA-GENERATED` header, a file the game did not write is never overwritten, settings key `library.write_song_files` (default on); a read-only folder keeps the store only (plain-file-songs.md PFS-43, PFS-45; implemented for the `.txt` and the stems; extracted audio follows). Every prepared song is `playable-reduced` with flag `SCORING_CONTOUR` (scored by its contour, ADR-0034); without lyrics it also carries `lyrics-free` (`la` syllables); every failure ends in `failed` with a catalogued reason and retry. Recognition runs without the Silero filter: it drops sung words (English WER +0.12, [st3r-l1](../evidence/reports/st3r-l1.md) §3.1), and words invented on silence meet no note. Grid 300 BPM, gap 0, until MS2/MS3 replace the timing model.

## Alternatives considered
| Option | Why not |
|---|---|
| Port the pipeline to Rust now | Re-implements tuned tooling before quality is known; ADR-0028 already places preparation in Python. |
| Worker as a long-lived service with IPC socket | Product forbids network APIs (contract test); one process per song needs no protocol state. |
| Store only, never write the song folder | Other UltraStar games cannot use the result and stems are not reusable (C-21); read-only folders and sync tools are handled by the fallback and the setting. |
| Content-hash key | Hashing a 10 MB file on every list scan; path+size+mtime suffices until MS4 moves files between folders. |

## Consequences
WP-M2-34 MS1 implements this (`product/prep`, `usn-core/src/prepare.rs`, song list, `product/README.md` §Song preparation). MS2/MS3 change stage internals only; MS4 adds the queue, model installation and packaging. Revisit when a stage needs a GPU or a non-Python runtime, or when RC-SIM resources (SP-K8) exceed the budget.
