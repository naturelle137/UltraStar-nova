---
id: ADR-0032
title: Song preparation in the product – worker process, pipeline stages, readiness UI, store, fallbacks
status: accepted
date: 2026-12-07
authority: agent
reversibility: high
traces: [ADR-0028, ADR-0033, DR-ARC-B, DR-AD06, DR-AD11, DR-IF03, DR-IF04, DR-IF15, DR-IF16, SP-K2, SP-K4, KPI-07, KPI-16, VM-12, ML-P1, WP-M2-34]
---

## Context
CEO goal: a bare audio file becomes a playable, scored song inside the product. ADR-0028 fixes Godot + Rust core with Python song preparation as a separate process. The strand building blocks exist as tooling (`usn.contour`, `usn.syllabify`, `usn.align`, `usn.assemble`, `usn.codec`, `usn.pipeline`); the readiness machine DR-IF03 exists in the Rust core. ADR-0033 admits Spleeter 2stems, Whisper and Silero VAD weights for the product. DR-AD11 (preparation mode) and DR-AD06 (runtime) are open; this ADR settles them for M2.

## Decision
The Rust core prepares one song at a time on request (DR-AD11: on demand from the song list; background queue in WP-M2-34 MS4). It decodes the file with the product decoder to a 44.1 kHz WAV in a job directory (same start alignment as playback) and starts the worker `usn-prep` (`product/prep`, Python, EUPL-1.2) through `platform::spawn_background` at lowest priority; on Linux it dies with the game. The worker runs CPU-only with onnxruntime and numpy/librosa (DR-AD06 for M2); models load only from the model directory, SHA-256 checked, never from git or CI. Stages, each stamped in `prep.json` (DR-IF04): separate (Spleeter 2stems U-Net exported to ONNX, STFT in numpy; fallback spectral mask) → pitch (`usn.contour`) → lyrics (embedded tag, else sidecar `.lrc` with line times, else ASR when MS3 lands, else none) → pair (every syllable kept: missing note → join or split, extra note → `~`) → assemble (`usn.assemble`, classic writer, KPI-16 re-import). Progress and verdict travel as JSON lines `usn.prep-event/0` on stdout; the readiness ticket fences them; cancel ends the process and removes the job directory. The result is stored in `<data dir>/prepared/<key>/` (`song.txt`, `prep.json`; key from path, size and change time); the song folder is never written; playing loads the stored `.txt` with the original audio. Without lyrics the song is `playable-reduced` (`lyrics-free`, `la` syllables); every failure ends in `failed` with a catalogued reason and retry. Grid 300 BPM, gap 0, until MS2/MS3 replace the timing model.

## Alternatives considered
| Option | Why not |
|---|---|
| Port the pipeline to Rust now | Re-implements tuned tooling before quality is known; ADR-0028 already places preparation in Python. |
| Worker as a long-lived service with IPC socket | Product forbids network APIs (contract test); one process per song needs no protocol state. |
| Store next to the song file | Writes into the user's library (read-only folders, sync tools); the store keeps the library untouched. |
| Content-hash key | Hashing a 10 MB file on every list scan; path+size+mtime suffices until MS4 moves files between folders. |

## Consequences
WP-M2-34 MS1 implements this (`product/prep`, `usn-core/src/prepare.rs`, song list, `product/README.md` §Song preparation). MS2/MS3 change stage internals only; MS4 adds the queue, model installation and packaging. Revisit when a stage needs a GPU or a non-Python runtime, or when RC-SIM resources (SP-K8) exceed the budget.
