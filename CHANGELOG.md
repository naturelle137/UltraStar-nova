<!--
SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
SPDX-License-Identifier: CC-BY-SA-4.0
-->

# Changelog

All notable changes per release. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions 0.MINOR.PATCH ([SR-R4..SR-R6](docs/strategy/strategic-roadmap.md)): minor for new features, patch for fixes, no release candidates from v0.1.0 on, v0.9.0 is feature complete, nothing from 1.0.0 without CEO approval. A tag `v<version>` needs a section `## [<version>]` here; the workflow "Artefact" publishes it as the GitHub release notes (no author credits). New entries are files in [changelog.d/](changelog.d/README.md); `scripts/changelog-release.py` moves them here at a release.

## [Unreleased]

## [0.1.0-rc.5] - 2026-12-26

Pre-release: fifth release candidate of the classic-play MVP (milestone M3), published before the owner acceptance on the reference NUC. Not v0.1.0; measured on the development PC in the NUC simulation profile only.

### Added
- Two separate microphones are two singers. Settings › Audio gives each of the two a microphone (a device, or one channel of a stereo device) with a live level bar and the name; "Ins Mikrofon singen" assigns them by voice. Each has its own input delay, and unplugging one pauses and names whose it is.

### Changed
- Settings › Audio: the row "Stereo microphone" is gone. Each of the two singers has a row of their own, where a channel of a stereo microphone is picked too; what you had set before still applies.

### Fixed
- Party mode: a round with the singing evening list or a collection starts right from the main menu again. The game loads the song library first and says so; before, it reported that the source had no playable song. After a sung round, cancel in "Wer singt?" leads back to the main menu, not to the song list.
- The "Tonart" picker, the choice before singing a song that is not prepared yet and the song list's other dialogs and panels no longer overlap the search field.
- Two singers at once: the second singer's points are grouped like the first's, and the result shows one row per singer, so both names can be read.

## [0.1.0-rc.4] - 2026-12-24

Pre-release: fourth release candidate of the classic-play MVP (milestone M3), published before the owner acceptance on the reference NUC. Not v0.1.0; measured on the development PC in the NUC simulation profile only.

### Added
- "Tonart" −6 … +6 before a song starts: F10 or right stick down in the song list opens it for the focused song, left/right change it by one semitone. Music, notes and scoring move together, the key shows beside the title while you sing and is remembered for that song. Song files are never changed. A song in another key takes a few seconds longer to load; medley rounds play in the original key.
- Song list: the focused song shows a facts line under title and artist (duet badge, length, decade, language, record holder, when it was last sung; missing values are left out). "Überrasch mich" (F9 or right stick up) focuses a random song of the current filter and search that was not sung in the last 2 hours.
- Every song can be found by genre: a song without a genre takes the most common genre of the same artist's other songs in the library, and, only if you said yes to the online question (now also naming MusicBrainz, artist name only), the genre MusicBrainz lists for the artist. The song list and the genre filter mark derived genres; song files are never changed.
- Settings › Songs shows how many songs have their vocals separated ("Gesang getrennt: N von M Songs") and how much space that takes.

### Changed
- Every song starts at once, also the first time: the game no longer makes you wait while it separates the vocals. It does that in the background while no song loads or plays, starting with your evening list and the focused song. Until a song is separated it plays from its own audio, and the vocals control says that it follows later.
- Separated vocals and instrumentals made in the background take much less disk space. With a storage budget set, those of songs on the evening list and of the songs played last are removed last; the "Free space" dialog names what goes.
- Preparing a song with online lyrics on finds the text at LRCLIB more often, also when title or artist in the file carry extras such as "(Album Version)" or "feat.".

## [0.1.0-rc.3] - 2026-12-23

Pre-release: third release candidate of the classic-play MVP (milestone M3), published before the owner acceptance on the reference NUC. Not v0.1.0; measured on the development PC in the NUC simulation profile only.

### Added
- Song wishes from phones: Settings › General › "Songwünsche per Handy" (off by default). When on, the song list shows a short address; a phone on the same Wi-Fi opens it, searches the library with covers and puts songs on the evening list, which the TV shows at once with a note. The game starts a small helper program for this (`usn-wishd`); it listens only on your home network, needs the secret in the address (new every time), and is closed when the setting is off.
- Song wishes: the TV shows the address as a QR code (song list and evening panel) that a phone camera opens, and the phone page lists what is sung now and next ("Jetzt dran", "Als Nächstes"), marking songs that are not prepared yet.
- Party mode: "Wer singt?" offers Party next to Players and Open Mic. A group sets up 2–4 teams or players and 3, 5 or 7 rounds; every round is a Duell in which two sing the same song at once on the split microphone (a silent or missing channel scores nothing) and the higher score wins. The songs come from the singing evening list, at random from a collection or picked in the song list. After every round a points table shows the round winner, at the end a podium with the evening's best line and longest note streak. The evening survives a restart and stays apart from the highscores.
- Party round types: besides the Duell an evening can be sung as Staffel (the song is split into parts, the microphone passes at line breaks with an on-screen cue and a count-down, each side's parts sum up), Medley (30–45 s excerpts of four songs back to back: the medley tags where a song has them, else the longest repeated block of lines, else 40 s from the first repeat) or Blind (the lyrics fade out after the first line of each part). The round type is chosen in the Party setup, standings and podium work as for the Duell. The Party setup rows now show and change the difficulty of each entrant, which applies to every round type.
- With online lookup on and a USDB account stored, a plain audio or video file gets a matching USDB chart searched and fitted to your own audio (offset and tempo), like a hand-made chart beside it; a chart that does not fit your audio is not used.

### Fixed
- Plain audio and video files without an UltraStar `.txt` show a clean title and artist in the song list (file-name clutter such as underscores and upload tags is gone), and the sung line no longer shows a `~` for held syllables.

## [0.1.0-rc.2] - 2026-12-22

Pre-release: second release candidate of the classic-play MVP (milestone M3), published before the owner acceptance on the reference NUC. Not v0.1.0; measured on the development PC in the NUC simulation profile only.

### Added
- The song's music video plays full screen behind the notes and lyrics, in step with the song, with a dark veil for readability and a setting for its placement; a prepared song made from a video file keeps its video, and a video the game cannot decode falls back step by step instead of a black screen.
- Online lyrics are asked once when a song folder is set up, and the song list shows where each song's lyrics came from.
- Collections and singing-evening lists in the song list, operable by controller, with an offer of the next song of the evening.
- The song list can be grouped by artist, genre, language and decade; filter by artist.
- Prepared songs are first-class entries of the song list, marked with their scoring mode; a prepared song can be exported as a classic `.txt` to correct it and imported again as a classic song; old prepared songs are evicted from the cache.
- Difficulty per player changes the pitch tolerance and is shown in the result and the highscores.
- English interface: every screen fits and reads in German and English.
- Preparation without a lyrics source recognises the words offline with a larger speech model (Whisper medium).
- An unprepared song without its own line times gets synced lyrics from LRCLIB while you confirm (only with online lyrics allowed): a short lookup, 4 s at most, then the song starts with the lines or without text; heavy preparation still waits until the song ends.
- A song that is not prepared yet can be sung at once: the song list offers "Jetzt singen (ohne Wertung)" or "Aufbereiten". Singing starts with the original audio and the lyrics line by line when the file has line times (embedded `SYLT` tag or a sidecar `.lrc`), otherwise with the hint that the text follows; there are no notes and no score. The song is prepared when it has ended, so the next play is scored.
- DS-REC-I: owner takes can be recorded in the game window (`usn-dsreci session --gui`) with lyrics and note lanes shown; the game writes the dry microphone take (`--usn-record-wav`).
- GitHub releases: a `v*` tag publishes the installable artefact with these notes.
- Pre-releases: a tag such as `v0.1.0-rc.1` is published as a GitHub pre-release.
- Player voice: two opt-in settings for less delay, as environment variables: `USN_VOICE_LATENCY=short` (about 10 ms less for higher voices) and `USN_AUDIO_BUFFER=128`.
- Player voice: your own voice through the speakers, pulled onto the song's notes and polished (noise gate, eight sound presets, feedback damping); Page Up/Down while singing fades the original vocals out and your voice in, Home/End switches the sound. Scoring still uses the unprocessed microphone.
- Duet: with two players and a split stereo microphone both sing at once, each with an own star, live points, result and highscore entry, and each with an own player voice through the speakers. Three or four players take turns in pairs; without a split players take turns as before.
- Stereo microphones such as the SingStar USB adapter: Settings › Audio › Stereo microphone gives the left and the right channel to player 1 and 2 or the other way round (as in UltraStar Deluxe).
- Microphone sensitivity (Settings › Audio, and Insert/Delete while singing): sound below the level, such as the room or the other singer's microphone, no longer scores. New default "Automatic": the level follows the noise in the room, so a singer farther from the microphone still counts.
- Singing with loudspeakers: the song that comes out of the speakers, including the original vocals, no longer scores.
- A hand-made chart saved beside a plain audio or video file (for example a USDB `.txt`) is checked against the file's own audio when the file is prepared: a chart that fits is refitted to it (offset and tempo) and played as a classic song labelled "Handgemachter Chart", scored in full note mode; a chart of another song or version is ignored and the song is generated as before.
- Songs with their own UltraStar `.txt` and no stems are separated into instrumental and vocals when started (progress shown in the song list), so the player voice can fade the original vocals out; the stems are kept in the game's store, never in the song folder, and a song still plays from its audio file when separation is unavailable or fails.
- Settings: "Own voice" and "Voice sound" (what a song starts with; the live slider and Home/End now save them) and "Output offset" (0–500 ms for a Bluetooth speaker or headphone that plays late: notes and scoring move with it).
- Player voice: the presence level and the "Tina match" sound follow the song's own vocal stem; a held high female vowel no longer counts as feedback.
- Microphone restoration: the harsh crackle of a microphone that overloads when you sing loud or close (such as the SingStar microphones) is repaired before your voice reaches the speakers; "p"/"b" pops and handling thumps are cut, the boomy bass of singing right at the microphone is reduced and breaths are turned down. Scoring gets the same overload repair and ignores rumble below the singing range; it still measures only what you sing.
- Microphone test kit (`usn-miclab`): a live tuner that shows whether you hit and hold a note, a guided recording series for comparing microphones (distance, loudness, pops, breath, handling, latency) and a report.

### Changed
- Shorter audio buffers (256 frames) and notes and lyrics shown when they are audible: the reported output latency is taken into account.

### Fixed
- The preparation worker no longer stalls the game: no fork at its start, no huge pages, one CPU while a song plays, background decoding at lowest priority.
- No dropouts at the start of an audio stream.
- Clipped microphone peaks longer than a few milliseconds are repaired too.
- A song sung into a microphone starts once the microphone stream runs steadily (at most half a second of silence before it): opening it could disturb the audio in the first moment of the song.

## [0.1.0-rc.1] - 2026-12-14

Pre-release: release candidate of the classic-play MVP (milestone M3), published before the owner acceptance on the reference NUC. Not v0.1.0; it is measured on the development PC in the NUC simulation profile only, not on real NUC hardware, with no real microphone and no device latency.

### Added
- Classic karaoke play from UltraStar `.txt` songs: playback in sync with the song clock, live pitch scoring from the microphone, result screen and tamper-evident highscores that name their scoring rule version.
- Players: player setup before song selection, turns and Open Mic.
- Song list: search, filters by genre, edition, tag, language and decade, local cover fallback (including an embedded picture), UltraStar 1.1.0 tags, video files (mp4/m4v/mov) as song input, and a video preview background in song selection; the preview starts at the song's UltraStar Deluxe start point.
- Song preparation from a bare audio or video file: a playable, scored song with recognised words and singable pitches, a background queue that resumes after a restart, a mono-source mark, and the prepared UltraStar `.txt` written into the song folder. Instrumental and vocals stems are kept; a song vocals level can be set while playing.
- Lyrics from LRCLIB aligned to the audio (online lyrics switch in Settings, off by default) and, as the last online source, USDB with your own account (account entry in Settings, stored in the Secret Service).
- Settings grouped by topic with a fold-out column, including difficulty and song-folder writes.
- Komet look for all screens, render scale with FSR 1.0, live score on the play screen.
- Complete operation by controller alone; German interface.
- Installable release artefact: one tarball with the game, the preparation worker, the recognition models, NOTICES and SBOM (FFmpeg and dav1d included), an install script, a desktop entry and an install guide.

### Changed
- Prepared songs keep only notes with lead-voice evidence, with word timing as evidence also for songs that have lyrics.
- The scoring-rules id and version are no longer shown in the interface.
- The play screen keeps its frame cost within tolerance; the live score runs off the frame thread.

### Fixed
- The song starts after a short silent lead-in, with warmed-up memory and audio path, so no first frame is lost.
- Realtime audio threads keep the stream free of dropouts under host load; a repeated capture timestamp at stream start no longer drops samples.
- A missing recognition model is named; a failing GDExtension gives a clear message and exit code 1; the build refuses hosts older than glibc 2.39 readably.
- A cancelled preparation keeps its state; damaged cache entries and worker failure reasons are reported; worker output is validated before it is published.
- Installing twice within the same second works; failed account removal is reported; the result screen keeps the score below its caption.

### Known limits
- ML-P2 is not reached: the owner acceptance on the real NUC is outstanding.
- Lead and backing voices of live recordings are not separated; crowd noise in live recordings can show up in prepared songs.
