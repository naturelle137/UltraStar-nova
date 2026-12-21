---
id: ui-direction
title: UI direction Komet – look, motifs, player identity, views and release staging
status: draft
version: 0.3
date: 2026-12-10
depends_on: [ADR-0007, ADR-0015, ADR-0029, strategic-roadmap]
traces: [CEO-16, CEO-33, ML-C1, ML-C4, ML-C7, ML-C17, ML-C22, SR-R1, SR-R2, SR-R2a, SR-Z9, SR-Z10]
prefix: UID-
---

# UI direction Komet

SSOT for the look and the views of the product UI. Decision: ADR-0029. Release content (number of singers): ADR-0015. Colour and size values are [PROPOSAL] until checked on the reference display.

## 1. Look

| ID | Rule | Marker |
|---|---|---|
| UID-L1 | Background near-black `#070F14`; brand accent turquoise `#27E0DA` (assets/brand/README.md). Turquoise is the only accent of menus and chrome. | [DECISION ADR-0029] |
| UID-L2 | Motifs from the brand kit: comet tail (menu path, cover path), wave line (microphone level, start screen), four-point spark (focus, special notes), rounded equaliser blocks (spectrum). | [DECISION ADR-0029] |
| UID-L3 | Neon recipe for every coloured element: dark fill, outline in the element colour, outer glow in the same colour; lit parts run from the colour to a lighter tone of the same hue (never to white-pink or grey); trail and marker are white-hot inside the glow of the colour. | [DECISION ADR-0029] |
| UID-L4 | Typefaces: Exo 2 italic (titles, menu entries, numbers), Nunito (lyrics, text); both OFL-1.1, registered in docs/legal/third-party.md, files in product/godot/fonts/. | [PROPOSAL] |
| UID-L5 | Original design: no names, characters, art, sounds, screens or layouts of existing karaoke games. | [DECISION ADR-0029] |

## 2. Player identity

Marks per singer: colour, shape (bound to the colour) and, with several simultaneous singers, a fixed position (own track, or own tube within a shared note). Colour alone never carries meaning. A player chooses a colour (unique among the players), a name and one of eight original avatars (`product/godot/ui/avatars.gd`, CC BY-SA 4.0 like the brand kit); the default colour follows the player number. Turquoise stays the accent of menus and chrome (UID-L1).

| ID | Player (default) | Colour | Lighter tone | Shape | Marker |
|---|---|---|---|---|---|
| UID-C1 | 1 | neon turquoise `#27E0DA` | `#9DFFF9` | star | [PROPOSAL] |
| UID-C2 | 2 | neon red `#FF3D5A` | `#FF6B7F` | circle | [PROPOSAL] |
| UID-C3 | 3 | neon yellow `#FFE61A` | `#FFF27A` | diamond | [PROPOSAL] |
| UID-C4 | 4 | neon violet `#B86BFF` | `#D3A6FF` | triangle | [PROPOSAL] |

## 3. Screens

| ID | Screen | Content | Marker |
|---|---|---|---|
| UID-S1 | Start | Logo, wave line reacting to the microphone; a sung note or the confirm button starts. | [PROPOSAL] |
| UID-S2 | Menu | Entries along the comet tail, last sung song as video preview (until song video exists: the brand symbol in its light). Entries of capabilities that a release does not deliver are absent. | [PROPOSAL] |
| UID-S3 | Song selection | Covers on a comet path, preview video of the focused song behind a scrim (delivered, issue #614: it fades in over the blurred cover 1 s after the preview audio became audible; songs without a playable video keep the blurred cover). Grouping (delivered, WP-M5-04): the list can be grouped by artist, genre, language or decade; a header line above the list names the group of the focused song, its size and position (`Grouped by Genre – Pop (12) · group 2 of 14`), the page keys (LB RB, PgUp PgDn) jump to the first song of the previous or next group, songs without a value form the last group. The grouping is chosen in the first row of the filter choice (R3, F6; confirm takes the next one) or with F4; artist is a filter facet beside genre, edition, tag, language and decade. | [PROPOSAL] |
| UID-S4 | Play | Note tracks on top, large current line with syllable fill and the next line below, progress, score; avatar, shape and name of the singer, whose trace and score use the singer colour (the result card too). The score sits in the right half and never covers the song info (title, artist) in the left half. No screen shows a scoring-rules id or version; it lives in the data only (ADR-0034). | [PROPOSAL] |
| UID-S5 | Who sings | Between menu and song selection, from the MVP: mode `Players` (default) or `Open Mic`, remembered (CFG players.json). Players: 1–4 with name (character wheel; empty = "Player N"), colour with shape, avatar; one confirm continues. With two or more players and a split stereo microphone two sing each song at once (duet, CEO request 2026-12-16): each has an own star and points on the play screen and the result screen; each hears the microphone channel the Audio settings assign to them (`audio.mic_left`/`audio.mic_right`, UltraStar Deluxe style split of a stereo microphone such as the SingStar USB adapter). Without a split (or on a mono microphone) players take turns one by one; with a split and three or four players pairs take turns; the song selection shows who is next and passes the turn (L3), reopens the setup (left trigger), and a finished song preselects the next pair. Both sing the chosen voice of a duet song. Highscores take each player's name. Open Mic: no players; the name is entered after a top-list score, left empty it stores "Open Mic". | [PROPOSAL] |
| UID-S6 | View settings | Track layout, video placement, theme; shows only delivered options. | [DECISION ADR-0029]; layout [PROPOSAL] |
| UID-S7 | Settings | Topics left (General, Songs, Audio, Playback, Display, Back), the rows of the lit topic on a glass panel to its right, one screen, no sub-pages. Focus on the topics: rows dimmed (preview); right or confirm moves the focus into the column, where left/right/confirm change the value; cancel (or left on a row without a value) returns to the topics, cancel there to the menu. Topic and row are core state (`SETTINGS_TOPICS`); the calibration returns to Audio › input delay. Long values are ellipsised. The main menu is unchanged. | [PROPOSAL] (mockup approved by the CEO, issue #628) |
| UID-S8 | Collections (panel of the song list) | Opened from the song list by the Guide button or F8, in the place of the list, beside the filter panel of UID-S3 (R3, F6). Level 1: the collections with their song count, `New collection`, and `Show all songs` while one is shown. Level 2 per collection: show only it, add or remove the focused song, the songs in it, rename, delete. A member whose song is not in the library is listed as unavailable (struck ring, as a song that cannot be sung) and is not a row of the list; the active-filter line names the collection and the number of unavailable members. Songs in a collection carry the chip `Collection: <name>` (two shown, the rest counted). Names are typed on the character wheel of the player screen (20 characters); delete asks first with the cursor on `Keep it`. A collection is one more filter beside search, sort and the facets; `clear all` of the filter panel ends it too. Operable by directions, confirm and cancel alone (UID-F6, KPI-08 flow `collections`); every box through `ui/komet.gd`, fit probe at 1280x800 and 1920x1080 in German and English (`product/tests/test_collection_panel.py`). The panel is `product/godot/ui/collection_panel.gd`; the lists live in the core (`collections.json`, CFG-30..35). | [PROPOSAL] (owner acceptance OA-16) |
| UID-S9 | Singing evening (last entry of the collection panel, result screen) | The second kind of list (ML-C8, FLD-36): the evening is one ordered queue, `Singing evening (n)` is the last entry of UID-S8's first level. Level: `Add the focused song` (at the end), `Sing the evening` (from its first song that can be sung), `Clear the evening` (asks first, cursor on `Keep it`), then the queue as `1. Artist – Title` in singing order; an entry whose file is gone or that cannot be sung shows `(unavailable)` or `(cannot be sung)`. An entry opens `Move up`, `Move down`, `Sing from here`, `Remove from the evening`; a move keeps the cursor so that it repeats. The offer exists only for a song started from the evening: its result screen lists `Next song 2/3: Artist – Title` (confirm sings it; the singer's turn passes as after any song) and `Back` (cancel too: back to the song list, evening ended); entries passed over (file gone, cannot be sung or load fails) are named in a notice under the list (`Skipped: Artist – Title (file missing)`); at the end of the list the notice says `That was the last song of the evening` and `Back` is the only item. Highscores, player turns and the result screen are those of a song chosen from the list. Operable by directions, confirm and cancel alone (UID-F6, KPI-08 flow `evening`); fit probe at 1280x800 and 1920x1080 in German and English (`product/tests/test_evening.py`). The evening is the first `evening` list of `collections.json`, created with the first song added; panel `product/godot/ui/collection_panel.gd`, result `product/godot/main.gd`, flow in `usn-core` `App::evening`. | [PROPOSAL] (owner acceptance OA-16) |

## 4. Views and release staging

| ID | View option | Values | Release | Marker |
|---|---|---|---|---|
| UID-V1 | Video placement | full screen behind the tracks (default), own frame, none (spectrum) | from MVP where a song has a video; formats per DR-EX05 | placement choice [DECISION ADR-0029]; staging [PROPOSAL]. Delivered on the play screen (PFS-42): Settings › Display › Video, "full screen" / "in frame" (a 16:9 frame in the middle of the screen, half its width, behind the note lane) / "off" (no decoding, the play screen's own background); stored as `video` in `display.json`; songs without a video keep their background in every placement |
| UID-V2 | Solo | one track | MVP (SR-R1) | [DECISION ADR-0015] |
| UID-V3 | Separate tracks | one track per singer, ≥ 2 singers; stacked (default) or grid with four | first regular release (SR-R2 / SR-R2a) | separate tracks, ≥ 2 singers [DECISION ADR-0015]; 3–4 singers and grid [PROPOSAL] |
| UID-V4 | Shared tracks | 2 singers on one track; 4 singers on one track or on two tracks of two | later (SR-Z9) | [DECISION ADR-0015] |
| UID-V5 | Shared-note rendering | one note outline with one tube per singer; hit lights the own tube, a miss leaves the note as a line in the own colour, silence parks the marker | later (SR-Z9) | [PROPOSAL] |
| UID-V6 | Hi-Fi theme | Komet style with spectrum, VU meter per singer, LED notes, dial menu, turntable selection; never the default | later (SR-Z10) | [DECISION ADR-0029] |

## 5. Constraints

| ID | Rule | Marker |
|---|---|---|
| UID-F1 | Presentation takes a list of singers and a track assignment as data from the first play screen on; a duet (UID-S5) adds the second singer's pitch and points from a second capture lane (one device, channels split per player) with its own pitch and scoring stream. | [DERIVED ADR-0015] |
| UID-F2 | Glow has a reduced level that keeps outline, fill and shape. The level is chosen from frame-time evidence on the reference class, never by dropping notes or lyrics. Default: full glow, render scale 100 % ([frame-cost-rcsim](../evidence/reports/frame-cost-rcsim.md): GPU time fits; late frames 0.19 % in RC-SIM, within the 0.30 % tolerance of that report; every other setting is within it too). | [PROPOSAL] |
| UID-F3 | Lyrics and notes stay legible over any video: the full-screen play video is dimmed to 46 % behind the scrim, with a further band over the lyrics strip (50 %) and over the title and score strip (40 %); the scrim is fixed, a player who finds a video too busy turns it off (UID-V1). Screenshots on bright videos: [docs/pr-artifacts/821-play-video](../pr-artifacts/821-play-video). Couch-distance legibility of four tracks is unproven and needs an owner check before 3–4 singers are credited. | [PROPOSAL] |
| UID-F4 | Effects never drive timing: drawing follows the audio clock; the play video is shown at `#VIDEOGAP` + song clock and never moves it. | [PROPOSAL] basis ML-C1, TL-K7 |
| UID-F5 | Resolution: every screen is laid out in a 1920x1080 design space (wider or taller windows extend it) and drawn at the native window resolution, sharp up to 2160p. Render scale setting (stored in `display.json` beside the settings): 100 % native; FSR 1.0 (EASU + RCAS) at 77/67/59/50 % (ultra quality, quality, balanced, performance) for weak GPUs. Glow level (UID-F2) is a setting of its own. A UI/font scale of 100–200 % is a separate, optional setting (CEO 2026-12: meant for small text at 2160p; unnecessary while every screen is legible at 2160p); resolution settings are not urgent. | [PROPOSAL] |
| UID-F6 | Every screen draws its fonts, boxes, glow and sparks through `ui/komet.gd`; no screen uses the engine fallback font. A merge conflict in a screen script keeps the Komet side and ports the functional change into it (example: the older rule-version highscore lists of #539). `test_komet.py::test_screens_draw_only_through_komet` enforces it. | [DECISION] |
