// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! App state machine shared by UI input and the control interface (DR-IF10 (b)). It holds no
//! user-facing text: screens and menu items are ids that the presentation layer maps through
//! the translation catalogues (DR-IF15).

use crate::calibration::Phase;
use crate::collections::{Cmd as ListCmd, Collections};
use crate::wishes::Wishes;
use crate::control::{Command, Dir, GroupBy};
use crate::devices::{Devices, Kind};
use crate::highscore::Highscores;
use crate::party::{self, Phase as PartyPhase, RoundType, Source as PartySource};
use crate::players::{Outcome, Setup};
use crate::prefs::Display;
use crate::score::Score;
use crate::songlist::{Chosen, Shown, SongList};
use std::collections::HashMap;
use crate::evict;
use std::time::Duration;
use usn_session::{Command as Sing, State as SessionState};

pub const LOCALES: [&str; 2] = ["de", "en"];
/// Difficulty levels in cycling order; `normal` is the default.
pub const DIFFICULTIES: [&str; 3] = ["easy", "normal", "hard"];
pub const FIXTURE_SONG: &str = "tone-440";

/// Settings topics and their rows (items, in display order). A new topic or setting needs an
/// entry here and its item id in the presentation catalogues; nothing else.
pub const SETTINGS_TOPICS: [(&str, &[&str]); 5] = [
    ("general", &["locale", "difficulty", "song-wishes"]),
    ("songs", &["folder", "write-files", "online-lyrics", "online-genre", "usdb-account", "storage-budget", "free-space", "stems"]),
    ("audio", &["microphone", "microphone-2", "mic-sing", "output", "calibration", "mic-sensitivity", "output-offset"]),
    ("playback", &["song-vocals", "voice-level", "voice-preset", "preview-volume"]),
    ("display", &["render-scale", "glow", "video"]),
];
/// The audio rows while the two singers have a device each: each device has its input delay.
const AUDIO_ROWS_TWO_DEVICES: &[&str] = &["microphone", "microphone-2", "mic-sing", "output", "calibration", "calibration-2", "mic-sensitivity", "output-offset"];
/// Focus list of the topic column: the topics, then the way back to the main menu.
/// The surprise pick leaves out songs sung within this time.
pub const SURPRISE_COOLDOWN_MS: u64 = 2 * 60 * 60 * 1000;

fn now_ms() -> u64 {
    std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map_or(0, |d| d.as_millis() as u64)
}

const SETTINGS_TOPIC_ITEMS: [&str; 6] = ["general", "songs", "audio", "playback", "display", "back"];

/// Rows that open something instead of carrying a value to step with left and right.
fn opens_something(id: &str) -> bool {
    matches!(id, "folder" | "calibration" | "calibration-2" | "mic-sing" | "usdb-account" | "free-space" | "stems")
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Screen {
    /// First screen (UID-S1): logo and microphone wave line; confirm or a sung note leads to the menu.
    Start,
    Menu,
    Settings,
    Calibration,
    /// Player setup between the menu and the song selection (UID-S5).
    Players,
    /// Party mode (#830): the next Duell, the points table after a round, the podium.
    Party,
    Songs,
    Voice,
    Play,
    Result,
}

impl Screen {
    pub fn id(self) -> &'static str {
        match self {
            Screen::Start => "start",
            Screen::Menu => "menu",
            Screen::Settings => "settings",
            Screen::Calibration => "calibration",
            Screen::Players => "players",
            Screen::Party => "party",
            Screen::Songs => "songs",
            Screen::Voice => "voice",
            Screen::Play => "play",
            Screen::Result => "result",
        }
    }

    pub fn items(self) -> &'static [&'static str] {
        match self {
            Screen::Menu => &["play", "settings", "songs", "quit"],
            // the topic column; the rows of the open topic come from `App::items`
            Screen::Settings => &SETTINGS_TOPIC_ITEMS,
            Screen::Result => &["back"],
            // the voice items depend on the loaded song (`App::items`)
            Screen::Start | Screen::Players | Screen::Party | Screen::Songs | Screen::Play | Screen::Calibration | Screen::Voice => &[],
        }
    }
}

/// Budgets the Settings row steps through, in bytes (user choices, no recommendation: TL-K8).
pub const STORAGE_STEPS: [u64; 6] = [1_000_000_000, 2_000_000_000, 5_000_000_000, 10_000_000_000, 20_000_000_000, 50_000_000_000];

/// Manual output offset (#767): Settings row steps and upper limit in ms.
const OUTPUT_OFFSET_STEP: u32 = 10;
const OUTPUT_OFFSET_MAX: u32 = 500;

/// Next value of a stepped Settings row in `0..=max`: `step` apart, past the end wraps to 0.
fn wrap_step(now: u32, step: u32, max: u32, back: bool) -> u32 {
    match (back, now) {
        (false, v) if v >= max => 0,
        (false, v) => (v + step).min(max),
        (true, 0) => max,
        (true, v) => v.saturating_sub(step),
    }
}

/// Next budget of the Settings row: off, then the steps, then off again.
fn step_budget(now: Option<u64>, back: bool) -> Option<u64> {
    match (now, back) {
        (None, false) => Some(STORAGE_STEPS[0]),
        (None, true) => STORAGE_STEPS.last().copied(),
        (Some(b), false) => STORAGE_STEPS.iter().copied().find(|s| *s > b),
        (Some(b), true) => STORAGE_STEPS.iter().rev().copied().find(|s| *s < b),
    }
}

/// The dialog of the `free-space` row: what the budget removes, shown before it is removed;
/// confirm removes it, cancel closes (ADR-0042).
#[derive(Debug, Clone, PartialEq)]
pub struct Storage {
    pub budget: Option<u64>,
    /// What eviction removes now; none without a budget or when the plan could not be made.
    pub plan: Option<evict::Plan>,
    /// Names of the songs in the plan, in plan order (the file name of the audio, if known).
    pub names: Vec<String>,
    /// Catalogue id of why no plan could be made.
    pub error: Option<&'static str>,
    /// After confirm: entries removed, bytes freed, entries that could not be removed.
    pub done: Option<(usize, u64, usize)>,
}

impl Storage {
    pub fn json(&self) -> serde_json::Value {
        serde_json::json!({
            "budget": self.budget,
            "plan": self.plan.as_ref().map(evict::Plan::json),
            "names": self.names,
            // what the free-space dialog lists: song, bytes, and whether it is only separated vocals
            "items": self.plan.as_ref().map(|p| self.names.iter().zip(&p.evict).map(|(n, i)| serde_json::json!({"name": n, "size": i.size, "stems": i.stems})).collect::<Vec<_>>()),
            "error": self.error,
            "done": self.done.map(|(n, bytes, failed)| serde_json::json!({"removed": n, "freed_bytes": bytes, "failed": failed})),
        })
    }
}

/// Entries after the one being sung that the phone page lists.
const QUEUE_SHOWN: usize = 20;

/// A wish a guest sent from a phone and the game put on the evening list.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct WishNotice {
    /// Running number (1, 2, ...): the view shows a toast when it changes.
    pub seq: u64,
    pub name: String,
    pub artist: String,
    pub title: String,
}

/// An entry of the evening list that was passed over: `missing` (the song file is gone) or
/// `unplayable` (not ready to sing, or it could not be loaded).
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Skipped {
    pub pos: usize,
    pub reason: &'static str,
}

/// What the result screen of an evening song offers: the next playable entry (none at the end of
/// the list) and the entries passed over to reach it.
#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct Offer {
    pub next: Option<usize>,
    pub skipped: Vec<Skipped>,
}

/// The singing evening in progress (ML-C8, FLD-36): the entry of the evening list being sung (0-based)
/// and, once its result is on show, the offer of the next one. Only a song started from the
/// evening list belongs to the evening; one chosen from the song list does not.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct EveningRun {
    pub pos: usize,
    pub offer: Option<Offer>,
}

/// Side effects the host (gdext/Godot) performs after a command.
#[derive(Debug, Clone, PartialEq)]
pub enum Effect {
    ScreenChanged(Screen),
    /// A song was selected (event `t_sel`).
    SongSelected { song: &'static str, rep: u64 },
    /// A song of the song list was chosen (event `t_sel`); the host loads it off the frame loop
    /// and reports back through `song_loaded` / `load_failed`.
    SongPicked { id: String, rep: u64 },
    /// The song sung from the list ends or is aborted: the host drops it.
    SongLeft,
    VoiceChosen(usize),
    StartAudio,
    StopAudio,
    /// Hold the audio clock and the capture; continue at the same song time.
    PauseAudio,
    ResumeAudio,
    /// Start the song again from 0 and drop what was sung.
    RestartAudio,
    SetLocale(&'static str),
    /// The difficulty changed (persisted by the host).
    SetDifficulty(&'static str),
    /// Prepared songs are written into the song folder or not (persisted and applied by the host).
    SetWriteSongFiles(bool),
    SetOnlineLyrics(bool),
    SetOnlineGenre(bool),
    /// Song wishes from phones on or off (#833; persisted by the host; the helper is already
    /// started or ended).
    SetSongWishes(bool),
    /// Level of the vocals stem in % (persisted by the host, applied at the next song start).
    SetSongVocals(u8),
    /// Which player each microphone channel (left, right) belongs to (persisted by the host,
    /// applied at the next capture start; see [`crate::capture::ChannelMap`]).
    SetMicChannels([u8; 2]),
    /// Microphone sensitivity 1..=10 (persisted by the host, applied at once).
    SetMicSensitivity(u8),
    /// Volume of the song preview in % (persisted by the host, applied at once; 0 is off).
    SetPreviewVolume(u8),
    /// Player voice (#767): slider step at song start, 0..=10 (persisted by the host).
    SetVoiceLevel(u8),
    /// Player voice (#767): effect preset index, 0..=7 (persisted by the host).
    SetVoicePreset(u8),
    /// Manual output offset in ms (#767), 0..=500 (persisted by the host, applied at once).
    SetOutputOffset(u16),
    /// Byte budget of the prepared songs (persisted by the host; none: no eviction, DR-HW08).
    SetStorageBudget(Option<u64>),
    /// The player setup changed (persisted by the host).
    SetPlayers,
    /// The party evening or its setup changed (persisted by the host as `party.json`).
    SetParty,
    /// The folder changed to this valid path (persisted by the host).
    SetFolder(String),
    /// The player chose this microphone or output (persisted by the host; for the input also the
    /// second singer's device and the channels).
    SetDevice(Kind),
    /// The scene should let the user choose a song folder.
    PickFolder,
    /// The scene should open the USDB account dialog (#612).
    OpenUsdbAccount,
    /// Play the cue track and capture the responses (the host reports back with
    /// [`App::calibration_finished`]).
    StartCalibration,
    StopCalibration,
    /// The player accepted this input offset in ms: apply to scoring and persist.
    SetOffset(f64),
    /// The display options changed (persisted by the host, applied by the scene).
    SetDisplay(Display),
    Quit,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Reply {
    Ok,
    Err(&'static str),
    State,
    /// Answer of a list command (`result`).
    Data(serde_json::Value),
}

#[derive(Debug)]
pub struct App {
    pub screen: Screen,
    pub focus: usize,
    /// Settings: the topic lit in the left column (index into [`SETTINGS_TOPICS`]).
    pub topic: usize,
    /// Settings: the focus is in the right column (the rows of `topic`), not on the topics.
    pub column: bool,
    /// Settings: the row last focused per topic.
    pub rows: [usize; SETTINGS_TOPICS.len()],
    pub locale: &'static str,
    /// One of [`DIFFICULTIES`].
    pub difficulty: &'static str,
    /// `library.write_song_files` (PFS-45).
    pub write_song_files: bool,
    /// `general.song_wishes` (#833): the LAN helper runs and guests wish songs from their phones.
    pub song_wishes: bool,
    /// The helper process of the song wishes; the game process itself opens no port (PFS-53).
    pub wishes: Wishes,
    /// Wishes taken onto the evening list since the start, and the last one (for the toast).
    wish_count: u64,
    wish_last: Option<WishNotice>,
    /// `library.online_lyrics` (#612).
    pub online_lyrics: bool,
    /// `library.online_lyrics` holds an answer (PFS-53); without one the lookup is never on.
    pub online_lyrics_asked: bool,
    /// `library.online_genre` (PFS-59): the genre lookup may ask musicbrainz.org.
    pub online_genre: bool,
    /// `library.online_genre` holds an answer. A yes to the lyrics question of an older settings
    /// file is none: the genre question is asked once more.
    pub online_genre_asked: bool,
    /// The genre question was put off; it returns at the next start or folder choice.
    genre_deferred: bool,
    /// The one-time question "look lyrics up online?" is on show (after the folder choice or from
    /// the Settings row while it is not answered).
    pub lyrics_question: bool,
    /// `library.storage_budget` (DR-HW08, ADR-0042): none means nothing is evicted.
    pub storage_budget: Option<u64>,
    /// The open dialog of the `free-space` row.
    pub storage: Option<Storage>,
    /// How many songs have separated vocals (the `stems` row); none until the first count.
    pub stems: Option<crate::stems::Census>,
    /// The budget changed or space was freed: the host lets the stem background try again.
    pub stems_retry: bool,
    /// `audio.song_vocals` (PFS-44), 0..=100 %.
    pub song_vocals: u8,
    /// `audio.mic_left`, `audio.mic_right`: player (1, 2) of each microphone channel, 0 = unused.
    pub mic_channels: [u8; 2],
    /// `audio.mic_sensitivity`, 1..=10 ([`crate::capture::sensitivity_db`]).
    pub mic_sensitivity: u8,
    /// `audio.preview_volume` (issue #613), 0..=100 %, 0 = off.
    pub preview_volume: u8,
    /// `audio.voice_level` (#767), 0..=10: player voice slider step at song start (0 = off).
    pub voice_level: u8,
    /// `audio.voice_preset` (#767), 0..=7: player voice effect preset.
    pub voice_preset: u8,
    /// `audio.output_offset_ms` (#767), 0..=500: added to the reported output latency.
    pub output_offset_ms: u16,
    pub folder: Option<String>,
    /// Applied microphone latency offset in ms (accepted calibration or stored).
    pub offset_ms: f64,
    pub calibration: Phase,
    /// State of the sing session (usn-session transition table); none before the first one of
    /// the chosen song. An ended session stays until the next song is selected or started.
    pub session: Option<SessionState>,
    pub rep: u64,
    pub songs: SongList,
    pub chosen: Option<Chosen>,
    /// A chosen song is being loaded by the host.
    pub loading: bool,
    /// The song sung comes from the list: abort and leaving its result return there.
    pub from_list: bool,
    /// The singing evening in progress (WP-M5-03); none when the song came from the song list.
    pub evening: Option<EveningRun>,
    /// Which of `P1`, `P2` the loaded duet offers on the voice screen.
    pub voices: [bool; 2],
    /// Code why the chosen song could not be loaded or sung (the view shows its catalogue text;
    /// cancel dismisses it).
    pub load_error: Option<String>,
    /// Score of the song just sung (result screen).
    pub score: Option<Score>,
    /// Score of the second singer of a duet (result screen).
    pub score2: Option<Score>,
    /// Persistent highscores; none without a settings data directory.
    pub highscores: Option<Highscores>,
    /// Collections and singing-evening lists; none without a settings data directory.
    pub collections: Option<Collections>,
    /// The key each song is sung in (#862); none without a settings data directory.
    pub keys: Option<crate::keys::SongKeys>,
    /// The key picker (Tonart) of the focused song is on show: `(song path, key)`.
    key_pick: Option<(String, i8)>,
    /// Delay before a library scan starts (test hook for slow disks).
    pub scan_delay: Duration,
    /// Microphone and output: lists, choice, fallback.
    pub devices: Devices,
    /// "Sing into your microphone" is on: the singer (0, 1) who is asked to sing.
    pub mic_assign: Option<u8>,
    /// The singer whose microphone the calibration screen measures.
    pub calib_singer: u8,
    /// Input delay of the second singer's microphone in ms.
    pub offset2_ms: f64,
    /// Render scale and glow level of the scene (UID-F2, UID-F5).
    pub display: Display,
    /// Mode, players and whose turn it is.
    pub setup: Setup,
    /// The party evening in progress (#830); kept apart from the highscores.
    pub party: Option<party::Run>,
    /// The song of the party round is picked in the song list.
    party_pick: bool,
    /// The round was asked for while the library was loading: it starts when the scan has ended.
    party_wait: bool,
    /// The songs of a Medley round after the first one, which is `chosen` (#832).
    pub medley_extra: Vec<Chosen>,
}

impl Default for App {
    fn default() -> Self {
        Self {
            screen: Screen::Start,
            focus: 0,
            topic: 0,
            column: false,
            rows: [0; SETTINGS_TOPICS.len()],
            locale: LOCALES[0],
            difficulty: DIFFICULTIES[1],
            write_song_files: true,
            song_wishes: false,
            wishes: Wishes::default(),
            wish_count: 0,
            wish_last: None,
            online_lyrics: false,
            online_lyrics_asked: false,
            online_genre: false,
            online_genre_asked: false,
            genre_deferred: false,
            lyrics_question: false,
            storage_budget: None,
            storage: None,
            stems: None,
            stems_retry: false,
            song_vocals: 100,
            mic_channels: crate::capture::UNSPLIT,
            mic_sensitivity: crate::capture::SENSITIVITY_DEFAULT,
            preview_volume: crate::preview::DEFAULT_VOLUME,
            voice_level: 0,
            voice_preset: 0,
            output_offset_ms: 0,
            folder: None,
            offset_ms: 0.0,
            calibration: Phase::Idle,
            session: None,
            rep: 0,
            songs: SongList::default(),
            chosen: None,
            loading: false,
            from_list: false,
            evening: None,
            voices: [true; 2],
            load_error: None,
            score: None,
            score2: None,
            highscores: None,
            collections: None,
            keys: None,
            key_pick: None,
            scan_delay: Duration::ZERO,
            devices: Devices::default(),
            mic_assign: None,
            calib_singer: 0,
            offset2_ms: 0.0,
            display: Display::default(),
            setup: Setup::default(),
            party: None,
            party_pick: false,
            party_wait: false,
            medley_extra: Vec::new(),
        }
    }
}

impl App {
    /// App with the stored preferences applied; unknown locales fall back to the default.
    pub fn with_prefs(locale: &str, folder: Option<&str>) -> Self {
        let locale = LOCALES.iter().find(|l| **l == locale).copied().unwrap_or(LOCALES[0]);
        Self { locale, folder: folder.map(String::from), ..Self::default() }
    }

    /// The song is running (not paused, not ended).
    pub fn playing(&self) -> bool {
        self.session == Some(SessionState::Playing)
    }

    /// The pause overlay is open.
    pub fn paused(&self) -> bool {
        self.session == Some(SessionState::Paused)
    }

    /// A session is open: playing or paused.
    fn singing(&self) -> bool {
        self.session.is_some_and(|s| !s.ended())
    }

    /// Apply a session command through the usn-session transition table.
    fn sing(&mut self, cmd: Sing, fx: &mut Vec<Effect>) -> Reply {
        let Some(state) = self.session.filter(|s| !s.ended()) else { return Reply::Err("not-singing") };
        match state.apply(cmd) {
            Ok(next) => self.session = Some(next),
            Err("ALREADY_PAUSED") => return Reply::Err("already-paused"),
            Err("NOT_PAUSED") => return Reply::Err("not-paused"),
            Err(_) => return Reply::Err("not-singing"),
        }
        self.focus = 0;
        match cmd {
            Sing::Pause => fx.push(Effect::PauseAudio),
            Sing::Resume => fx.push(Effect::ResumeAudio),
            Sing::Restart => {
                self.score = None;
                self.score2 = None;
                fx.push(Effect::RestartAudio);
            }
            Sing::Abort | Sing::Finish => fx.push(Effect::StopAudio),
        }
        Reply::Ok
    }

    /// Begin at the menu instead of the start screen (`--usn-skip-start`).
    pub fn skip_start(&mut self) {
        self.screen = Screen::Menu;
    }

    /// The first voiced pitch frame was seen: the start screen gives way to the menu.
    pub fn voiced(&mut self) -> Vec<Effect> {
        let mut fx = Vec::new();
        if self.screen == Screen::Start {
            self.goto(Screen::Menu, &mut fx);
        }
        fx
    }

    /// The name entry of the result screen is open: it takes up, down, confirm and cancel.
    pub fn entering_name(&self) -> bool {
        self.screen == Screen::Result && self.highscores.as_ref().is_some_and(Highscores::entering)
    }

    /// Focusable items of the current screen; none while a name is entered, and the calibration
    /// screen offers what its phase allows.
    pub fn items(&self) -> &'static [&'static str] {
        if self.entering_name() {
            return &[];
        }
        if self.screen == Screen::Play && self.paused() {
            return &["resume", "restart", "abort"];
        }
        if self.screen == Screen::Party {
            return match self.party.as_ref().map(|r| r.phase) {
                Some(PartyPhase::Next) => &["party-sing", "party-end"],
                Some(PartyPhase::Standings) => &["party-next", "party-end"],
                Some(PartyPhase::Podium) => &["party-done"],
                _ => &[],
            };
        }
        if self.screen == Screen::Voice {
            return match self.voices {
                [true, true] => &["voice-p1", "voice-p2"],
                [true, false] => &["voice-p1"],
                [false, true] => &["voice-p2"],
                [false, false] => &[],
            };
        }
        if self.screen == Screen::Settings && self.column {
            return self.settings_rows(self.topic);
        }
        if self.screen == Screen::Result && self.evening.as_ref().and_then(|r| r.offer.as_ref()).is_some_and(|o| o.next.is_some()) {
            return &["evening-next", "back"];
        }
        match (self.screen, &self.calibration) {
            (Screen::Calibration, Phase::Idle) => &["calibrate", "cancel"],
            (Screen::Calibration, Phase::Running) => &["cancel"],
            (Screen::Calibration, Phase::Proposed { .. }) => &["accept", "retry", "cancel"],
            (Screen::Calibration, Phase::Failed(_)) => &["retry", "cancel"],
            (s, _) => s.items(),
        }
    }

    /// The rows of a settings topic as they are now.
    pub fn settings_rows(&self, topic: usize) -> &'static [&'static str] {
        match SETTINGS_TOPICS[topic] {
            ("audio", _) if self.devices.separate() => AUDIO_ROWS_TWO_DEVICES,
            (_, rows) => rows,
        }
    }

    /// The host finished a run: `Proposed` or `Failed`. Ignored unless a run is going.
    pub fn calibration_finished(&mut self, phase: Phase) {
        if self.calibration == Phase::Running {
            self.calibration = phase;
            self.focus = 0;
        }
    }

    fn calibration_state(&self) -> Result<(), &'static str> {
        if self.screen == Screen::Calibration { Ok(()) } else { Err("not-on-calibration-screen") }
    }

    /// Leave the calibration screen without changing the stored offset.
    fn leave_calibration(&mut self, fx: &mut Vec<Effect>) {
        if self.calibration == Phase::Running {
            fx.push(Effect::StopCalibration);
        }
        self.calibration = Phase::Idle;
        self.goto(Screen::Settings, fx);
    }

    fn calibrate(&mut self, fx: &mut Vec<Effect>) -> Reply {
        if self.calibration == Phase::Running {
            return Reply::Err("already-running");
        }
        self.calibration = Phase::Running;
        self.focus = 0;
        fx.push(Effect::StartCalibration);
        Reply::Ok
    }

    fn accept(&mut self, fx: &mut Vec<Effect>) -> Reply {
        let Phase::Proposed { offset_ms, .. } = self.calibration else { return Reply::Err("nothing-to-accept") };
        self.offset_ms = offset_ms;
        self.calibration = Phase::Idle;
        fx.push(Effect::SetOffset(offset_ms));
        self.goto(Screen::Settings, fx);
        Reply::Ok
    }

    fn goto(&mut self, s: Screen, fx: &mut Vec<Effect>) {
        if let Some(h) = self.highscores.as_mut() {
            h.leave();
        }
        // a finished song: the next player is up (a cancelled one never reaches the result)
        if self.screen == Screen::Result && s != Screen::Result {
            self.setup.next_turn();
            // the next song of the evening starts: the former score is gone
            if matches!(s, Screen::Voice | Screen::Play) {
                self.score = None;
                self.score2 = None;
            }
        }
        if !matches!(s, Screen::Songs | Screen::Voice | Screen::Play) {
            self.party_pick = false;
        }
        if s == Screen::Party {
            self.setup.duell = None;
        } else {
            self.party_wait = false;
        }
        // the evening ends where the song list, the menu or any other screen takes over
        if !matches!(s, Screen::Voice | Screen::Play | Screen::Result) {
            self.evening = None;
        }
        // settings and calibration show what is plugged in now
        if matches!(s, Screen::Settings | Screen::Calibration) {
            self.devices.refresh();
        }
        let from_calibration = self.screen == Screen::Calibration;
        if s != Screen::Settings {
            self.mic_assign = None;
        }
        self.screen = s;
        self.focus = 0;
        // before the first genre lookup, which runs while the song list is on show (PFS-59)
        self.lyrics_question = s == Screen::Songs && self.genre_question() && !self.genre_deferred;
        if s == Screen::Settings {
            // back from the calibration: Audio > the delay row stays lit; else the first topic
            if !from_calibration {
                (self.topic, self.column, self.rows) = (0, false, [0; SETTINGS_TOPICS.len()]);
            }
            self.focus = if self.column { self.rows[self.topic] } else { self.topic };
        }
        fx.push(Effect::ScreenChanged(s));
    }

    /// Settings topics with their rows, the lit topic and whether the focus is in its column.
    pub fn settings_json(&self) -> serde_json::Value {
        serde_json::json!({
            "topics": (0..SETTINGS_TOPICS.len()).map(|i| serde_json::json!({"id": SETTINGS_TOPICS[i].0, "rows": self.settings_rows(i)})).collect::<Vec<_>>(),
            "topic": self.topic,
            "column": self.column,
            "mic_assign": self.mic_assign,
            "stems": self.stems.map(|c| c.json()),
        })
    }

    /// Settings: keep topic and remembered row in step with the focus.
    fn settings_follow(&mut self) {
        if self.column {
            self.rows[self.topic] = self.focus;
        } else {
            self.topic = self.focus.min(SETTINGS_TOPICS.len() - 1);
        }
    }

    /// Settings: open the column of the lit topic, or leave it again (topic stays lit).
    fn settings_column(&mut self, open: bool) {
        self.column = open;
        self.focus = if open { self.rows[self.topic] } else { self.topic };
    }

    /// The player said yes to the lyrics lookup only, to a question that did not name the genre
    /// lookup: the open question is about the genre alone.
    pub fn genre_question(&self) -> bool {
        self.online_lyrics_asked && self.online_lyrics && !self.online_genre_asked
    }

    fn set_online_genre(&mut self, on: bool, fx: &mut Vec<Effect>) {
        self.online_genre = on;
        self.online_genre_asked = true;
        fx.push(Effect::SetOnlineGenre(on));
    }

    /// Settings: change the value of a row (`back` steps the other way) or open what it opens.
    fn change(&mut self, id: &str, back: bool, fx: &mut Vec<Effect>) -> Reply {
        match id {
            "locale" => {
                let next = if self.locale == LOCALES[0] { LOCALES[1] } else { LOCALES[0] };
                self.locale = next;
                fx.push(Effect::SetLocale(next));
            }
            "difficulty" => {
                let n = DIFFICULTIES.len();
                let i = DIFFICULTIES.iter().position(|d| *d == self.difficulty).unwrap_or(1);
                self.difficulty = DIFFICULTIES[(i + if back { n - 1 } else { 1 }) % n];
                self.setup.difficulty_initialized = false;
                fx.push(Effect::SetDifficulty(self.difficulty));
            }
            "song-wishes" => {
                let on = !self.song_wishes;
                self.set_song_wishes(on, fx);
            }
            "write-files" => {
                self.write_song_files = !self.write_song_files;
                fx.push(Effect::SetWriteSongFiles(self.write_song_files));
            }
            "online-lyrics" if !self.online_lyrics_asked => self.lyrics_question = true,
            "online-lyrics" => {
                self.online_lyrics = !self.online_lyrics;
                fx.push(Effect::SetOnlineLyrics(self.online_lyrics));
            }
            // never asked, or asked before the question named musicbrainz.org: the question, not a switch
            "online-genre" if !self.online_lyrics_asked || self.genre_question() => self.lyrics_question = true,
            "online-genre" => self.set_online_genre(!self.online_genre, fx),
            "storage-budget" => {
                self.set_budget(step_budget(self.storage_budget, back));
                fx.push(Effect::SetStorageBudget(self.storage_budget));
            }
            "free-space" => self.open_storage(),
            // shows how far the background separation has come; there is nothing to change
            "stems" => {}
            "song-vocals" => {
                // steps of 10 %, after 100 % comes 0 %
                self.song_vocals = match (back, self.song_vocals) {
                    (false, v) if v >= 100 => 0,
                    (false, v) => (v + 10).min(100),
                    (true, 0) => 100,
                    (true, v) => v.saturating_sub(10),
                };
                fx.push(Effect::SetSongVocals(self.song_vocals));
            }
            "mic-sensitivity" => {
                let n = crate::capture::SENSITIVITY_MAX + 1;
                // automatic (0), 1..=10, after 10 comes automatic
                self.mic_sensitivity = (self.mic_sensitivity + if back { n - 1 } else { 1 }) % n;
                fx.push(Effect::SetMicSensitivity(self.mic_sensitivity));
            }
            "preview-volume" => {
                // the upstream steps: Off, 3, 5, 10, 20 .. 100 %, then Off again
                self.preview_volume = if back { crate::preview::prev_volume(self.preview_volume) } else { crate::preview::next_volume(self.preview_volume) };
                fx.push(Effect::SetPreviewVolume(self.preview_volume));
            }
            "voice-level" => {
                self.voice_level = wrap_step(u32::from(self.voice_level), 1, crate::voice::STEPS, back) as u8;
                fx.push(Effect::SetVoiceLevel(self.voice_level));
            }
            "voice-preset" => {
                self.voice_preset = wrap_step(u32::from(self.voice_preset), 1, crate::voicefx::PRESETS.len() as u32 - 1, back) as u8;
                fx.push(Effect::SetVoicePreset(self.voice_preset));
            }
            "output-offset" => {
                self.output_offset_ms = wrap_step(u32::from(self.output_offset_ms), OUTPUT_OFFSET_STEP, OUTPUT_OFFSET_MAX, back) as u16;
                fx.push(Effect::SetOutputOffset(self.output_offset_ms));
            }
            "render-scale" => {
                self.display.render_scale = if back { self.display.prev_scale() } else { self.display.next_scale() };
                fx.push(Effect::SetDisplay(self.display));
            }
            "glow" => {
                self.display.glow_reduced = !self.display.glow_reduced;
                fx.push(Effect::SetDisplay(self.display));
            }
            "video" => {
                self.display.video = self.display.video.step(back);
                fx.push(Effect::SetDisplay(self.display));
            }
            "folder" => fx.push(Effect::PickFolder),
            "usdb-account" => fx.push(Effect::OpenUsdbAccount),
            "output" => {
                let r = if back { self.devices.cycle_back(Kind::Output) } else { self.devices.cycle(Kind::Output) };
                return Self::device_chosen(Kind::Output, r, fx);
            }
            "microphone" | "microphone-2" => {
                let singer = usize::from(id == "microphone-2");
                return match self.devices.step_singer(singer, back, self.mic_channels) {
                    Ok(map) => {
                        self.mics_changed(map, fx);
                        Reply::Ok
                    }
                    Err(code) => Reply::Err(code),
                };
            }
            "mic-sing" => {
                if self.devices.fixed(Kind::Input) {
                    return Reply::Err("device-fixed");
                }
                self.devices.refresh();
                if self.devices.available(Kind::Input).next().is_none() {
                    return Reply::Err("no-devices");
                }
                self.mic_assign = Some(0);
            }
            "calibration" | "calibration-2" => {
                self.calib_singer = u8::from(id == "calibration-2");
                self.calibration = Phase::Idle;
                self.goto(Screen::Calibration, fx);
            }
            _ => return Reply::Err("nothing-to-select"),
        }
        Reply::Ok
    }

    /// The singers' microphones changed (settings, listening): persist and apply.
    fn mics_changed(&mut self, map: [u8; 2], fx: &mut Vec<Effect>) {
        let changed = map != self.mic_channels;
        self.set_mic_channels(map);
        fx.push(Effect::SetDevice(Kind::Input));
        if changed {
            fx.push(Effect::SetMicChannels(map));
        }
    }

    /// "Sing into your microphone": the asked singer was heard on channel `channel` (0 = the whole
    /// device) of the input `id`. The next singer is asked, after the second the listening ends.
    pub fn mic_heard(&mut self, id: &str, channel: u8) -> Vec<Effect> {
        let mut fx = Vec::new();
        let Some(singer) = self.mic_assign else { return fx };
        let Some(device) = self.devices.available(Kind::Input).find(|d| d.id == id).cloned() else { return fx };
        let mic = crate::devices::SingerMic { device: Some(device), channel };
        let map = self.devices.assign(usize::from(singer), Some(mic), self.mic_channels);
        self.mics_changed(map, &mut fx);
        self.mic_assign = (singer == 0).then_some(1);
        fx
    }

    /// Choose a singer's microphone by value: `default` (singer 1), `none` (singer 2) or a device
    /// id, with `|left` or `|right` for one channel.
    fn choose_mic(&mut self, singer: usize, value: &str, fx: &mut Vec<Effect>) -> Reply {
        if self.devices.fixed(Kind::Input) {
            return Reply::Err("device-fixed");
        }
        self.devices.refresh();
        let (id, channel) = match value.rsplit_once('|') {
            Some((id, "left")) => (id, 1),
            Some((id, "right")) => (id, 2),
            _ => (value, 0),
        };
        let mic = match id {
            crate::devices::DEFAULT if singer == 0 => Some(crate::devices::SingerMic { device: None, channel }),
            "none" if singer == 1 => None,
            _ => {
                let Some(device) = self.devices.available(Kind::Input).find(|d| d.id == id).cloned() else {
                    return Reply::Err("unknown-device");
                };
                Some(crate::devices::SingerMic { device: Some(device), channel })
            }
        };
        let map = self.devices.assign(singer, mic, self.mic_channels);
        self.mics_changed(map, fx);
        Reply::Ok
    }

    fn device_chosen(kind: Kind, result: Result<(), &'static str>, fx: &mut Vec<Effect>) -> Reply {
        match result {
            Ok(()) => {
                fx.push(Effect::SetDevice(kind));
                Reply::Ok
            }
            Err(code) => Reply::Err(code),
        }
    }

    /// Abort an open session (playing or paused): the audio stops.
    fn stop(&mut self, fx: &mut Vec<Effect>) {
        self.sing(Sing::Abort, fx);
    }

    /// The song on the play screen is sung without preparation: no notes, no score (lyric lines only).
    pub fn sing_along(&self) -> bool {
        self.chosen.as_ref().is_some_and(|c| c.sing_along)
    }

    /// An unprepared song that was sung along with is prepared now that nothing plays (never during
    /// the song, TL-K5/#749); the list shows its progress.
    fn prepare_after_sing_along(&mut self) {
        if let Some(path) = self.chosen.as_ref().filter(|c| c.sing_along).map(|c| c.path.clone()) {
            let _ = self.songs.prepare_path(&path);
        }
    }

    /// A sing-along song reached its end: the audio stops, there is no result, the list is shown and
    /// the song's preparation is queued. The host calls this in place of [`App::song_ended`].
    pub fn sing_along_ended(&mut self) -> Vec<Effect> {
        let mut fx = Vec::new();
        if !self.sing_along() || self.session != Some(SessionState::Playing) {
            return fx;
        }
        self.sing(Sing::Finish, &mut fx);
        self.prepare_after_sing_along();
        self.leave_song(&mut fx);
        fx
    }

    /// Back from the play or result screen to the song list, focus kept.
    fn leave_song(&mut self, fx: &mut Vec<Effect>) {
        self.from_list = false;
        fx.push(Effect::SongLeft);
        // a party round that was left is announced again
        if self.party.as_ref().is_some_and(|r| r.phase == PartyPhase::Singing) {
            self.party_abandon(fx);
            self.goto(Screen::Party, fx);
            return;
        }
        self.goto(Screen::Songs, fx);
    }

    /// The round of the party was left before its end.
    fn party_abandon(&mut self, fx: &mut Vec<Effect>) {
        if let Some(run) = self.party.as_mut() {
            run.abandon();
        }
        self.setup.duell = None;
        fx.push(Effect::SetParty);
    }

    /// The song reached its end: stop the audio. The host scores it and calls [`App::show_result`].
    pub fn song_ended(&mut self) -> Vec<Effect> {
        let mut fx = Vec::new();
        self.sing(Sing::Finish, &mut fx);
        fx
    }

    /// The song chosen in the list cannot be sung: back to the list, which shows `code`.
    pub fn sing_failed(&mut self, code: &str) -> Vec<Effect> {
        let mut fx = Vec::new();
        if self.from_list {
            self.stop(&mut fx);
            self.chosen = None;
            self.load_error = Some(code.to_string());
            self.leave_song(&mut fx);
        }
        fx
    }

    /// The chosen song is loaded: `voices` says which of `P1`, `P2` a duet has (`None`: solo,
    /// which plays at once). A duet with neither stays on the list with `voice-unsupported`.
    pub fn song_loaded_with_voices(&mut self, voices: Option<[bool; 2]>) -> Vec<Effect> {
        match voices {
            None => self.song_loaded(),
            Some([false, false]) => {
                self.load_failed("voice-unsupported");
                Vec::new()
            }
            Some(v) if self.loading => {
                self.loading = false;
                self.from_list = true;
                self.prompt_voice(v)
            }
            Some(_) => Vec::new(),
        }
    }

    pub fn prompt_voice(&mut self, voices: [bool; 2]) -> Vec<Effect> {
        let mut fx = Vec::new();
        self.voices = voices;
        self.goto(Screen::Voice, &mut fx);
        fx
    }

    fn choose_voice(&mut self, voice: usize, fx: &mut Vec<Effect>) -> Reply {
        if self.screen != Screen::Voice { return Reply::Err("not-on-voice-screen"); }
        if !self.voices[voice] { return Reply::Err("voice-missing"); }
        fx.push(Effect::VoiceChosen(voice));
        self.goto(Screen::Play, fx);
        self.session = Some(SessionState::Playing);
        fx.push(Effect::StartAudio);
        Reply::Ok
    }

    /// The host finished loading the chosen song: play it.
    pub fn song_loaded(&mut self) -> Vec<Effect> {
        let mut fx = Vec::new();
        if !self.loading {
            return fx;
        }
        self.loading = false;
        self.from_list = true;
        self.goto(Screen::Play, &mut fx);
        self.session = Some(SessionState::Playing);
        fx.push(Effect::StartAudio);
        fx
    }

    /// The host could not load the chosen song: stay on the list and keep the code.
    pub fn load_failed(&mut self, code: &str) {
        if self.loading {
            self.loading = false;
            self.chosen = None;
            if self.party.as_ref().is_some_and(|r| r.phase == PartyPhase::Singing) {
                self.setup.duell = None;
                if let Some(run) = self.party.as_mut() {
                    run.abandon();
                }
            }
            // an entry of the evening that cannot be loaded is skipped: the next one is offered
            if let (Screen::Result, Some(run)) = (self.screen, self.evening.clone()) {
                let mut skipped = run.offer.map(|o| o.skipped).unwrap_or_default();
                skipped.push(Skipped { pos: run.pos, reason: "unplayable" });
                let offer = self.offer_after(Some(run.pos), skipped);
                self.evening = Some(EveningRun { pos: run.pos, offer: Some(offer) });
                self.focus = 0;
                return;
            }
            self.load_error = Some(code.to_string());
        }
    }

    /// The members of the evening list: `(song id, missing)`.
    fn evening_members(&self) -> Vec<(String, bool)> {
        self.collections.as_ref().and_then(Collections::evening).map(|v| v.members).unwrap_or_default()
    }

    /// The song ids of the evening list, in order (guest wishes land at its end).
    pub fn evening_ids(&self) -> Vec<String> {
        self.evening_members().into_iter().map(|(id, _)| id).collect()
    }

    /// Why the entry cannot be sung now; none when it can.
    fn unplayable(&self, id: &str, missing: bool) -> Option<&'static str> {
        if missing || self.songs.find(id).is_none() {
            Some("missing")
        } else if !self.songs.playable(id) {
            Some("unplayable")
        } else {
            None
        }
    }

    /// The first playable entry after `after` (the first entry of the list for `None`); the entries
    /// before it are skipped (`skipped` holds the earlier ones).
    fn offer_after(&self, after: Option<usize>, mut skipped: Vec<Skipped>) -> Offer {
        for (pos, (id, missing)) in self.evening_members().iter().enumerate().skip(after.map_or(0, |a| a + 1)) {
            match self.unplayable(id, *missing) {
                None => return Offer { next: Some(pos), skipped },
                Some(reason) => skipped.push(Skipped { pos, reason }),
            }
        }
        Offer { next: None, skipped }
    }

    /// Song list: sing the evening from entry `pos` (0-based), else from its first playable entry.
    fn evening_start(&mut self, pos: Option<i64>, fx: &mut Vec<Effect>) -> Reply {
        let members = self.evening_members();
        let at = match pos {
            Some(p) => {
                let Some((p, (id, missing))) = usize::try_from(p).ok().and_then(|p| members.get(p).map(|m| (p, m.clone()))) else {
                    return Reply::Err("bad-position");
                };
                if self.unplayable(&id, missing).is_some() {
                    return Reply::Err("entry-unplayable");
                }
                p
            }
            None => match self.offer_after(None, Vec::new()).next {
                Some(p) => p,
                None => return Reply::Err("nothing-to-sing"),
            },
        };
        self.evening = None;
        self.begin_evening_entry(at, fx)
    }

    /// The result screen: confirm on `evening-next`.
    fn evening_next(&mut self, fx: &mut Vec<Effect>) -> Reply {
        match self.evening.as_ref().and_then(|r| r.offer.as_ref()).and_then(|o| o.next) {
            Some(pos) => self.begin_evening_entry(pos, fx),
            None => Reply::Err("no-next-song"),
        }
    }

    /// Choose entry `pos` of the evening list like a song chosen in the list (the host loads it).
    fn begin_evening_entry(&mut self, pos: usize, fx: &mut Vec<Effect>) -> Reply {
        if self.loading {
            return Reply::Err("song-loading");
        }
        let Some((id, _)) = self.evening_members().into_iter().nth(pos) else { return Reply::Err("bad-position") };
        match self.songs.choose_path(&id) {
            Ok(c) => {
                let offer = self.evening.take().and_then(|r| r.offer);
                self.start_chosen(c, fx);
                self.evening = Some(EveningRun { pos, offer });
                Reply::Ok
            }
            Err(code) => Reply::Err(code),
        }
    }

    /// A song is chosen: the host loads it off the frame loop.
    fn start_chosen(&mut self, c: Chosen, fx: &mut Vec<Effect>) {
        // a party round: both entrants of the Duell sing the song at once
        let round = self.screen == Screen::Party || (self.screen == Screen::Songs && self.party_pick);
        let rest = std::mem::take(&mut self.medley_extra);
        if let Some(run) = self.party.as_mut().filter(|r| round && r.phase == PartyPhase::Next) {
            let pair = run.pair();
            let mut songs = vec![c.path.clone()];
            if run.round_type == RoundType::Medley {
                songs.extend(rest.iter().map(|r| r.path.clone()));
                self.medley_extra = rest;
            }
            run.begin_all(&songs);
            self.setup.duell = Some(pair);
            self.setup.turn = pair[0];
            self.evening = None;
            self.score = None;
            self.score2 = None;
            fx.push(Effect::SetParty);
        }
        self.rep += 1;
        self.loading = true;
        self.load_error = None;
        self.session = None;
        fx.push(Effect::SongPicked { id: c.id.clone(), rep: self.rep });
        self.chosen = Some(c);
    }

    /// Step the microphone sensitivity by `delta` (live keys while singing); returns the new level.
    /// From automatic the keys start at step 5, whose threshold it has before the room is heard.
    pub fn nudge_mic_sensitivity(&mut self, delta: i32) -> Vec<Effect> {
        let from = if self.mic_sensitivity == crate::capture::SENSITIVITY_AUTO { 5 } else { self.mic_sensitivity };
        let v = (i32::from(from) + delta).clamp(1, i32::from(crate::capture::SENSITIVITY_MAX)) as u8;
        if v == self.mic_sensitivity {
            return Vec::new();
        }
        self.mic_sensitivity = v;
        vec![Effect::SetMicSensitivity(v)]
    }

    /// Which player each microphone channel belongs to; split channels let two sing at once.
    pub fn set_mic_channels(&mut self, map: [u8; 2]) {
        self.mic_channels = map;
        self.sync_split();
    }

    /// Two can sing at once: the channels are split or each has a device of their own.
    pub fn sync_split(&mut self) {
        self.setup.split = self.mic_channels[0] != self.mic_channels[1] || self.devices.separate();
        self.setup.next_turn_if_stale();
    }

    /// The sung song is scored: show the result and, for a top-list score, ask for the name.
    /// `song` is the highscore key of the sung song and voice.
    pub fn show_result(&mut self, score: Score, song: Option<&str>) -> Vec<Effect> {
        self.show_duet_result(score, None, song)
    }

    /// [`App::show_result`] with the score of the duet partner (stored under the partner's name).
    pub fn show_duet_result(&mut self, score: Score, score2: Option<Score>, song: Option<&str>) -> Vec<Effect> {
        let mut fx = Vec::new();
        if self.party.as_ref().is_some_and(|r| r.phase == PartyPhase::Singing) {
            return self.party_round_sung(score, score2);
        }
        self.goto(Screen::Result, &mut fx);
        if let (Some(h), Some(song)) = (self.highscores.as_mut(), song) {
            h.offer(song, &score);
            // a player's score needs no name entry; a failed write keeps the entry open
            if let Some(name) = self.setup.singer_name().filter(|_| h.entering()) {
                let _ = h.submit_as(&name);
            }
            if let (Some(s2), Some(name), false) = (score2.as_ref(), self.setup.partner_name(), h.entering()) {
                h.offer(song, s2);
                if h.entering() {
                    let _ = h.submit_as(&name);
                }
            }
        }
        self.score = Some(score);
        self.score2 = score2;
        if let Some(pos) = self.evening.as_ref().map(|r| r.pos) {
            let offer = self.offer_after(Some(pos), Vec::new());
            self.evening = Some(EveningRun { pos, offer: Some(offer) });
        }
        fx
    }

    /// Calibration state for the state query (cue times let a test build a synthetic capture).
    pub fn calibration_json(&self) -> serde_json::Value {
        let (proposed, spread, reason) = match &self.calibration {
            Phase::Proposed { offset_ms, spread_ms } => (Some(*offset_ms), Some(*spread_ms), None),
            Phase::Failed(r) => (None, None, Some(*r)),
            _ => (None, None, None),
        };
        serde_json::json!({
            "phase": self.calibration.id(),
            "offset_ms": self.offset_ms,
            "proposed_ms": proposed,
            "spread_ms": spread,
            "reason": reason,
            "cues_s": crate::calibration::cues_s(),
        })
    }

    /// Per-frame poll of the library scan; the readiness state id when the scan finished. The
    /// song folder is watched while the list is on show and no song is being started, never
    /// during singing.
    pub fn poll_songs(&mut self) -> Option<&'static str> {
        if self.screen == Screen::Songs && !self.loading {
            self.songs.watch(self.scan_delay);
        } else {
            self.songs.unwatch();
        }
        // the online genre lookup runs only while the list is on show: never during a song (#861)
        self.songs.pump_genres(self.screen == Screen::Songs && !self.loading);
        let prepared = self.songs.poll_preparation();
        if prepared == Some("songs.prepared") {
            self.evict_after_preparation();
        }
        let polled = self.songs.poll();
        // every finished scan tells the lists which songs are present (missing ones stay members)
        let scanned = self.songs.take_scanned();
        if let (true, Some(c)) = (scanned, self.collections.as_mut()) {
            c.rescan(self.songs.entries());
            self.sync_collections();
        }
        self.poll_wishes(scanned || polled.is_some());
        polled.or(prepared)
    }

    /// Song wishes on or off (#833): the helper starts or ends at once, so "off" means no open port
    /// when the row is changed. The host persists the setting.
    fn set_song_wishes(&mut self, on: bool, fx: &mut Vec<Effect>) {
        self.song_wishes = on;
        self.apply_song_wishes();
        fx.push(Effect::SetSongWishes(on));
    }

    /// Bring the helper in line with `song_wishes` (also at the start of the game, after the
    /// setting was read).
    pub fn apply_song_wishes(&mut self) {
        if self.song_wishes {
            self.wishes.start();
            self.wishes.send_catalogue(&self.songs.wish_catalogue());
        } else {
            self.wishes.stop();
        }
    }

    /// Take the wishes of the helper onto the evening list; `songs_changed` hands it the songs again.
    fn poll_wishes(&mut self, songs_changed: bool) {
        if !self.wishes.running() {
            return;
        }
        let (wishes, ready) = self.wishes.poll();
        if ready || (songs_changed && self.wishes.running()) {
            self.wishes.send_catalogue(&self.songs.wish_catalogue());
        }
        for w in wishes {
            self.take_wish(&w.song, &w.name);
        }
        if self.wishes.running() {
            let queue = self.queue_json();
            self.wishes.send_queue(&queue);
        }
    }

    /// The QR code of the address guests open, one `0`/`1` string per row; empty while the helper
    /// does not serve.
    pub fn wish_qr(&self) -> Vec<String> {
        let crate::wishes::Status::Ready { url } = self.wishes.status() else { return Vec::new() };
        let rows = crate::wishes::qr_modules(url).unwrap_or_default();
        rows.iter().map(|r| r.iter().map(|d| if *d { '1' } else { '0' }).collect()).collect()
    }

    /// What the phone page shows (#834): `now` is the evening entry being sung (none outside a
    /// singing evening), `next` the entries after it (all of them before the evening starts), at
    /// most [`QUEUE_SHOWN`] with `total` counting every one. An entry carries artist, title and
    /// `ready`: false while the song is not prepared yet (or cannot be sung otherwise). Entries of
    /// songs the library does not know have no names to show and are left out.
    pub fn queue_json(&self) -> serde_json::Value {
        let members = self.evening_members();
        let entry = |(id, missing): &(String, bool)| {
            let e = self.songs.find(id)?;
            Some(serde_json::json!({"artist": e.artist, "title": e.title, "ready": self.unplayable(id, *missing).is_none()}))
        };
        let pos = self.evening.as_ref().map(|r| r.pos);
        let now = pos.and_then(|p| members.get(p)).and_then(entry);
        let next: Vec<_> = members.iter().enumerate().filter(|(i, _)| pos.is_none_or(|p| *i > p)).filter_map(|(_, m)| entry(m)).collect();
        let total = next.len();
        serde_json::json!({"now": now, "next": next.into_iter().take(QUEUE_SHOWN).collect::<Vec<_>>(), "total": total})
    }

    /// Append a wished song to the evening list (made when there is none); a song that is on it
    /// already, or one the library does not know, is not added.
    fn take_wish(&mut self, song: &str, name: &str) {
        let Some(c) = self.collections.as_mut() else { return };
        if self.songs.find(song).is_none() {
            return;
        }
        let list = match c.evening() {
            Some(v) if v.members.iter().any(|(id, _)| id == song) => return,
            Some(v) => v.id,
            None => match c.run(&ListCmd::Create { kind: Some("evening".into()), name: "evening".into() }) {
                Ok(v) => v["id"].as_str().unwrap_or_default().to_string(),
                Err(_) => return,
            },
        };
        if c.run(&ListCmd::Add { list: Some(list), song: song.into(), pos: None, has_pos: false }).is_err() {
            return;
        }
        self.sync_collections();
        let e = self.songs.find(song);
        self.wish_count += 1;
        self.wish_last = Some(WishNotice {
            seq: self.wish_count,
            name: name.into(),
            artist: e.map(|e| e.artist.clone()).unwrap_or_default(),
            title: e.map(|e| e.title.clone()).unwrap_or_default(),
        });
    }

    /// The song wishes for the views and the state query: the setting, the helper's state
    /// (`off`, `starting`, `ready`, `failed`), the address while it is ready, the reason while it
    /// failed, and the last wish taken (`seq` counts them).
    pub fn wishes_json(&self) -> serde_json::Value {
        use crate::wishes::Status;
        let (url, reason) = match self.wishes.status() {
            Status::Ready { url } => (Some(url.as_str()), None),
            Status::Failed(r) => (None, Some(r.as_str())),
            _ => (None, None),
        };
        let last = self.wish_last.as_ref().map(|w| serde_json::json!({"seq": w.seq, "name": w.name, "artist": w.artist, "title": w.title}));
        serde_json::json!({"enabled": self.song_wishes, "status": self.wishes.status().id(), "url": url, "reason": reason, "count": self.wish_count, "last": last})
    }

    /// The collection panel as JSON: `status` (`ok`, `damaged`, `unavailable`), the focused song
    /// of the list (`focused`, a path), the collection shown (`shown`) and per collection its
    /// members with artist and title (empty for a member that is not in the library: `missing`).
    pub fn collections_view(&self) -> serde_json::Value {
        use serde_json::json;
        let Some(c) = self.collections.as_ref() else { return json!({"status": "unavailable", "lists": [], "evening": {"id": null, "members": []}}) };
        let focused = self.songs.focused_path();
        let lists: Vec<_> = c
            .collections()
            .into_iter()
            .map(|v| {
                let members: Vec<_> = v
                    .members
                    .iter()
                    .map(|(id, missing)| {
                        let e = self.songs.find(id);
                        json!({"id": id, "missing": missing, "artist": e.map_or("", |e| e.artist.as_str()),
                               "title": e.map_or("", |e| e.title.as_str()), "audio_only": e.is_some_and(|e| e.audio_only)})
                    })
                    .collect();
                json!({"id": v.id, "name": v.name, "count": v.members.len(), "missing": v.members.iter().filter(|m| m.1).count(),
                       "has_focused": focused.is_some_and(|f| v.members.iter().any(|m| m.0 == f)), "members": members})
            })
            .collect();
        let status = if c.damaged() { "damaged" } else { "ok" };
        let evening = c.evening().map_or(json!({"id": null, "members": []}), |v| {
            let members: Vec<_> = v.members.iter().map(|(id, missing)| self.evening_entry(id, *missing)).collect();
            json!({"id": v.id, "members": members})
        });
        json!({"status": status, "focused": focused, "shown": self.songs.collection_id(), "lists": lists, "evening": evening})
    }

    /// One entry of the evening list for the views: the song's names (empty for a song that is not
    /// in the library) and why it cannot be sung now (`missing`, `unplayable`; null when it can).
    fn evening_entry(&self, id: &str, missing: bool) -> serde_json::Value {
        let e = self.songs.find(id);
        serde_json::json!({"id": id, "missing": missing, "artist": e.map_or("", |e| e.artist.as_str()),
            "title": e.map_or("", |e| e.title.as_str()), "audio_only": e.is_some_and(|e| e.audio_only),
            "unplayable": self.unplayable(id, missing)})
    }

    /// The singing evening in progress and its offer, for the result screen and the state query:
    /// `active`, `pos` (0-based) and `current` (the entry sung), `count`, `offer` {`next`, `skipped`: entries with
    /// `pos` and `reason`} (null before the result is on show).
    pub fn evening_json(&self) -> serde_json::Value {
        use serde_json::json;
        let members = self.evening_members();
        let entry = |pos: usize| members.get(pos).map_or(json!(null), |(id, missing)| {
            let mut v = self.evening_entry(id, *missing);
            v["pos"] = json!(pos);
            v
        });
        let run = self.evening.as_ref();
        let offer = run.and_then(|r| r.offer.as_ref()).map(|o| {
            let skipped: Vec<_> = o.skipped.iter().map(|k| {
                let mut v = entry(k.pos);
                v["reason"] = json!(k.reason);
                v
            }).collect();
            json!({"next": o.next.map(&entry), "skipped": skipped})
        });
        json!({"active": run.is_some(), "pos": run.map(|r| r.pos), "current": run.map_or(json!(null), |r| entry(r.pos)), "count": members.len(), "offer": offer})
    }

    /// The song list follows the collections: its chips, and the collection it shows.
    pub fn sync_collections(&mut self) {
        let id = self.songs.collection_id().map(String::from);
        // a deleted collection is no longer shown
        let _ = self.push_collections(id);
    }

    /// Hand the lists to the song list and show collection `id` (`None`: all songs).
    fn push_collections(&mut self, id: Option<String>) -> Result<(), &'static str> {
        let views = self.collections.as_ref().ok_or("collections-unavailable")?.collections();
        let mut memberships: HashMap<String, Vec<String>> = HashMap::new();
        for v in &views {
            for (song, _) in &v.members {
                memberships.entry(song.clone()).or_default().push(v.name.clone());
            }
        }
        let shown = match id {
            None => None,
            Some(id) => match views.iter().find(|v| v.id == id) {
                Some(v) => Some(Shown {
                    id: v.id.clone(),
                    name: v.name.clone(),
                    members: v.members.iter().filter(|m| !m.1).map(|m| m.0.clone()).collect(),
                    missing: v.members.iter().filter(|m| m.1).count(),
                }),
                None if self.songs.collection_id() == Some(id.as_str()) => None,
                None => return Err("no-such-list"),
            },
        };
        self.songs.set_collections(memberships, shown);
        Ok(())
    }

    /// The key the song at `path` is sung in (#862); 0 for a song without one.
    pub fn song_key(&self, path: &str) -> i8 {
        self.keys.as_ref().map_or(0, |k| k.get(path))
    }

    /// The key picker is on show.
    pub fn key_picking(&self) -> bool {
        self.key_pick.is_some()
    }

    /// State of the key picker for the view: song path, the key; null while closed.
    pub fn key_pick_json(&self) -> serde_json::Value {
        match &self.key_pick {
            Some((path, key)) => {
                let e = self.songs.find(path);
                serde_json::json!({"path": path, "artist": e.map(|e| &e.artist), "title": e.map(|e| &e.title), "key": key,
                    "min": -crate::shift::MAX_KEY, "max": crate::shift::MAX_KEY})
            }
            None => serde_json::Value::Null,
        }
    }

    fn set_pick_key(&mut self, key: i8) -> Reply {
        let Some((path, now)) = self.key_pick.as_mut() else { return Reply::Err("no-key-picker") };
        if key.unsigned_abs() > crate::shift::MAX_KEY as u8 {
            return Reply::Err("key-out-of-range");
        }
        if key == *now {
            return Reply::Err("key-limit");
        }
        if let Some(keys) = self.keys.as_mut() {
            if let Err(code) = keys.set(path, key) {
                return Reply::Err(code);
            }
        }
        *now = key;
        Reply::Ok
    }

    /// The key picker takes the directions, confirm (sing the song in that key) and cancel.
    fn key_pick_command(&mut self, cmd: &Command, fx: &mut Vec<Effect>) -> Option<Reply> {
        let (_, now) = self.key_pick.clone()?;
        Some(match cmd {
            Command::State => return None,
            Command::Navigate(Dir::Left) => self.set_pick_key((now - 1).max(-crate::shift::MAX_KEY)),
            Command::Navigate(Dir::Right) => self.set_pick_key((now + 1).min(crate::shift::MAX_KEY)),
            Command::Key(Some(k)) => self.set_pick_key(*k),
            Command::Key(None) => Reply::Ok,
            Command::Abort => {
                self.key_pick = None;
                Reply::Ok
            }
            Command::Select => {
                self.key_pick = None;
                return self.songs_command(&Command::Select, fx);
            }
            _ => Reply::Err("choice-open"),
        })
    }

    /// The surprise pick: a random song of the list as shown, none sung within [`SURPRISE_COOLDOWN_MS`] of `now`.
    pub fn surprise(&mut self, seed: u64, now: u64) -> bool {
        let sung = self.highscores.as_ref();
        let songs = &mut self.songs;
        let recent = |keys: &[String]| sung.is_some_and(|h| h.facts(keys, false).1.is_some_and(|t| t.saturating_add(SURPRISE_COOLDOWN_MS) > now));
        songs.surprise(seed, &recent)
    }

    /// Record holder and last sung time of the song at `path` for the list row, as JSON.
    pub fn song_facts(&self, path: &str) -> serde_json::Value {
        let keys = self.songs.highscore_keys(path);
        let (record, last) = self.highscores.as_ref().map_or((None, None), |h| h.facts(&keys, self.songs.contour_scored(path)));
        serde_json::json!({"record": record.map(|(name, points)| serde_json::json!({"name": name, "points": points})), "last_sung_ms": last})
    }

    fn songs_command(&mut self, cmd: &Command, fx: &mut Vec<Effect>) -> Option<Reply> {
        if let Some(r) = self.key_pick_command(cmd, fx) {
            return Some(r);
        }
        // Tonart: the key picker of the focused song opens (a key given is set at once)
        if let Command::Key(k) = cmd {
            if self.loading || self.songs.choosing() || self.songs.keyboard_open() {
                return Some(Reply::Err("not-available"));
            }
            let path = self.songs.focused_path()?.to_string();
            self.key_pick = Some((path.clone(), self.song_key(&path)));
            return Some(match k {
                Some(k) => self.set_pick_key(*k),
                None => Reply::Ok,
            });
        }
        // the reason of a refused choice stays until the next command; cancel only dismisses it
        if !matches!(cmd, Command::State | Command::Abort) {
            self.songs.dismiss();
        }
        if self.songs.choosing() {
            // the choice between singing now and preparing takes the cursor, confirm and cancel
            return match cmd {
                Command::State => None,
                Command::Navigate(d) => Some(if self.songs.choice_move(*d) { Reply::Ok } else { Reply::Err("no-focus") }),
                Command::Abort => {
                    self.songs.close_choice();
                    Some(Reply::Ok)
                }
                Command::Select => Some(match self.songs.take_choice() {
                    Ok(Some(c)) => {
                        self.evening = None;
                        self.score = None;
                        self.score2 = None;
                        self.start_chosen(c, fx);
                        Reply::Ok
                    }
                    Ok(None) => Reply::Ok,
                    Err(code) => Reply::Err(code),
                }),
                _ => Some(Reply::Err("choice-open")),
            };
        }
        let moved = match cmd {
            Command::Abort if self.load_error.is_some() => self.load_error.take().is_some(),
            Command::Navigate(d) if self.songs.keyboard_open() => self.songs.keyboard_move(*d),
            Command::Select if self.songs.keyboard_open() => self.songs.keyboard_press(),
            Command::Abort if self.songs.back() => true,
            Command::Cancel => {
                return Some(if self.songs.cancel_preparation() { Reply::Ok } else { Reply::Err("nothing-to-cancel") })
            }
            Command::Search(s) => return Some(if self.songs.search(s) { Reply::Ok } else { Reply::Err("nothing-to-search") }),
            Command::Filter(f) => return Some(if self.songs.filter(f.clone()) { Reply::Ok } else { Reply::Err("nothing-to-search") }),
            Command::Group(by) => {
                return Some(if match by {
                    None => self.songs.toggle_group(),
                    Some(GroupBy::None) => self.songs.set_group(None),
                    Some(GroupBy::By(g)) => self.songs.set_group(Some(*g)),
                } {
                    Reply::Ok
                } else {
                    Reply::Err("nothing-to-search")
                })
            }
            Command::Navigate(Dir::Down) => self.songs.down(),
            Command::Navigate(Dir::Up) => self.songs.up(),
            Command::Navigate(Dir::Left | Dir::Right) => false,
            Command::Page(Dir::Down) => self.songs.page_down(),
            Command::Page(Dir::Up) => self.songs.page_up(),
            Command::Sort => self.songs.toggle_sort(),
            Command::Rescan => return Some(self.songs.rescan(self.scan_delay).map_or_else(Reply::Err, |()| Reply::Ok)),
            Command::Surprise => {
                let seed = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map_or(1, |d| d.as_nanos() as u64);
                return Some(if self.surprise(seed, now_ms()) { Reply::Ok } else { Reply::Err("no-surprise") });
            }
            Command::Export => return Some(self.songs.export().map_or_else(Reply::Err, |()| Reply::Ok)),
            Command::Select => {
                if self.loading {
                    return Some(Reply::Err("song-loading"));
                }
                // a plain audio file that is not prepared: sing it now or prepare it first
                if self.songs.open_choice() {
                    return Some(Reply::Ok);
                }
                // an outdated prepared song is prepared again (ADR-0032)
                match self.songs.prepare() {
                    Ok(true) => return Some(Reply::Ok),
                    Err(code) => return Some(Reply::Err(code)),
                    Ok(false) => {}
                }
                return Some(match self.songs.choose() {
                    Ok(c) => {
                        self.evening = None;
                        self.score = None;
                        self.score2 = None;
                        self.start_chosen(c, fx);
                        Reply::Ok
                    }
                    Err(code) => Reply::Err(code),
                });
            }
            Command::EveningStart(pos) => return Some(self.evening_start(*pos, fx)),
            _ => return None,
        };
        Some(if moved { Reply::Ok } else { Reply::Err("no-focus") })
    }

    /// Open the song selection.
    fn open_songs(&mut self, fx: &mut Vec<Effect>) {
        self.songs.start(self.folder.as_deref(), self.scan_delay);
        self.goto(Screen::Songs, fx);
    }

    fn open_players(&mut self, fx: &mut Vec<Effect>) {
        self.sync_party_setup();
        if !self.setup.difficulty_initialized {
            self.setup.difficulties = [self.difficulty; crate::players::MAX_PLAYERS];
            self.setup.difficulty_initialized = true;
        }
        self.setup.open();
        self.goto(Screen::Players, fx);
    }

    /// The player setup takes the directions, confirm and cancel.
    fn players_command(&mut self, cmd: &Command, fx: &mut Vec<Effect>) -> Option<Reply> {
        let outcome = match cmd {
            Command::Navigate(d) => Ok(self.setup.navigate(*d)),
            Command::Select => self.setup.confirm(),
            Command::Abort if self.setup.close_wheel() => Ok(Outcome::Moved),
            _ => return None,
        };
        Some(match outcome {
            Ok(Outcome::Moved) => Reply::Ok,
            Ok(Outcome::Changed) => {
                fx.push(Effect::SetPlayers);
                Reply::Ok
            }
            Ok(Outcome::Continue) if self.setup.party.selected => self.party_start(fx),
            Ok(Outcome::Resume) => {
                self.goto(Screen::Party, fx);
                Reply::Ok
            }
            Ok(Outcome::Continue) => {
                self.open_songs(fx);
                Reply::Ok
            }
            Err(code) => Reply::Err(code),
        })
    }

    /// The song sources the setup offers: the evening list, every collection, the song list.
    fn sync_party_setup(&mut self) {
        let mut sources = vec![PartySource::Evening];
        if let Some(c) = self.collections.as_ref() {
            sources.extend(c.collections().into_iter().map(|v| PartySource::Collection(v.id)));
        }
        sources.push(PartySource::Pick);
        // a Medley draws its songs itself: it has no "pick in the list"
        if !sources.contains(&self.setup.party.source) || (self.setup.party.round_type == RoundType::Medley && self.setup.party.source == PartySource::Pick) {
            self.setup.party.source = PartySource::Evening;
        }
        self.setup.sources = sources;
        self.setup.resumable = self.party.is_some();
    }

    /// The setup as the state query and the setup screen show it: the name of the chosen collection too.
    pub fn players_view(&self) -> serde_json::Value {
        let mut v = self.setup.view();
        if let (PartySource::Collection(id), Some(c)) = (&self.setup.party.source, self.collections.as_ref()) {
            v["party"]["collection_name"] = c.collections().into_iter().find(|l| l.id == *id).map(|l| l.name).into();
        }
        v
    }

    /// A new evening with the entrants of the setup.
    fn party_start(&mut self, fx: &mut Vec<Effect>) -> Reply {
        let entrants = (0..self.setup.count())
            .map(|i| {
                let p = &self.setup.roster.profiles[i];
                party::Entrant { name: self.setup.display_name(i), colour: p.colour, avatar: p.avatar }
            })
            .collect();
        let seed = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map_or(1, |d| d.as_nanos() as u64);
        self.party = Some(party::Run::new(&self.setup.party, entrants, seed));
        self.load_error = None;
        fx.push(Effect::SetParty);
        self.goto(Screen::Party, fx);
        Reply::Ok
    }

    /// The songs the round may take: the evening list or the collection, playable ones only.
    fn party_candidates(&self, run: &party::Run) -> Vec<String> {
        let members = match &run.source {
            PartySource::Evening => self.evening_members(),
            PartySource::Collection(id) => self.collections.as_ref().and_then(|c| c.collections().into_iter().find(|v| v.id == *id)).map(|v| v.members).unwrap_or_default(),
            PartySource::Pick => Vec::new(),
        };
        // a Medley cuts excerpts from the notes of a song's own `.txt`: plain audio files are left out
        let medley = run.round_type == RoundType::Medley;
        members
            .into_iter()
            .filter(|(id, missing)| self.unplayable(id, *missing).is_none() && !(medley && self.songs.find(id).is_none_or(|e| e.audio_only)))
            .map(|(id, _)| id)
            .collect()
    }

    /// The round announced is asked for. A song drawn from a source needs the library, which only
    /// the song list keeps loaded: else it is scanned first and the round starts after it.
    fn party_sing(&mut self, fx: &mut Vec<Effect>) -> Reply {
        if self.loading {
            return Reply::Err("song-loading");
        }
        let Some(run) = self.party.as_ref().filter(|r| r.phase == PartyPhase::Next) else { return Reply::Err("nothing-to-select") };
        self.load_error = None;
        if run.source != PartySource::Pick && !self.songs.complete() {
            if !self.songs.scanning() {
                self.songs.start(self.folder.as_deref(), self.scan_delay);
            }
            if self.songs.scanning() {
                self.party_wait = true;
                return Reply::Ok;
            }
        }
        self.party_launch(fx)
    }

    /// Per-frame poll after [`App::poll_songs`]: the round waiting for the library starts.
    pub fn poll_party(&mut self) -> Vec<Effect> {
        let mut fx = Vec::new();
        if self.party_wait && !self.songs.scanning() {
            self.party_wait = false;
            self.party_launch(&mut fx);
        }
        fx
    }

    /// The Duell announced is sung: the song comes from the source, or the players pick it.
    fn party_launch(&mut self, fx: &mut Vec<Effect>) -> Reply {
        let Some(run) = self.party.as_ref().filter(|r| r.phase == PartyPhase::Next) else { return Reply::Err("nothing-to-select") };
        if run.source == PartySource::Pick {
            self.open_songs(fx);
            self.party_pick = true;
            return Reply::Ok;
        }
        // without a library no source can be judged empty
        if !self.songs.complete() {
            self.load_error = Some("songs-failed".into());
            return Reply::Err("songs-failed");
        }
        if run.round_type == RoundType::Medley {
            let picks = run.choose_medley(&self.party_candidates(run));
            let mut chosen: Vec<Chosen> = picks.iter().filter_map(|p| self.songs.choose_path(p).ok()).collect();
            if chosen.is_empty() {
                self.load_error = Some("nothing-to-sing".into());
                return Reply::Err("nothing-to-sing");
            }
            let first = chosen.remove(0);
            self.medley_extra = chosen;
            self.start_chosen(first, fx);
            return Reply::Ok;
        }
        let Some(song) = run.choose_song(&self.party_candidates(run)) else {
            self.load_error = Some("nothing-to-sing".into());
            return Reply::Err("nothing-to-sing");
        };
        match self.songs.choose_path(&song) {
            Ok(c) => {
                self.start_chosen(c, fx);
                Reply::Ok
            }
            Err(code) => {
                self.load_error = Some(code.into());
                Reply::Err(code)
            }
        }
    }

    /// The Duell ended: the table is updated and shown.
    fn party_round_sung(&mut self, score: Score, score2: Option<Score>) -> Vec<Effect> {
        let mut fx = vec![Effect::SetParty];
        let sung = |s: &Score| party::Sung { points: s.points, line: s.best_line, streak: s.streak };
        // a missing channel scores nothing
        let second = score2.as_ref().map(sung).unwrap_or_default();
        if let Some(run) = self.party.as_mut() {
            run.finish([sung(&score), second]);
        }
        self.score = Some(score);
        self.score2 = score2;
        // the round did not come from the song list: cancel later leads to the menu, not there
        self.from_list = false;
        self.goto(Screen::Party, &mut fx);
        fx
    }

    /// The party screens: confirm sings, goes on or ends the evening, cancel goes back to the setup.
    fn party_command(&mut self, cmd: &Command, fx: &mut Vec<Effect>) -> Option<Reply> {
        let phase = self.party.as_ref()?.phase;
        match cmd {
            Command::Select => match self.items().get(self.focus).copied() {
                Some("party-sing") => Some(self.party_sing(fx)),
                Some("party-next") => {
                    if let Some(run) = self.party.as_mut() {
                        run.advance();
                    }
                    self.focus = 0;
                    fx.push(Effect::SetParty);
                    Some(Reply::Ok)
                }
                Some("party-end" | "party-done") => Some(self.party_end(fx)),
                _ => Some(Reply::Err("nothing-to-select")),
            },
            Command::Abort => {
                if self.loading {
                    self.loading = false;
                    self.chosen = None;
                    self.party_abandon(fx);
                    return Some(Reply::Ok);
                }
                if phase == PartyPhase::Podium {
                    return Some(self.party_end(fx));
                }
                self.open_players(fx);
                Some(Reply::Ok)
            }
            _ => None,
        }
    }

    /// The evening is over (or given up): it is dropped and the menu shows.
    fn party_end(&mut self, fx: &mut Vec<Effect>) -> Reply {
        self.party = None;
        self.load_error = None;
        fx.push(Effect::SetParty);
        self.goto(Screen::Menu, fx);
        Reply::Ok
    }

    /// The type of the party round being sung; none outside one.
    pub fn party_round(&self) -> Option<RoundType> {
        self.party.as_ref().filter(|r| r.phase == PartyPhase::Singing).map(|r| r.round_type)
    }

    /// The party evening for the state query and the party screens; null without one.
    pub fn party_view(&self) -> serde_json::Value {
        let Some(run) = self.party.as_ref() else { return serde_json::Value::Null };
        let mut v = run.view();
        v["error"] = self.load_error.clone().into();
        v["loading_songs"] = self.party_wait.into();
        v
    }

    /// What the host stores as `party.json`: the setup of the party and the evening in progress.
    pub fn party_store(&self) -> String {
        party::store(&self.setup.party, self.party.as_ref())
    }

    /// Take what `party.json` holds; false (nothing taken) when it is damaged.
    pub fn load_party(&mut self, text: &str) -> bool {
        let Some((config, run)) = party::load(text) else { return false };
        self.setup.party = config;
        self.setup.resumable = run.is_some();
        self.party = run;
        if self.setup.party.selected {
            self.setup.roster.open_mic = false;
        }
        self.setup.open();
        true
    }

    /// The store key of the song in use (loading, being sung or its result on show).
    fn in_use(&self) -> Vec<String> {
        let using = self.loading || matches!(self.screen, Screen::Voice | Screen::Play | Screen::Result);
        self.chosen.as_ref().filter(|_| using).and_then(|c| self.songs.store_key(c)).into_iter().collect()
    }

    fn set_budget(&mut self, budget: Option<u64>) {
        self.storage_budget = budget;
        self.songs.set_storage_budget(budget);
        self.stems_retry = true;
    }

    /// Open the dialog of `free-space`: the plan of the budget, nothing removed yet.
    fn open_storage(&mut self) {
        let budget = self.storage_budget;
        let mut dialog = Storage { budget, plan: None, names: Vec::new(), error: None, done: None };
        if let Some(b) = budget {
            match self.songs.storage_plan(b, &self.in_use(), &self.evening_ids()) {
                Ok(plan) => {
                    dialog.names = self.songs.storage_names(&plan);
                    dialog.plan = Some(plan);
                }
                Err(code) => dialog.error = Some(code),
            }
        }
        self.storage = Some(dialog);
    }

    /// While the dialog of `free-space` is open: confirm removes what it shows, cancel closes it.
    fn storage_command(&mut self, cmd: &Command) -> Option<Reply> {
        let dialog = self.storage.as_ref()?;
        match cmd {
            Command::State => None,
            Command::Select if dialog.done.is_none() && dialog.plan.as_ref().is_some_and(|p| !p.evict.is_empty()) => {
                let budget = dialog.budget?;
                let reply = match self.songs.storage_evict(budget, &self.in_use(), &self.evening_ids()) {
                    Ok((plan, applied)) => {
                        let ok = |a: &&evict::Applied| matches!(a.status, "deleted" | "vanished");
                        let freed = plan.evict.iter().filter(|i| applied.iter().filter(ok).any(|a| a.key == i.key)).map(|i| i.size).sum();
                        let removed = applied.iter().filter(ok).count();
                        self.stems_retry = true;
                        if let Some(d) = self.storage.as_mut() {
                            d.done = Some((removed, freed, applied.len() - removed));
                            d.plan = None;
                            d.names.clear();
                        }
                        Reply::Ok
                    }
                    Err(code) => Reply::Err(code),
                };
                Some(reply)
            }
            Command::Select | Command::Abort | Command::Cancel => {
                self.storage = None;
                Some(Reply::Ok)
            }
            Command::Navigate(_) => Some(Reply::Ok),
            _ => None,
        }
    }

    /// A preparation finished: with a budget set, the oldest results go until it holds. The song
    /// just prepared and the one in use stay.
    fn evict_after_preparation(&mut self) {
        let Some(budget) = self.storage_budget else { return };
        let mut keep = self.in_use();
        keep.extend(self.songs.last_stored());
        let _ = self.songs.storage_evict(budget, &keep, &self.evening_ids());
    }

    /// The background made the stems of the song `path`: with a budget set, the entries the player
    /// wants least go until it holds; this song and the one in use stay. True when something had to
    /// go (the store is full: the background then only works for wanted songs).
    pub fn stems_made(&mut self, path: &str) -> bool {
        let Some(budget) = self.storage_budget else { return false };
        let mut keep = self.in_use();
        keep.extend(self.songs.store_keys_of(&[path.to_string()]));
        let listed = self.evening_ids();
        match self.songs.storage_plan(budget, &keep, &listed) {
            Ok(plan) if !plan.evict.is_empty() => self.songs.storage_evict(budget, &keep, &listed).is_ok(),
            _ => false,
        }
    }

    /// While a name is entered, up/down turn the wheel, confirm applies and cancel skips.
    fn name_command(&mut self, cmd: &Command) -> Option<Reply> {
        if !self.entering_name() {
            return None;
        }
        let h = self.highscores.as_mut()?;
        match cmd {
            Command::Navigate(d) => h.turn(matches!(d, Dir::Down | Dir::Right)),
            Command::Select => return Some(h.confirm().map_or_else(Reply::Err, |()| Reply::Ok)),
            Command::Abort => h.leave(),
            _ => return None,
        }
        Some(Reply::Ok)
    }

    pub fn dispatch(&mut self, cmd: Command) -> (Reply, Vec<Effect>) {
        let mut fx = Vec::new();
        if let Command::List(c) = &cmd {
            let reply = match self.collections.as_mut() {
                None => Reply::Err("collections-unavailable"),
                Some(l) => l.run(c).map_or_else(Reply::Err, Reply::Data),
            };
            if matches!(reply, Reply::Data(_)) {
                self.sync_collections();
            }
            return (reply, fx);
        }
        if let Command::ShowCollection(id) = &cmd {
            return (self.push_collections(id.clone()).map_or_else(Reply::Err, |()| Reply::Ok), fx);
        }
        // while the game listens for a voice, confirm or cancel ends it and the focus stays
        if self.screen == Screen::Settings && self.mic_assign.is_some() {
            match cmd {
                Command::Select | Command::Abort => {
                    self.mic_assign = None;
                    return (Reply::Ok, fx);
                }
                Command::Navigate(_) => return (Reply::Ok, fx),
                _ => {}
            }
        }
        let items = self.items();
        if self.screen == Screen::Players {
            if let Some(reply) = self.players_command(&cmd, &mut fx) {
                return (reply, fx);
            }
        }
        if self.screen == Screen::Party {
            if let Some(reply) = self.party_command(&cmd, &mut fx) {
                return (reply, fx);
            }
        }
        if self.screen == Screen::Songs && !self.loading && !self.songs.choosing() && self.key_pick.is_none() {
            match cmd {
                Command::Players => {
                    self.open_players(&mut fx);
                    return (Reply::Ok, fx);
                }
                Command::NextSinger if self.setup.takes_turns() => {
                    self.setup.next_turn();
                    return (Reply::Ok, fx);
                }
                _ => {}
            }
        }
        if self.screen == Screen::Songs {
            if let Some(reply) = self.songs_command(&cmd, &mut fx) {
                return (reply, fx);
            }
        }
        if let Some(reply) = self.name_command(&cmd) {
            return (reply, fx);
        }
        if let Some(reply) = self.storage_command(&cmd) {
            return (reply, fx);
        }
        let reply = match cmd {
            Command::State => Reply::State,
            Command::List(_) | Command::ShowCollection(_) => unreachable!("answered before the screens"),
            Command::NextSinger => Reply::Err("no-other-singer"),
            Command::Players => Reply::Err("not-on-songs-screen"),
            Command::Voice(v) => match v.as_str() {
                "P1" => self.choose_voice(0, &mut fx),
                "P2" => self.choose_voice(1, &mut fx),
                _ => Reply::Err("invalid-voice"),
            },
            Command::Calibrate | Command::Accept | Command::Cancel if self.calibration_state().is_err() => {
                Reply::Err("not-on-calibration-screen")
            }
            Command::Calibrate => self.calibrate(&mut fx),
            Command::Accept => self.accept(&mut fx),
            Command::Cancel => {
                self.leave_calibration(&mut fx);
                Reply::Ok
            }
            Command::Page(_) | Command::Sort | Command::Group(_) | Command::Rescan | Command::Surprise | Command::Export | Command::Key(_) | Command::Search(_) | Command::Filter(_) | Command::EveningStart(_) => Reply::Err("not-on-songs-screen"),
            Command::Navigate(d) => {
                if items.is_empty() {
                    Reply::Err("no-focus")
                } else {
                    let n = items.len();
                    match d {
                        Dir::Down => self.focus = (self.focus + 1) % n,
                        Dir::Up => self.focus = (self.focus + n - 1) % n,
                        Dir::Left | Dir::Right if self.screen == Screen::Settings => {
                            let id = items.get(self.focus).copied().unwrap_or("");
                            match (self.column, d) {
                                (false, Dir::Right) if id != "back" => self.settings_column(true),
                                (true, Dir::Left) if opens_something(id) => self.settings_column(false),
                                (true, _) => return (self.change(id, d == Dir::Left, &mut fx), fx),
                                _ => {}
                            }
                        }
                        Dir::Left | Dir::Right => return (Reply::Err("no-focus"), fx),
                    }
                    if self.screen == Screen::Settings {
                        self.settings_follow();
                    }
                    Reply::Ok
                }
            }
            Command::Select => match (self.screen, items.get(self.focus).copied()) {
                (Screen::Start, _) => {
                    self.goto(Screen::Menu, &mut fx);
                    Reply::Ok
                }
                (Screen::Menu, Some("play")) => {
                    self.rep += 1;
                    self.session = None;
                    fx.push(Effect::SongSelected { song: FIXTURE_SONG, rep: self.rep });
                    self.goto(Screen::Play, &mut fx);
                    Reply::Ok
                }
                (Screen::Menu, Some("settings")) => {
                    self.goto(Screen::Settings, &mut fx);
                    Reply::Ok
                }
                (Screen::Menu, Some("songs")) => {
                    self.open_players(&mut fx);
                    Reply::Ok
                }
                (Screen::Menu, Some("quit")) => {
                    fx.push(Effect::Quit);
                    Reply::Ok
                }
                (Screen::Settings, Some("back")) if !self.column => {
                    self.goto(Screen::Menu, &mut fx);
                    Reply::Ok
                }
                (Screen::Settings, Some(_)) if !self.column => {
                    self.settings_column(true);
                    Reply::Ok
                }
                (Screen::Settings, Some(id)) => self.change(id, false, &mut fx),
                (Screen::Calibration, Some("calibrate" | "retry")) => self.calibrate(&mut fx),
                (Screen::Calibration, Some("accept")) => self.accept(&mut fx),
                (Screen::Calibration, Some("cancel")) => {
                    self.leave_calibration(&mut fx);
                    Reply::Ok
                }
                (Screen::Voice, Some("voice-p1")) => self.choose_voice(0, &mut fx),
                (Screen::Voice, Some("voice-p2")) => self.choose_voice(1, &mut fx),
                (Screen::Play, Some("resume")) => self.sing(Sing::Resume, &mut fx),
                (Screen::Play, Some("restart")) => self.sing(Sing::Restart, &mut fx),
                (Screen::Play, Some("abort")) => return self.dispatch(Command::Abort),
                (Screen::Result, Some("evening-next")) => self.evening_next(&mut fx),
                (Screen::Result, Some("back")) if self.from_list => {
                    self.leave_song(&mut fx);
                    Reply::Ok
                }
                (Screen::Result, Some("back")) => {
                    self.goto(Screen::Menu, &mut fx);
                    Reply::Ok
                }
                _ => Reply::Err("nothing-to-select"),
            },
            Command::Start => {
                if self.screen != Screen::Play {
                    Reply::Err("not-on-play-screen")
                } else if self.singing() {
                    Reply::Err("already-playing")
                } else {
                    self.session = Some(SessionState::Playing);
                    self.score = None;
                    self.score2 = None;
                    fx.push(Effect::StartAudio);
                    Reply::Ok
                }
            }
            Command::Pause => self.sing(Sing::Pause, &mut fx),
            Command::Resume => self.sing(Sing::Resume, &mut fx),
            Command::Restart => self.sing(Sing::Restart, &mut fx),
            Command::Abort => {
                self.stop(&mut fx);
                self.loading = false;
                if self.from_list {
                    if self.screen == Screen::Play {
                        self.prepare_after_sing_along();
                    }
                    self.leave_song(&mut fx);
                    return (Reply::Ok, fx);
                }
                self.songs.cancel();
                self.load_error = None;
                if self.screen == Screen::Settings && self.column {
                    self.settings_column(false);
                    Reply::Ok
                } else if self.screen == Screen::Calibration {
                    self.leave_calibration(&mut fx);
                    Reply::Ok
                } else if matches!(self.screen, Screen::Start | Screen::Menu) {
                    Reply::Ok
                } else if self.screen == Screen::Songs && self.party_pick && self.party.is_some() {
                    self.goto(Screen::Party, &mut fx);
                    Reply::Ok
                } else {
                    self.goto(Screen::Menu, &mut fx);
                    Reply::Ok
                }
            }
            Command::Quit => {
                self.stop(&mut fx);
                self.loading = false;
                if self.calibration == Phase::Running {
                    fx.push(Effect::StopCalibration);
                }
                self.songs.cancel();
                fx.push(Effect::Quit);
                Reply::Ok
            }
            Command::Folder(p) if !crate::prefs::valid_folder(&p) => Reply::Err("invalid-folder"),
            Command::Folder(p) => {
                self.folder = Some(p.clone());
                fx.push(Effect::SetFolder(p));
                self.lyrics_question = !self.online_lyrics_asked || self.genre_question();
                Reply::Ok
            }
            Command::LyricsAnswer(None) => {
                self.genre_deferred |= self.genre_question();
                self.lyrics_question = false;
                Reply::Ok
            }
            Command::LyricsAnswer(Some(on)) => {
                // the genre question alone leaves the lyrics lookup as it is; the first question
                // covers both
                if !self.genre_question() {
                    self.online_lyrics = on;
                    self.online_lyrics_asked = true;
                    fx.push(Effect::SetOnlineLyrics(on));
                }
                self.set_online_genre(on, &mut fx);
                self.lyrics_question = false;
                Reply::Ok
            }
            Command::Setting { key, value } if key == "output" => {
                let r = self.devices.choose(Kind::Output, &value);
                Self::device_chosen(Kind::Output, r, &mut fx)
            }
            Command::Setting { key, value } if key == "microphone" || key == "microphone-2" => {
                self.choose_mic(usize::from(key == "microphone-2"), &value, &mut fx)
            }
            Command::Setting { key, value } => match (key.as_str(), LOCALES.iter().find(|l| **l == value)) {
                ("locale", Some(l)) => {
                    self.locale = l;
                    fx.push(Effect::SetLocale(l));
                    Reply::Ok
                }
                ("locale", None) => Reply::Err("unsupported-locale"),
                ("difficulty", _) => match DIFFICULTIES.iter().find(|d| **d == value) {
                    Some(d) => {
                        self.difficulty = d;
                        self.setup.difficulty_initialized = false;
                        fx.push(Effect::SetDifficulty(d));
                        Reply::Ok
                    }
                    None => Reply::Err("unsupported-difficulty"),
                },
                ("song-wishes", _) => match value.as_str() {
                    "on" | "off" => {
                        self.set_song_wishes(value == "on", &mut fx);
                        Reply::Ok
                    }
                    _ => Reply::Err("unsupported-value"),
                },
                ("write-song-files", _) => match value.as_str() {
                    "on" | "off" => {
                        self.write_song_files = value == "on";
                        fx.push(Effect::SetWriteSongFiles(self.write_song_files));
                        Reply::Ok
                    }
                    _ => Reply::Err("unsupported-value"),
                },
                ("online-lyrics", _) => match value.as_str() {
                    "on" | "off" => {
                        self.online_lyrics = value == "on";
                        self.online_lyrics_asked = true;
                        self.lyrics_question = false;
                        fx.push(Effect::SetOnlineLyrics(self.online_lyrics));
                        Reply::Ok
                    }
                    _ => Reply::Err("unsupported-value"),
                },
                ("online-genre", _) => match value.as_str() {
                    "on" | "off" => {
                        self.set_online_genre(value == "on", &mut fx);
                        self.lyrics_question = false;
                        Reply::Ok
                    }
                    _ => Reply::Err("unsupported-value"),
                },
                ("storage-budget", _) => match (value.as_str(), value.parse::<u64>()) {
                    ("off", _) | (_, Ok(0)) => {
                        self.set_budget(None);
                        fx.push(Effect::SetStorageBudget(None));
                        Reply::Ok
                    }
                    (_, Ok(b)) if b <= usn_settings::MAX_BUDGET => {
                        self.set_budget(Some(b));
                        fx.push(Effect::SetStorageBudget(Some(b)));
                        Reply::Ok
                    }
                    _ => Reply::Err("unsupported-value"),
                },
                ("song-vocals", _) => match value.parse::<u8>() {
                    Ok(v) if v <= 100 => {
                        self.song_vocals = v;
                        fx.push(Effect::SetSongVocals(v));
                        Reply::Ok
                    }
                    _ => Reply::Err("unsupported-value"),
                },
                ("mic-sensitivity", _) => match value.parse::<u8>() {
                    Ok(v) if v <= crate::capture::SENSITIVITY_MAX => {
                        self.mic_sensitivity = v;
                        fx.push(Effect::SetMicSensitivity(v));
                        Reply::Ok
                    }
                    _ => Reply::Err("unsupported-value"),
                },
                ("mic-left" | "mic-right", _) => match value.parse::<u8>() {
                    Ok(v) if v <= 2 => {
                        let mut map = self.mic_channels;
                        map[usize::from(key == "mic-right")] = v;
                        self.set_mic_channels(map);
                        fx.push(Effect::SetMicChannels(self.mic_channels));
                        Reply::Ok
                    }
                    _ => Reply::Err("unsupported-value"),
                },
                ("voice-level", _) => match value.parse::<u8>() {
                    Ok(v) if u32::from(v) <= crate::voice::STEPS => {
                        self.voice_level = v;
                        fx.push(Effect::SetVoiceLevel(v));
                        Reply::Ok
                    }
                    _ => Reply::Err("unsupported-value"),
                },
                ("voice-preset", _) => match value.parse::<u8>() {
                    Ok(v) if usize::from(v) < crate::voicefx::PRESETS.len() => {
                        self.voice_preset = v;
                        fx.push(Effect::SetVoicePreset(v));
                        Reply::Ok
                    }
                    _ => Reply::Err("unsupported-value"),
                },
                ("output-offset", _) => match value.parse::<u16>() {
                    Ok(v) if u32::from(v) <= OUTPUT_OFFSET_MAX => {
                        self.output_offset_ms = v;
                        fx.push(Effect::SetOutputOffset(v));
                        Reply::Ok
                    }
                    _ => Reply::Err("unsupported-value"),
                },
                ("preview-volume", _) => match value.parse::<u8>() {
                    Ok(v) if v <= 100 => {
                        self.preview_volume = v;
                        fx.push(Effect::SetPreviewVolume(v));
                        Reply::Ok
                    }
                    _ => Reply::Err("unsupported-value"),
                },
                _ => Reply::Err("unknown-setting"),
            },
        };
        (reply, fx)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::control::Search;
    use serde_json::json;

    fn at_menu() -> App {
        let mut a = App::default();
        a.skip_start();
        a
    }

    fn run(app: &mut App, cmds: &[Command]) -> Vec<Effect> {
        cmds.iter().flat_map(|c| app.dispatch(c.clone()).1).collect()
    }

    fn chosen(path: &str) -> Chosen {
        Chosen { id: path.into(), path: path.into(), txt: None, contour: None, sing_along: false }
    }

    /// Setup of the Duell evening with `n` entrants and Pick as the song source, evening started.
    fn party_evening(n: usize) -> App {
        let mut a = at_menu();
        run(&mut a, &[Command::Select, Command::Navigate(Dir::Down)]); // "songs" -> setup
        a.screen = Screen::Players;
        a.setup.open();
        a.setup.party.selected = true;
        a.setup.party.count = n;
        a.setup.party.source = PartySource::Pick;
        a.sync_party_setup();
        a.setup.open();
        assert_eq!(a.dispatch(Command::Select).0, Reply::Ok, "one confirm starts the evening");
        a
    }

    fn sing_round(a: &mut App, p1: u32, p2: Option<u32>) {
        let score = |points| Score { points, best_line: (points / 100).min(100), streak: points / 1000, ..Score::default() };
        assert_eq!(a.dispatch(Command::Select).0, Reply::Ok); // sing -> the song list
        assert_eq!(a.screen, Screen::Songs);
        a.songs.start(None, Duration::ZERO);
        a.start_chosen(chosen(&format!("song{}", a.party.as_ref().unwrap().round())), &mut Vec::new());
        assert_eq!(a.party.as_ref().unwrap().phase, PartyPhase::Singing);
        assert!(a.setup.duet() && a.setup.partner().is_some(), "both entrants sing at once");
        a.loading = false;
        a.screen = Screen::Play;
        a.song_ended();
        let fx = a.show_duet_result(score(p1), p2.map(score), Some("key"));
        assert!(fx.contains(&Effect::SetParty) && fx.contains(&Effect::ScreenChanged(Screen::Party)));
        assert_eq!(a.screen, Screen::Party);
    }

    #[test]
    fn a_party_evening_runs_from_setup_through_three_duell_rounds_to_the_podium() {
        let mut a = party_evening(3);
        assert_eq!((a.screen, a.items()), (Screen::Party, &["party-sing", "party-end"][..]));
        sing_round(&mut a, 5000, Some(4000)); // E0 beats E1
        assert_eq!(a.items(), &["party-next", "party-end"]);
        assert!(a.highscores.is_none() && a.score.is_some());
        run(&mut a, &[Command::Select]);
        sing_round(&mut a, 3000, None); // a missing channel scores nothing: E0 beats E2
        run(&mut a, &[Command::Select]);
        sing_round(&mut a, 1000, Some(2000)); // E2 beats E1
        run(&mut a, &[Command::Select]);
        assert_eq!(a.items(), &["party-done"]);
        let v = a.party_view();
        let top: Vec<_> = v["standings"].as_array().unwrap().iter().map(|r| (r["index"].as_u64().unwrap(), r["points"].as_u64().unwrap())).collect();
        assert_eq!((v["phase"].clone(), top), (json!("podium"), vec![(0, 4), (2, 2), (1, 0)]));
        assert_eq!((v["best_streak"]["index"].clone(), v["best_streak"]["value"].clone()), (json!(0), json!(5)));
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::SetParty, Effect::ScreenChanged(Screen::Menu)]);
        assert!(a.party.is_none() && a.party_view().is_null());
    }

    #[test]
    fn the_round_type_of_the_setup_is_the_type_of_every_round_and_a_medley_has_no_pick() {
        for kind in [RoundType::Staffel, RoundType::Blind] {
            let mut a = at_menu();
            run(&mut a, &[Command::Select, Command::Navigate(Dir::Down)]);
            a.screen = Screen::Players;
            a.setup.open();
            (a.setup.party.selected, a.setup.party.round_type, a.setup.party.source) = (true, kind, PartySource::Pick);
            a.sync_party_setup();
            a.setup.open();
            assert_eq!(a.dispatch(Command::Select).0, Reply::Ok);
            assert_eq!((a.party_view()["type"].clone(), a.party_round()), (json!(kind.id()), None), "announced, not sung yet");
            run(&mut a, &[Command::Select]);
            a.start_chosen(chosen("s"), &mut Vec::new());
            assert_eq!(a.party_round(), Some(kind));
            assert!(a.setup.duet(), "two sides score");
        }
        let mut a = at_menu();
        a.setup.party.round_type = RoundType::Medley;
        a.setup.party.source = PartySource::Pick;
        a.sync_party_setup();
        assert_eq!(a.setup.party.source, PartySource::Evening, "a Medley draws its songs itself");
    }

    #[test]
    fn leaving_a_party_round_announces_it_again_and_the_evening_survives_a_restart() {
        let mut a = party_evening(2);
        run(&mut a, &[Command::Select]);
        a.start_chosen(chosen("s"), &mut Vec::new());
        a.loading = false;
        a.screen = Screen::Play;
        a.from_list = true;
        a.session = Some(SessionState::Playing);
        let fx = run(&mut a, &[Command::Abort]);
        assert_eq!((a.screen, a.party.as_ref().unwrap().phase, a.setup.duell), (Screen::Party, PartyPhase::Next, None));
        assert!(fx.contains(&Effect::SetParty));
        sing_round(&mut a, 10, Some(20));
        let stored = a.party_store();
        let mut b = App::default();
        assert!(b.load_party(&stored));
        assert_eq!((b.party.clone(), b.setup.party.selected, b.setup.resumable), (a.party.clone(), true, true));
        b.skip_start();
        b.open_players(&mut Vec::new());
        assert_eq!(b.setup.view()["row"], "continue");
        run(&mut b, &[Command::Navigate(Dir::Up), Command::Select]); // the row before Continue: resume
        assert_eq!((b.screen, b.party_view()["phase"].clone()), (Screen::Party, json!("standings")));
        assert!(!b.load_party("{"));
    }

    #[test]
    fn the_party_cancel_key_goes_back_to_the_setup_and_the_evening_can_be_resumed() {
        let mut a = party_evening(2);
        run(&mut a, &[Command::Abort]);
        assert_eq!(a.screen, Screen::Players);
        assert!(a.setup.resumable && a.party.is_some());
        run(&mut a, &[Command::Navigate(Dir::Up), Command::Select]);
        assert_eq!(a.screen, Screen::Party);
        run(&mut a, &[Command::Navigate(Dir::Down), Command::Select]); // end the evening
        assert_eq!((a.screen, a.party.is_none()), (Screen::Menu, true));
    }

    #[test]
    fn a_regular_song_chosen_beside_a_party_evening_is_no_round() {
        let mut a = party_evening(2);
        run(&mut a, &[Command::Abort]);
        a.setup.party.selected = false;
        a.setup.open();
        run(&mut a, &[Command::Select]); // continue to the song list as Players
        assert_eq!(a.screen, Screen::Songs);
        a.start_chosen(chosen("regular"), &mut Vec::new());
        assert_eq!((a.party.as_ref().unwrap().phase, a.setup.duell), (PartyPhase::Next, None));
    }

    #[test]
    fn duet_choice_starts_the_selected_voice_and_cancel_returns_to_songs() {
        let mut a = App { screen: Screen::Songs, loading: true, ..App::default() };
        assert_eq!(a.song_loaded_with_voices(Some([true; 2])), vec![Effect::ScreenChanged(Screen::Voice)]);
        assert_eq!(a.items(), &["voice-p1", "voice-p2"]);
        assert_eq!(a.dispatch(Command::Voice("P3".into())).0, Reply::Err("invalid-voice"));
        assert_eq!(a.dispatch(Command::Voice("P2".into())).1, vec![Effect::VoiceChosen(1), Effect::ScreenChanged(Screen::Play), Effect::StartAudio]);
        assert!(a.playing());
        let mut b = App { screen: Screen::Songs, loading: true, ..App::default() };
        b.song_loaded_with_voices(Some([true; 2]));
        assert_eq!(b.dispatch(Command::Abort).1, vec![Effect::SongLeft, Effect::ScreenChanged(Screen::Songs)]);
    }

    #[test]
    fn a_missing_duet_voice_is_neither_offered_nor_started() {
        let mut a = App { screen: Screen::Songs, loading: true, ..App::default() };
        a.song_loaded_with_voices(Some([true, false]));
        assert_eq!(a.items(), &["voice-p1"]);
        assert_eq!(a.dispatch(Command::Voice("P2".into())), (Reply::Err("voice-missing"), vec![]));
        assert!(a.screen == Screen::Voice && !a.playing());
        let mut b = App { screen: Screen::Songs, loading: true, ..App::default() };
        assert_eq!(b.song_loaded_with_voices(Some([false; 2])), vec![]);
        assert_eq!((b.screen, b.load_error.as_deref(), b.playing()), (Screen::Songs, Some("voice-unsupported"), false));
    }

    #[test]
    fn start_screen_leads_to_the_menu_by_select_or_voiced_frame() {
        let mut a = App::default();
        assert_eq!(a.screen, Screen::Start);
        assert_eq!(a.dispatch(Command::Navigate(Dir::Down)).0, Reply::Err("no-focus"));
        assert_eq!(a.dispatch(Command::Abort).1, vec![]);
        assert_eq!(a.screen, Screen::Start);
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::ScreenChanged(Screen::Menu)]);
        assert_eq!(a.voiced(), vec![]); // the menu stays
        let mut b = App::default();
        assert_eq!(b.voiced(), vec![Effect::ScreenChanged(Screen::Menu)]);
        assert_eq!(b.screen, Screen::Menu);
        let mut c = App::default();
        assert_eq!(run(&mut c, &[Command::Quit]), vec![Effect::Quit]);
    }

    #[test]
    fn user_flow_menu_to_play_and_back() {
        let mut a = at_menu();
        let fx = run(&mut a, &[Command::Select, Command::Start]);
        assert_eq!(
            fx,
            vec![
                Effect::SongSelected { song: FIXTURE_SONG, rep: 1 },
                Effect::ScreenChanged(Screen::Play),
                Effect::StartAudio
            ]
        );
        assert!(a.playing());
        let fx = run(&mut a, &[Command::Abort]);
        assert_eq!(fx, vec![Effect::StopAudio, Effect::ScreenChanged(Screen::Menu)]);
        assert!(!a.playing());
        assert_eq!(a.screen, Screen::Menu);
    }

    #[test]
    fn pause_menu_resumes_restarts_and_aborts() {
        let mut a = at_menu();
        assert_eq!(a.dispatch(Command::Pause).0, Reply::Err("not-singing"));
        run(&mut a, &[Command::Select]);
        assert_eq!(a.dispatch(Command::Restart).0, Reply::Err("not-singing")); // not started yet
        run(&mut a, &[Command::Start]);
        assert_eq!(a.dispatch(Command::Resume).0, Reply::Err("not-paused"));
        assert_eq!(run(&mut a, &[Command::Pause]), vec![Effect::PauseAudio]);
        assert!(a.paused() && !a.playing());
        assert_eq!(a.items(), ["resume", "restart", "abort"]);
        assert_eq!(a.dispatch(Command::Pause).0, Reply::Err("already-paused"));
        assert_eq!(a.dispatch(Command::Start).0, Reply::Err("already-playing"));
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::ResumeAudio]); // focus: resume
        assert!(a.playing() && a.items().is_empty());
        let fx = run(&mut a, &[Command::Pause, Command::Navigate(Dir::Down), Command::Select]);
        assert_eq!(fx, vec![Effect::PauseAudio, Effect::RestartAudio]);
        assert!(a.playing() && a.focus == 0);
        let fx = run(&mut a, &[Command::Pause, Command::Navigate(Dir::Up), Command::Select]);
        assert_eq!(fx, vec![Effect::PauseAudio, Effect::StopAudio, Effect::ScreenChanged(Screen::Menu)]);
        assert_eq!(a.session, Some(SessionState::List));
        assert_eq!(a.dispatch(Command::Resume).0, Reply::Err("not-singing"));
        run(&mut a, &[Command::Select]);
        assert_eq!(a.session, None);
    }

    #[test]
    fn result_screen_follows_the_song_and_leads_back_to_the_menu() {
        let mut a = at_menu();
        run(&mut a, &[Command::Select, Command::Start]);
        let score = Score { points: 1, pitch_percent: 2, notes: 4, ..Score::default() };
        assert_eq!(a.song_ended(), vec![Effect::StopAudio]);
        assert_eq!(a.show_result(score.clone(), None), vec![Effect::ScreenChanged(Screen::Result)]);
        assert_eq!((a.screen, a.score.clone()), (Screen::Result, Some(score)));
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::ScreenChanged(Screen::Menu)]);
    }

    /// Put the focus on a settings row of its topic column.
    fn at_row(a: &mut App, id: &str) {
        a.screen = Screen::Settings;
        a.topic = SETTINGS_TOPICS.iter().position(|(_, rows)| rows.contains(&id)).unwrap();
        a.column = true;
        a.focus = a.items().iter().position(|i| *i == id).unwrap();
        a.rows[a.topic] = a.focus;
    }

    fn open_calibration(a: &mut App) {
        if a.screen == Screen::Start {
            run(a, &[Command::Select]);
        }
        if a.screen == Screen::Menu {
            run(a, &[Command::Navigate(Dir::Down), Command::Select]);
        }
        if a.screen == Screen::Settings {
            at_row(a, "calibration");
            run(a, &[Command::Select]);
            assert_eq!(a.screen, Screen::Calibration);
            return;
        }
        // Audio topic, open its column, third row
        run(a, &[Command::Navigate(Dir::Down), Command::Navigate(Dir::Down), Command::Select, Command::Navigate(Dir::Down), Command::Navigate(Dir::Down), Command::Select]);
        assert_eq!(a.screen, Screen::Calibration);
    }

    #[test]
    fn calibration_flow_accept_retry_and_cancel() {
        let mut a = App::default();
        a.offset_ms = 40.0;
        open_calibration(&mut a);
        assert_eq!(a.dispatch(Command::Accept).0, Reply::Err("nothing-to-accept"));
        assert_eq!(run(&mut a, &[Command::Calibrate]), vec![Effect::StartCalibration]);
        assert_eq!(a.dispatch(Command::Calibrate).0, Reply::Err("already-running"));
        assert_eq!(a.items(), ["cancel"]);
        a.calibration_finished(Phase::Failed("too_few"));
        assert_eq!(a.items(), ["retry", "cancel"]);
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::StartCalibration]); // retry
        a.calibration_finished(Phase::Proposed { offset_ms: 120.0, spread_ms: 2.0 });
        assert_eq!(a.items(), ["accept", "retry", "cancel"]);
        assert_eq!(a.offset_ms, 40.0, "a proposal changes nothing yet");
        assert_eq!(run(&mut a, &[Command::Cancel]), vec![Effect::ScreenChanged(Screen::Settings)]);
        assert_eq!((a.offset_ms, a.calibration.clone()), (40.0, Phase::Idle));
        open_calibration(&mut a);
        run(&mut a, &[Command::Calibrate]);
        a.calibration_finished(Phase::Proposed { offset_ms: 120.0, spread_ms: 2.0 });
        let fx = run(&mut a, &[Command::Accept]);
        assert_eq!(fx, vec![Effect::SetOffset(120.0), Effect::ScreenChanged(Screen::Settings)]);
        assert_eq!(a.offset_ms, 120.0);
    }

    #[test]
    fn calibration_abort_stops_a_running_run_and_commands_need_the_screen() {
        let mut a = App::default();
        assert_eq!(a.dispatch(Command::Calibrate).0, Reply::Err("not-on-calibration-screen"));
        assert_eq!(a.dispatch(Command::Accept).0, Reply::Err("not-on-calibration-screen"));
        assert_eq!(a.dispatch(Command::Cancel).0, Reply::Err("not-on-calibration-screen"));
        open_calibration(&mut a);
        run(&mut a, &[Command::Calibrate]);
        assert_eq!(run(&mut a, &[Command::Abort]), vec![Effect::StopCalibration, Effect::ScreenChanged(Screen::Settings)]);
        a.calibration_finished(Phase::Failed("x")); // a late result is ignored
        assert_eq!(a.calibration, Phase::Idle);
    }

    #[test]
    fn a_top_score_asks_for_a_name_before_the_menu_items() {
        let dir = std::env::temp_dir().join(format!("usn-app-hs-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        let song = "a".repeat(64);
        let score = Score { points: 7, notes: 1, ..Score::default() };
        let mut a = App { highscores: Some(Highscores::open(&dir)), ..App::default() };
        a.setup.roster.open_mic = true;
        a.show_result(score.clone(), Some(&song));
        assert!(a.entering_name() && a.items().is_empty());
        assert_eq!(run(&mut a, &[Command::Select]), vec![]); // appends "A"
        run(&mut a, &[Command::Navigate(Dir::Up), Command::Select]); // "done" is one step back
        assert!(!a.entering_name());
        assert_eq!(a.highscores.as_ref().unwrap().view(&song)["top"][0]["name"], "A");
        // cancel skips the entry and stays on the result; a second cancel leaves
        a.show_result(score, Some(&song));
        assert_eq!(run(&mut a, &[Command::Abort]), vec![]);
        assert_eq!((a.screen, a.entering_name()), (Screen::Result, false));
        assert_eq!(run(&mut a, &[Command::Abort]), vec![Effect::ScreenChanged(Screen::Menu)]);
        std::fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn list_commands_answer_on_every_screen_and_a_scan_reaches_the_lists() {
        use crate::control::parse;
        let dir = std::env::temp_dir().join(format!("usn-app-lists-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        let mut a = App::default();
        let ask = |a: &mut App, line: &str| a.dispatch(parse(line).unwrap()).0;
        assert_eq!(ask(&mut a, r#"{"cmd":"lists"}"#), Reply::Err("collections-unavailable"));
        a.collections = Some(Collections::open(&dir));
        for screen in [Screen::Start, Screen::Menu, Screen::Settings, Screen::Play] {
            a.screen = screen;
            assert_eq!(ask(&mut a, r#"{"cmd":"lists"}"#), Reply::Data(serde_json::json!([])), "{screen:?}");
        }
        assert_eq!(ask(&mut a, r#"{"cmd":"list-create","kind":"evening","name":"Fri"}"#), Reply::Data(serde_json::json!({"id": "L0001"})));
        assert_eq!(ask(&mut a, r#"{"cmd":"list-add","list":"L0001","song":"x"}"#), Reply::Err("no-such-song"));
        // the scan hand-over: only a finished scan reaches the store, once
        assert!(!a.songs.take_scanned());
        std::fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn song_wishes_start_the_helper_only_when_on_and_a_wish_lands_on_the_evening_list() {
        use crate::control::parse;
        let dir = std::env::temp_dir().join(format!("usn-app-wish-{}", std::process::id()));
        let songs = dir.join("songs");
        let _ = std::fs::remove_dir_all(&dir);
        for (d, artist) in [("a", "Alpha"), ("b", "Beta")] {
            std::fs::create_dir_all(songs.join(d)).unwrap();
            std::fs::write(songs.join(d).join("s.txt"), format!("#TITLE:T{d}\n#ARTIST:{artist}\n#MP3:s.wav\n#BPM:120\n#GAP:0\n: 0 4 0 la\nE\n")).unwrap();
            std::fs::write(songs.join(d).join("s.wav"), [0u8; 8]).unwrap();
        }
        // a stand-in helper: ready at once; once it has the catalogue it wishes song a twice (the second
        // is on the list already), a song the library does not know, and song b
        let got = dir.join("catalogue.txt");
        let script = dir.join("helper.sh");
        std::fs::write(
            &script,
            format!(
                "#!/bin/sh\necho '{{\"ready\":{{\"url\":\"http://192.168.1.7:8765/?k=abc\",\"port\":8765}}}}'\nread line\necho \"$line\" > '{}'\n\
                 echo '{{\"wish\":{{\"song\":\"a\",\"name\":\"Eva\"}}}}'\necho '{{\"wish\":{{\"song\":\"a\",\"name\":\"Bo\"}}}}'\n\
                 echo '{{\"wish\":{{\"song\":\"zz\",\"name\":\"X\"}}}}'\necho '{{\"wish\":{{\"song\":\"b\",\"name\":\"Cy\"}}}}'\ncat >/dev/null\n",
                got.display()
            ),
        )
        .unwrap();
        let mut a = App::default();
        a.collections = Some(Collections::open(&dir.join("cfg")));
        a.wishes.set_command(vec!["/bin/sh".into(), script.to_string_lossy().into_owned()]);
        a.songs.start(songs.to_str(), Duration::ZERO);
        while a.poll_songs().is_none() {
            std::thread::sleep(Duration::from_millis(5));
        }
        // off by default: no helper, no port
        assert!(!a.song_wishes && !a.wishes.running());
        assert_eq!((a.wishes_json()["enabled"].clone(), a.wishes_json()["status"].clone()), (false.into(), "off".into()));
        let ask = |a: &mut App, line: &str| a.dispatch(parse(line).unwrap());
        assert_eq!(ask(&mut a, r#"{"cmd":"setting","key":"song-wishes","value":"maybe"}"#).0, Reply::Err("unsupported-value"));
        assert!(!a.wishes.running());
        assert_eq!(ask(&mut a, r#"{"cmd":"setting","key":"song-wishes","value":"on"}"#), (Reply::Ok, vec![Effect::SetSongWishes(true)]));
        let t = std::time::Instant::now();
        while a.wishes_json()["count"] != 2 && t.elapsed() < Duration::from_secs(5) {
            a.poll_songs();
            std::thread::sleep(Duration::from_millis(5));
        }
        let w = a.wishes_json();
        assert_eq!((w["status"].clone(), w["url"].clone(), w["count"].clone()), ("ready".into(), "http://192.168.1.7:8765/?k=abc".into(), 2.into()));
        assert_eq!(w["last"], serde_json::json!({"seq": 2, "name": "Cy", "artist": "Beta", "title": "Tb"}));
        // the evening list got a and b once each, in the order of the wishes
        let view = a.collections_view();
        let ids: Vec<&str> = view["evening"]["members"].as_array().unwrap().iter().map(|m| m["id"].as_str().unwrap()).collect();
        assert_eq!(ids, ["a", "b"]);
        assert_eq!(view["evening"]["members"][0]["artist"], "Alpha");
        // the helper got both songs with their names
        let line = std::fs::read_to_string(&got).unwrap();
        let cat: serde_json::Value = serde_json::from_str(&line).unwrap();
        let titles: Vec<&str> = cat["catalogue"].as_array().unwrap().iter().map(|s| s["title"].as_str().unwrap()).collect();
        assert_eq!(titles, ["Ta", "Tb"]);
        // #834: the QR code carries the address; the queue lists the evening, "now" only while it is sung
        let qr = a.wish_qr();
        assert!(qr.len() >= 21 && qr.iter().all(|r| r.len() == qr.len() && r.chars().all(|c| c == '0' || c == '1')));
        let ready = a.songs.playable("a");
        let q = a.queue_json();
        assert_eq!(q["now"], serde_json::Value::Null);
        assert_eq!(q["next"], serde_json::json!([{"artist": "Alpha", "title": "Ta", "ready": ready}, {"artist": "Beta", "title": "Tb", "ready": ready}]));
        assert_eq!(q["total"], 2);
        a.evening = Some(EveningRun { pos: 0, offer: None });
        let q = a.queue_json();
        assert_eq!((q["now"]["title"].clone(), q["next"][0]["title"].clone(), q["total"].clone()), ("Ta".into(), "Tb".into(), 1.into()));
        a.evening = None;
        // off ends the helper at once
        assert_eq!(ask(&mut a, r#"{"cmd":"setting","key":"song-wishes","value":"off"}"#), (Reply::Ok, vec![Effect::SetSongWishes(false)]));
        assert!(!a.wishes.running());
        assert_eq!(a.wishes_json()["status"], "off");
        assert!(a.wish_qr().is_empty(), "no address, no code");
        std::fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn the_settings_row_toggles_song_wishes_and_a_helper_that_is_missing_says_so() {
        let mut a = at_menu();
        run(&mut a, &[nav(Dir::Down), Command::Select, nav(Dir::Right)]);
        assert_eq!((a.topic, a.items()), (0, ["locale", "difficulty", "song-wishes"].as_slice()));
        run(&mut a, &[nav(Dir::Down), nav(Dir::Down)]);
        assert_eq!(a.items()[a.focus], "song-wishes");
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::SetSongWishes(true)]);
        assert_eq!((a.song_wishes, a.wishes_json()["status"].clone(), a.wishes_json()["reason"].clone()), (true, "failed".into(), "helper-missing".into()));
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::SetSongWishes(false)]);
        assert_eq!((a.song_wishes, a.wishes_json()["status"].clone()), (false, "off".into()));
    }

    #[test]
    fn show_collection_follows_the_lists_and_a_deleted_collection_is_not_shown() {
        use crate::control::parse;
        let dir = std::env::temp_dir().join(format!("usn-app-show-{}", std::process::id()));
        let songs = dir.join("songs");
        let _ = std::fs::remove_dir_all(&dir);
        for (d, artist) in [("a", "Alpha"), ("b", "Beta"), ("c", "Gamma")] {
            std::fs::create_dir_all(songs.join(d)).unwrap();
            std::fs::write(songs.join(d).join("s.txt"), format!("#TITLE:T{d}\n#ARTIST:{artist}\n#MP3:s.wav\n#BPM:120\n#GAP:0\n: 0 4 0 la\nE\n")).unwrap();
            std::fs::write(songs.join(d).join("s.wav"), [0u8; 8]).unwrap();
        }
        let mut a = App::default();
        a.collections = Some(Collections::open(&dir.join("cfg")));
        a.songs.start(songs.to_str(), Duration::ZERO);
        while a.poll_songs().is_none() {
            std::thread::sleep(Duration::from_millis(5));
        }
        let ask = |a: &mut App, line: &str| a.dispatch(parse(line).unwrap()).0;
        let total = |a: &App| a.songs.to_json(None)["total"].as_u64().unwrap();
        assert_eq!(ask(&mut a, r#"{"cmd":"show-collection","list":"L0001"}"#), Reply::Err("no-such-list"));
        assert_eq!(ask(&mut a, r#"{"cmd":"list-create","kind":"collection","name":"Mine"}"#), Reply::Data(serde_json::json!({"id": "L0001"})));
        assert_eq!(ask(&mut a, r#"{"cmd":"list-create","kind":"evening","name":"Fri"}"#), Reply::Data(serde_json::json!({"id": "L0002"})));
        for song in ["a", "c"] {
            assert!(matches!(ask(&mut a, &format!(r#"{{"cmd":"list-add","list":"L0001","song":"{song}"}}"#)), Reply::Data(_)));
        }
        assert_eq!(ask(&mut a, r#"{"cmd":"show-collection","list":"L0002"}"#), Reply::Err("no-such-list"), "an evening list is not a collection");
        assert_eq!(ask(&mut a, r#"{"cmd":"show-collection","list":"L0001"}"#), Reply::Ok);
        assert_eq!(total(&a), 2);
        // adding while it is shown reaches the view at once; so do removing and renaming
        ask(&mut a, r#"{"cmd":"list-add","list":"L0001","song":"b"}"#);
        assert_eq!(total(&a), 3);
        ask(&mut a, r#"{"cmd":"list-remove","list":"L0001","song":"b"}"#);
        ask(&mut a, r#"{"cmd":"list-rename","list":"L0001","name":"Better"}"#);
        let j = a.songs.to_json(None);
        assert_eq!((j["total"].clone(), j["collection"]["name"].clone(), j["rows"][0]["collections"].clone()), (2.into(), "Better".into(), serde_json::json!(["Better"])));
        let view = a.collections_view();
        assert_eq!((view["status"].as_str(), view["shown"].as_str(), view["focused"].as_str()), (Some("ok"), Some("L0001"), Some("a")));
        assert_eq!((view["lists"][0]["has_focused"].clone(), view["lists"][0]["count"].clone()), (true.into(), 2.into()));
        assert_eq!(view["lists"][0]["members"][0]["title"], "Ta");
        // deleting the shown collection shows all songs again; so does asking for none
        ask(&mut a, r#"{"cmd":"list-delete","list":"L0001"}"#);
        assert_eq!((total(&a), a.songs.collection_id()), (3, None));
        ask(&mut a, r#"{"cmd":"list-create","kind":"collection","name":"Again"}"#);
        assert_eq!(ask(&mut a, r#"{"cmd":"show-collection","list":"L0003"}"#), Reply::Ok);
        assert_eq!(total(&a), 0);
        assert_eq!(ask(&mut a, r#"{"cmd":"show-collection"}"#), Reply::Ok);
        assert_eq!(total(&a), 3);
        std::fs::remove_dir_all(&dir).unwrap();
    }

    /// An app on the songs `a` (Alpha), `b`, `c` of a generated library and an evening list [c, a, b].
    fn evening_app(tag: &str) -> (App, std::path::PathBuf) {
        use crate::control::parse;
        let dir = std::env::temp_dir().join(format!("usn-app-evening-{tag}-{}", std::process::id()));
        let songs = dir.join("songs");
        let _ = std::fs::remove_dir_all(&dir);
        for (d, artist) in [("a", "Alpha"), ("b", "Beta"), ("c", "Gamma")] {
            std::fs::create_dir_all(songs.join(d)).unwrap();
            std::fs::write(songs.join(d).join("s.txt"), format!("#TITLE:T{d}\n#ARTIST:{artist}\n#MP3:s.wav\n#BPM:120\n#GAP:0\n: 0 4 0 la\nE\n")).unwrap();
            std::fs::write(songs.join(d).join("s.wav"), [0u8; 8]).unwrap();
        }
        let mut a = App { highscores: Some(Highscores::open(&dir.join("cfg"))), screen: Screen::Songs, ..App::default() };
        a.collections = Some(Collections::open(&dir.join("cfg")));
        a.folder = songs.to_str().map(String::from);
        a.songs.start(songs.to_str(), Duration::ZERO);
        while a.poll_songs().is_none() {
            std::thread::sleep(Duration::from_millis(5));
        }
        let ask = |a: &mut App, line: &str| a.dispatch(parse(line).unwrap()).0;
        assert_eq!(ask(&mut a, r#"{"cmd":"list-create","kind":"evening","name":"Evening"}"#), Reply::Data(serde_json::json!({"id": "L0001"})));
        for song in ["a", "b", "c"] {
            ask(&mut a, &format!(r#"{{"cmd":"list-add","list":"L0001","song":"{song}"}}"#));
        }
        assert_eq!(ask(&mut a, r#"{"cmd":"list-reorder","list":"L0001","src":2,"dst":0}"#), Reply::Data(serde_json::Value::Null));
        (a, dir)
    }

    fn sing(a: &mut App) {
        assert!(a.loading);
        a.song_loaded();
        assert_eq!((a.screen, a.playing()), (Screen::Play, true));
        a.song_ended();
        a.show_result(Score { points: 7, notes: 1, ..Score::default() }, None);
        assert_eq!(a.screen, Screen::Result);
    }

    fn chosen_path(a: &App) -> String {
        a.chosen.as_ref().map(|c| c.path.clone()).unwrap_or_default()
    }

    #[test]
    fn the_evening_offers_the_next_song_skips_a_missing_one_and_ends_on_the_list() {
        use serde_json::json;
        let (mut a, dir) = evening_app("flow");
        // nothing is offered for a song chosen in the list
        assert_eq!(a.dispatch(Command::Select).0, Reply::Ok);
        sing(&mut a);
        assert_eq!((a.items(), a.evening_json()["offer"].clone()), (&["back"][..], json!(null)));
        a.dispatch(Command::Select);
        assert_eq!(a.screen, Screen::Songs);
        // the evening: [c, a, b]; b's file is gone
        let found: Vec<_> = a.songs.entries().iter().filter(|e| e.path != "b").cloned().collect();
        a.collections.as_mut().unwrap().rescan(&found);
        assert_eq!(a.dispatch(Command::EveningStart(Some(2))).0, Reply::Err("entry-unplayable"));
        assert_eq!(a.dispatch(Command::EveningStart(Some(3))).0, Reply::Err("bad-position"));
        assert_eq!(a.dispatch(Command::EveningStart(None)).0, Reply::Ok);
        assert_eq!(chosen_path(&a), "c");
        sing(&mut a);
        let j = a.evening_json();
        assert_eq!((j["pos"].clone(), j["offer"]["next"]["id"].clone(), j["offer"]["next"]["title"].clone()), (json!(0), json!("a"), json!("Ta")));
        assert_eq!((a.items(), a.focus), (&["evening-next", "back"][..], 0));
        // confirm sings the second; the singer's turn passes as after any song
        assert_eq!(a.dispatch(Command::Select).0, Reply::Ok);
        assert_eq!((chosen_path(&a), a.score.is_some()), ("a".into(), true), "the result stays until the song is loaded");
        sing(&mut a);
        // the third is missing: skipped with its reason, nothing more to offer
        let j = a.evening_json();
        assert_eq!(j["offer"]["next"], json!(null));
        assert_eq!((j["offer"]["skipped"][0]["id"].clone(), j["offer"]["skipped"][0]["reason"].clone()), (json!("b"), json!("missing")));
        assert_eq!(a.items(), &["back"]);
        assert_eq!(a.dispatch(Command::Select).0, Reply::Ok);
        assert_eq!((a.screen, a.evening.clone()), (Screen::Songs, None), "the end of the list returns to the song list");
        std::fs::remove_dir_all(dir).unwrap();
    }

    #[test]
    fn back_on_the_result_ends_the_evening_and_an_entry_that_cannot_be_loaded_is_skipped() {
        let (mut a, dir) = evening_app("back");
        assert_eq!(a.dispatch(Command::EveningStart(Some(0))).0, Reply::Ok);
        sing(&mut a);
        // the offered entry fails to load: the one after it is offered, the evening is not blocked
        a.dispatch(Command::Select);
        assert!(a.loading);
        a.load_failed("audio-unreadable");
        assert_eq!((a.screen, a.load_error.clone(), a.loading), (Screen::Result, None, false));
        let j = a.evening_json();
        assert_eq!((j["offer"]["next"]["id"].clone(), j["offer"]["skipped"][0]["reason"].clone()), ("b".into(), "unplayable".into()));
        assert_eq!(a.items(), &["evening-next", "back"]);
        // back returns to the list and ends the evening
        assert_eq!(a.dispatch(Command::Abort).0, Reply::Ok);
        assert_eq!((a.screen, a.evening.clone()), (Screen::Songs, None));
        assert_eq!(a.dispatch(Command::Select).0, Reply::Ok, "the list works as before");
        assert_eq!(a.evening, None);
        // a song that fails right at the start of the evening is a message on the list, as always
        a.load_failed("audio-unreadable");
        assert_eq!((a.screen, a.load_error.as_deref()), (Screen::Songs, Some("audio-unreadable")));
        // no evening list: nothing to sing; the command belongs to the list
        std::fs::remove_dir_all(&dir).unwrap();
        let mut b = App::default();
        assert_eq!(b.dispatch(Command::EveningStart(None)).0, Reply::Err("not-on-songs-screen"));
        b.screen = Screen::Songs;
        assert_eq!(b.dispatch(Command::EveningStart(None)).0, Reply::Err("nothing-to-sing"));
    }

    #[test]
    fn the_surprise_pick_skips_songs_sung_in_the_last_two_hours_and_the_list_shows_record_and_last_sung() {
        let dir = std::env::temp_dir().join(format!("usn-app-surprise-{}", std::process::id()));
        let songs = dir.join("songs");
        let _ = std::fs::remove_dir_all(&dir);
        for (d, artist) in [("a", "Alpha"), ("b", "Beta"), ("c", "Gamma")] {
            std::fs::create_dir_all(songs.join(d)).unwrap();
            std::fs::write(songs.join(d).join("s.txt"), format!("#TITLE:T{d}\n#ARTIST:{artist}\n#MP3:s.wav\n#BPM:120\n#GAP:0\n: 0 4 0 la\nE\n")).unwrap();
            std::fs::write(songs.join(d).join("s.wav"), [0u8; 8]).unwrap();
        }
        let key = |d: &str| usn_loop::highscore_key(&std::fs::read(songs.join(d).join("s.txt")).unwrap(), None);
        let mut a = App { highscores: Some(Highscores::open(&dir.join("cfg"))), screen: Screen::Songs, ..App::default() };
        a.setup.roster.open_mic = true;
        a.songs.start(songs.to_str(), Duration::ZERO);
        while a.poll_songs().is_none() {
            std::thread::sleep(Duration::from_millis(5));
        }
        let focus = |a: &App| a.songs.to_json(None)["rows"].as_array().unwrap().iter().find(|r| r["focus"] == true).unwrap()["path"].as_str().unwrap().to_string();
        assert_eq!(focus(&a), "a");
        // nobody sang yet: no record, no last sung
        let facts = a.song_facts("b");
        assert_eq!((facts["record"].clone(), facts["last_sung_ms"].clone()), (serde_json::Value::Null, serde_json::Value::Null));
        // "b" is sung now (the entry is stored with the time of now): only "c" can come up
        a.show_result(Score { points: 4200, notes: 1, ..Score::default() }, Some(&key("b")));
        assert!(a.highscores.as_ref().unwrap().entering());
        run(&mut a, &[Command::Select]);
        run(&mut a, &[Command::Navigate(Dir::Up), Command::Select]);
        let facts = a.song_facts("b");
        assert_eq!(facts["record"], serde_json::json!({"name": "A", "points": 4200}));
        let at = facts["last_sung_ms"].as_u64().unwrap();
        assert!(at <= now_ms());
        a.screen = Screen::Songs;
        for seed in 1..10u64 {
            assert!(a.surprise(seed, at + 60_000), "c is left");
            assert_eq!(focus(&a), "c");
            a.songs.dispatch_focus_for_test("a");
        }
        // two hours later it may come up again: every other song is in the pool
        let mut seen = std::collections::HashSet::new();
        for seed in 1..40u64 {
            assert!(a.surprise(seed.wrapping_mul(0x9E37_79B9_7F4A_7C15), at + SURPRISE_COOLDOWN_MS));
            seen.insert(focus(&a));
            a.songs.dispatch_focus_for_test("a");
        }
        assert!(seen.contains("b") && seen.contains("c") && !seen.contains("a"), "{seen:?}");
        // the command: the control interface answers, and a pick that finds nothing says so
        assert_eq!(a.dispatch(crate::control::parse(r#"{"cmd":"surprise"}"#).unwrap()).0, Reply::Ok);
        assert!(a.songs.filter(usn_library::filter::Filter { genre: vec!["none".into()], ..Default::default() }));
        assert_eq!(a.dispatch(Command::Surprise).0, Reply::Err("no-surprise"));
        assert_eq!(a.songs.to_json(None)["no_surprise"], true);
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn a_finished_song_passes_the_turn_and_a_cancelled_one_does_not() {
        let dir = std::env::temp_dir().join(format!("usn-app-turns-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        let song = "a".repeat(64);
        let mut a = App { highscores: Some(Highscores::open(&dir)), screen: Screen::Songs, ..App::default() };
        assert_eq!(a.dispatch(Command::NextSinger).0, Reply::Err("no-other-singer"));
        a.set_mic_channels([1, 2]);
        a.setup.roster.count = 2;
        assert_eq!(a.dispatch(Command::NextSinger).0, Reply::Err("no-other-singer"), "two players sing at once");
        a.setup.roster.count = 3;
        a.setup.roster.profiles[0].name = "ANNA".into();
        a.setup.default_name = "Spieler %d".into();
        let score = Score { points: 7, notes: 1, ..Score::default() };
        for _ in 0..2 {
            a.from_list = true;
            a.screen = Screen::Play;
            a.show_result(score.clone(), Some(&song));
            assert!(!a.entering_name(), "no name entry for a player");
            run(&mut a, &[Command::Select]);
        }
        let top = a.highscores.as_ref().unwrap().view(&song)["top"].clone();
        assert_eq!((&top[0]["name"], &top[1]["name"]), (&serde_json::json!("ANNA"), &serde_json::json!("Spieler 3")));
        assert_eq!(a.setup.turn, 1);
        a.from_list = true;
        a.screen = Screen::Play;
        a.session = Some(SessionState::Playing);
        run(&mut a, &[Command::Abort]);
        assert_eq!((a.screen, a.setup.turn), (Screen::Songs, 1));
        run(&mut a, &[Command::NextSinger]);
        assert_eq!(a.setup.turn, 0);
        assert_eq!(run(&mut a, &[Command::Players]), vec![Effect::ScreenChanged(Screen::Players)]);
        assert_eq!(run(&mut a, &[Command::Abort]), vec![Effect::ScreenChanged(Screen::Menu)]);
        std::fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn navigation_wraps() {
        let mut a = at_menu();
        run(&mut a, &[Command::Navigate(Dir::Up)]);
        assert_eq!(a.focus, 3);
        run(&mut a, &[Command::Navigate(Dir::Down)]);
        assert_eq!(a.focus, 0);
    }

    #[test]
    fn difficulty_and_song_file_writing_by_ui_and_by_setting() {
        let mut a = at_menu();
        a.screen = Screen::Settings;
        let at = at_row;
        at(&mut a, "difficulty");
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::SetDifficulty("hard")]);
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::SetDifficulty("easy")]);
        at(&mut a, "write-files");
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::SetWriteSongFiles(false)]);
        assert_eq!((a.difficulty, a.write_song_files), ("easy", false));
        let set = |k: &str, v: &str| Command::Setting { key: k.into(), value: v.into() };
        assert_eq!(a.dispatch(set("difficulty", "normal")), (Reply::Ok, vec![Effect::SetDifficulty("normal")]));
        assert_eq!(a.dispatch(set("difficulty", "x")).0, Reply::Err("unsupported-difficulty"));
        assert_eq!(a.dispatch(set("write-song-files", "on")), (Reply::Ok, vec![Effect::SetWriteSongFiles(true)]));
        assert_eq!(a.dispatch(set("write-song-files", "x")).0, Reply::Err("unsupported-value"));
        at(&mut a, "online-lyrics");
        // not answered yet: the row asks the question instead of switching, never silently on
        assert_eq!(run(&mut a, &[Command::Select]), vec![]);
        assert!(a.lyrics_question && !a.online_lyrics);
        assert_eq!(a.dispatch(Command::LyricsAnswer(Some(true))), (Reply::Ok, vec![Effect::SetOnlineLyrics(true), Effect::SetOnlineGenre(true)]));
        assert!(!a.lyrics_question && a.online_lyrics && a.online_lyrics_asked);
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::SetOnlineLyrics(false)], "answered: the row switches");
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::SetOnlineLyrics(true)]);
        assert_eq!(a.dispatch(set("online-lyrics", "off")), (Reply::Ok, vec![Effect::SetOnlineLyrics(false)]));
        assert_eq!(a.dispatch(set("online-lyrics", "x")).0, Reply::Err("unsupported-value"));
        // the genre lookup has its own row and switches without touching the lyrics lookup
        at(&mut a, "online-genre");
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::SetOnlineGenre(false)]);
        assert_eq!(a.dispatch(set("online-genre", "on")), (Reply::Ok, vec![Effect::SetOnlineGenre(true)]));
        assert!(!a.online_lyrics && a.online_genre);
        assert_eq!(a.dispatch(set("online-genre", "x")).0, Reply::Err("unsupported-value"));
    }

    #[test]
    fn song_vocals_steps_by_ten_wraps_and_is_set_by_command() {
        let mut a = at_menu();
        at_row(&mut a, "song-vocals");
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::SetSongVocals(0)]);
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::SetSongVocals(10)]);
        let set = |v: &str| Command::Setting { key: "song-vocals".into(), value: v.into() };
        assert_eq!(a.dispatch(set("95")), (Reply::Ok, vec![Effect::SetSongVocals(95)]));
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::SetSongVocals(100)]);
        for bad in ["101", "-1", "x"] {
            assert_eq!(a.dispatch(set(bad)), (Reply::Err("unsupported-value"), vec![]), "{bad}");
        }
        assert_eq!(a.song_vocals, 100);
    }

    #[test]
    fn the_storage_budget_steps_from_off_and_is_set_by_command() {
        let mut a = at_menu();
        at_row(&mut a, "storage-budget");
        assert_eq!(a.storage_budget, None);
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::SetStorageBudget(Some(1_000_000_000))]);
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::SetStorageBudget(Some(2_000_000_000))]);
        assert_eq!(run(&mut a, &[nav(Dir::Left)]), vec![Effect::SetStorageBudget(Some(1_000_000_000))]);
        assert_eq!(run(&mut a, &[nav(Dir::Left)]), vec![Effect::SetStorageBudget(None)]);
        assert_eq!(run(&mut a, &[nav(Dir::Left)]), vec![Effect::SetStorageBudget(Some(50_000_000_000))]);
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::SetStorageBudget(None)]);
        let set = |v: &str| Command::Setting { key: "storage-budget".into(), value: v.into() };
        assert_eq!(a.dispatch(set("123456")), (Reply::Ok, vec![Effect::SetStorageBudget(Some(123_456))]));
        // a value between the steps goes to the next step up, or the previous one down
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::SetStorageBudget(Some(1_000_000_000))]);
        assert_eq!(a.dispatch(set("off")), (Reply::Ok, vec![Effect::SetStorageBudget(None)]));
        assert_eq!(a.dispatch(set("-1")).0, Reply::Err("unsupported-value"));
        assert_eq!(a.dispatch(set("9007199254740992")).0, Reply::Err("unsupported-value"));
        assert_eq!(a.dispatch(set("5GB")).0, Reply::Err("unsupported-value"));
    }

    #[test]
    fn the_stems_row_shows_the_count_and_changes_nothing() {
        let mut a = at_menu();
        assert!(a.settings_json()["stems"].is_null());
        a.stems = Some(crate::stems::Census { done: 12, total: 525, bytes: 1_400_000_000 });
        assert_eq!(a.settings_json()["stems"], serde_json::json!({"done": 12, "total": 525, "bytes": 1_400_000_000u64}));
        at_row(&mut a, "stems");
        assert_eq!(run(&mut a, &[Command::Select, nav(Dir::Left), nav(Dir::Right)]), vec![]);
        // no budget, nothing to evict: the store is never "full"
        assert!(!a.stems_made("any"));
    }

    #[test]
    fn free_space_shows_what_it_removes_and_asks_before_it_removes_anything() {
        let mut a = at_menu();
        at_row(&mut a, "free-space");
        // no budget: the dialog says so and a confirm only closes it
        assert_eq!(run(&mut a, &[Command::Select]), vec![]);
        assert_eq!(a.storage.as_ref().map(|s| (s.budget, s.plan.is_some(), s.error)), Some((None, false, None)));
        assert_eq!(run(&mut a, &[Command::Select]), vec![]);
        assert!(a.storage.is_none());
        // a budget without a store cannot be planned: the code is shown, cancel closes
        a.storage_budget = Some(1);
        run(&mut a, &[Command::Select]);
        assert_eq!(a.storage.as_ref().and_then(|s| s.error), Some("no-store"));
        assert_eq!(a.storage.as_ref().unwrap().json()["error"], "no-store");
        assert_eq!(a.dispatch(Command::Abort).0, Reply::Ok);
        assert!(a.storage.is_none());
    }

    #[test]
    fn a_budget_change_and_freed_space_let_the_stem_background_try_again() {
        let mut a = at_menu();
        for value in ["1", "off"] {
            a.stems_retry = false;
            a.dispatch(Command::Setting { key: "storage-budget".into(), value: value.into() });
            assert!(a.stems_retry, "{value}");
        }
        at_row(&mut a, "storage-budget");
        a.stems_retry = false;
        run(&mut a, &[Command::Select]);
        assert!(a.stems_retry);
        let store = std::env::temp_dir().join(format!("usn-app-{}-retry", std::process::id()));
        let entry = store.join("0123456789abcdef");
        std::fs::create_dir_all(&entry).unwrap();
        std::fs::write(entry.join("prep.json"), r#"{"schema":"usn.prep-stems/0","pipeline":"old"}"#).unwrap();
        crate::evict::touch(&store, "0123456789abcdef", None);
        a.songs.set_preparation(store.clone(), None);
        a.storage_budget = Some(1);
        at_row(&mut a, "free-space");
        run(&mut a, &[Command::Select]);
        a.stems_retry = false;
        run(&mut a, &[Command::Select]);
        assert_eq!(a.storage.as_ref().and_then(|s| s.done).map(|d| d.0), Some(1));
        assert!(a.stems_retry);
        std::fs::remove_dir_all(&store).unwrap();
    }

    #[test]
    fn player_voice_rows_step_wrap_and_are_set_by_command() {
        let mut a = at_menu();
        let set = |k: &str, v: &str| Command::Setting { key: k.into(), value: v.into() };
        at_row(&mut a, "voice-level");
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::SetVoiceLevel(1)]);
        assert_eq!(a.dispatch(set("voice-level", "10")), (Reply::Ok, vec![Effect::SetVoiceLevel(10)]));
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::SetVoiceLevel(0)]);
        assert_eq!(a.dispatch(set("voice-level", "11")).0, Reply::Err("unsupported-value"));
        at_row(&mut a, "voice-preset");
        assert_eq!(a.dispatch(set("voice-preset", "7")), (Reply::Ok, vec![Effect::SetVoicePreset(7)]));
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::SetVoicePreset(0)]);
        assert_eq!(a.dispatch(set("voice-preset", "8")).0, Reply::Err("unsupported-value"));
        at_row(&mut a, "output-offset");
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::SetOutputOffset(10)]);
        assert_eq!(a.dispatch(set("output-offset", "500")), (Reply::Ok, vec![Effect::SetOutputOffset(500)]));
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::SetOutputOffset(0)]);
        assert_eq!(run(&mut a, &[nav(Dir::Left)]), vec![Effect::SetOutputOffset(500)]);
        assert_eq!(a.dispatch(set("output-offset", "501")).0, Reply::Err("unsupported-value"));
        assert_eq!(a.dispatch(set("output-offset", "-1")).0, Reply::Err("unsupported-value"));
    }

    #[test]
    fn preview_volume_steps_like_upstream_wraps_to_off_and_is_set_by_command() {
        let mut a = at_menu();
        at_row(&mut a, "preview-volume");
        assert_eq!(a.preview_volume, 30);
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::SetPreviewVolume(40)]);
        let set = |v: &str| Command::Setting { key: "preview-volume".into(), value: v.into() };
        assert_eq!(a.dispatch(set("100")), (Reply::Ok, vec![Effect::SetPreviewVolume(100)]));
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::SetPreviewVolume(0)]);
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::SetPreviewVolume(3)]);
        for bad in ["101", "-1", "x"] {
            assert_eq!(a.dispatch(set(bad)), (Reply::Err("unsupported-value"), vec![]), "{bad}");
        }
        assert_eq!(a.preview_volume, 3);
    }

    #[test]
    fn locale_switch_by_ui_and_by_setting() {
        let mut a = at_menu();
        let fx = run(
            &mut a,
            &[Command::Navigate(Dir::Down), Command::Select, Command::Select, Command::Select],
        );
        assert_eq!(fx, vec![Effect::ScreenChanged(Screen::Settings), Effect::SetLocale("en")]);
        assert_eq!(a.locale, "en");
        let (r, fx) = a.dispatch(Command::Setting { key: "locale".into(), value: "de".into() });
        assert_eq!((r, fx), (Reply::Ok, vec![Effect::SetLocale("de")]));
        let (r, _) = a.dispatch(Command::Setting { key: "locale".into(), value: "xx".into() });
        assert_eq!(r, Reply::Err("unsupported-locale"));
    }

    #[test]
    fn two_microphones_are_assigned_by_the_rows_by_setting_and_by_voice() {
        let list = std::env::temp_dir().join(format!("usn-app-mics-{}.json", std::process::id()));
        let all = r#"{"inputs":[{"id":"a","name":"A","default":true},{"id":"b","name":"B"},{"id":"s","name":"Stereo","channels":2}]}"#;
        std::fs::write(&list, all).unwrap();
        let mut a = App { devices: Devices::new(crate::devices::Source::Injected(list)), ..App::default() };
        a.devices.refresh();
        a.skip_start();
        let set = |key: &str, value: &str| Command::Setting { key: key.into(), value: value.into() };
        let shown = |a: &App| {
            a.devices.singers(a.mic_channels).map(|m| m.map(|m| format!("{}{}", m.device.map_or("default".into(), |d| d.id), ["", "|left", "|right"][usize::from(m.channel)])))
        };
        let pair = |a: &str, b: &str| [Some(a.to_string()), Some(b.to_string())];
        assert_eq!(shown(&a), [Some("default".into()), None]);
        assert!(!a.setup.split);
        // a second device: singer 1 is pinned to the device that was the default
        assert_eq!(a.dispatch(set("microphone-2", "b")).0, Reply::Ok);
        assert_eq!(shown(&a), pair("a", "b"));
        assert!(a.setup.split && a.devices.separate());
        assert_eq!(a.settings_rows(2), AUDIO_ROWS_TWO_DEVICES);
        // singer 1 takes singer 2's device: singer 2 has none
        assert_eq!(a.dispatch(set("microphone", "b")).0, Reply::Ok);
        assert_eq!(shown(&a), [Some("b".into()), None]);
        assert!(!a.setup.split);
        // one channel each of a stereo device is the split of old settings
        assert_eq!(a.dispatch(set("microphone", "s")).0, Reply::Ok);
        assert_eq!(a.dispatch(set("microphone-2", "s|right")).0, Reply::Ok);
        assert_eq!((shown(&a), a.mic_channels), (pair("s|left", "s|right"), [1, 2]));
        assert_eq!(a.dispatch(set("microphone", "s|right")).0, Reply::Ok);
        assert_eq!((shown(&a), a.mic_channels), (pair("s|right", "s|left"), [2, 1]));
        // singer 2 moves to a device of their own: singer 1 has the whole stereo device again
        assert_eq!(a.dispatch(set("microphone-2", "a")).0, Reply::Ok);
        assert_eq!((shown(&a), a.mic_channels), (pair("s", "a"), [1, 1]));
        assert_eq!(a.dispatch(set("microphone-2", "none")).0, Reply::Ok);
        assert_eq!(shown(&a), [Some("s".into()), None]);
        assert_eq!(a.dispatch(set("microphone-2", "zz")).0, Reply::Err("unknown-device"));

        // "Sing into your microphone": both singers in turn
        a.screen = Screen::Settings;
        a.mic_assign = Some(0);
        assert_eq!(a.dispatch(Command::Navigate(Dir::Down)).0, Reply::Ok);
        assert!(!a.mic_heard("b", 0).is_empty());
        assert_eq!(a.mic_assign, Some(1));
        assert!(!a.mic_heard("s", 2).is_empty());
        assert_eq!((a.mic_assign, shown(&a)), (None, pair("b", "s|right")));
        a.mic_assign = Some(0);
        assert_eq!(a.dispatch(Command::Abort).0, Reply::Ok);
        assert_eq!((a.mic_assign, a.screen), (None, Screen::Settings), "cancel ends the listening only");
        assert!(a.mic_heard("a", 0).is_empty());
    }

    #[test]
    fn devices_are_chosen_in_the_settings_and_by_setting() {
        let list = std::env::temp_dir().join(format!("usn-app-devices-{}.json", std::process::id()));
        std::fs::write(&list, r#"{"inputs":[{"id":"m","name":"Mic"}],"outputs":[{"id":"o","name":"Out"}]}"#).unwrap();
        let mut a = App { devices: Devices::new(crate::devices::Source::Injected(list.clone())), ..App::default() };
        a.skip_start();
        run(&mut a, &[Command::Navigate(Dir::Down), Command::Select]);
        let fx = run(&mut a, &[nav(Dir::Down), nav(Dir::Down), Command::Select, Command::Select]);
        assert_eq!(fx, vec![Effect::SetDevice(Kind::Input)]);
        // singer 2 has no free microphone while singer 1 has the only one whole
        let fx = run(&mut a, &[nav(Dir::Down), Command::Select]);
        assert_eq!(fx, vec![Effect::SetDevice(Kind::Input)]);
        assert!(!a.devices.two_singers(a.mic_channels));
        let fx = run(&mut a, &[nav(Dir::Down), nav(Dir::Down), Command::Select]);
        assert_eq!(fx, vec![Effect::SetDevice(Kind::Output)]);
        // calibration is row 4, then the sensitivity
        let fx = run(&mut a, &[nav(Dir::Down)]);
        assert_eq!(fx, vec![]);
        let fx = run(&mut a, &[nav(Dir::Down), Command::Select, Command::Navigate(Dir::Left), Command::Navigate(Dir::Left)]);
        // from automatic: forward to 1, back to automatic, back again to 10
        assert_eq!(fx, vec![Effect::SetMicSensitivity(1), Effect::SetMicSensitivity(0), Effect::SetMicSensitivity(10)]);
        a.mic_sensitivity = 0;
        assert_eq!(a.nudge_mic_sensitivity(-1), vec![Effect::SetMicSensitivity(4)]);
        assert_eq!(a.nudge_mic_sensitivity(-9), vec![Effect::SetMicSensitivity(1)]);
        assert_eq!(a.nudge_mic_sensitivity(-1), vec![]);
        assert_eq!(a.devices.chosen(Kind::Input).unwrap().id, "m");
        let set = |key: &str, value: &str| Command::Setting { key: key.into(), value: value.into() };
        assert_eq!(a.dispatch(set("microphone", "default")), (Reply::Ok, vec![Effect::SetDevice(Kind::Input)]));
        assert_eq!(a.dispatch(set("output", "zz")), (Reply::Err("unknown-device"), vec![]));
        assert_eq!(a.dispatch(set("mic-left", "2")), (Reply::Ok, vec![Effect::SetMicChannels([2, 1])]));
        assert_eq!(a.dispatch(set("mic-right", "3")).0, Reply::Err("unsupported-value"));
        std::fs::remove_file(list).unwrap();
    }

    fn nav(d: Dir) -> Command {
        Command::Navigate(d)
    }

    #[test]
    fn every_setting_sits_in_exactly_one_topic() {
        let rows: Vec<&str> = SETTINGS_TOPICS.iter().flat_map(|(_, r)| r.iter().copied()).collect();
        let mut sorted = rows.clone();
        sorted.sort_unstable();
        sorted.dedup();
        assert_eq!(sorted.len(), rows.len(), "no row twice");
        assert_eq!(rows.len(), 25, "the genre switch, the song wishes switch, the eleven settings of the former flat list, the video placement, the online lyrics switch, the USDB account, the storage budget, the free-space action, the separated-vocals count, the second microphone, the listening for voices, the microphone sensitivity, the output offset and the two player voice rows");
        let ids: Vec<&str> = SETTINGS_TOPICS.iter().map(|(t, _)| *t).collect();
        assert_eq!(&SETTINGS_TOPIC_ITEMS[..ids.len()], &ids[..]);
        assert_eq!(SETTINGS_TOPIC_ITEMS.last(), Some(&"back"));
    }

    #[test]
    fn settings_topic_focus_enter_leave_and_back_to_the_menu() {
        let mut a = at_menu();
        run(&mut a, &[nav(Dir::Down), Command::Select]);
        assert_eq!((a.screen, a.column, a.topic, a.focus), (Screen::Settings, false, 0, 0));
        assert_eq!(a.items(), ["general", "songs", "audio", "playback", "display", "back"]);
        // up and down move the topic focus and light the topic
        run(&mut a, &[nav(Dir::Down), nav(Dir::Down)]);
        assert_eq!((a.topic, a.focus), (2, 2));
        run(&mut a, &[nav(Dir::Up), nav(Dir::Up), nav(Dir::Up)]);
        assert_eq!((a.topic, a.focus, a.items()[a.focus]), (4, 5, "back"), "wraps to back; the last topic stays shown");
        // right on back does nothing, A leaves for the menu
        assert_eq!(a.dispatch(nav(Dir::Right)).0, Reply::Ok);
        assert!(!a.column);
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::ScreenChanged(Screen::Menu)]);
        // right opens the column of the lit topic, A does too
        run(&mut a, &[nav(Dir::Down), Command::Select, nav(Dir::Down), nav(Dir::Down), nav(Dir::Right)]);
        assert_eq!((a.column, a.topic, a.items().len(), a.focus), (true, 2, 7, 0));
        // B leaves the column (topic still lit), B again goes to the menu
        assert_eq!(run(&mut a, &[nav(Dir::Down), Command::Abort]), vec![]);
        assert_eq!((a.column, a.topic, a.focus), (false, 2, 2));
        run(&mut a, &[Command::Select]);
        assert_eq!((a.column, a.focus), (true, 1), "the row last used comes back");
        run(&mut a, &[Command::Abort]);
        assert_eq!(run(&mut a, &[Command::Abort]), vec![Effect::ScreenChanged(Screen::Menu)]);
    }

    #[test]
    fn settings_left_right_change_values_and_left_on_an_opener_goes_back() {
        let mut a = at_menu();
        run(&mut a, &[nav(Dir::Down), Command::Select, nav(Dir::Right)]);
        assert_eq!(run(&mut a, &[nav(Dir::Right)]), vec![Effect::SetLocale("en")]);
        assert_eq!(run(&mut a, &[nav(Dir::Left)]), vec![Effect::SetLocale("de")]);
        run(&mut a, &[nav(Dir::Down)]);
        assert_eq!(run(&mut a, &[nav(Dir::Left)]), vec![Effect::SetDifficulty("easy")]);
        assert_eq!(run(&mut a, &[nav(Dir::Right), nav(Dir::Right)]), vec![Effect::SetDifficulty("normal"), Effect::SetDifficulty("hard")]);
        // the song folder opens a dialog on A and has no value: left goes back, right does nothing
        run(&mut a, &[Command::Abort, nav(Dir::Down), nav(Dir::Right)]);
        assert_eq!((a.topic, a.column, a.items()[a.focus]), (1, true, "folder"));
        assert_eq!(run(&mut a, &[nav(Dir::Right)]), vec![Effect::PickFolder], "right equals A");
        assert_eq!(run(&mut a, &[nav(Dir::Left)]), vec![]);
        assert_eq!((a.topic, a.column, a.focus), (1, false, 1));
        // the USDB account opens its dialog like the folder, and has no value to step with
        at_row(&mut a, "usdb-account");
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::OpenUsdbAccount]);
        assert_eq!(run(&mut a, &[nav(Dir::Right)]), vec![Effect::OpenUsdbAccount], "right equals A");
        // steps backward
        at_row(&mut a, "song-vocals");
        assert_eq!(run(&mut a, &[nav(Dir::Left)]), vec![Effect::SetSongVocals(90)]);
        a.song_vocals = 0;
        assert_eq!(run(&mut a, &[nav(Dir::Left)]), vec![Effect::SetSongVocals(100)]);
        at_row(&mut a, "preview-volume");
        a.preview_volume = 3;
        assert_eq!(run(&mut a, &[nav(Dir::Left)]), vec![Effect::SetPreviewVolume(0)]);
        assert_eq!(run(&mut a, &[nav(Dir::Left)]), vec![Effect::SetPreviewVolume(100)]);
        at_row(&mut a, "video");
        assert_eq!(a.display.video, crate::prefs::VideoPlacement::Full);
        let fx = run(&mut a, &[nav(Dir::Right)]);
        assert_eq!(a.display.video, crate::prefs::VideoPlacement::Frame);
        assert_eq!(fx, vec![Effect::SetDisplay(a.display)]);
        run(&mut a, &[nav(Dir::Left), nav(Dir::Left)]);
        assert_eq!(a.display.video, crate::prefs::VideoPlacement::Off);
        at_row(&mut a, "render-scale");
        let up = run(&mut a, &[nav(Dir::Right)]);
        assert_eq!(run(&mut a, &[nav(Dir::Left)]).len(), 1);
        assert_ne!(up, vec![]);
    }

    #[test]
    fn calibration_returns_to_audio_delay_row_and_the_menu_starts_fresh() {
        let mut a = at_menu();
        open_calibration(&mut a);
        run(&mut a, &[Command::Cancel]);
        assert_eq!((a.screen, a.topic, a.column, a.items()[a.focus]), (Screen::Settings, 2, true, "calibration"));
        run(&mut a, &[Command::Select, Command::Calibrate]);
        a.calibration_finished(Phase::Proposed { offset_ms: 10.0, spread_ms: 1.0 });
        run(&mut a, &[Command::Accept]);
        assert_eq!((a.topic, a.column, a.items()[a.focus]), (2, true, "calibration"));
        // abort in the calibration returns the same way, then back to the topics and the menu
        run(&mut a, &[Command::Select, Command::Abort]);
        assert_eq!((a.screen, a.column, a.items()[a.focus]), (Screen::Settings, true, "calibration"));
        run(&mut a, &[Command::Abort, Command::Abort]);
        assert_eq!(a.screen, Screen::Menu);
        run(&mut a, &[nav(Dir::Down), Command::Select]);
        assert_eq!((a.topic, a.column, a.focus), (0, false, 0), "entering from the menu starts at the first topic");
    }

    #[test]
    fn invalid_commands_leave_state_unchanged() {
        let mut a = at_menu();
        assert_eq!(a.dispatch(Command::Start).0, Reply::Err("not-on-play-screen"));
        assert_eq!(a.dispatch(Command::Setting { key: "x".into(), value: "y".into() }).0, Reply::Err("unknown-setting"));
        run(&mut a, &[Command::Select]);
        assert_eq!(a.dispatch(Command::Navigate(Dir::Down)).0, Reply::Err("no-focus"));
        run(&mut a, &[Command::Start]);
        assert_eq!(a.dispatch(Command::Start).0, Reply::Err("already-playing"));
    }

    #[test]
    fn an_old_yes_is_asked_about_the_genre_before_the_song_list_looks_it_up() {
        let old = || App { screen: Screen::Menu, online_lyrics: true, online_lyrics_asked: true, ..App::default() };
        let to_songs = |a: &mut App| {
            let mut fx = Vec::new();
            a.goto(Screen::Songs, &mut fx);
        };
        let mut a = old();
        to_songs(&mut a);
        assert!(a.lyrics_question && a.genre_question() && !a.online_genre);
        let (_, fx) = a.dispatch(Command::LyricsAnswer(Some(false)));
        assert_eq!(fx, vec![Effect::SetOnlineGenre(false)], "no keeps the lyrics lookup on");
        assert!(a.online_lyrics && !a.online_genre && a.online_genre_asked && !a.lyrics_question);
        to_songs(&mut a);
        assert!(!a.lyrics_question, "answered once");
        // later: nothing saved, not asked again in this run
        let mut b = old();
        to_songs(&mut b);
        assert_eq!(b.dispatch(Command::LyricsAnswer(None)).1, vec![]);
        to_songs(&mut b);
        assert!(!b.lyrics_question && !b.online_genre && !b.online_genre_asked);
        let mut c = old();
        to_songs(&mut c);
        assert_eq!(c.dispatch(Command::LyricsAnswer(Some(true))).1, vec![Effect::SetOnlineGenre(true)]);
        // a player who said no, and a fresh install, are not asked over the song list
        for (on, asked) in [(false, true), (false, false)] {
            let mut d = App { online_lyrics: on, online_lyrics_asked: asked, ..old() };
            to_songs(&mut d);
            assert!(!d.lyrics_question);
        }
    }

    #[test]
    fn the_folder_choice_asks_the_lyrics_question_once() {
        let mut a = App::default();
        assert!(!a.lyrics_question);
        assert_eq!(a.dispatch(Command::Folder("/songs".into())).1, vec![Effect::SetFolder("/songs".into())]);
        assert!(a.lyrics_question && !a.online_lyrics, "asked, and not on without an answer");
        // later: closes without an answer, the next folder choice asks again
        assert_eq!(a.dispatch(Command::LyricsAnswer(None)), (Reply::Ok, vec![]));
        assert!(!a.lyrics_question && !a.online_lyrics_asked);
        a.dispatch(Command::Folder("/more".into()));
        assert!(a.lyrics_question);
        assert_eq!(a.dispatch(Command::LyricsAnswer(Some(false))), (Reply::Ok, vec![Effect::SetOnlineLyrics(false), Effect::SetOnlineGenre(false)]), "one question, both answers");
        assert!(a.online_lyrics_asked && !a.online_lyrics);
        a.dispatch(Command::Folder("/third".into()));
        assert!(!a.lyrics_question, "answered once: not asked again");
        // an invalid folder asks nothing
        let mut b = App::default();
        assert_eq!(b.dispatch(Command::Folder("rel".into())).0, Reply::Err("invalid-folder"));
        assert!(!b.lyrics_question);
    }

    #[test]
    fn folder_change_is_an_effect_and_invalid_paths_are_rejected() {
        let mut a = App::with_prefs("en", Some("/old"));
        a.skip_start();
        assert_eq!((a.locale, a.folder.as_deref()), ("en", Some("/old")));
        assert_eq!(App::with_prefs("xx", None).locale, "de");
        let (r, fx) = a.dispatch(Command::Folder("/new".into()));
        assert_eq!((r, fx), (Reply::Ok, vec![Effect::SetFolder("/new".into())]));
        let (r, fx) = a.dispatch(Command::Folder("rel".into()));
        assert_eq!((r, fx), (Reply::Err("invalid-folder"), vec![]));
        assert_eq!(a.folder.as_deref(), Some("/new"));
        let fx = run(&mut a, &[Command::Navigate(Dir::Down), Command::Select, Command::Navigate(Dir::Down), Command::Select, Command::Select]);
        assert_eq!(fx, vec![Effect::ScreenChanged(Screen::Settings), Effect::PickFolder]);
    }

    #[test]
    fn an_unprepared_plain_file_is_sung_at_once_and_its_preparation_is_queued_after_the_song() {
        let dir = std::env::temp_dir().join(format!("usn-app-singalong-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        let (songs, store) = (dir.join("songs"), dir.join("store"));
        std::fs::create_dir_all(&songs).unwrap();
        std::fs::write(songs.join("tune.wav"), [0u8; 8]).unwrap();
        // a worker that never finishes within the test: the queue shows the running job
        let cmd = Some(vec!["sleep".to_string(), "30".to_string()]);
        let mut a = App { screen: Screen::Songs, ..App::default() };
        a.songs.set_preparation(store, cmd);
        a.folder = songs.to_str().map(String::from);
        a.songs.start(songs.to_str(), Duration::ZERO);
        while a.poll_songs().is_none() {
            std::thread::sleep(Duration::from_millis(5));
        }
        // select opens the choice, "sing now" is the default; cancel closes it and queues nothing
        assert_eq!(run(&mut a, &[Command::Select]), vec![]);
        assert!(a.songs.choosing() && a.chosen.is_none() && !a.loading);
        let j = a.songs.to_json(None);
        assert_eq!((j["choice"]["focus"].as_u64(), j["choice"]["options"].clone()), (Some(0), serde_json::json!(["sing-now", "prepare"])));
        assert_eq!(a.dispatch(Command::Search(Search::Keyboard)).0, Reply::Err("choice-open"));
        assert_eq!(a.dispatch(Command::Abort).0, Reply::Ok);
        assert!(!a.songs.choosing() && a.songs.to_json(None)["preparation"].is_null());
        // the default option starts the song: no result, nothing queued while it plays
        run(&mut a, &[Command::Select]);
        let fx = run(&mut a, &[Command::Select]);
        assert!(matches!(fx.as_slice(), [Effect::SongPicked { .. }]));
        assert!(a.loading && a.sing_along());
        assert_eq!(a.song_loaded(), vec![Effect::ScreenChanged(Screen::Play), Effect::StartAudio]);
        assert!(a.playing() && a.sing_along() && a.songs.to_json(None)["preparation"].is_null());
        // song end: straight back to the list, the song's preparation runs now
        assert_eq!(a.sing_along_ended(), vec![Effect::StopAudio, Effect::SongLeft, Effect::ScreenChanged(Screen::Songs)]);
        assert!(a.score.is_none() && !a.playing());
        let j = a.songs.to_json(None);
        assert_eq!(j["rows"][0]["state"], "preparing");
        assert_eq!(j["preparation"]["path"], "tune.wav");
        a.songs.cancel();
        // aborting the song also queues it; the other option queues it without singing
        let mut b = App { screen: Screen::Songs, ..App::default() };
        b.songs.set_preparation(dir.join("store2"), Some(vec!["sleep".to_string(), "30".to_string()]));
        b.folder = songs.to_str().map(String::from);
        b.songs.start(songs.to_str(), Duration::ZERO);
        while b.poll_songs().is_none() {
            std::thread::sleep(Duration::from_millis(5));
        }
        run(&mut b, &[Command::Select, Command::Select]);
        b.song_loaded();
        assert_eq!(run(&mut b, &[Command::Abort]), vec![Effect::StopAudio, Effect::SongLeft, Effect::ScreenChanged(Screen::Songs)]);
        assert_eq!(b.songs.to_json(None)["rows"][0]["state"], "preparing");
        b.songs.cancel();
        let mut c = App { screen: Screen::Songs, ..App::default() };
        c.songs.set_preparation(dir.join("store3"), Some(vec!["sleep".to_string(), "30".to_string()]));
        c.folder = songs.to_str().map(String::from);
        c.songs.start(songs.to_str(), Duration::ZERO);
        while c.poll_songs().is_none() {
            std::thread::sleep(Duration::from_millis(5));
        }
        run(&mut c, &[Command::Select, Command::Navigate(Dir::Down)]);
        assert_eq!(c.songs.to_json(None)["choice"]["focus"], 1);
        assert_eq!(run(&mut c, &[Command::Select]), vec![]);
        assert!(!c.songs.choosing() && c.chosen.is_none() && !c.loading);
        assert_eq!(c.songs.to_json(None)["rows"][0]["state"], "preparing");
        c.songs.cancel();
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn the_key_picker_sets_a_key_per_song_remembers_it_and_sings_the_song_on_confirm() {
        let dir = std::env::temp_dir().join(format!("usn-app-keys-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        let d = dir.join("s1");
        std::fs::create_dir_all(&d).unwrap();
        std::fs::write(d.join("a.txt"), "#TITLE:T\n#ARTIST:A\n#MP3:a.wav\n#BPM:120\n#GAP:0\n: 0 4 0 la\nE\n").unwrap();
        std::fs::write(d.join("a.wav"), [0u8; 8]).unwrap();
        let (cfg, mut a) = (dir.join("cfg"), App::with_prefs("en", dir.to_str()));
        std::fs::create_dir_all(&cfg).unwrap();
        a.keys = Some(crate::keys::SongKeys::open(&cfg));
        a.screen = Screen::Songs;
        a.songs.start(dir.to_str(), Duration::ZERO);
        while a.poll_songs().is_none() {
            std::thread::sleep(Duration::from_millis(5));
        }
        // no picker: no key to set
        assert_eq!(a.dispatch(Command::Key(None)).0, Reply::Ok);
        assert!(a.key_picking() && a.key_pick_json()["key"] == 0 && a.key_pick_json()["max"] == 6);
        // left and right step by one semitone and stop at six either way
        for _ in 0..9 {
            a.dispatch(nav(Dir::Right));
        }
        assert_eq!((a.key_pick_json()["key"].as_i64(), a.dispatch(nav(Dir::Right)).0), (Some(6), Reply::Err("key-limit")));
        a.dispatch(Command::Key(Some(-2)));
        assert_eq!(a.song_key("s1"), -2);
        assert_eq!(a.dispatch(Command::Key(Some(9))).0, Reply::Err("key-out-of-range"));
        // the song list is not moved by the picker; cancel closes it and the key stays
        assert_eq!(a.dispatch(Command::Page(Dir::Down)).0, Reply::Err("choice-open"));
        assert_eq!(a.dispatch(Command::Abort).0, Reply::Ok);
        assert!(!a.key_picking() && a.song_key("s1") == -2);
        // remembered beside the settings, and read again by a new session
        assert_eq!(crate::keys::SongKeys::open(&cfg).get("s1"), -2);
        // confirm in the picker starts the song; the host reads the key of the chosen song
        a.dispatch(Command::Key(None));
        let (r, fx) = a.dispatch(Command::Select);
        assert_eq!(r, Reply::Ok);
        assert!(matches!(fx.as_slice(), [Effect::SongPicked { .. }]) && !a.key_picking());
        assert_eq!(a.chosen.as_ref().map(|c| a.song_key(&c.path)), Some(-2));
        // not while a song loads
        assert_eq!(a.dispatch(Command::Key(None)).0, Reply::Err("not-available"));
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn song_list_screen_chooses_valid_songs_and_abort_returns_to_menu() {
        let dir = std::env::temp_dir().join(format!("usn-app-songs-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        let d = dir.join("s1");
        std::fs::create_dir_all(&d).unwrap();
        std::fs::write(d.join("a.txt"), "#TITLE:T\n#ARTIST:A\n#MP3:a.wav\n#BPM:120\n#GAP:0\n: 0 4 0 la\nE\n").unwrap();
        std::fs::write(d.join("a.wav"), [0u8; 8]).unwrap();
        let mut a = App::with_prefs("en", dir.to_str());
        a.skip_start();
        let fx = run(&mut a, &[Command::Navigate(Dir::Up), Command::Navigate(Dir::Up), Command::Select]);
        assert_eq!(fx, vec![Effect::ScreenChanged(Screen::Players)]);
        assert_eq!(run(&mut a, &[Command::Select]), vec![Effect::ScreenChanged(Screen::Songs)]);
        assert_eq!(a.dispatch(Command::Select).0, Reply::Err("nothing-to-select")); // still scanning
        while a.poll_songs().is_none() {
            std::thread::sleep(Duration::from_millis(5));
        }
        let (r, fx) = a.dispatch(Command::Select);
        assert_eq!(r, Reply::Ok);
        let id = crate::songlist::song_id("s1");
        assert_eq!(fx, vec![Effect::SongPicked { id: id.clone(), rep: 1 }]);
        assert_eq!(a.chosen.as_ref().map(|c| c.id.as_str()), Some(id.as_str()));
        assert_eq!(a.dispatch(Command::Select).0, Reply::Err("song-loading"));
        // the host reports a failed load: the list stays, the code is kept for the view
        a.load_failed("audio-unreadable");
        assert_eq!((a.screen, a.load_error.as_deref(), a.chosen.is_none()), (Screen::Songs, Some("audio-unreadable"), true));
        assert_eq!(a.dispatch(Command::Select).0, Reply::Ok);
        assert!(a.load_error.is_none());
        // loaded: the play screen starts the song; abort and song end return to the list
        assert_eq!(a.song_loaded(), vec![Effect::ScreenChanged(Screen::Play), Effect::StartAudio]);
        assert!(a.playing() && a.from_list);
        let back = vec![Effect::StopAudio, Effect::SongLeft, Effect::ScreenChanged(Screen::Songs)];
        assert_eq!(run(&mut a, &[Command::Abort]), back);
        assert!(!a.playing() && a.songs.status() == &crate::songlist::Status::Ready);
        // song end: result, whose only item and cancel lead back to the list; again and again
        for leave in [Command::Select, Command::Abort] {
            assert_eq!(a.dispatch(Command::Select).0, Reply::Ok);
            assert!(a.score.is_none(), "the former score is gone");
            a.song_loaded();
            assert_eq!(a.song_ended(), vec![Effect::StopAudio]);
            assert_eq!(a.show_result(Score::default(), None), vec![Effect::ScreenChanged(Screen::Result)]);
            assert_eq!(run(&mut a, &[leave]), vec![Effect::SongLeft, Effect::ScreenChanged(Screen::Songs)]);
            assert!(!a.from_list);
        }
        // the song cannot be sung: back on the list with the code, which cancel dismisses
        a.dispatch(Command::Select);
        a.song_loaded();
        assert_eq!(a.sing_failed("mic-unavailable"), back);
        assert_eq!((a.screen, a.load_error.as_deref()), (Screen::Songs, Some("mic-unavailable")));
        assert_eq!(run(&mut a, &[Command::Abort]), vec![]);
        assert_eq!((a.screen, a.load_error.as_deref()), (Screen::Songs, None));
        assert_eq!(a.dispatch(Command::Page(Dir::Down)).0, Reply::Ok);
        // cancel closes the keyboard, then clears the search, then leaves the list
        run(&mut a, &[Command::Search(Search::Keyboard), Command::Select]); // types "a"
        assert!(a.songs.keyboard_open());
        assert_eq!(run(&mut a, &[Command::Abort]), vec![]);
        assert!(!a.songs.keyboard_open() && a.songs.query() == "a");
        assert_eq!(run(&mut a, &[Command::Abort]), vec![]);
        assert_eq!((a.songs.query(), a.screen), ("", Screen::Songs));
        assert_eq!(run(&mut a, &[Command::Abort]), vec![Effect::ScreenChanged(Screen::Menu)]);
        assert_eq!(a.dispatch(Command::Sort).0, Reply::Err("not-on-songs-screen"));
        assert_eq!(a.dispatch(Command::Search(Search::Erase)).0, Reply::Err("not-on-songs-screen"));
        std::fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn quit_stops_audio_and_folder_is_stored() {
        let mut a = at_menu();
        run(&mut a, &[Command::Folder("/songs".into()), Command::Select, Command::Start]);
        assert_eq!(a.folder.as_deref(), Some("/songs"));
        assert_eq!(run(&mut a, &[Command::Quit]), vec![Effect::StopAudio, Effect::Quit]);
    }
}
