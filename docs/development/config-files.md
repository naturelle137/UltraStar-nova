---
id: config-files
title: Hand-editable config files (settings, song folder, audio devices, display, players)
status: approved
date: 2026-12-10
traces: [PVR-40, PFS-17, PFS-18, PFS-31, PFS-47, DR-SUB09, DR-IF10, UID-F5]
prefix: CFG-
---

<!--
SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
SPDX-License-Identifier: EUPL-1.2
-->

# Hand-editable config files

Reference for a player who edits the game's config files by hand (PVR-40, PFS-47). Source of truth is the code: `product/core/crates/settings/src/{lib,json}.rs` (settings.json), `product/core/crates/usn-core/src/prefs.rs` (the other files). Tests: `product/tests/test_prefs.py`, `test_devices.py`, `test_settings.py`, `test_players.py`.

## 1. Common rules

| ID | Rule |
|---|---|
| CFG-01 | Config dir: `$XDG_CONFIG_HOME/usn/` if that variable is an absolute path, else `~/.config/usn/` (Linux). Flag `--usn-config-dir=PATH` overrides it. |
| CFG-02 | Format: strict JSON, UTF-8. No comments, no trailing commas, no `NaN`/`Infinity`. Duplicate keys: the last one wins. Integer keys (`version`) must be written as integers (`1`, not `1.0`). |
| CFG-03 | Missing file: defaults, nothing is created until the game saves a change. |
| CFG-04 | Damaged or unusable file (not JSON, not an object, wrong `version`, a key with an invalid value): the game runs with defaults for what it cannot use, raises a `prefs.*-damaged` event, and never overwrites the file. In-game changes then apply for the current run only and are not saved (`SOURCE_PRESERVED`). Fix or delete the file and restart. |
| CFG-05 | Saves are atomic (temp file `<name>.tmp`, rename). The game rewrites the whole file with keys sorted; formatting and key order of a hand-edited file are not kept. Only `settings.json` keeps unknown keys; the other files drop them on the next save. |
| CFG-06 | The game reads the files at start. Edit while the game is closed; a running game overwrites on its next save. |

## 2. settings.json

Keys: `version`, `device`, `calibration`, `language`, `difficulty`, `library.write_song_files`, `audio.song_vocals`, `audio.preview_volume`, `library.online_lyrics`, `library.storage_budget`. Any other key is kept untouched on save.

| Key | Type | Allowed | Default | Invalid or missing |
|---|---|---|---|---|
| `version` | integer | `1` | `1` | any other value: `UNSUPPORTED_VERSION`, file preserved (CFG-04) |
| `device` | string or `null` | 1..256 characters, no control characters (below 32, and 127); `null` = none | `null` | `INVALID_VALUE`, default used, file preserved |
| `calibration` | object or `null` | `{"device": <as above, required>, "offset_ms": <number, -1000..1000>}` | `null` | `INVALID_VALUE`, default used, file preserved |
| `language` | string | `"de"`, `"en"` | `"de"` | `INVALID_VALUE`, default used, file preserved |
| `difficulty` | string | `"easy"`, `"normal"`, `"hard"` | `"normal"` | `INVALID_VALUE`, default used, file preserved |
| `library.write_song_files` | boolean | `true`, `false` | `true` | absent: default, file not flagged; any other value: `INVALID_VALUE`, default used, file preserved |
| `library.online_lyrics` | boolean | `true`, `false` | `false` | as `library.write_song_files`; `true` starts the preparation worker with `--online-lyrics` (PFS-53): one request to `lrclib.net` per prepared song without tag or `.lrc`, with artist and title |
| `library.storage_budget` | integer or `null` | `null` = no budget; else bytes `0`..`2^53 - 1` the prepared songs in the store may use together (ADR-0042) | `null`: nothing is evicted, ever | as `library.write_song_files` |
| `audio.song_vocals` | integer | `0`..`100` (% level of the vocals stem of a song with `#INSTRUMENTAL` and `#VOCALS`; `0` = instrumental only) | `100` (one default for every song: it sounds as with the vocals) | as `library.write_song_files` |
| `audio.preview_volume` | integer | `0`..`100` (% volume of the song preview in the song selection; `0` = off) | `30` (UltraStar Deluxe default) | as `library.write_song_files` |

- A key that is absent counts as `MISSING`: its default is used and the file is preserved like for an invalid value (CFG-04). Write `device`, `calibration`, `language` and `difficulty`; `library.write_song_files`, `library.online_lyrics`, `audio.song_vocals`, `audio.preview_volume` and `library.storage_budget` may be left out.
- `calibration.device` must equal `device`. If not, the calibration is ignored (`DEVICE_MISMATCH`); this does not block saving, and the next calibration of the active microphone replaces it.
- `offset_ms` accepts integers and decimals. The Settings screen (UID-S7) groups its items by topic (General: locale, difficulty; Songs: song folder, song-file writes, online lyrics, USDB account, storage budget, free space; Audio: devices, input delay, song vocals, song preview; Display: render scale, glow) and offers locale, song folder, the item "Write song files into the song folder" (`library.write_song_files`), the item "Look up lyrics online (LRCLIB)" (`library.online_lyrics`, off by default; applies from the next prepared song), the item "Difficulty" (`difficulty`), the item "Song vocals" (`audio.song_vocals`, steps of 10, after 100 comes 0), the item "Song preview" (`audio.preview_volume`, steps Off, 3, 5, 10, 20 … 100 %, then Off; applies at once), the item "Storage for prepared songs" (`library.storage_budget`, steps Off, 1, 2, 5, 10, 20, 50 GB; Off is the default and evicts nothing) and the action "Free space" (shows the songs and bytes that the budget removes and asks first; ADR-0042), devices, display and calibration; these items cycle with the select action or right/left (keyboard, controller) and save at once. Editing the file stays possible.
- Song vocals has an effect only when both stem files of the song can be read and the instrumental is not silent (mono source prepared without the separation model). Otherwise the song plays from its `#AUDIO` file and the event log names the reason (`audio.stems-none`, `-no-instrumental`, `-no-vocals`, `-unreadable`, `-silent-instrumental`). The new level applies from the next song start.

```json
{
  "audio.song_vocals": 30,
  "calibration": {"device": "USB Karaoke Microphone", "offset_ms": 123.5},
  "device": "USB Karaoke Microphone",
  "difficulty": "hard",
  "language": "en",
  "version": 1
}
```

| Example line | Meaning |
|---|---|
| `audio.song_vocals` | the song's own vocals at 30 % |
| `calibration` | latency offset of 123.5 ms measured for that microphone |
| `device` | label of the microphone the calibration belongs to |
| `difficulty` | `hard`; the Settings item "Difficulty" changes it |
| `language` | UI language English |
| `version` | schema version, always `1` |

## 3. song-folder.json

| Key | Type | Allowed | Default | Invalid or missing |
|---|---|---|---|---|
| `version` | integer | `1` | - | file unusable (CFG-04) |
| `folder` | string or `null` | absolute path, 1..4096 characters, no control characters; the folder need not exist (the library scan reports a missing one); `null` = no folder chosen | none | file unusable (CFG-04): no folder, `prefs.folder-damaged`, file kept |

```json
{
  "folder": "/home/player/Songs",
  "version": 1
}
```

| Example line | Meaning |
|---|---|
| `folder` | absolute path of the song folder |
| `version` | schema version, always `1` |

## 4. audio-devices.json

Keys `version`, `input` (microphone), `output` (playback). Both device keys are required; a missing one makes the file unusable.

| Key | Type | Allowed | Default (no file) | Invalid or missing |
|---|---|---|---|---|
| `version` | integer | `1` | - | file unusable (CFG-04), `prefs.devices-damaged` |
| `input` | object or `null` | `{"id": string, "name": string}`; `null` = system default | `null` | file unusable |
| `output` | object or `null` | as `input` | `null` | file unusable |
| `id`, `name` | string | 1..256 characters each, no control characters | - | file unusable |

- Unusable file: both devices follow the system default for the run; the file is kept.
- A chosen device that is not plugged in at start: the game uses the system default for that run (`fallback`) and uses the chosen device again once it is present. The file is not changed.
- `id` is what the game matches; `name` is the label shown. Take both from a file the game wrote.

```json
{
  "input": {"id": "pipewire:usb-mic", "name": "USB Karaoke Microphone"},
  "output": null,
  "version": 1
}
```

| Example line | Meaning |
|---|---|
| `input` | microphone fixed to this device |
| `output` | `null`: playback follows the system default |
| `version` | schema version, always `1` |

## 5. display.json

Render scale and glow level (UID-F5, UID-F2). Flags `--usn-render-scale=50..100` and `--usn-glow=full|reduced` win over the file.

| Key | Type | Allowed | Default (no file) | Invalid or missing |
|---|---|---|---|---|
| `version` | integer | `1` | - | file unusable (CFG-04), `prefs.display-damaged` |
| `render_scale` | integer | `100`, `77`, `67`, `59`, `50` (% of window resolution) | `100` | file unusable |
| `glow` | string | `"full"`, `"reduced"` | `"full"` | file unusable |

An unusable file gives `100` / `"full"` for the run and is kept.

```json
{
  "glow": "reduced",
  "render_scale": 67,
  "version": 1
}
```

| Example line | Meaning |
|---|---|
| `glow` | reduced glow |
| `render_scale` | UI drawn at 67 % and upscaled (FSR 1.0 "quality") |
| `version` | schema version, always `1` |

## 6. players.json

Player setup before the song selection (UID-S5). The setup screen writes it on every change.

| Key | Type | Allowed | Default (no file) | Invalid or missing |
|---|---|---|---|---|
| `version` | integer | `1` | - | file unusable (CFG-04), `prefs.players-damaged` |
| `mode` | string | `"players"`, `"open-mic"` | `"players"` | file unusable |
| `players` | array | 1..4 objects, no two with the same `colour`; kept in Open Mic too | one player | file unusable |
| `name` | string | 0..12 characters, no control characters; `""` = shown and stored as "Player N" in the UI language | `""` | file unusable |
| `colour` | string | `"turquoise"`, `"red"`, `"yellow"`, `"violet"` (each with its shape, UID-C1..C4) | `"turquoise"` | file unusable |
| `avatar` | string | `"comet"`, `"planet"`, `"rocket"`, `"moon"`, `"note"`, `"robot"`, `"cat"`, `"ghost"` | `"comet"` | file unusable |

An unusable file gives one unnamed player in mode `players` for the run and is kept. Whose turn it is is not stored: a start begins with player 1.

```json
{
  "mode": "players",
  "players": [
    {"avatar": "comet", "colour": "turquoise", "name": "ANNA"},
    {"avatar": "robot", "colour": "yellow", "name": ""}
  ],
  "version": 1
}
```

| Example line | Meaning |
|---|---|
| `mode` | players are set up and take turns |
| `players` | `ANNA` first, then the unnamed second player ("Player 2") |
| `version` | schema version, always `1` |

## 7. highscores.json

Written and read by the game only and sealed per entry (PFS-31): entries whose seal does not match are dropped, so hand edits do not survive. Not a config file; do not edit.
