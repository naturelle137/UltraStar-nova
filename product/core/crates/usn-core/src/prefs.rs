// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Persistent preferences of the app shell (DR-SUB09, DR-IF10): locale and song folder survive a
//! restart. Locale is the `language` key of the settings store (`settings.json`, atomic writes,
//! damaged files kept); the song folder lives in `song-folder.json` next to it with the same
//! rules, the chosen audio devices in `audio-devices.json` and the display options (render scale,
//! glow level; UID-F2, UID-F5) in `display.json`. The directory comes from the platform layer; callers and tests pass their own.
//! Everything here runs on the main thread, never on the audio thread. A failing disk never
//! panics and never blocks the app: the in-memory value stays in effect.

use std::fs;
use std::path::{Path, PathBuf};

use crate::devices::{Device, Kind};
use crate::players::{Player, Roster, AVATARS, COLOURS};
use usn_settings::json::{self, Json};
use usn_settings::{commit, SaveCode, SettingsStore};

pub const SETTINGS_FILE: &str = "settings.json";
pub const FOLDER_FILE: &str = "song-folder.json";
pub const DEVICES_FILE: &str = "audio-devices.json";
pub const DISPLAY_FILE: &str = "display.json";
pub const PLAYERS_FILE: &str = "players.json";
const PLAYERS_VERSION: &str = "1";
const DISPLAY_VERSION: &str = "1";
const FOLDER_VERSION: &str = "1";
const DEVICES_VERSION: &str = "1";
const MAX_DEVICE_CHARS: usize = 256;
const MAX_FOLDER_CHARS: usize = 4096;

/// A song folder is an absolute path without control characters. Existence is not required
/// (removable media); the library scan reports a missing folder.
pub fn valid_folder(p: &str) -> bool {
    !p.is_empty()
        && p.chars().count() <= MAX_FOLDER_CHARS
        && Path::new(p).is_absolute()
        && !p.chars().any(|c| (c as u32) < 32 || c as u32 == 127)
}

/// Render scale steps in % in the order the settings entry cycles through them (UID-F5): native,
/// then the FSR 1.0 modes (ultra quality, quality, balanced, performance) for weak GPUs.
pub const RENDER_SCALES: [u16; 5] = [100, 77, 67, 59, 50];

/// Where a song's video plays on the play screen (UID-V1).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum VideoPlacement {
    /// Full screen behind notes and lyrics.
    #[default]
    Full,
    /// In a frame beside the highway.
    Frame,
    /// No video.
    Off,
}

impl VideoPlacement {
    pub fn id(self) -> &'static str {
        match self {
            Self::Full => "full",
            Self::Frame => "frame",
            Self::Off => "off",
        }
    }

    fn from_id(s: &str) -> Option<Self> {
        [Self::Full, Self::Frame, Self::Off].into_iter().find(|p| p.id() == s)
    }

    /// The next placement in the settings cycle (full, frame, off); `back` goes the other way.
    pub fn step(self, back: bool) -> Self {
        match (self, back) {
            (Self::Full, false) | (Self::Off, true) => Self::Frame,
            (Self::Frame, false) | (Self::Full, true) => Self::Off,
            (Self::Off, false) | (Self::Frame, true) => Self::Full,
        }
    }
}

/// Display options of the scene (UID-F2, UID-F5, UID-V1).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Display {
    /// Share of the window resolution the UI is rendered at, in % (one of [`RENDER_SCALES`]).
    pub render_scale: u16,
    /// Reduced glow (UID-F2) instead of the full one.
    pub glow_reduced: bool,
    /// Placement of the song video on the play screen (UID-V1).
    pub video: VideoPlacement,
}

impl Default for Display {
    fn default() -> Self {
        Self { render_scale: 100, glow_reduced: false, video: VideoPlacement::Full }
    }
}

impl Display {
    /// The next render scale step after the current one.
    pub fn next_scale(self) -> u16 {
        let i = RENDER_SCALES.iter().position(|s| *s == self.render_scale).unwrap_or(0);
        RENDER_SCALES[(i + 1) % RENDER_SCALES.len()]
    }

    /// The render scale step before the current one.
    pub fn prev_scale(self) -> u16 {
        let i = RENDER_SCALES.iter().position(|s| *s == self.render_scale).unwrap_or(0);
        RENDER_SCALES[(i + RENDER_SCALES.len() - 1) % RENDER_SCALES.len()]
    }
}

/// `{"version":1,"render_scale":100,"glow":"full"|"reduced","video":"full"|"frame"|"off"}` (`video` may be absent); none when anything is off.
fn parse_display(text: &str) -> Option<Display> {
    let rec = json::parse(text).ok()?;
    if !matches!(rec.get("version"), Some(Json::Int(v)) if v == DISPLAY_VERSION) {
        return None;
    }
    let scale = match rec.get("render_scale") {
        Some(Json::Int(v)) => v.parse::<u16>().ok().filter(|s| RENDER_SCALES.contains(s))?,
        _ => return None,
    };
    let glow_reduced = match rec.get("glow") {
        Some(Json::Str(g)) if g == "full" => false,
        Some(Json::Str(g)) if g == "reduced" => true,
        _ => return None,
    };
    // absent in files written before the setting existed: the default
    let video = match rec.get("video") {
        None => VideoPlacement::Full,
        Some(Json::Str(v)) => VideoPlacement::from_id(v)?,
        _ => return None,
    };
    Some(Display { render_scale: scale, glow_reduced, video })
}

fn valid_text(s: &str) -> bool {
    !s.is_empty() && s.chars().count() <= MAX_DEVICE_CHARS && !s.chars().any(|c| (c as u32) < 32 || c as u32 == 127)
}

/// What `audio-devices.json` holds.
#[derive(Debug, Clone, Default, PartialEq)]
struct DeviceFile {
    /// Input and output (index: [`Kind`]); `input` is the first singer's microphone.
    devices: [Option<Device>; 2],
    /// The second singer's own device.
    second: Option<Device>,
    /// Channel of each singer's device (0 = whole, 1 left, 2 right).
    channels: [u8; 2],
    /// Input delay in ms of the calibrated microphones other than the last one, by their label.
    delays: Vec<(String, f64)>,
}

/// `{"version":1,"input":{"id","name"}|null,"output":...,"input2"?:{..}|null,"channels"?:[c,c],
/// "delays"?:{label:ms}}`; none when anything is off.
fn parse_devices(text: &str) -> Option<DeviceFile> {
    let rec = json::parse(text).ok()?;
    if !matches!(rec.get("version"), Some(Json::Int(v)) if v == DEVICES_VERSION) {
        return None;
    }
    let device = |v: &Json| -> Option<Option<Device>> {
        if *v == Json::Null {
            return Some(None);
        }
        match (v.get("id"), v.get("name")) {
            (Some(Json::Str(id)), Some(Json::Str(name))) if valid_text(id) && valid_text(name) => {
                Some(Some(Device { id: id.clone(), name: name.clone() }))
            }
            _ => None,
        }
    };
    let mut out = DeviceFile::default();
    for kind in Kind::ALL {
        out.devices[kind as usize] = device(rec.get(kind.id())?)?;
    }
    if let Some(v) = rec.get("input2") {
        out.second = device(v)?;
    }
    match rec.get("channels") {
        None => {}
        Some(Json::Arr(a)) if a.len() == 2 => {
            for (c, v) in out.channels.iter_mut().zip(a) {
                *c = match v {
                    Json::Int(i) => i.parse::<u8>().ok().filter(|i| *i <= 2)?,
                    _ => return None,
                };
            }
        }
        _ => return None,
    }
    match rec.get("delays") {
        None => {}
        Some(Json::Obj(o)) => {
            for (label, v) in o {
                let ms = v.as_f64().filter(|ms| ms.is_finite() && (-1000.0..=1000.0).contains(ms))?;
                out.delays.push((label.clone(), ms));
            }
        }
        _ => return None,
    }
    Some(out)
}

/// `{"version":1,"mode":"players"|"open-mic","players":[{"name","colour","avatar"}]}` with 1..4
/// players and no shared colour; none when anything is off.
fn parse_players(text: &str) -> Option<Roster> {
    let rec = json::parse(text).ok()?;
    if !matches!(rec.get("version"), Some(Json::Int(v)) if v == PLAYERS_VERSION) {
        return None;
    }
    let open_mic = match rec.get("mode") {
        Some(Json::Str(m)) if m == "players" => false,
        Some(Json::Str(m)) if m == "open-mic" => true,
        _ => return None,
    };
    let Some(Json::Arr(list)) = rec.get("players") else { return None };
    let players = list
        .iter()
        .map(|p| match (p.get("name"), p.get("colour"), p.get("avatar")) {
            (Some(Json::Str(name)), Some(Json::Str(colour)), Some(Json::Str(avatar))) if !name.chars().any(char::is_control) => Some(Player {
                name: name.clone(),
                colour: COLOURS.iter().position(|c| c == colour)?,
                avatar: AVATARS.iter().position(|a| a == avatar)?,
            }),
            _ => None,
        })
        .collect::<Option<Vec<_>>>()?;
    Roster::new(open_mic, players)
}

pub struct Prefs {
    dir: PathBuf,
    store: SettingsStore,
    folder: Option<String>,
    /// The folder file exists but cannot be used: it is kept and never overwritten.
    folder_preserved: bool,
    /// Chosen devices and what belongs to each microphone; none follows the system default.
    devices: DeviceFile,
    devices_preserved: bool,
    display: Display,
    display_preserved: bool,
    players: Roster,
    players_preserved: bool,
    /// The party evening and its setup (`party.json`, [`crate::party`]); none when never stored.
    party: Option<String>,
    party_preserved: bool,
    /// Event ids (`prefs.*`) raised while loading or saving, drained by the host.
    pub events: Vec<String>,
}

impl Prefs {
    /// Load from `dir`. Missing files give defaults; damaged files give defaults plus an event
    /// and stay untouched.
    pub fn open(dir: &Path) -> Prefs {
        let store = SettingsStore::load(&dir.join(SETTINGS_FILE));
        let mut events = Vec::new();
        if store.reasons.iter().any(|(_, r)| r != "DEVICE_MISMATCH") {
            events.push("prefs.settings-damaged".to_string());
        }
        let (folder, folder_preserved) = match fs::read(dir.join(FOLDER_FILE)) {
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => (None, false),
            Err(_) => (None, true),
            Ok(b) => match String::from_utf8(b).ok().and_then(|t| json::parse(&t).ok()) {
                Some(rec)
                    if matches!(rec.get("version"), Some(Json::Int(v)) if v == FOLDER_VERSION) =>
                {
                    match rec.get("folder") {
                        Some(Json::Null) => (None, false),
                        Some(Json::Str(s)) if valid_folder(s) => (Some(s.clone()), false),
                        _ => (None, true),
                    }
                }
                _ => (None, true),
            },
        };
        if folder_preserved {
            events.push("prefs.folder-damaged".to_string());
        }
        let (devices, devices_preserved) = match fs::read(dir.join(DEVICES_FILE)) {
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => Default::default(),
            Err(_) => (Default::default(), true),
            Ok(b) => match String::from_utf8(b).ok().and_then(|t| parse_devices(&t)) {
                Some(d) => (d, false),
                None => (Default::default(), true),
            },
        };
        if devices_preserved {
            events.push("prefs.devices-damaged".to_string());
        }
        let (display, display_preserved) = match fs::read(dir.join(DISPLAY_FILE)) {
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => (Display::default(), false),
            Err(_) => (Display::default(), true),
            Ok(b) => match String::from_utf8(b).ok().and_then(|t| parse_display(&t)) {
                Some(d) => (d, false),
                None => (Display::default(), true),
            },
        };
        if display_preserved {
            events.push("prefs.display-damaged".to_string());
        }
        let (players, players_preserved) = match fs::read(dir.join(PLAYERS_FILE)) {
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => (Roster::default(), false),
            Err(_) => (Roster::default(), true),
            Ok(b) => match String::from_utf8(b).ok().and_then(|t| parse_players(&t)) {
                Some(r) => (r, false),
                None => (Roster::default(), true),
            },
        };
        if players_preserved {
            events.push("prefs.players-damaged".to_string());
        }
        let (party, party_preserved) = match fs::read(dir.join(crate::party::FILE)) {
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => (None, false),
            Err(_) => (None, true),
            Ok(b) => match String::from_utf8(b).ok().filter(|t| crate::party::load(t).is_some()) {
                Some(t) => (Some(t), false),
                None => (None, true),
            },
        };
        if party_preserved {
            events.push("prefs.party-damaged".to_string());
        }
        Prefs {
            dir: dir.to_path_buf(),
            store,
            folder,
            folder_preserved,
            devices,
            devices_preserved,
            display,
            display_preserved,
            players,
            players_preserved,
            party,
            party_preserved,
            events,
        }
    }

    /// The stored party evening and setup; none when nothing valid is stored.
    pub fn party(&self) -> Option<&str> {
        self.party.as_deref()
    }

    /// Persist the party evening and setup if it differs. Returns false when the stored file is
    /// damaged (kept) or the write failed; the app keeps using it in memory.
    pub fn set_party(&mut self, text: &str) -> bool {
        if self.party.as_deref() == Some(text) {
            return true;
        }
        if self.party_preserved {
            self.events.push("prefs.party-source-preserved".into());
            return false;
        }
        if commit(&self.dir.join(crate::party::FILE), text).is_err() {
            self.events.push("prefs.party-write-failed".into());
            return false;
        }
        self.party = Some(text.to_string());
        true
    }

    /// Stored locale; the default when nothing valid is stored.
    pub fn locale(&self) -> &str {
        match self.store.values.iter().find(|(k, _)| k == "language") {
            Some((_, Json::Str(s))) => s,
            _ => "de",
        }
    }

    /// `general.song_wishes`: the LAN helper of the song wishes runs (#833); off unless the file says true.
    pub fn song_wishes(&self) -> bool {
        matches!(self.store.values.iter().find(|(k, _)| k == usn_settings::SONG_WISHES), Some((_, Json::Bool(true))))
    }

    /// `library.write_song_files`: a prepared song's `.txt` also goes into its song folder (PFS-45).
    pub fn write_song_files(&self) -> bool {
        !matches!(self.store.values.iter().find(|(k, _)| k == usn_settings::WRITE_SONG_FILES), Some((_, Json::Bool(false))))
    }

    /// `library.online_lyrics`: the worker may look lyrics up at LRCLIB (#612); only after the
    /// player said yes (PFS-53).
    pub fn online_lyrics(&self) -> bool {
        matches!(self.store.values.iter().find(|(k, _)| k == usn_settings::ONLINE_LYRICS), Some((_, Json::Bool(true))))
    }

    /// `library.online_lyrics` holds an answer (`true`/`false`); `null` or absent: not asked yet.
    pub fn online_lyrics_asked(&self) -> bool {
        matches!(self.store.values.iter().find(|(k, _)| k == usn_settings::ONLINE_LYRICS), Some((_, Json::Bool(_))))
    }

    /// `library.online_genre` (PFS-59): the genre lookup may ask musicbrainz.org; only after a yes
    /// to a question that named it.
    pub fn online_genre(&self) -> bool {
        matches!(self.store.values.iter().find(|(k, _)| k == usn_settings::ONLINE_GENRE), Some((_, Json::Bool(true))))
    }

    /// `library.online_genre` holds an answer; `null` or absent: not asked yet.
    pub fn online_genre_asked(&self) -> bool {
        matches!(self.store.values.iter().find(|(k, _)| k == usn_settings::ONLINE_GENRE), Some((_, Json::Bool(_))))
    }

    /// Persist `library.online_genre` if it differs from the stored one.
    pub fn set_online_genre(&mut self, on: bool) -> SaveCode {
        if self.online_genre_asked() && self.online_genre() == on && self.store.reasons.is_empty() {
            return SaveCode::Ok;
        }
        self.set_key(usn_settings::ONLINE_GENRE, Json::Bool(on), "online-genre")
    }

    /// `library.storage_budget` (DR-HW08): bytes the prepared songs may use; none (default) means no
    /// eviction.
    pub fn storage_budget(&self) -> Option<u64> {
        match self.store.values.iter().find(|(k, _)| k == usn_settings::STORAGE_BUDGET) {
            Some((_, Json::Int(v))) => v.parse().ok(),
            _ => None,
        }
    }

    /// Persist `library.storage_budget` (`None` writes `null`) if it differs from the stored one.
    pub fn set_storage_budget(&mut self, bytes: Option<u64>) -> SaveCode {
        if self.storage_budget() == bytes && self.store.reasons.is_empty() {
            return SaveCode::Ok;
        }
        self.set_key(usn_settings::STORAGE_BUDGET, bytes.map_or(Json::Null, |b| Json::Int(b.to_string())), "storage-budget")
    }

    /// `audio.song_vocals`: level in % of the vocals stem of a song played from its stems (PFS-44).
    pub fn song_vocals(&self) -> u8 {
        match self.store.values.iter().find(|(k, _)| k == usn_settings::SONG_VOCALS) {
            Some((_, Json::Int(v))) => v.parse().unwrap_or(100),
            _ => 100,
        }
    }

    /// Persist `audio.song_vocals` if it differs from the stored one. Values above 100 are never written.
    pub fn set_song_vocals(&mut self, level: u8) -> SaveCode {
        if self.song_vocals() == level && self.store.reasons.is_empty() {
            return SaveCode::Ok;
        }
        self.set_key(usn_settings::SONG_VOCALS, Json::Int(level.to_string()), "song-vocals")
    }

    /// `audio.mic_left`, `audio.mic_right`: player of each microphone channel (0 = unused).
    pub fn mic_channels(&self) -> [u8; 2] {
        [usn_settings::MIC_LEFT, usn_settings::MIC_RIGHT].map(|key| match self.store.values.iter().find(|(k, _)| k == key) {
            Some((_, Json::Int(v))) => v.parse().ok().filter(|v| *v <= 2).unwrap_or(1),
            _ => 1,
        })
    }

    /// Persist the channel players that differ from the stored ones. Values above 2 are never written.
    pub fn set_mic_channels(&mut self, map: [u8; 2]) -> SaveCode {
        let old = self.mic_channels();
        let mut code = SaveCode::Ok;
        for (i, (key, id)) in [(usn_settings::MIC_LEFT, "mic-left"), (usn_settings::MIC_RIGHT, "mic-right")].into_iter().enumerate() {
            if old[i] != map[i] || !self.store.reasons.is_empty() {
                code = self.set_key(key, Json::Int(map[i].to_string()), id);
            }
        }
        code
    }

    /// `audio.mic_sensitivity`: 0 (automatic) or 1..=10, see [`crate::capture::sensitivity_db`].
    pub fn mic_sensitivity(&self) -> u8 {
        match self.store.values.iter().find(|(k, _)| k == usn_settings::MIC_SENSITIVITY) {
            Some((_, Json::Int(v))) => v.parse().ok().filter(|v| *v <= crate::capture::SENSITIVITY_MAX).unwrap_or(crate::capture::SENSITIVITY_DEFAULT),
            _ => crate::capture::SENSITIVITY_DEFAULT,
        }
    }

    pub fn set_mic_sensitivity(&mut self, level: u8) -> SaveCode {
        if self.mic_sensitivity() == level && self.store.reasons.is_empty() {
            return SaveCode::Ok;
        }
        self.set_key(usn_settings::MIC_SENSITIVITY, Json::Int(level.to_string()), "mic-sensitivity")
    }

    /// `audio.preview_volume`: volume in % of the song preview in the song selection; 0 is off.
    pub fn preview_volume(&self) -> u8 {
        match self.store.values.iter().find(|(k, _)| k == usn_settings::PREVIEW_VOLUME) {
            Some((_, Json::Int(v))) => v.parse().unwrap_or(crate::preview::DEFAULT_VOLUME),
            _ => crate::preview::DEFAULT_VOLUME,
        }
    }

    /// Persist `audio.preview_volume` if it differs from the stored one. Values above 100 are never written.
    pub fn set_preview_volume(&mut self, level: u8) -> SaveCode {
        if self.preview_volume() == level && self.store.reasons.is_empty() {
            return SaveCode::Ok;
        }
        self.set_key(usn_settings::PREVIEW_VOLUME, Json::Int(level.to_string()), "preview-volume")
    }

    fn int_key(&self, key: &str, max: u32) -> u32 {
        match self.store.values.iter().find(|(k, _)| k == key) {
            Some((_, Json::Int(v))) => v.parse().ok().filter(|v| *v <= max).unwrap_or(0),
            _ => 0,
        }
    }

    fn set_int_key(&mut self, key: &str, value: u32, max: u32, event: &str) -> SaveCode {
        if value > max {
            return SaveCode::InvalidValue;
        }
        if self.int_key(key, max) == value && self.store.reasons.is_empty() {
            return SaveCode::Ok;
        }
        self.set_key(key, Json::Int(value.to_string()), event)
    }

    /// `audio.voice_level` (#767): player voice slider step at song start, 0..=10.
    pub fn voice_level(&self) -> u8 {
        self.int_key(usn_settings::VOICE_LEVEL, 10) as u8
    }

    pub fn set_voice_level(&mut self, v: u8) -> SaveCode {
        self.set_int_key(usn_settings::VOICE_LEVEL, u32::from(v), 10, "voice-level")
    }

    /// `audio.voice_preset` (#767): player voice effect preset, 0..=7.
    pub fn voice_preset(&self) -> u8 {
        self.int_key(usn_settings::VOICE_PRESET, 7) as u8
    }

    pub fn set_voice_preset(&mut self, v: u8) -> SaveCode {
        self.set_int_key(usn_settings::VOICE_PRESET, u32::from(v), 7, "voice-preset")
    }

    /// `audio.output_offset_ms` (#767): manual output offset in ms, 0..=500.
    pub fn output_offset_ms(&self) -> u16 {
        self.int_key(usn_settings::OUTPUT_OFFSET, 500) as u16
    }

    pub fn set_output_offset_ms(&mut self, v: u16) -> SaveCode {
        self.set_int_key(usn_settings::OUTPUT_OFFSET, u32::from(v), 500, "output-offset")
    }

    /// Stored difficulty (`easy`, `normal`, `hard`); `normal` when nothing valid is stored.
    pub fn difficulty(&self) -> &str {
        match self.store.values.iter().find(|(k, _)| k == "difficulty") {
            Some((_, Json::Str(s))) => s,
            _ => "normal",
        }
    }

    pub fn folder(&self) -> Option<&str> {
        self.folder.as_deref()
    }

    /// Persist one settings key. A hand-edited invalid file is kept untouched (`SourcePreserved`).
    fn set_key(&mut self, key: &str, value: Json, what: &str) -> SaveCode {
        let code = self.store.save(&Json::Obj(vec![(key.into(), value)]));
        if code != SaveCode::Ok {
            self.events.push(format!("prefs.{what}-{}", code.as_str().to_lowercase().replace('_', "-")));
        }
        code
    }

    /// Persist the difficulty if it differs from the stored one. Invalid values are never written.
    pub fn set_difficulty(&mut self, difficulty: &str) -> SaveCode {
        if self.difficulty() == difficulty && self.store.reasons.is_empty() {
            return SaveCode::Ok;
        }
        self.set_key("difficulty", Json::Str(difficulty.into()), "difficulty")
    }

    /// Persist `general.song_wishes` if it differs from the stored one.
    pub fn set_song_wishes(&mut self, on: bool) -> SaveCode {
        if self.song_wishes() == on && self.store.reasons.is_empty() {
            return SaveCode::Ok;
        }
        self.set_key(usn_settings::SONG_WISHES, Json::Bool(on), "song-wishes")
    }

    /// Persist `library.write_song_files` if it differs from the stored one.
    pub fn set_write_song_files(&mut self, on: bool) -> SaveCode {
        if self.write_song_files() == on && self.store.reasons.is_empty() {
            return SaveCode::Ok;
        }
        self.set_key(usn_settings::WRITE_SONG_FILES, Json::Bool(on), "write-song-files")
    }

    /// Persist `library.online_lyrics` if it differs from the stored one.
    pub fn set_online_lyrics(&mut self, on: bool) -> SaveCode {
        if self.online_lyrics_asked() && self.online_lyrics() == on && self.store.reasons.is_empty() {
            return SaveCode::Ok;
        }
        self.set_key(usn_settings::ONLINE_LYRICS, Json::Bool(on), "online-lyrics")
    }

    /// Persist the locale if it differs from the stored one. Invalid values are never written.
    pub fn set_locale(&mut self, locale: &str) -> SaveCode {
        if self.locale() == locale && self.store.reasons.is_empty() {
            return SaveCode::Ok;
        }
        let changes = Json::Obj(vec![("language".into(), Json::Str(locale.into()))]);
        let code = self.store.save(&changes);
        if code != SaveCode::Ok {
            self.events.push(format!("prefs.locale-{}", code.as_str().to_lowercase().replace('_', "-")));
        }
        code
    }

    /// The stored device choice; none follows the system default.
    pub fn device(&self, kind: Kind) -> Option<&Device> {
        self.devices.devices[kind as usize].as_ref()
    }

    /// The second singer's own device and both singers' channels.
    pub fn singers(&self) -> (Option<&Device>, [u8; 2]) {
        (self.devices.second.as_ref(), self.devices.channels)
    }

    /// Persist the second singer's device and the channels if they differ.
    pub fn set_singers(&mut self, second: Option<&Device>, channels: [u8; 2]) -> bool {
        if second.is_some_and(|d| !valid_text(&d.id) || !valid_text(&d.name)) || channels.iter().any(|c| *c > 2) {
            return false;
        }
        if self.singers() == (second, channels) {
            return true;
        }
        (self.devices.second, self.devices.channels) = (second.cloned(), channels);
        self.write_devices()
    }

    /// Persist the device choice if it differs. Returns false when the value is invalid (nothing
    /// stored) or the write failed; the app keeps using it in memory.
    pub fn set_device(&mut self, kind: Kind, device: Option<&Device>) -> bool {
        if device.is_some_and(|d| !valid_text(&d.id) || !valid_text(&d.name)) {
            return false;
        }
        if self.device(kind) == device {
            return true;
        }
        self.devices.devices[kind as usize] = device.cloned();
        self.write_devices()
    }

    /// Call before storing the input choice: a singer on "default" who is now fixed to the very
    /// device that was the default keeps the input delay calibrated under "default".
    pub fn follow_pinned_default(&mut self, devices: &crate::devices::Devices) {
        let Some(d) = devices.chosen(Kind::Input).filter(|d| devices.is_default_input(d)) else { return };
        if self.device(Kind::Input).is_some() || self.offset_ms(&d.id).is_some() {
            return;
        }
        if let Some(ms) = self.offset_ms(crate::devices::DEFAULT) {
            self.devices.delays.push((d.id.clone(), ms));
            self.write_devices();
        }
    }

    fn write_devices(&mut self) -> bool {
        if self.devices_preserved {
            self.events.push("prefs.devices-source-preserved".into());
            return false;
        }
        let one = |d: &Option<Device>| match d {
            None => Json::Null,
            Some(d) => Json::Obj(vec![("id".into(), Json::Str(d.id.clone())), ("name".into(), Json::Str(d.name.clone()))]),
        };
        let f = &self.devices;
        let mut rec = vec![("version".into(), Json::Int(DEVICES_VERSION.into()))];
        rec.extend(Kind::ALL.map(|k| (k.id().to_string(), one(&f.devices[k as usize]))));
        // a setup with one microphone writes the file as it always was
        if f.second.is_some() {
            rec.push(("input2".into(), one(&f.second)));
        }
        if f.channels != [0, 0] {
            rec.push(("channels".into(), Json::Arr(f.channels.iter().map(|c| Json::Int(c.to_string())).collect())));
        }
        if !f.delays.is_empty() {
            rec.push(("delays".into(), Json::Obj(f.delays.iter().map(|(l, ms)| (l.clone(), Json::Float(*ms))).collect())));
        }
        if commit(&self.dir.join(DEVICES_FILE), &json::dump(&Json::Obj(rec))).is_err() {
            self.events.push("prefs.devices-write-failed".into());
            return false;
        }
        true
    }

    /// Stored calibration offset in ms for this microphone (`device` label); `None` when none is
    /// stored or it belongs to another microphone.
    pub fn offset_ms(&self, device: &str) -> Option<f64> {
        match self.calibration() {
            Some((d, ms)) if d == device => Some(ms),
            _ => self.devices.delays.iter().find(|(l, _)| l == device).map(|(_, ms)| *ms),
        }
    }

    /// The last calibration: microphone and delay (`calibration` of the settings).
    fn calibration(&self) -> Option<(String, f64)> {
        let (_, cal) = self.store.values.iter().find(|(k, _)| k == "calibration")?;
        match (cal.get("device"), cal.get("offset_ms").and_then(Json::as_f64)) {
            (Some(Json::Str(d)), Some(o)) => Some((d.clone(), o)),
            _ => None,
        }
    }

    /// Persist the calibration offset of the microphone `device` (settings keys `device` and
    /// `calibration`, one write). Invalid values are never written. The delay of the microphone
    /// calibrated before moves to `audio-devices.json`: every device keeps its own.
    pub fn set_offset_ms(&mut self, device: &str, offset_ms: f64) -> SaveCode {
        let former = self.calibration().filter(|(d, _)| d != device);
        let changes = Json::Obj(vec![
            ("device".into(), Json::Str(device.into())),
            (
                "calibration".into(),
                Json::Obj(vec![
                    ("device".into(), Json::Str(device.into())),
                    ("offset_ms".into(), Json::Float(offset_ms)),
                ]),
            ),
        ]);
        let code = self.store.save(&changes);
        if code != SaveCode::Ok {
            self.events.push(format!("prefs.offset-{}", code.as_str().to_lowercase().replace('_', "-")));
            return code;
        }
        let listed = self.devices.delays.iter().any(|(l, _)| l == device);
        if former.is_some() || listed {
            self.devices.delays.retain(|(l, _)| l != device && former.as_ref().is_none_or(|(d, _)| l != d));
            self.devices.delays.extend(former);
            self.write_devices();
        }
        code
    }

    /// Stored display options; the defaults when nothing valid is stored.
    pub fn display(&self) -> Display {
        self.display
    }

    /// Persist the display options if they differ from the stored ones. Returns false when a
    /// value is invalid (nothing stored), the stored file is damaged (kept) or the write failed;
    /// the app keeps using them in memory.
    pub fn set_display(&mut self, d: Display) -> bool {
        if !RENDER_SCALES.contains(&d.render_scale) {
            return false;
        }
        if self.display == d && !self.display_preserved {
            return true;
        }
        self.display = d;
        if self.display_preserved {
            self.events.push("prefs.display-source-preserved".into());
            return false;
        }
        let rec = Json::Obj(vec![
            ("version".into(), Json::Int(DISPLAY_VERSION.into())),
            ("render_scale".into(), Json::Int(d.render_scale.to_string())),
            ("glow".into(), Json::Str(if d.glow_reduced { "reduced" } else { "full" }.into())),
            ("video".into(), Json::Str(d.video.id().into())),
        ]);
        if commit(&self.dir.join(DISPLAY_FILE), &json::dump(&rec)).is_err() {
            self.events.push("prefs.display-write-failed".into());
            return false;
        }
        true
    }

    /// Stored player setup; the defaults (one player) when nothing valid is stored.
    pub fn players(&self) -> &Roster {
        &self.players
    }

    /// Persist the player setup if it differs. Returns false when the stored file is damaged
    /// (kept) or the write failed; the app keeps using the setup in memory.
    pub fn set_players(&mut self, roster: &Roster) -> bool {
        let one = |p: &Player| {
            Json::Obj(vec![
                ("name".into(), Json::Str(p.name.clone())),
                ("colour".into(), Json::Str(COLOURS[p.colour].into())),
                ("avatar".into(), Json::Str(AVATARS[p.avatar].into())),
            ])
        };
        let same = self.players.open_mic == roster.open_mic && self.players.players() == roster.players();
        self.players = roster.clone();
        if same {
            return true;
        }
        if self.players_preserved {
            self.events.push("prefs.players-source-preserved".into());
            return false;
        }
        let rec = Json::Obj(vec![
            ("version".into(), Json::Int(PLAYERS_VERSION.into())),
            ("mode".into(), Json::Str(if roster.open_mic { "open-mic" } else { "players" }.into())),
            ("players".into(), Json::Arr(roster.players().iter().map(one).collect())),
        ]);
        if commit(&self.dir.join(PLAYERS_FILE), &json::dump(&rec)).is_err() {
            self.events.push("prefs.players-write-failed".into());
            return false;
        }
        true
    }

    /// Persist the song folder if it differs from the stored one. Returns false when the value
    /// is invalid (nothing stored) or the write failed; the app keeps using it in memory.
    pub fn set_folder(&mut self, path: &str) -> bool {
        if !valid_folder(path) {
            return false;
        }
        if self.folder.as_deref() == Some(path) {
            return true;
        }
        self.folder = Some(path.to_string());
        if self.folder_preserved {
            self.events.push("prefs.folder-source-preserved".into());
            return false;
        }
        let rec = Json::Obj(vec![
            ("version".into(), Json::Int(FOLDER_VERSION.into())),
            ("folder".into(), Json::Str(path.into())),
        ]);
        if commit(&self.dir.join(FOLDER_FILE), &json::dump(&rec)).is_err() {
            self.events.push("prefs.folder-write-failed".into());
            return false;
        }
        true
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn scratch(tag: &str) -> PathBuf {
        let d = std::env::temp_dir().join(format!("usn-prefs-{tag}-{}", std::process::id()));
        let _ = fs::remove_dir_all(&d);
        fs::create_dir_all(&d).unwrap();
        d
    }

    #[test]
    fn missing_files_give_defaults_and_values_survive_reopen() {
        let d = scratch("rt");
        let mut p = Prefs::open(&d.join("cfg"));
        assert_eq!((p.locale(), p.folder()), ("de", None));
        assert!(p.events.is_empty());
        assert_eq!(p.set_locale("en"), SaveCode::Ok);
        assert!(p.set_folder("/songs"));
        let p = Prefs::open(&d.join("cfg"));
        assert_eq!((p.locale(), p.folder()), ("en", Some("/songs")));
    }

    #[test]
    fn writing_song_files_is_on_unless_the_file_says_false() {
        let d = scratch("wsf");
        let file = d.join(SETTINGS_FILE);
        assert!(Prefs::open(&d).write_song_files());
        let rec = |v: &str| format!(r#"{{"version":1,"device":null,"calibration":null,"language":"de","difficulty":"normal"{v}}}"#);
        for (extra, on) in [("", true), (r#","library.write_song_files":true"#, true), (r#","library.write_song_files":false,"x":1"#, false)] {
            fs::write(&file, rec(extra)).unwrap();
            let p = Prefs::open(&d);
            assert_eq!((p.write_song_files(), p.events.is_empty()), (on, true), "{extra}");
        }
        // a value that is no boolean is invalid: the default, the file kept
        let bad = rec(r#","library.write_song_files":"no""#);
        fs::write(&file, &bad).unwrap();
        let p = Prefs::open(&d);
        assert_eq!((p.write_song_files(), p.events.as_slice()), (true, &["prefs.settings-damaged".to_string()][..]));
        assert_eq!(fs::read_to_string(&file).unwrap(), bad);
    }

    #[test]
    fn song_wishes_are_off_by_default_persist_and_an_invalid_value_keeps_the_file() {
        let d = scratch("wishes");
        let mut p = Prefs::open(&d);
        assert!(!p.song_wishes(), "off: no open port");
        assert_eq!(p.set_song_wishes(true), SaveCode::Ok);
        assert!(Prefs::open(&d).song_wishes());
        assert_eq!(p.set_song_wishes(false), SaveCode::Ok);
        assert!(!Prefs::open(&d).song_wishes());
        let bad = r#"{"version":1,"device":null,"calibration":null,"language":"de","difficulty":"normal","general.song_wishes":"on"}"#;
        fs::write(d.join(SETTINGS_FILE), bad).unwrap();
        let mut p = Prefs::open(&d);
        assert_eq!((p.song_wishes(), p.events.as_slice()), (false, &["prefs.settings-damaged".to_string()][..]));
        assert_eq!(p.set_song_wishes(true), SaveCode::SourcePreserved);
        assert_eq!(fs::read_to_string(d.join(SETTINGS_FILE)).unwrap(), bad);
    }

    #[test]
    fn song_vocals_defaults_to_100_survives_reopen_and_an_invalid_value_keeps_the_file() {
        let d = scratch("vocals");
        let mut p = Prefs::open(&d);
        assert_eq!(p.song_vocals(), 100);
        assert_eq!(p.set_song_vocals(0), SaveCode::Ok);
        assert_eq!(Prefs::open(&d).song_vocals(), 0);
        assert_eq!(p.set_song_vocals(101), SaveCode::InvalidValue);
        for bad in ["101", "-1", "50.5", "\"50\"", "null"] {
            let text = format!(r#"{{"version":1,"device":null,"calibration":null,"language":"de","difficulty":"normal","audio.song_vocals":{bad}}}"#);
            fs::write(d.join(SETTINGS_FILE), &text).unwrap();
            let mut p = Prefs::open(&d);
            assert_eq!((p.song_vocals(), p.events.as_slice()), (100, &["prefs.settings-damaged".to_string()][..]), "{bad}");
            assert_eq!(p.set_song_vocals(40), SaveCode::SourcePreserved);
            assert_eq!(fs::read_to_string(d.join(SETTINGS_FILE)).unwrap(), text);
        }
        fs::remove_dir_all(d).unwrap();
    }

    #[test]
    fn player_voice_and_output_offset_default_to_0_survive_reopen_and_an_invalid_value_keeps_the_file() {
        let d = scratch("voice");
        let mut p = Prefs::open(&d);
        assert_eq!((p.voice_level(), p.voice_preset(), p.output_offset_ms()), (0, 0, 0));
        assert_eq!(p.set_voice_level(6), SaveCode::Ok);
        assert_eq!(p.set_voice_preset(3), SaveCode::Ok);
        assert_eq!(p.set_output_offset_ms(180), SaveCode::Ok);
        let q = Prefs::open(&d);
        assert_eq!((q.voice_level(), q.voice_preset(), q.output_offset_ms()), (6, 3, 180));
        assert_eq!(p.set_voice_level(11), SaveCode::InvalidValue);
        assert_eq!(p.set_voice_preset(8), SaveCode::InvalidValue);
        assert_eq!(p.set_output_offset_ms(501), SaveCode::InvalidValue);
        let text = r#"{"version":1,"device":null,"calibration":null,"language":"de","difficulty":"normal","audio.output_offset_ms":-5}"#;
        std::fs::write(d.join("settings.json"), text).unwrap();
        let mut p = Prefs::open(&d);
        assert_eq!((p.output_offset_ms(), p.events.as_slice()), (0, &["prefs.settings-damaged".to_string()][..]));
        assert_eq!(p.set_output_offset_ms(40), SaveCode::SourcePreserved);
    }

    #[test]
    fn preview_volume_defaults_to_30_survives_reopen_and_an_invalid_value_keeps_the_file() {
        let d = scratch("preview");
        let mut p = Prefs::open(&d);
        assert_eq!(p.preview_volume(), 30);
        assert_eq!(p.set_preview_volume(0), SaveCode::Ok);
        assert_eq!(Prefs::open(&d).preview_volume(), 0);
        assert_eq!(p.set_preview_volume(101), SaveCode::InvalidValue);
        let text = r#"{"version":1,"device":null,"calibration":null,"language":"de","difficulty":"normal","audio.preview_volume":"30"}"#;
        fs::write(d.join(SETTINGS_FILE), text).unwrap();
        let mut p = Prefs::open(&d);
        assert_eq!((p.preview_volume(), p.events.as_slice()), (30, &["prefs.settings-damaged".to_string()][..]));
        assert_eq!(p.set_preview_volume(40), SaveCode::SourcePreserved);
        assert_eq!(fs::read_to_string(d.join(SETTINGS_FILE)).unwrap(), text);
        fs::remove_dir_all(d).unwrap();
    }

    #[test]
    fn a_yes_to_the_old_lyrics_question_leaves_the_genre_lookup_unanswered() {
        let d = scratch("genre-consent");
        let old = r#"{"version":1,"device":null,"calibration":null,"language":"de","difficulty":"normal","library.online_lyrics":true}"#;
        std::fs::write(d.join("settings.json"), old).unwrap();
        let mut p = Prefs::open(&d);
        assert!(p.online_lyrics() && !p.online_genre() && !p.online_genre_asked());
        assert_eq!(p.set_online_genre(false), SaveCode::Ok);
        let again = Prefs::open(&d);
        assert!(again.online_lyrics() && again.online_genre_asked() && !again.online_genre());
    }

    #[test]
    fn online_lyrics_is_not_asked_by_default_persists_and_rejects_a_damaged_value() {
        let d = scratch("online");
        let mut p = Prefs::open(&d);
        assert!(!p.online_lyrics() && !p.online_lyrics_asked());
        assert_eq!(p.set_online_lyrics(false), SaveCode::Ok);
        assert!(Prefs::open(&d).online_lyrics_asked() && !Prefs::open(&d).online_lyrics(), "an answer of no is an answer");
        assert_eq!(p.set_online_lyrics(true), SaveCode::Ok);
        assert!(Prefs::open(&d).online_lyrics());
        let text = r#"{"version":1,"device":null,"calibration":null,"language":"de","difficulty":"normal","library.online_lyrics":"yes"}"#;
        fs::write(d.join(SETTINGS_FILE), text).unwrap();
        let mut p = Prefs::open(&d);
        assert_eq!((p.online_lyrics(), p.events.as_slice()), (false, &["prefs.settings-damaged".to_string()][..]));
        assert_eq!(p.set_online_lyrics(true), SaveCode::SourcePreserved);
        fs::remove_dir_all(d).unwrap();
    }

    #[test]
    fn storage_budget_is_off_by_default_persists_and_rejects_a_damaged_value() {
        let d = scratch("budget");
        let mut p = Prefs::open(&d);
        assert_eq!(p.storage_budget(), None);
        assert_eq!(p.set_storage_budget(Some(5_000_000_000)), SaveCode::Ok);
        assert_eq!(Prefs::open(&d).storage_budget(), Some(5_000_000_000));
        assert_eq!(p.set_storage_budget(None), SaveCode::Ok);
        assert_eq!(Prefs::open(&d).storage_budget(), None);
        let text = r#"{"version":1,"device":null,"calibration":null,"language":"de","difficulty":"normal","library.storage_budget":"5GB"}"#;
        fs::write(d.join(SETTINGS_FILE), text).unwrap();
        let mut p = Prefs::open(&d);
        assert_eq!((p.storage_budget(), p.events.as_slice()), (None, &["prefs.settings-damaged".to_string()][..]));
        assert_eq!(p.set_storage_budget(Some(1)), SaveCode::SourcePreserved);
        fs::remove_dir_all(d).unwrap();
    }

    #[test]
    fn difficulty_and_song_file_writing_survive_reopen_and_keep_unknown_keys() {
        let d = scratch("diff");
        let file = d.join(SETTINGS_FILE);
        let mut p = Prefs::open(&d);
        assert_eq!((p.difficulty(), p.write_song_files()), ("normal", true));
        assert_eq!(p.set_difficulty("hard"), SaveCode::Ok);
        assert_eq!(p.set_write_song_files(false), SaveCode::Ok);
        let p = Prefs::open(&d);
        assert_eq!((p.difficulty(), p.write_song_files()), ("hard", false));
        let text = fs::read_to_string(&file).unwrap().replace("\"version\"", "\"x\":[1],\"version\"");
        fs::write(&file, text).unwrap();
        let mut p = Prefs::open(&d);
        assert_eq!(p.set_difficulty("easy"), SaveCode::Ok);
        assert!(fs::read_to_string(&file).unwrap().contains("\"x\""));
        // an invalid value is never written; a hand-edited invalid file stays as it is
        assert_eq!(p.set_difficulty("expert"), SaveCode::InvalidValue);
        let bad = fs::read_to_string(&file).unwrap().replace("\"easy\"", "\"expert\"");
        fs::write(&file, &bad).unwrap();
        let mut p = Prefs::open(&d);
        assert_eq!(p.difficulty(), "normal");
        assert_eq!(p.set_write_song_files(true), SaveCode::SourcePreserved);
        assert_eq!(fs::read_to_string(&file).unwrap(), bad);
    }

    #[test]
    fn calibration_offset_survives_reopen_and_belongs_to_its_microphone() {
        let d = scratch("cal");
        let mut p = Prefs::open(&d);
        assert_eq!(p.offset_ms("mic"), None);
        assert_eq!(p.set_offset_ms("mic", 123.5), SaveCode::Ok);
        assert_eq!(p.set_locale("en"), SaveCode::Ok); // other keys stay
        let p = Prefs::open(&d);
        assert_eq!((p.offset_ms("mic"), p.offset_ms("other"), p.locale()), (Some(123.5), None, "en"));
        assert!(p.events.is_empty());
        let mut p = Prefs::open(&d);
        assert_eq!(p.set_offset_ms("mic", 5000.0), SaveCode::InvalidValue);
        assert_eq!(p.offset_ms("mic"), Some(123.5));
        assert!(!d.join(DEVICES_FILE).exists(), "one microphone writes no devices file");
        // a second microphone keeps the first one's delay, also after a restart
        assert_eq!(p.set_offset_ms("second", 80.0), SaveCode::Ok);
        let second = Device { id: "second".into(), name: "Second".into() };
        assert!(p.set_singers(Some(&second), [0, 1]));
        let q = Prefs::open(&d);
        assert_eq!((q.offset_ms("mic"), q.offset_ms("second"), q.events.len()), (Some(123.5), Some(80.0), 0));
        assert_eq!(q.singers(), (Some(&second), [0, 1]));
        assert_eq!(p.set_offset_ms("mic", 100.0), SaveCode::Ok);
        assert_eq!((p.offset_ms("mic"), p.offset_ms("second")), (Some(100.0), Some(80.0)));
    }

    #[test]
    fn pinning_singer_one_to_the_default_device_keeps_the_calibrated_delay() {
        let d = scratch("pin");
        let list = d.join("list.json");
        fs::write(&list, r#"{"inputs":[{"id":"a","name":"A","default":true},{"id":"b","name":"B"}]}"#).unwrap();
        let mut devices = crate::devices::Devices::new(crate::devices::Source::Injected(list));
        devices.refresh();
        let mut p = Prefs::open(&d);
        assert_eq!(p.set_offset_ms(crate::devices::DEFAULT, 70.0), SaveCode::Ok);
        // another device than the default has no delay yet
        devices.choose(Kind::Input, "b").unwrap();
        p.follow_pinned_default(&devices);
        assert_eq!(p.offset_ms("b"), None);
        devices.choose(Kind::Input, "a").unwrap();
        p.follow_pinned_default(&devices);
        assert_eq!(p.offset_ms("a"), Some(70.0));
        assert_eq!(Prefs::open(&d).offset_ms("a"), Some(70.0));
    }

    #[test]
    fn device_choice_survives_reopen_and_damage_is_preserved() {
        let d = scratch("dev");
        let mic = Device { id: "pipewire:mic".into(), name: "USB \"Mic\"".into() };
        let mut p = Prefs::open(&d);
        assert_eq!(p.device(Kind::Input), None);
        assert!(p.set_device(Kind::Input, Some(&mic)));
        assert!(!p.set_device(Kind::Output, Some(&Device { id: "a\nb".into(), name: "x".into() })));
        let mut p = Prefs::open(&d);
        assert_eq!((p.device(Kind::Input), p.device(Kind::Output)), (Some(&mic), None));
        assert!(p.set_device(Kind::Input, None));
        assert_eq!(Prefs::open(&d).device(Kind::Input), None);
        fs::write(d.join(DEVICES_FILE), b"{\"version\": 2}").unwrap();
        let mut p = Prefs::open(&d);
        assert_eq!(p.events, ["prefs.devices-damaged"]);
        assert!(!p.set_device(Kind::Input, Some(&mic)));
        assert_eq!(p.device(Kind::Input), Some(&mic)); // in effect for this run
        assert_eq!(fs::read(d.join(DEVICES_FILE)).unwrap(), b"{\"version\": 2}");
    }

    #[test]
    fn display_options_survive_reopen_and_damage_is_preserved() {
        let d = scratch("display");
        let mut p = Prefs::open(&d);
        assert_eq!(p.display(), Display::default());
        assert!(!p.set_display(Display { render_scale: 90, ..Display::default() }));
        let want = Display { render_scale: 67, glow_reduced: true, video: VideoPlacement::Frame };
        assert!(p.set_display(want));
        assert_eq!(Prefs::open(&d).display(), want);
        fs::write(d.join(DISPLAY_FILE), "{\"version\":1,\"render_scale\":300,\"glow\":\"full\"}").unwrap();
        let mut p = Prefs::open(&d);
        assert_eq!((p.display(), p.events.clone()), (Display::default(), vec!["prefs.display-damaged".to_string()]));
        assert!(!p.set_display(want));
        assert_eq!(p.display(), want);
        assert!(fs::read_to_string(d.join(DISPLAY_FILE)).unwrap().contains("300"));
    }

    #[test]
    fn video_placement_is_optional_in_old_files_and_an_unknown_one_damages_the_file() {
        let d = scratch("display-video");
        fs::write(d.join(DISPLAY_FILE), "{\"version\":1,\"render_scale\":67,\"glow\":\"reduced\"}").unwrap();
        let p = Prefs::open(&d);
        assert_eq!(p.display(), Display { render_scale: 67, glow_reduced: true, video: VideoPlacement::Full });
        assert!(p.events.is_empty());
        fs::write(d.join(DISPLAY_FILE), "{\"version\":1,\"render_scale\":67,\"glow\":\"full\",\"video\":\"wall\"}").unwrap();
        assert_eq!(Prefs::open(&d).events, ["prefs.display-damaged"]);
        // the cycle visits every placement in both directions
        let mut v = VideoPlacement::Full;
        let fwd: Vec<_> = (0..3).map(|_| { v = v.step(false); v }).collect();
        assert_eq!(fwd, [VideoPlacement::Frame, VideoPlacement::Off, VideoPlacement::Full]);
        assert_eq!(VideoPlacement::Full.step(true), VideoPlacement::Off);
    }

    #[test]
    fn players_survive_reopen_and_a_damaged_file_is_kept() {
        let d = scratch("players");
        let mut p = Prefs::open(&d);
        assert_eq!(p.players(), &Roster::default());
        let mut want = Roster { open_mic: false, count: 2, ..Roster::default() };
        want.profiles[1] = Player { name: "ÄÖ 12".into(), colour: 1, avatar: 7 };
        assert!(p.set_players(&want));
        assert_eq!(Prefs::open(&d).players(), &want);
        let one = |c: &str| format!(r#"{{"name":"","colour":"{c}","avatar":"cat"}}"#);
        let rec = |players: Vec<String>| format!(r#"{{"version":1,"mode":"players","players":[{}]}}"#, players.join(","));
        for bad in [rec(vec![]), rec(["red", "yellow", "violet", "turquoise", "red"].map(one).to_vec()), rec(vec![one("red"), one("red")]), "{".into()] {
            fs::write(d.join(PLAYERS_FILE), &bad).unwrap();
            let mut p = Prefs::open(&d);
            assert_eq!((p.players(), p.events.as_slice()), (&Roster::default(), &["prefs.players-damaged".to_string()][..]), "{bad}");
            assert!(!p.set_players(&want));
            assert_eq!(fs::read_to_string(d.join(PLAYERS_FILE)).unwrap(), bad);
        }
    }

    #[test]
    fn the_party_evening_survives_reopen_and_a_damaged_file_is_kept() {
        let d = scratch("party");
        let mut p = Prefs::open(&d);
        assert_eq!(p.party(), None);
        let text = crate::party::store(&crate::party::Config { selected: true, ..Default::default() }, None);
        assert!(p.set_party(&text));
        assert_eq!(Prefs::open(&d).party(), Some(text.as_str()));
        fs::write(d.join(crate::party::FILE), "{").unwrap();
        let mut p = Prefs::open(&d);
        assert_eq!((p.party(), p.events.as_slice()), (None, &["prefs.party-damaged".to_string()][..]));
        assert!(!p.set_party(&text));
        assert_eq!(fs::read_to_string(d.join(crate::party::FILE)).unwrap(), "{");
    }

    #[test]
    fn render_scale_cycles_through_every_step() {
        let mut d = Display::default();
        let mut seen = vec![];
        for _ in RENDER_SCALES {
            d.render_scale = d.next_scale();
            seen.push(d.render_scale);
        }
        assert_eq!(seen.last(), Some(&100));
        seen.sort_unstable();
        let mut all = RENDER_SCALES.to_vec();
        all.sort_unstable();
        assert_eq!(seen, all);
    }

    #[test]
    fn unchanged_value_is_not_written_again() {
        let d = scratch("once");
        let mut p = Prefs::open(&d);
        p.set_locale("en");
        p.set_folder("/songs");
        fs::remove_file(d.join(SETTINGS_FILE)).unwrap();
        fs::remove_file(d.join(FOLDER_FILE)).unwrap();
        p.set_locale("en");
        p.set_folder("/songs");
        assert!(!d.join(SETTINGS_FILE).exists() && !d.join(FOLDER_FILE).exists());
    }

    #[test]
    fn invalid_values_are_never_stored() {
        let d = scratch("inv");
        let mut p = Prefs::open(&d);
        assert_eq!(p.set_locale("fr"), SaveCode::InvalidValue);
        for bad in ["", "relative/dir", "/a\nb", "/a\u{7f}"] {
            assert!(!p.set_folder(bad), "{bad:?}");
        }
        assert!(!d.join(SETTINGS_FILE).exists() && !d.join(FOLDER_FILE).exists());
        assert_eq!((p.locale(), p.folder()), ("de", None));
    }

    #[test]
    fn damaged_files_give_defaults_event_and_stay_byte_identical() {
        let d = scratch("dmg");
        fs::write(d.join(SETTINGS_FILE), b"{").unwrap();
        fs::write(d.join(FOLDER_FILE), b"garbage").unwrap();
        let mut p = Prefs::open(&d);
        assert_eq!((p.locale(), p.folder()), ("de", None));
        assert_eq!(p.events, ["prefs.settings-damaged", "prefs.folder-damaged"]);
        assert_eq!(p.set_locale("en"), SaveCode::SourcePreserved);
        assert!(!p.set_folder("/songs"));
        assert_eq!(p.folder(), Some("/songs")); // in effect for this run
        assert_eq!(fs::read(d.join(SETTINGS_FILE)).unwrap(), b"{");
        assert_eq!(fs::read(d.join(FOLDER_FILE)).unwrap(), b"garbage");
    }

    #[test]
    fn unwritable_directory_does_not_crash() {
        let d = scratch("ro");
        // a directory squats on the temp file name: every commit fails, as on a read-only disk
        fs::create_dir(d.join(format!("{SETTINGS_FILE}.tmp"))).unwrap();
        fs::create_dir(d.join(format!("{FOLDER_FILE}.tmp"))).unwrap();
        let mut p = Prefs::open(&d);
        assert_eq!(p.set_locale("en"), SaveCode::WriteFailed);
        assert!(!p.set_folder("/songs"));
        assert_eq!(p.folder(), Some("/songs"));
        assert!(p.events.iter().any(|e| e == "prefs.folder-write-failed"));
    }
}
