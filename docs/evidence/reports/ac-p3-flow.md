---
id: ac-p3-flow
evidence: ML-E1 (scripted user flow), ML-E5 (readiness states on the flow); no credit granted, no threshold edited
wp: WP-M4-12
traces: AC-P3 row 7, DR-M21, ML-P3, ML-E1, ML-E5, DR-DX06, DR-DS02, FSS-02, ADR-0032, ADR-0034, ADR-0040, KPI-07, KPI-08, KPI-16, ML-C3, ML-C6, ML-C9
date: 2026-12-17
---

# AC-P3 row 7: the user flow on a freely licensed song

A player drops one audio file into the song folder, the game prepares it, the player plays and sings, the result screen shows the contour label and a score. The flow runs in CI on a real, freely licensed song, and on the host with the installed worker on the same file. Offline after the one fetch, RC-DEV, no corpus, no lyrics, no RC-SIM claim (the times below are dev-PC wall times, not measurements under a profile).

## 1. Method

| Item | Value |
|---|---|
| Song | FSS-02 of [free-songs.yaml](../../../tools/fixtures/free-songs.yaml), fetched by URL and SHA-256 `5cf7301b…59ca` into `$USN_WORK_DIR/cache/<sha256>/` (`usn.fetch`, fail closed); never committed (DR-DX06 guard of `scripts/check.sh` green). Register row: [third-party.md](../../legal/third-party.md) (CI use added) |
| Dropped file | one FLAC file in an empty folder, title and artist as tags: an excerpt of 24 s from second 30 (`USN_FLOW_START_S`, `USN_FLOW_SECONDS`) of the Ogg file, converted by FFmpeg at test time into a temporary folder. The product decodes no Vorbis (`decode.rs` refuses `.ogg`), so the Ogg file itself cannot be dropped; the excerpt keeps CI and the host run short. The whole 278.6 s file was prepared and played once on the host (§3) |
| Test | `product/tests/test_free_song_flow.py` (part of `scripts/check.sh`), probe `free_song_probe.gd`: the real main scene, joypad events only (menu, song list, A confirms the offer, A starts the song, name entry skipped); the control interface is not used to act |
| Synthetic take | rendered at test time by the DS-SYN note renderer (`usn.fixtures`) from the reference contour the product stored for the prepared song (harmonic notes at its pitch, `render_take`); `silence` is an all-zero WAV. Read by the virtual microphone (`--usn-mic=FILE`) |
| Worker | CI: the stub of `free_song.py` (known tune as result, 1 s delay). Host: `USN_FLOW_WORKER=installed` runs the installed worker `bin/usn-prep` with the models of `USN_MODEL_DIR` |
| CI | `.github/workflows/ci.yml` job `product`: `actions/cache` of `$USN_WORK_DIR/cache`, key = the SHA-256 of the song; no other change. Not in the cache and no network: the test is skipped with that reason on a dev PC and fails in CI (`CI`/`GITHUB_ACTIONS` set); a hash mismatch always fails (`usn.fetch.NetworkError` separates the two) |
| Pad | `python product/tests/kpi08.py --only free-song`: the same flow on the virtual uinput pad of the KPI-08 suite (Xbox 360 id), Gamescope 1920x1080, the control interface only reads the state |
| Screens | `product/tests/free_song_demo.py` (Gamescope headless backend, 1440x900, German and English, installed worker) |
| Product | commit `621b37e4` plus this change; debug build, Godot 4.7.2, dev PC, FFmpeg system package |

## 2. Result

| Check (AC-P3 row 7) | Stub worker (CI) | Installed worker (host) |
|---|---|---|
| Readiness states in order | not-prepared, preparing, playable-reduced | not-prepared, preparing, playable-reduced |
| Verdict and flag on the song | playable-reduced; `SCORING_CONTOUR` last in the flags (stub also `lyrics-free`), row `contour` true | playable-reduced; flags `["SCORING_CONTOUR"]`, row `contour` true; chip "Tonverlauf-Wertung (reduziert), automatisch aufbereitet" / "contour scoring (reduced), prepared automatically" |
| Result, silence | mode `contour`, 0 points, contour label shown | mode `contour`, 0 points, contour label shown |
| Result, in-tune take | mode `contour`, 10,000 points, contour label shown | mode `contour`, 9,788 points (note points 8,809, line bonus 979, pitch hit 98 %), contour label shown |
| After a restart | state stays playable-reduced, no second preparation (states list is the single entry) | same |
| Classic fixture (test_gameflow library, same probe) | state classic-valid, mode `notes`, points above 0, no contour label, no row flag | same (the test runs it in both variants) |
| Pad flow | pass (30 s) | pass (80 s): the states in order, silence 0, in-tune above 0, both `contour` |

Two points are by construction: the in-tune take is rendered from the product's own stored contour, so its score proves the path (prepare, store, play, score, label), not a scoring quality; the quality of the contour mode stays with SP-K6 (AC-P3 row 2). Silence scores 0 in both modes.

## 3. Timings

Dev PC, no scope wrapper, other jobs may have run: wall times, one run each unless stated. Not an RC-SIM figure and no credit.

| Step | Time |
|---|---|
| `test_free_song_flow.py`, stub, whole test (three game runs) | 22 s |
| same, installed worker | 88 s |
| Real worker, preparation of the 24 s excerpt (confirm → prepared) | 16.6 s, 17.9 s, 24.5 s, 41.4 s (four runs, the spread is load of the shared PC) |
| Real worker, preparation of the whole file (278.6 s audio) | 201.3 s; 530 notes generated; flags `SCORING_CONTOUR`; played to the end in 275.6 s, silence 0 points |
| Playing the excerpt | 24.2 s (real worker: the generated notes run to the end of the excerpt; stub: the song ends with its last note after 6.5 s) |

## 4. States seen and screens

Screens in [docs/pr-artifacts/777-free-song-flow/](../../pr-artifacts/777-free-song-flow/) (1440x900, German `de_*`, English `en_*`; `summary.json` holds the probe output of the run): `*_silence-1-list.png` song list with the not prepared entry and the offer; `*_silence-2-preparing.png` the entry while it is prepared; `*_in-tune-3-prepared.png` the prepared entry with the contour mode chip; `*_in-tune-4-play.png` the play screen (generated notes, live score); `*_in-tune-5-result.png` and `*_silence-5-result.png` the result screens with the label "Reduzierter Modus: Wertung nach dem Tonverlauf" / "Reduced mode: scored by the pitch contour". `pad-1920x1080_prepared.png`: the prepared entry in the pad run. The "song screen" of the work package is the song list entry with its readiness line and verdict chip (the game has no separate song detail screen). The screens carry the song title and artist and generated placeholder text ("la~~~"), no lyrics, no audio.

## 5. Generated data without a hand-made chart

FSS-02 has no hand-made chart. The notes and contour the worker generated (51 notes in the excerpt, 530 in the whole song) are not judged against one here: no note-level F, no range or octave check, no SP-K2..K4 claim. This work package changes no preparation step; a change to preparation repeats the real-song check against a hand-made chart (DS-DEV).

## 6. Licence and attribution

Song: **Aaja Yo Andhyarole (female version)**. Lyrics Suman Pokhrel, music Bednidhi Poudel, vocal Samjhana Rai. Licence CC BY-SA 4.0. File page: <https://commons.wikimedia.org/wiki/File:Aaja_Yo_Andhyarole_Female.ogg>. Change: cut to an excerpt of 24 s (from second 30) and converted from Ogg Vorbis to FLAC with tags, in a temporary folder during the test; the excerpt, its stored preparation result and the takes are deleted with the folder and never leave the machine. The song is not redistributed; the screenshots show only its title and artist.

## 7. Proposal for AC-P3 row 7 (cto)

Row 7 ("user-flow demo; CI test with freely licensed fixture audio", RC-DEV, CI; ML-E1, ML-E5) may be marked evidenced at the commit where `test_free_song_flow.py[stub]` is green on `main`: test, host run with the installed worker, pad run and the screens above. Not claimed: any L credit (ML-C3, ML-C6, ML-C9), any threshold, SP-K6/TL-K1 evidence, RC-SIM times. Follow-ups outside this work package: none required.
