---
id: config-files
title: Hand-editable config files (settings, song folder, audio devices, display, players, collections)
status: approved
date: 2026-12-10
traces: [PVR-40, PFS-16, PFS-17, PFS-18, PFS-31, PFS-47, PFS-48, DR-SUB09, DR-IF10, DR-M23, ML-C8, UID-F5, ADR-0036]
prefix: CFG-
---

<!--
SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
SPDX-License-Identifier: EUPL-1.2
-->

# Hand-editable config files

Reference for a player who edits the game's config files by hand (PVR-40, PFS-47). Source of truth is the code: `product/core/crates/settings/src/{lib,json}.rs` (settings.json), `product/core/crates/usn-core/src/prefs.rs` (the other files), `product/core/crates/collections/src/store.rs` and `usn-core/src/collections.rs` (collections.json), `usn-core/src/keys.rs` (song-keys.json). Tests: `product/tests/test_prefs.py`, `test_devices.py`, `test_settings.py`, `test_players.py`, `test_collections.py`, `test_key.py`.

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

Keys: `version`, `device`, `calibration`, `language`, `difficulty`, `general.song_wishes`, `library.write_song_files`, `audio.song_vocals`, `audio.preview_volume`, `audio.mic_left`, `audio.mic_right`, `audio.mic_sensitivity`, `audio.voice_level`, `audio.voice_preset`, `audio.output_offset_ms`, `library.online_lyrics`, `library.storage_budget`. Any other key is kept untouched on save.

| Key | Type | Allowed | Default | Invalid or missing |
|---|---|---|---|---|
| `version` | integer | `1` | `1` | any other value: `UNSUPPORTED_VERSION`, file preserved (CFG-04) |
| `device` | string or `null` | 1..256 characters, no control characters (below 32, and 127); `null` = none | `null` | `INVALID_VALUE`, default used, file preserved |
| `calibration` | object or `null` | `{"device": <as above, required>, "offset_ms": <number, -1000..1000>}` | `null` | `INVALID_VALUE`, default used, file preserved |
| `language` | string | `"de"`, `"en"` | `"de"` | `INVALID_VALUE`, default used, file preserved |
| `difficulty` | string | `"easy"`, `"normal"`, `"hard"` | `"normal"` | `INVALID_VALUE`, default used, file preserved |
| `general.song_wishes` | boolean | `true`, `false` | `false` (off: no helper process, no open port) | as `library.write_song_files`; `true` starts the LAN helper of the song wishes ([PFS-58](plain-file-songs.md)) with the game and at every later start, a new token each time |
| `library.write_song_files` | boolean | `true`, `false` | `true` | absent: default, file not flagged; any other value: `INVALID_VALUE`, default used, file preserved |
| `library.online_lyrics` | boolean or `null` | `true`, `false`, `null` | `null` (not asked yet, counts as off) | as `library.write_song_files`; the game asks once when the song folder is set and writes the answer; `true` starts the preparation worker with `--online-lyrics` (PFS-53): one request to `lrclib.net` per prepared song without tag or `.lrc`, with artist and title; also allows the genre lookup of [PFS-59](plain-file-songs.md): one request to `musicbrainz.org` per artist without any genre in the library, with the artist name only |
| `library.storage_budget` | integer or `null` | `null` = no budget; else bytes `0`..`2^53 - 1` the prepared songs in the store may use together (ADR-0042) | `null`: nothing is evicted, ever | as `library.write_song_files` |
| `audio.song_vocals` | integer | `0`..`100` (% level of the vocals stem of a song with `#INSTRUMENTAL` and `#VOCALS`; `0` = instrumental only) | `100` (one default for every song: it sounds as with the vocals) | as `library.write_song_files` |
| `audio.preview_volume` | integer | `0`..`100` (% volume of the song preview in the song selection; `0` = off) | `30` (UltraStar Deluxe default) | as `library.write_song_files` |
| `audio.voice_level` | integer | `0`..`10` (player voice slider step a song starts with; `0` = own voice off, original vocals 100 %; PFS-44) | `0` (the same in every mode: a song starts as the original until the player moves the slider; the live slider writes the step) | as `library.write_song_files` |
| `audio.voice_preset` | integer | `0`..`7` (index of the player voice effect preset, `natural` … `live-lean`; the live Home/End writes it) | `0` | as `library.write_song_files` |
| `audio.output_offset_ms` | integer | `0`..`500` (ms added to the output latency the backend reports; for a Bluetooth sink whose codec delay the backend does not report) | `0` | as `library.write_song_files` |
| `audio.mic_left`, `audio.mic_right` | integer | `0`..`2`: player (1, 2) who sings into the left / right channel of the microphone, `0` = channel unused; equal values (or a mono microphone) are no split, a player without a channel hears all of them. Applies while both players share one device; with a device per player (`audio-devices.json` `input2`, §4) it is not used. The Settings rows "Microphone <name>" write it when both take a channel of the same stereo device | `1` (both channels player 1: no split) | as `library.write_song_files` |
| `audio.mic_sensitivity` | integer | `0`..`10`: level a sound must reach to be scored (10 ms RMS): `10` = -50 dBFS … `5` = -30 dBFS … `1` = -14 dBFS; `0` = automatic, 18 dB above the noise floor within -44 … -30 dBFS (-30 dBFS with two singers). Quieter sound (room, the other singer's microphone, an empty channel) scores nothing; the song on the speakers scores nothing at any level ([ADR-0044](../decisions/0044-speaker-bleed-and-automatic-sensitivity.md)). While singing Insert raises, Delete lowers it | `0` | as `library.write_song_files` |

- A key that is absent counts as `MISSING`: its default is used and the file is preserved like for an invalid value (CFG-04). Write `device`, `calibration`, `language` and `difficulty`; `library.write_song_files`, `library.online_lyrics`, `audio.song_vocals`, `audio.preview_volume`, `audio.mic_left`, `audio.mic_right`, `audio.mic_sensitivity`, `audio.voice_level`, `audio.voice_preset`, `audio.output_offset_ms` and `library.storage_budget` may be left out.
- The output offset shifts what the singing screen shows (notes and lyrics when they are audible) and the scoring time by the same amount, on top of the reported output latency; set it until the notes line up with what is heard. A microphone calibration measured over the same Bluetooth output already contains the delay: then leave the offset at `0`.
- `calibration.device` must equal `device`. If not, the calibration is ignored (`DEVICE_MISMATCH`); this does not block saving, and the next calibration replaces it. Every microphone keeps its own input delay: `calibration` holds the one calibrated last, the delays of other microphones are in `audio-devices.json` `delays` (§4). Delays are matched by microphone name: two devices with the same name share one.
- `offset_ms` accepts integers and decimals. The Settings screen (UID-S7) groups its items by topic (General: locale, difficulty, song wishes from phones; Songs: song folder, song-file writes, online lyrics, USDB account, storage budget, free space, separated vocals (count and store bytes, read only, #863); Audio: microphone of player 1 and of player 2 (a device or one channel of a stereo device, each with a live level bar), "Sing into your microphone" (assigns both by voice), sound output, input delay (one row per player while each has an own device), microphone sensitivity, output offset; Playback: song vocals, own voice, voice sound, song preview; Display: render scale, glow, video) and offers locale, song folder, the item "Write song files into the song folder" (`library.write_song_files`), the item "Look up lyrics online (LRCLIB)" (`library.online_lyrics`, off by default; applies from the next prepared song), the item "Difficulty" (`difficulty`), the item "Song wishes from phones" (`general.song_wishes`, off by default), the item "Song vocals" (`audio.song_vocals`, steps of 10, after 100 comes 0), the items "Own voice" (`audio.voice_level`, 0..10), "Voice sound" (`audio.voice_preset`) and "Output offset" (`audio.output_offset_ms`, steps of 10 ms up to 500, then 0), the item "Song preview" (`audio.preview_volume`, steps Off, 3, 5, 10, 20 … 100 %, then Off; applies at once), the item "Storage for prepared songs" (`library.storage_budget`, steps Off, 1, 2, 5, 10, 20, 50 GB; Off is the default and evicts nothing) and the action "Free space" (shows the songs and bytes that the budget removes and asks first; ADR-0042), devices, display and calibration; these items cycle with the select action or right/left (keyboard, controller) and save at once. Editing the file stays possible.
- A song with its own `.txt` and without both stems gets them from a background separation after it was first seen idle (stored in `<data dir>/prepared/`, [plain-file-songs](plain-file-songs.md) PFS-13).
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

Keys `version`, `input` (microphone of player 1), `output` (playback); optional `input2`, `channels`, `delays`. `input` and `output` are required; a missing one makes the file unusable. The optional keys are written only when they say something: a setup with one microphone has none.

| Key | Type | Allowed | Default (no file) | Invalid or missing |
|---|---|---|---|---|
| `version` | integer | `1` | - | file unusable (CFG-04), `prefs.devices-damaged` |
| `input` | object or `null` | `{"id": string, "name": string}`; `null` = system default | `null` | file unusable |
| `output` | object or `null` | as `input` | `null` | file unusable |
| `input2` | object or `null` | as `input`: own microphone of player 2; the same `id` as `input` is no second device | none | file unusable |
| `channels` | array of two integers | channel of its device that player 1 and player 2 hear: `0` = all, `1` = left, `2` = right | `[0, 0]` | file unusable |
| `delays` | object | microphone `name` to input delay in ms (`-1000`..`1000`), for microphones other than the one in `settings.json` `calibration` | `{}` | file unusable |
| `id`, `name` | string | 1..256 characters each, no control characters | - | file unusable |

- Unusable file: both devices follow the system default for the run; the file is kept.
- A chosen device that is not plugged in at start: the game uses the system default for that run (`fallback`) and uses the chosen device again once it is present. The file is not changed.
- With a device per player there is no fallback (the default device may be the other player's): the missing one is named with its player, singing pauses if it is unplugged, and it continues when the device is back. The other microphone keeps running.
- A player 2 with an own device fixes player 1 to one too: the device that is the system default then (PipeWire metadata `default.audio.source`; if that names no listed device, the first other one), and its input delay goes with it. The row of player 1 offers no default meanwhile. With no other device, player 2 gets none.
- `id` is what the game matches; `name` is the label shown. Take both from a file the game wrote.

```json
{
  "delays": {"Headset Microphone": 80.0},
  "input": {"id": "pipewire:usb-mic", "name": "USB Karaoke Microphone"},
  "input2": {"id": "pipewire:headset", "name": "Headset Microphone"},
  "output": null,
  "version": 1
}
```

| Example line | Meaning |
|---|---|
| `delays` | input delay of the second microphone |
| `input` | microphone of player 1, fixed to this device |
| `input2` | microphone of player 2 |
| `output` | `null`: playback follows the system default |
| `version` | schema version, always `1` |

## 5. display.json

Render scale, glow level and video placement (UID-F5, UID-F2, UID-V1). Flags `--usn-render-scale=50..100` and `--usn-glow=full|reduced` win over the file.

| Key | Type | Allowed | Default (no file) | Invalid or missing |
|---|---|---|---|---|
| `version` | integer | `1` | - | file unusable (CFG-04), `prefs.display-damaged` |
| `render_scale` | integer | `100`, `77`, `67`, `59`, `50` (% of window resolution) | `100` | file unusable |
| `glow` | string | `"full"`, `"reduced"` | `"full"` | file unusable |
| `video` | string | `"full"`, `"frame"`, `"off"` (placement of the song video on the play screen) | `"full"` | absent: default, file kept; any other value: file unusable |

An unusable file gives `100` / `"full"` / `"full"` for the run and is kept.

```json
{
  "glow": "reduced",
  "render_scale": 67,
  "version": 1,
  "video": "frame"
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
| `mode` | players are set up; two sing at once, more take turns pair by pair |
| `players` | `ANNA` first, then the unnamed second player ("Player 2") |
| `version` | schema version, always `1` |

## 7. highscores.json

Written and read by the game only and sealed per entry (PFS-31): entries whose seal does not match are dropped, so hand edits do not survive. Not a config file; do not edit.

## 8. collections.json

The player's collections and singing-evening lists (ML-C8, FLD-34, FLD-36). Written by the game on every successful list command and by a library scan that changes the song catalogue; hand edits are possible but checked strictly (CFG-34). The song index stays rebuildable and holds no list (ADR-0036). The game's singing evening (UID-S9) is the first `evening` list in creation order, created with the first song added and deleted by `Clear the evening`; further `evening` lists made through the control interface stay in the file and are not shown.

| ID | Rule |
|---|---|
| CFG-30 | Format `usn.collections/0` (strict JSON, keys sorted). A list is `collection` (members are a set, listed by song key, no repeats) or `evening` (ordered, a song may repeat). A list has an id `L0001`.. that is never reused (`next`), and a name (trimmed, non-empty, unique ignoring case and accents). No file exists before the first list command or the first scan that finds songs. |
| CFG-31 | Member key = library entry key: the path of the song folder relative to the song folder set in Settings, `/`-separated (a plain audio file: the path of the file). Title, artist and content are not part of the key. Effect: renaming a song folder or moving it makes the old key vanish; its list members stay, marked missing, and do not follow to the new folder; the song at the new path is a new song that is in no list. Putting the folder back under its old path makes the member live again. Choosing another song folder in Settings does the same to every song whose relative path does not exist in the new one. A missing member is removed with `list-remove`. |
| CFG-32 | After every finished library scan the songs found are present and all others are marked `missing`; none is dropped from a list or from the catalogue. A scan that failed (song folder missing) or the cached index shown before the scan changes nothing. A scan that finds the same songs writes nothing. |
| CFG-33 | The catalogue holds per song key: `artist`, `genre`, `language` (the first value of the header), `decade` and `missing`; no title, no absolute path, no lyrics. The file lies in the config directory (CFG-01) only. |
| CFG-34 | Damaged or unusable file (not JSON, wrong `schema`, a wrong type, a name empty or taken, a member that is not in `songs`, a repeated member in a collection, an id not below `next`): the store is empty, the file is kept byte-identical and never replaced, no `.tmp` is written, event `collections.damaged`, state `collections.status` `damaged`; every list command fails with `store-damaged` and the song list works as before. Fix or delete the file and restart (unlike `highscores.json`, it is not moved aside). |
| CFG-35 | A failed command (reason code in kebab case: `bad-kind`, `name-empty`, `name-taken`, `no-such-list`, `no-such-song`, `already-member`, `not-member`, `bad-position`, `kind-mismatch`, `bad-facet`, `store-damaged`, `write-failed`) changes neither memory nor file. A write that fails raises event `collections.write-failed`. |

| Key | Type | Allowed |
|---|---|---|
| `schema` | string | `"usn.collections/0"` |
| `next` | integer | number of the next list id, above every id in use |
| `songs` | object | song key -> `{artist, genre, language}` (string, trimmed, non-empty, or `null`), `decade` (multiple of 10 or `null`), `missing` (boolean) |
| `lists` | object | id -> `{kind, name, items}`; `items`: song keys that are in `songs` |

```json
{
  "lists": {
    "L0001": {"items": ["Abba - Waterloo", "Nena - 99 Luftballons"], "kind": "evening", "name": "Friday"}
  },
  "next": 2,
  "schema": "usn.collections/0",
  "songs": {
    "Abba - Waterloo": {"artist": "ABBA", "decade": 1970, "genre": "Pop", "language": "English", "missing": false},
    "Nena - 99 Luftballons": {"artist": "Nena", "decade": 1980, "genre": null, "language": "German", "missing": true}
  }
}
```

| Example line | Meaning |
|---|---|
| `L0001` | the evening list "Friday": two songs in singing order |
| `Abba - Waterloo` | the key is the song folder name under the song folder |
| `"missing": true` | the folder of this song was not found by the last scan; it stays in the list |
| `next` | the next new list gets `L0002` |

## 9. party.json

The Party setup and the evening in progress (UID-S10, issue #830). Written by the game on every setup change in the mode Party and on every step of the evening; the `players.json` mode stays as it was. The rest of `players.json` (names, colours, avatars of the entrants) is read when an evening starts and copied into the evening.

| ID | Rule |
|---|---|
| CFG-40 | Format: object `{"version": 1, "config": {...}, "run": null or {...}}`. `config`: `selected` (bool, Party is the mode of "Wer singt?"), `kind` (`"players"`, `"teams"`), `type` (round type of every round: `"duell"`, `"staffel"`, `"medley"`, `"blind"`; absent = `duell`), `count` (2..4), `rounds` (3, 5 or 7), `source` (`{"kind": "evening"}`, `{"kind": "pick"}` or `{"kind": "collection", "collection": "<list id>"}`; a collection that no longer exists is replaced by `evening` when the setup opens). `run` (the evening): `kind`, `type` (as in `config`), `entrants` (2..4 of `name`, `colour`, `avatar` as in `players.json`), `rounds`, `source`, `seed` (decimal string, the random song choice), `phase` (`next`, `singing`, `standings`, `podium`), `used` (song keys sung; a Medley round adds up to four), `pushed` (how many of the last `used` belong to the round being sung, absent = 1), `done` (per finished round: `pair` of entrant indexes, `song`, `sung` of two `{points, line, streak}`). |
| CFG-41 | A start finds a round in `singing` announced again (its song is not counted); a `podium` or a finished evening in `next` shows the podium. |
| CFG-42 | Damaged or unusable file (not JSON, wrong `version`, a value out of range, an index outside the entrants, `done` longer than `rounds`): defaults, no evening, event `prefs.party-damaged`, the file is kept and never overwritten (CFG-04). |

```json
{
  "config": {"count": 2, "kind": "players", "rounds": 3, "selected": true, "source": {"kind": "evening"}, "type": "duell"},
  "run": null,
  "version": 1
}
```

| Example line | Meaning |
|---|---|
| `selected` | the setup opens in the mode Party |
| `count`, `rounds`, `type` | two entrants, three Duell rounds |
| `run` | no evening in progress |

## 10. song-keys.json

The key each song is sung in (#862, "Tonart"): the player picks it on the song list before the song starts (F10 or right stick down; left/right change it by one semitone). The song's `.txt` and folder are never changed.

| ID | Rule |
|---|---|
| CFG-50 | Format `{"schema": "usn.song-keys/0", "keys": {"<song key>": <semitones>}}`, semitones an integer -6..=6. Song key = library entry key as in CFG-31. A song without an entry is sung in its original key; key 0 is never stored (setting it removes the entry). Written atomically on every change; no file exists before the first non-zero key. |
| CFG-51 | Damaged or unusable file (not JSON, wrong `schema`, a key that is not an integer in -6..=6): no key is read, the file is kept byte-identical and never replaced, event `song-keys.damaged`; setting a key fails with `store-damaged`, songs play in their original key. A write that fails keeps the old key and raises `song-keys.write-failed`. |

```json
{"keys": {"Abba - Waterloo": -3, "Nena - 99 Luftballons": 2}, "schema": "usn.song-keys/0"}
```

| Example line | Meaning |
|---|---|
| `"Abba - Waterloo": -3` | sung three semitones lower: music, notes on the highway and the scored target pitches are all three semitones lower |

## 11. moods.json

The moods the player gave songs (#865), changed in the song list under Guide or F8 › "Stimmung dieses Songs". Songs without an entry show the moods the game detected (cached in `library-index/mood-features.json`, rebuilt when missing). The song folder is never changed.

| ID | Rule |
|---|---|
| CFG-865 | Format `{"version": 1, "songs": {"<song key>": ["<mood>", …]}}`: song key as in CFG-31, one or two different moods of `energetic`, `calm`, `romantic`, `rebellious`, `happy`. Unknown moods of an entry are ignored. Written atomically on every choice; "Automatisch erkennen" removes the entry. A file that is not JSON or has another `version` is never replaced: no choice is read, choosing fails with `mood-damaged`. |

