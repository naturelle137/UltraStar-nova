<!--
SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
SPDX-License-Identifier: CC-BY-SA-4.0
-->
# Product (ADR-0028)

Godot 4 scene (`godot/`) on a Rust core (`core/`) through gdext; contract and headless tests in `tests/`. Rust workspace root: `Cargo.toml` (members `core/crates/*`, `tests`).

| Path | Content |
|---|---|
| `core/crates/usn-core` | microphone capture and live pitch (`capture`: wait-free capture ring, `usn-pitch` YIN behind the DR-IF07 frame stream, WAV replay source, cpal input with feature `device`), naive score and result (`score`, rule `naive-0`, TD-001), microphone latency calibration (`calibration`: cue track, amplitude onsets in the capture, estimate through `usn-latcal`; offset stored with the preferences per microphone and subtracted from the pitch frame times), song loading (`song`: classic `.txt` -> song model, the only codec consumer), highscores of the app (`highscore`: top 10 per song and voice and rule version over `usn-highscores`, name entry on the result screen), playback state and presentation trace (`playback`), WAV audio in memory (`wav`), audio clock, event log `usn.eventlog/0`, control interface, app state machine, song list (`songlist`: scan on a worker thread over `usn-library`; sort by artist, title or recently added (song folder creation time, else last change) and focus over `usn-browse`; incremental search in memory: the ranked `usn-library` search over title and artist (singable songs), then every other song with a word starting with each typed word; on-screen keyboard; readiness verdict per song over `usn-readiness`: songs that are not ready are marked with their reason and cannot be chosen), audio drivers (null, cpal with feature `device`), measurement summary, platform layer (`platform/`: the only OS-specific code, DR-IF16) |
| `core/crates/usn-gdext` | `UsnApp` node: the boundary; exposes ids and numbers, never text |
| `godot/` | project, scene script `main.gd`, catalogues `i18n/{de,en}.po` (DR-IF15), `usn.gdextension` |
| `tests/` | `tests/contract.rs` (DR-IF10 contract, platform/network source scans, clock determinism), `test_headless.py` (start/quit, control, event log, no inet socket, catalogues), `test_songlist.py` (song folder -> list), `test_browse.py` (sort and search against the browse and DS-Q oracles, controller and keyboard run through `browse_probe.gd`), `test_calibration.py` (calibration flow with a synthetic delayed microphone WAV), `test_build.py` (cold import exits 0, import failures fail `build.sh`), `test_highscores.py` (highscores and name entry, controller-only run through `pad_probe.gd`), `measure.py` (host RC-SIM run) |

## Build and test

```
scripts/product-check.sh          # build, cargo test, headless tests (part of scripts/check.sh)
product/build.sh [--release]      # cargo build + install to godot/bin + Godot import
```
Toolchain: `cargo` (dev PC: inside distrobox `usn-dev`, the script does this itself; ADR-0021). Godot 4.7.x: `USN_GODOT` or `~/.local/share/usn-godot/Godot_v*_linux.x86_64` (official binary, runs on the host). Build output (`target/`, `godot/bin/`, `godot/.godot/`) is gitignored. `build.sh` lists `usn.gdextension` in `godot/.godot/extension_list.cfg` before the import (Godot 4.7.2 aborts when a cold `--import` first loads a GDExtension during its file scan) and fails on a non-zero exit or any `ERROR:` line of the import.

## Run

```
godot --path product/godot                       # window; keyboard/controller: up/down, accept, cancel
                                                 # song list: PageUp/Down or LB/RB page, Tab or Y sort, typing or X (on-screen keyboard) search
godot --headless --path product/godot -- --usn-audio=null --usn-event-log=/tmp/e.jsonl --usn-control
```
Flags after `--` (no flag, no extra behaviour; nothing listens on a socket):

| Flag | Effect |
|---|---|
| `--usn-glow=full\|reduced` | set Komet glow for menus and the song list (default full; reduced retains the focus outline and spark) |
| `--usn-control` | read JSON-line commands from stdin, replies as JSON lines on stdout |
| `--usn-event-log=PATH` | append the event log there (default `$XDG_STATE_HOME/usn/events/<pid>.jsonl`) |
| `--usn-audio=auto\|null\|device` | `null`: clock driven by a real-time thread, no sound; `device`: cpal output (`USN_AUDIO_DEVICE` selects by name part); `auto`: device, else null |
| `--usn-song=TXT` | play this classic song instead of the fixture tone: read through the song model, audio from `#AUDIO` next to the `.txt` (16-bit PCM WAV at the device rate) or `--usn-song-audio=WAV`; lyrics and note highway are drawn from the audio clock |
| `--usn-present-trace=PATH` | write the presentation timing trace v0 (DR-IF09) of the played song there (TL-K7 input) |
| `--usn-mic=WAV\|device\|device:NAME\|off` | live pitch source (default off): a WAV as the microphone (replay mode: deterministic, no device; samples become due with the audio clock, the whole WAV is logged at stop) or the capture device (first whose description or id contains NAME or `$USN_MIC_DEVICE`, else the default input; started with the output, mono mix of its channels). The play screen draws the newest voiced frame on the sing line, folded to the octave of the notes |
| `--usn-skip-start` | begin at the menu instead of the start screen (UID-S1: logo and a wave line that follows the microphone level; confirm or the first voiced frame of `--usn-mic` leads to the menu; the start screen's capture writes no pitch log). `--usn-measure` implies it |
| `--usn-mic-latency-ms=MS` | input latency subtracted from the frame times; overrides the stored calibration offset (default: the offset accepted in the settings, else 0) |
| `--usn-pitch-log=PATH` | write every DR-IF07 frame (`usn.pitch-frames/0`, song time) of the run there at stop; `onset_detected` and capture `xrun` events go to the event log |
| `--usn-scan-delay-ms=N` | test hook: the song list scan starts N ms late (shows that the frame loop runs during a scan) |
| `--usn-measure=SEC --usn-measure-out=PATH` | walk the user flow, sample the clock per frame, write the summary and quit |

Control commands (`{"cmd": ...}`): `navigate` (`dir`: up/down; left/right on the on-screen keyboard and the name entry), `select` (on the song list: choose the focused song; one that is not ready answers `song-invalid` and shows its reason (`state.songs.refused`) until the next command, `abort` only dismisses it; the id of a chosen song goes to `state.selected_song` and event `t_sel`; the song then loads on a worker thread, a second `select` answers `song-loading`, and it plays on the `play` screen (`state.playing_song`, event `t_play`; audio from `#AUDIO` next to the `.txt`); abort or song end return to the list with the focus kept; a failed load keeps the list and sets `state.load_error` until the next choice), `page` (`dir`: up/down), `sort` (next order: artist, title, recently added; while searching also best match, the order of a new query; the focused song stays), `search` (`query`: replace the query; or `op`: `type` with `char`, `erase`, `keyboard` to open/close it; on the keyboard `navigate` moves, `select` presses and `abort` closes; otherwise `abort` clears a query before it leaves the list; error `nothing-to-search` without a list), `start` (error code `song-unreadable`, `audio-unreadable`, `RC-…` or `audio-…` when `--usn-song` failed to load), `abort`, `quit`, `folder` (`path`), `setting` (`key`=`locale`, `value`=`de`/`en`), `calibrate` / `accept` / `cancel` (calibration screen: start or repeat a run, apply the proposed offset, leave without change; `abort` also leaves; error `not-on-calibration-screen`, `nothing-to-accept`, `already-running`), `state` (`score`: the `naive-0` score once the song has ended and the screen is `result`; `highscores`: `status`, `notice`, `top` and open name `entry` of the loaded song, null without one; `songs`: status, `sort` order, `query`, `keyboard`, focus, page of rows, `readiness` of the focused song (`state`, `reason`, `offers`; DR-IF03), `refused` choice (path, artist, title, catalogue `reason`), chosen; `calibration`: `phase` idle/running/proposed/failed, applied `offset_ms`, `proposed_ms`, `spread_ms`, failure `reason`, `cues_s`). Replies: `{"ok":true}`, `{"ok":false,"error":CODE}` or `{"ok":true,"state":{"schema":"usn.state/0",...}}`. UI input and control use the same state machine.

Highscores: `highscores.json` in the preferences directory (`--usn-config-dir`, store format of [highscores conformance](../tests/conformance/highscores/README.md)). A score above 0 that reaches the top 10 opens the name entry on the result screen: `navigate` turns the character wheel (controller or keyboard: up/down/left/right), `select` appends, deletes or stores (`name-empty`, `name-full`, `highscore-write-failed`), `abort` skips without storing. A damaged file is renamed to `highscores.json.damaged[-N]` and replaced (event `highscores.replaced`; `highscores.unavailable` when it cannot be renamed; `highscores.write-failed` on a failed save). Controller: A confirms, B cancels, D-pad or left stick moves. Screen changes are logged as `readiness` events with state `screen.<id>`; `ui_presented` follows each input.

Evidence of the closed loop (song, sing, score, result; CI end-to-end test) and the L1 credits: [walking-skeleton-l1.md](../docs/evidence/reports/walking-skeleton-l1.md). Evidence of live pitch and the TL-K4.S first value: [wp-m1-56-live-pitch.md](../docs/evidence/reports/wp-m1-56-live-pitch.md). Evidence of song playback and the TL-K7 first value: [wp-m1-54-playback.md](../docs/evidence/reports/wp-m1-54-playback.md). Evidence and limits of the integration: [wp-m1-52-integration.md](../docs/evidence/reports/wp-m1-52-integration.md).
