// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! GDExtension boundary (ADR-0028): the `UsnApp` node owns the product core for a Godot scene.
//! GDScript only renders state and forwards input; the audio clock, event log, state machine and
//! control interface are Rust. No user-facing text crosses this boundary, only ids (DR-IF15).
#![recursion_limit = "256"]

use godot::prelude::*;
use serde_json::{json, Value};
use std::cell::Cell;
use std::collections::VecDeque;
use std::path::PathBuf;
use std::sync::mpsc::{channel, Receiver};
use std::sync::Arc;
use usn_core::app::{App, Effect, Reply, Screen};
use usn_core::calibration::{self, Onsets, Phase};
use usn_core::decode;
use usn_core::usdbaccount;
use usn_core::audio::{self, Driver, RATE};
use usn_core::capture::{append_product_log, Diag, Frame, Live, Replay};
use usn_core::clock::{AudioClock, Reading};
use usn_core::control::{self, Command, Dir, Search};
use usn_core::devices::{Devices, Kind, Pick, Source as DeviceSource};
use usn_core::eventlog::{Event, EventLog, Source};
use usn_core::collections::Collections;
use usn_core::highscore::Highscores;
use usn_core::score::LiveScore;
use usn_core::measure::{Recorder, Sample};
use usn_core::platform::{self, monotonic_ms, monotonic_ns};
use usn_core::prefs::Prefs;
use usn_core::playback::Playback;
use usn_core::preview::{Mixer, Preview};
use usn_core::score;
use usn_core::song::Song;
use usn_core::wav::{Mix, Pcm};
use usn_video::{Background, Stage};


struct UsnExt;

#[gdextension]
unsafe impl ExtensionLibrary for UsnExt {}

#[derive(GodotClass)]
#[class(base=Node)]
struct UsnApp {
    base: Base<Node>,
    /// Prototype player voice (#760): slider state and microphone, shared with the output.
    voice_ctl: Arc<usn_core::voice::VoiceCtl>,
    /// Voices for the next song output, one per singing player (set by `start_audio`, taken by
    /// `output_on`).
    voice_next: Vec<usn_core::voice::Voice>,
    app: App,
    prefs: Option<Prefs>,
    clock: Arc<AudioClock>,
    log: Arc<EventLog>,
    driver: Option<Driver>,
    /// The injected output device the driver stands for (unplug watch).
    injected_out: Option<String>,
    audio_pref: String,
    control: Option<Receiver<String>>,
    effects: VecDeque<String>,
    t_play_pending: Cell<bool>,
    xruns_logged: u64,
    last_input_ms: Option<u64>,
    measure: Option<Measure>,
    song: Option<Loaded>,
    /// The party round being sung, cut into parts or excerpts (Staffel, Blind, Medley).
    round_plan: Option<RoundPlan>,
    song_error: Option<String>,
    loading: Option<Receiver<Result<Loaded, String>>>,
    /// Stems of classic songs made in the background while nothing plays (#859).
    background: usn_core::stems::Background,
    /// The focused song of the list and since when (its stems are made ahead after a dwell).
    focus_seen: Option<(String, std::time::Instant)>,
    /// Songs chosen in this run, latest first.
    recent: Vec<String>,
    playback: Option<Playback>,
    trace_path: Option<PathBuf>,
    period_ms: f64,
    mic: Option<MicConfig>,
    /// Test hook `--usn-mic2`: the WAV the second singer of a duet hears (else the first one's).
    mic2: Option<Arc<Pcm>>,
    capture: Option<Capture>,
    pitch_log: Option<PathBuf>,
    capture_log: Option<PathBuf>,
    /// `--usn-record-wav=PATH`: the dry microphone take of the song is written here (DS-REC-I).
    record_wav: Option<PathBuf>,
    /// The take being recorded (created once the song time of capture sample 0 is known).
    recorder: Option<usn_core::record::Recorder>,
    /// Facts of the song's capture and where a song without points reports them (#565).
    diag: Diag,
    product_log: PathBuf,
    /// Capture buffer stamps dropped with captures replaced since this one started.
    #[cfg(feature = "device")]
    stamps_replaced: u64,
    latest_pitch: Option<Frame>,
    performance: Vec<Frame>,
    /// Two players sing this song at once: the second sings from capture lane 2 (duet).
    duet: bool,
    latest_pitch2: Option<Frame>,
    performance2: Vec<Frame>,
    live_score2: LiveScore,
    /// Points of the frames sung so far (scoring rules v1 over the capture so far); none before
    /// the first update of a song and outside a song.
    live_score: LiveScore,
    live_points_ns: u64,
    mic_latency_s: f64,
    /// `--usn-mic-latency-ms` was given: it wins over the stored calibration.
    latency_flag: bool,
    /// The worker without arguments: the USDB account dialog calls `usdb-account` on it (#612).
    worker: Vec<String>,
    calib: Option<CalRun>,
    /// Key of the microphone in use: the calibration offset is stored under it.
    mic_key: Option<String>,
    /// When the input and output were last replaced (index: [`Kind`]; monotonic ns).
    replaced_ns: [Option<u64>; 2],
    /// Next look at the injected device list for unplugged devices (monotonic ns).
    unplug_check_ns: u64,
    frames: u64,
    /// Set while the capture belongs to the start screen (UID-S1): capture time since this
    /// monotonic instant, no pitch log.
    start_ns: Option<u64>,
    /// RMS level of the newest captured samples (drives the start screen's wave line).
    level: f32,
    /// Song preview of the song selection and its own output (issue #613); none elsewhere.
    preview: Option<(Preview, Driver)>,
    /// Video of the previewed song behind the song selection (issue #614) and the time of its
    /// last update (ms); none elsewhere.
    video: Option<(Background, u64)>,
    video_size: Vector2i,
    /// The song's video behind the play screen (issue #821) and the time of its last update (ms).
    stage: Option<(Stage, u64)>,
}

/// A running calibration: the response onsets heard so far (song time, no latency correction),
/// created once the song time of capture sample 0 is known.
struct CalRun {
    onsets: Option<Onsets>,
}

/// Where live pitch comes from: a WAV injected as the microphone (`--usn-mic=WAV`, replay mode,
/// AT-02 without a device), the capture device a start option names, or (without the option) the
/// microphone chosen in the settings.
enum MicConfig {
    Wav(Arc<Pcm>),
    Device(Option<String>),
    Chosen,
}

enum Input {
    Replay(Replay),
    #[cfg(feature = "device")]
    Device { input: usn_core::capture::Input, tail: u64, tail2: u64, stamp_tail: u64, stamps: Vec<usn_core::capture::Stamp>, stamps_lost: u64 },
}

impl Capture {
    /// A device stream that will report itself settled; a replayed file never will.
    fn settles(&self) -> bool {
        #[cfg(feature = "device")]
        if matches!(self.input, Input::Device { .. }) {
            return true;
        }
        false
    }

    /// The device stream is past its opening.
    fn settled(&self) -> bool {
        #[cfg(feature = "device")]
        if let Input::Device { input, .. } = &self.input {
            return input.shared.settled();
        }
        false
    }
}

/// Play goes on this long after the song end, beyond the microphone latency: half an analysis
/// window and the capture buffering (see [`Playback::drained`]).
const CAPTURE_TAIL_MS: f64 = 100.0;

/// Interval of the live score update.
const LIVE_SCORE_NS: u64 = 500_000_000;

/// A replacement lost again within this time is not replaced once more.
const REPLACE_AGAIN_NS: u64 = 2_000_000_000;

/// How often the injected device list is read for unplugged devices.
const UNPLUG_CHECK_NS: u64 = 200_000_000;

/// A running capture: its source and the pitch pipeline (created once the song time of capture
/// sample 0 is known).
struct Capture {
    input: Input,
    live: Option<Live>,
    /// The pitch pipeline of the second singer (duet), on capture lane 2.
    live2: Option<Live>,
    /// The WAV of the second singer, when a test gives one.
    replay2: Option<Replay>,
    /// Level gates (microphone sensitivity) of the scoring path, per lane.
    gates: [usn_core::capture::LevelGate; 2],
    /// The injected device this capture reads (unplug watch).
    injected: Option<String>,
    /// `live` belongs to the replaced capture and has to switch over to this one.
    takeover: bool,
    xruns_logged: u64,
    /// Paused time of the audio clock already left out of this capture.
    #[cfg(feature = "device")]
    paused_ns: u64,
}

/// A song read from disk at startup, before any playback: the audio callback never does I/O.
struct Loaded {
    id: String,
    song: Song,
    audio: Mix,
    /// Why the song does not play from its stems (event id, PFS-44).
    stem_fallback: Option<&'static str>,
    /// The song's video file and `#VIDEOGAP` (s), when it has one.
    video: Option<(PathBuf, f64)>,
    /// A Medley: the time span (s) of each excerpt on its timeline; empty for every other song.
    segments: Vec<(f64, f64)>,
}

/// How the party round being sung is cut up (#832).
struct RoundPlan {
    kind: usn_core::party::RoundType,
    /// Staffel and Blind: the parts of the song.
    parts: Vec<usn_core::rounds::Part>,
    /// Medley: the excerpts.
    segments: Vec<(f64, f64)>,
}

struct Measure {
    until_ns: u64,
    out: PathBuf,
    rec: Recorder,
    started_ns: u64,
}

fn rms(samples: &[f32]) -> f32 {
    if samples.is_empty() {
        return 0.0;
    }
    (samples.iter().map(|s| s * s).sum::<f32>() / samples.len() as f32).sqrt()
}

fn arg<'a>(args: &'a [String], key: &str) -> Option<&'a str> {
    args.iter().find_map(|a| a.strip_prefix(key)?.strip_prefix('='))
}

#[godot_api]
impl INode for UsnApp {
    fn init(base: Base<Node>) -> Self {
        let log = EventLog::new(Box::new(std::io::sink()), monotonic_ms());
        Self {
            base,
            voice_ctl: Arc::default(),
            voice_next: Vec::new(),
            app: App::default(),
            prefs: None,
            clock: Arc::new(AudioClock::new(RATE)),
            log: Arc::new(log),
            driver: None,
            injected_out: None,
            audio_pref: "auto".into(),
            control: None,
            effects: VecDeque::new(),
            t_play_pending: Cell::new(false),
            xruns_logged: 0,
            last_input_ms: None,
            measure: None,
            song: None,
            round_plan: None,
            song_error: None,
            loading: None,
            background: usn_core::stems::Background::default(),
            focus_seen: None,
            recent: Vec::new(),
            playback: None,
            trace_path: None,
            period_ms: usn_core::playback::DEFAULT_PERIOD_MS,
            mic: None,
            mic2: None,
            capture: None,
            pitch_log: None,
            capture_log: None,
            record_wav: None,
            recorder: None,
            diag: Diag::default(),
            product_log: PathBuf::new(),
            #[cfg(feature = "device")]
            stamps_replaced: 0,
            latest_pitch: None,
            performance: Vec::new(),
            duet: false,
            latest_pitch2: None,
            performance2: Vec::new(),
            live_score2: LiveScore::default(),
            live_score: LiveScore::default(),
            live_points_ns: 0,
            mic_latency_s: 0.0,
            latency_flag: false,
            worker: Vec::new(),
            calib: None,
            mic_key: None,
            replaced_ns: [None; 2],
            unplug_check_ns: 0,
            frames: 0,
            start_ns: None,
            level: 0.0,
            preview: None,
            video: None,
            video_size: Vector2i::ZERO,
            stage: None,
        }
    }
}

impl UsnApp {
    fn emit(&self, ev: Event) {
        self.flush_t_play();
        self.log.emit(monotonic_ms(), &ev);
    }

    /// Log a pending `t_play` with the audio thread's time of the first buffer (TL-K2: backend
    /// timestamp, not the time of the frame that notices it). Runs before any other event is
    /// logged: the log keeps `t_ms` monotonic, so a later event would push `t_play` behind it.
    fn flush_t_play(&self) {
        if let Some(t) = self.clock.first_buffer_ns().filter(|_| self.t_play_pending.get()) {
            self.t_play_pending.set(false);
            self.log.emit(t / 1_000_000, &Event::TPlay);
        }
    }

    /// Song time in seconds from the audio clock (DR-AP03).
    fn song_s(&self) -> f64 {
        self.clock.read(monotonic_ns()).interpolated_frames as f64 / f64::from(RATE)
    }

    /// The live slider and preset of the player voice are what the next song starts with (#767).
    fn save_voice(&mut self, level: u8, preset: u8) {
        self.app.voice_level = level;
        self.app.voice_preset = preset;
        if let Some(p) = self.prefs.as_mut() {
            p.set_voice_level(level);
            p.set_voice_preset(preset);
        }
    }

    fn start_audio(&mut self) {
        self.voice_ctl.set_start(self.app.voice_level, self.app.voice_preset);
        self.voice_ctl.howl_hits.store(0, std::sync::atomic::Ordering::Relaxed);
        let mix = self.song_mix();
        let lanes = if self.app.setup.duet() { 2 } else { 1 };
        self.voice_next = self.song.as_ref().map_or_else(Vec::new, |l| {
            let no_stems = l.audio.vocals.is_none();
            let stem = l.audio.vocals.as_deref().unwrap_or(&l.audio.base);
            let voice = usn_core::voice::Voice::new(Arc::clone(&self.voice_ctl), l.song.note_targets(), Some(stem), no_stems)
                .short_delay(usn_core::voice::short_delay_wanted());
            (0..lanes).map(|lane| voice.clone().for_lane(lane)).collect()
        });
        let hears = self.mic.is_some(); // the song starts once the microphone stream has settled
        if self.open_driver(mix, hears) {
            if let Some(why) = self.song.as_ref().and_then(|l| l.stem_fallback) {
                self.emit(Event::Readiness { state: why.into() });
            }
            self.t_play_pending.set(true);
            self.open_stage();
            self.playback = self.song.as_ref().map(|l| {
                let mut p = Playback::new(l.song.clone());
                p.set_period_ms(self.period_ms);
                p
            });
            let sing_along = self.song.as_ref().is_some_and(|l| l.song.sing_along.is_some());
            if sing_along {
                // no notes, no score: nothing listens to the microphone
                self.capture = None;
                self.latest_pitch = None;
                self.performance.clear();
                self.live_score = LiveScore::default();
                self.duet = false;
            } else {
                self.start_capture();
            }
            // only a device stream settles; without one there is nothing to wait for
            if !self.capture.as_ref().is_some_and(|c| c.settles()) {
                self.clock.input_ready();
            }
            // a song from the list is not sung into a microphone that cannot be opened
            if self.mic.is_some() && self.capture.is_none() && !sing_along {
                let fx = self.app.sing_failed("mic-unavailable");
                if !fx.is_empty() {
                    // the rejected song never played, even if its first buffer is already out
                    self.t_play_pending.set(false);
                    self.emit(Event::Readiness { state: "songs.mic-unavailable".into() });
                    self.run_effects(fx);
                }
            }
        }
    }

    /// The loaded song's audio with the player's vocals level.
    fn song_mix(&self) -> Option<Mix> {
        let gain = f32::from(self.app.song_vocals) / 100.0;
        self.song.as_ref().map(|l| Mix { vocals_gain: gain, ..l.audio.clone() })
    }

    /// Per frame: the preview follows the focused song while the song selection is on show and
    /// no song is being started; it fades out elsewhere and its output closes once silent.
    fn pump_preview(&mut self) {
        let on = self.app.screen == Screen::Songs && !self.app.loading;
        let want = if on { self.app.songs.focused_media() } else { None };
        if self.preview.is_none() {
            if want.is_none() || self.app.preview_volume == 0 {
                self.pump_video(None);
                return;
            }
            let (p, mixer) = Preview::new();
            let out = self.preview_output(mixer);
            self.preview = Some((p, out));
        }
        let Some((p, _)) = self.preview.as_mut() else { return };
        p.update(monotonic_ms(), want, self.app.preview_volume);
        if let Some(s) = p.poll_started() {
            // evidence of the start rule; stdout only, never the event log
            println!(
                "usn: preview {} start {} ms end {} ms rule {} latency {:.1} ms",
                s.key,
                (s.range.start_s * 1000.0).round(),
                (s.range.end_s * 1000.0).round(),
                s.range.rule.id(),
                s.latency_ms
            );
        }
        let clock = p.clock().map(|c| usn_video::Clock { key: c.key, pos_s: c.pos_s, audible_ms: c.audible_ms, video: c.video });
        if !on && p.idle() {
            self.preview = None;
        }
        self.pump_video(clock);
    }

    /// The song's video behind the play screen (issue #821), unless the player turned it off.
    /// A file that cannot be opened leaves the picture away: the song plays on.
    fn open_stage(&mut self) {
        self.stage = None;
        if self.app.display.video == usn_core::prefs::VideoPlacement::Off {
            return;
        }
        let Some((path, gap)) = self.song.as_ref().and_then(|l| l.video.clone()) else { return };
        self.stage = Some((Stage::open(path, gap), monotonic_ms()));
    }

    /// Per frame: the play video follows the song clock (UID-F4: it never drives it).
    fn pump_stage(&mut self, song_s: f64) {
        let on = self.app.screen == Screen::Play;
        let now = monotonic_ms();
        if let Some((st, last)) = self.stage.as_mut() {
            st.update(now.saturating_sub(*last) as f64 / 1000.0, song_s);
            *last = now;
        }
        if !on {
            self.stage = None;
        }
    }

    /// Per frame: the video background follows the audible preview; it fades out with it and
    /// closes once invisible off the song selection.
    fn pump_video(&mut self, clock: Option<usn_video::Clock>) {
        let now = monotonic_ms();
        if self.video.is_none() {
            if clock.is_none() {
                return;
            }
            self.video = Some((Background::new(), now));
        }
        let Some((bg, last)) = self.video.as_mut() else { return };
        bg.update(now.saturating_sub(*last) as f64 / 1000.0, clock.as_ref());
        *last = now;
        if self.preview.is_none() && bg.alpha() <= 0.0 {
            self.video = None;
        }
    }

    /// Output of the preview: the chosen output device, else the default; the null driver when
    /// no device is used or none can be opened (the preview is then silent, nothing else changes).
    fn preview_output(&mut self, mixer: Mixer) -> Driver {
        // one output owns the mixer at a time: the lock is never contended
        let mixer = Arc::new(std::sync::Mutex::new(mixer));
        let fill = || -> audio::Fill {
            let m = Arc::clone(&mixer);
            Box::new(move |out, ch| m.lock().unwrap_or_else(|e| e.into_inner()).fill(out, ch))
        };
        let injected = matches!(self.app.devices.source, DeviceSource::Injected(_));
        if self.audio_pref == "null" || injected {
            return audio::start_fill_null(fill());
        }
        #[cfg(feature = "device")]
        {
            let pick = self.app.devices.pick(Kind::Output);
            let opened = audio::start_fill_device(fill(), &pick).or_else(|e| {
                godot_warn!("usn: preview output ({e}); trying the default");
                audio::start_fill_device(fill(), &Pick::Default)
            });
            match opened {
                Ok(d) => return d,
                Err(e) => godot_warn!("usn: no preview output ({e}); preview silent"),
            }
        }
        audio::start_fill_null(fill())
    }

    /// Start the output (song audio or cue track) on a fresh clock; false when it failed.
    fn open_driver(&mut self, mix: Option<Mix>, await_input: bool) -> bool {
        // the song or cue track starts: the preview and its video stop at once
        self.preview = None;
        self.video = None;
        self.stage = None;
        let clock = Arc::new(AudioClock::new(RATE));
        if await_input {
            clock.await_input();
        }
        match self.output_on(&clock, mix) {
            Ok(d) => {
                self.clock = clock;
                self.xruns_logged = 0;
                self.driver = Some(d);
                true
            }
            Err(e) => {
                godot_error!("usn: audio start failed: {e}");
                false
            }
        }
    }

    /// An output driver on `clock`: the chosen device, else the default; `--usn-audio` decides
    /// whether a device is used at all.
    fn output_on(&mut self, clock: &Arc<AudioClock>, mix: Option<Mix>) -> Result<Driver, String> {
        self.injected_out = None;
        let injected = matches!(self.app.devices.source, DeviceSource::Injected(_));
        if self.audio_pref == "null" && !injected {
            return Ok(audio::start_null(Arc::clone(clock)));
        }
        self.app.devices.refresh();
        let mut pick = self.app.devices.pick(Kind::Output);
        let opened = if injected {
            // nothing real is opened: the null driver stands for the injected device
            self.injected_out = self.app.devices.injected(Kind::Output, &pick).map(|e| e.device.id.clone());
            match (&self.injected_out, &pick) {
                (None, Pick::NamePart(p)) => Err(format!("no output device matching {p:?}")),
                _ => Ok(audio::start_null(Arc::clone(clock))),
            }
        } else {
            let voice = std::mem::take(&mut self.voice_next);
            Self::start_device(clock, mix.clone(), &pick, voice.clone()).or_else(|e| {
                if !matches!(pick, Pick::Id(_)) {
                    return Err(e);
                }
                godot_warn!("usn: chosen output failed ({e}); using the default");
                self.app.devices.open_failed(Kind::Output);
                pick = Pick::Default;
                Self::start_device(clock, mix, &pick, voice)
            })
        };
        self.app.devices.set_unavailable(Kind::Output, opened.is_err());
        opened.or_else(|e| {
            if self.audio_pref == "device" {
                Err(e)
            } else {
                godot_warn!("usn: no audio device ({e}); using null driver");
                Ok(audio::start_null(Arc::clone(clock)))
            }
        })
    }

    /// Follow a change of the selected microphone: its stored calibration offset applies
    /// (`--usn-mic-latency-ms` wins).
    fn use_mic_key(&mut self, key: Option<String>) {
        if self.mic_key == key {
            return;
        }
        if !self.latency_flag {
            let stored = key.as_deref().and_then(|k| self.prefs.as_ref()?.offset_ms(k));
            self.mic_latency_s = stored.unwrap_or(0.0) / 1000.0;
        }
        self.mic_key = key;
        self.app.offset_ms = self.mic_latency_s * 1000.0;
    }

    /// Key of the microphone that would be opened now.
    fn selected_mic_key(&self) -> Option<String> {
        Some(match self.mic.as_ref()? {
            MicConfig::Wav(_) => "replay".into(),
            MicConfig::Device(None) => "default".into(),
            MicConfig::Device(Some(n)) => n.clone(),
            MicConfig::Chosen => self.app.devices.pick(Kind::Input).label().into(),
        })
    }

    /// Open the configured microphone; a chosen one that is missing or fails gives way to the
    /// default.
    fn open_input(&mut self) -> Option<Result<(Input, Option<String>), String>> {
        let opened = match self.mic.as_ref()? {
            MicConfig::Wav(pcm) => Ok((Input::Replay(Replay::new(pcm)), None)),
            MicConfig::Device(name) => {
                let name = name.clone().or_else(|| std::env::var("USN_MIC_DEVICE").ok()).filter(|n| !n.is_empty());
                self.app.devices.refresh();
                self.input_for(&name.map_or(Pick::Default, Pick::NamePart))
            }
            MicConfig::Chosen => {
                self.app.devices.refresh();
                let pick = self.app.devices.pick(Kind::Input);
                // PipeWire offers its "default input" even when there is no microphone at all
                let none = self.app.devices.source == DeviceSource::System
                    && self.app.devices.available(Kind::Input).next().is_none();
                let opened = if none { Err("no input device".to_string()) } else { self.input_for(&pick) };
                let opened = opened.or_else(|e| {
                    if !matches!(pick, Pick::Id(_)) {
                        return Err(e);
                    }
                    godot_warn!("usn: chosen microphone failed ({e}); using the default");
                    self.app.devices.open_failed(Kind::Input);
                    self.input_for(&Pick::Default)
                });
                self.app.devices.set_unavailable(Kind::Input, opened.is_err());
                opened
            }
        };
        let key = self.selected_mic_key();
        self.use_mic_key(key);
        Some(opened)
    }

    /// The input `pick` names, and its id when it is an injected device.
    fn input_for(&self, pick: &Pick) -> Result<(Input, Option<String>), String> {
        if matches!(self.app.devices.source, DeviceSource::Injected(_)) {
            let e = self.app.devices.injected(Kind::Input, pick).ok_or_else(|| format!("no input device {:?}", pick.label()))?;
            let pcm = match &e.wav {
                Some(p) => Pcm::parse(&std::fs::read(p).map_err(|_| "audio-unreadable".to_string())?)?,
                None => Pcm { rate: RATE, channels: 1, samples: Vec::new() },
            };
            return Ok((Input::Replay(Replay::new(&pcm)), Some(e.device.id.clone())));
        }
        #[cfg(feature = "device")]
        return usn_core::capture::start_device(pick, self.app.mic_channels)
            .map(|input| (Input::Device { input, tail: 0, tail2: 0, stamp_tail: 0, stamps: Vec::new(), stamps_lost: 0 }, None));
        #[cfg(not(feature = "device"))]
        Err("built without feature device".to_string())
    }

    /// A device in use was unplugged: continue on the default and show the notice.
    fn watch_devices(&mut self) {
        #[cfg(feature = "device")]
        let mut mic_lost = matches!(self.capture.as_ref().map(|c| &c.input), Some(Input::Device { input, .. }) if input.shared.lost());
        #[cfg(not(feature = "device"))]
        let mut mic_lost = false;
        let mut out_lost = self.driver.as_ref().is_some_and(Driver::lost);
        let now = monotonic_ns();
        let in_id = self.capture.as_ref().and_then(|c| c.injected.clone());
        if (in_id.is_some() || self.injected_out.is_some()) && now >= self.unplug_check_ns {
            self.unplug_check_ns = now + UNPLUG_CHECK_NS;
            self.app.devices.refresh();
            let gone = |kind, id: &String| !self.app.devices.available(kind).any(|d| d.id == *id);
            mic_lost |= in_id.as_ref().is_some_and(|id| gone(Kind::Input, id));
            out_lost |= self.driver.is_some() && self.injected_out.as_ref().is_some_and(|id| gone(Kind::Output, id));
        }
        if (mic_lost || out_lost) && self.calib.is_some() {
            // a run across two devices measures nothing
            self.stop_calibration();
            self.app.calibration_finished(Phase::Failed(if mic_lost { "no-microphone" } else { "no-audio" }));
            self.app.devices.refresh();
            return;
        }
        if out_lost {
            if self.replaced_just_now(Kind::Output, now) {
                self.drop_output();
            } else {
                self.replace_output();
            }
        }
        if mic_lost {
            if self.replaced_just_now(Kind::Input, now) {
                self.stop_capture(); // what was sung still counts
                self.app.devices.set_unavailable(Kind::Input, true);
            } else {
                self.replace_input();
            }
        }
    }

    fn replaced_just_now(&mut self, kind: Kind, now: u64) -> bool {
        self.replaced_ns[kind as usize].replace(now).is_some_and(|t| now - t < REPLACE_AGAIN_NS)
    }

    /// No output holds: the song goes on silently on the null driver.
    fn drop_output(&mut self) {
        self.driver = None;
        self.injected_out = None;
        self.clock.hold();
        self.driver = Some(audio::start_null(Arc::clone(&self.clock)));
        self.app.devices.set_unavailable(Kind::Output, true);
    }

    /// The song continues where it stood, on the same clock; the gap counts as a pause.
    fn replace_output(&mut self) {
        self.driver = None;
        self.clock.hold();
        let clock = Arc::clone(&self.clock);
        let mix = self.song_mix();
        match self.output_on(&clock, mix) {
            Ok(d) => self.driver = Some(d),
            Err(e) => godot_error!("usn: audio restart failed: {e}"),
        }
        self.emit(Event::Readiness { state: "audio.output-replaced".into() });
    }

    fn replace_input(&mut self) {
        self.emit(Event::Readiness { state: "audio.input-replaced".into() });
        if self.start_ns.is_some() {
            self.stop_capture();
            return self.start_idle_capture();
        }
        // the capture log covers one capture: stamps of the replaced one count as lost (never clean)
        #[cfg(feature = "device")]
        if let Some(Input::Device { stamps, stamps_lost, .. }) = self.capture.as_ref().map(|c| &c.input) {
            self.stamps_replaced += (stamps.len() as u64 + stamps_lost).max(1);
        }
        if let Some(rec) = self.recorder.as_mut() {
            rec.flag("mic-replaced");
        }
        let (old, old2) = self.capture.take().map_or((None, None), |c| (c.live, c.live2));
        self.start_capture_keeping(old, old2);
    }

    /// Calibration run: cue track out, capture in with no correction; ends in `poll_calibration`.
    fn start_calibration(&mut self) {
        let fail = if self.mic.is_none() {
            Some("no-microphone")
        } else if !self.open_driver(Some(Arc::new(calibration::cue_track()).into()), false) {
            Some("no-audio")
        } else {
            self.start_capture();
            if self.capture.is_some() {
                self.calib = Some(CalRun { onsets: None });
                None
            } else {
                self.driver = None;
                Some("no-microphone")
            }
        };
        if let Some(reason) = fail {
            self.app.calibration_finished(Phase::Failed(reason));
        }
    }

    fn stop_calibration(&mut self) {
        if self.calib.take().is_some() {
            self.capture = None; // no pitch frames, no pitch log
            self.driver = None;
        }
    }

    /// Per frame: the run is over once the clock passed the cue track.
    fn poll_calibration(&mut self, song_s: f64) {
        if self.calib.is_some() && song_s >= calibration::end_s() {
            self.pump_calibration(song_s);
            let run = self.calib.as_ref().and_then(|c| c.onsets.as_ref());
            let phase = calibration::evaluate(run.map(Onsets::times_s).unwrap_or_default());
            self.stop_calibration();
            self.app.calibration_finished(phase);
        }
    }

    /// Render thread: feed the captured samples of a calibration run to the onset detector.
    fn pump_calibration(&mut self, song_s: f64) {
        let (Some(run), Some(c)) = (self.calib.as_mut(), self.capture.as_mut()) else { return };
        match &mut c.input {
            Input::Replay(r) => {
                let o = run.onsets.get_or_insert_with(|| Onsets::new(r.rate, 0.0));
                o.push(r.due(song_s));
            }
            #[cfg(feature = "device")]
            Input::Device { input, tail, .. } => {
                if run.onsets.is_none() {
                    if let (Some(co), Some(oo)) = (input.shared.origin_ns(), self.clock.origin_ns()) {
                        run.onsets = Some(Onsets::new(input.shared.rate, (co as f64 - oo as f64) / 1e9));
                    }
                }
                if let Some(o) = run.onsets.as_mut() {
                    let mut buf = Vec::new();
                    o.skip(input.shared.ring.drain(tail, &mut buf));
                    o.push(&buf);
                }
            }
        }
    }

    /// Duplex: the capture starts with the output.
    fn start_capture(&mut self) {
        self.latest_pitch = None;
        self.performance.clear();
        self.live_score = LiveScore::default();
        // a song sung by two players at once; the start screen and the calibration hear one
        self.duet = self.app.setup.duet() && self.start_ns.is_none() && self.calib.is_none() && self.song.is_some();
        self.latest_pitch2 = None;
        self.performance2.clear();
        self.live_score2 = LiveScore::default();
        #[cfg(feature = "device")]
        {
            self.stamps_replaced = 0;
        }
        self.diag = Diag::default();
        self.recorder = None;
        self.start_capture_keeping(None, None);
    }

    /// `live`, `live2`: the frames of a replaced capture, continued by the new one.
    fn start_capture_keeping(&mut self, live: Option<Live>, live2: Option<Live>) {
        let Some(opened) = self.open_input() else { return };
        match opened {
            Ok((input, injected)) => {
                let (rate, source) = match &input {
                    Input::Replay(r) => (r.rate, format!("WAV {} Hz", r.rate)),
                    #[cfg(feature = "device")]
                    Input::Device { input, .. } => {
                        let rate = input.shared.rate;
                        let split = if input.split { " split" } else { "" };
                        (rate, format!("{:?} {rate} Hz {} ch {}{split}", input.device, input.channels, input.format))
                    }
                };
                self.diag.rate = rate;
                self.diag.sources.push(source);
                #[cfg(feature = "device")]
                if let Input::Device { input, .. } = &input {
                    self.voice_ctl.set_mic(Some(Arc::clone(&input.shared)));
                    self.duet &= input.split;
                }
                let replay2 = self.mic2.as_ref().filter(|_| self.duet && matches!(input, Input::Replay(_))).map(|p| Replay::new(p));
                self.capture = Some(Capture {
                    replay2,
                    input,
                    takeover: live.is_some(),
                    live,
                    live2,
                    gates: Default::default(),
                    injected,
                    xruns_logged: 0,
                    #[cfg(feature = "device")]
                    paused_ns: 0,
                })
            }
            Err(e) => {
                // what was sung before the microphone vanished still counts
                if let Some(mut l) = live {
                    self.keep_frames(&mut l);
                }
                if let Some(mut l) = live2 {
                    self.performance2 = l.finish();
                }
                self.diag.sources.push(format!("failed to open: {e}"));
                godot_warn!("usn: microphone start failed: {e}")
            }
        }
    }

    /// Render thread: move captured samples through the pitch detector. Frames are stamped in
    /// song time; onsets and capture xruns go to the event log, all frames to the pitch log.
    fn pump_capture(&mut self, song_s: f64) {
        if self.calib.is_some() {
            return self.pump_calibration(song_s);
        }
        let Some(c) = self.capture.as_mut() else { return };
        // sound heard late (Bluetooth codec delay, #767) is sung late: the manual output offset
        // shifts scoring time like it shifts the display
        let lat = self.mic_latency_s + f64::from(self.app.output_offset_ms) / 1000.0;
        let duet = self.duet;
        // the song as the speakers play it now: what of it reaches the microphone scores nothing
        let vocals_gain = f32::from(self.app.song_vocals) / 100.0 * usn_core::voice::mix_at(self.voice_ctl.step()).0;
        let song = self.song.as_ref().filter(|_| self.start_ns.is_none()).map(|l| Mix { vocals_gain, ..l.audio.clone() });
        let judge = |live: Option<&mut Live>| {
            if let (Some(l), Some(mix)) = (live, song.as_ref()) {
                l.against(Some(usn_core::bleed::Judge::new(mix.clone())));
            }
        };
        // two singers: the automatic gate would let in the other one's voice, so it stays at step 5
        let level_step = match self.app.mic_sensitivity {
            usn_core::capture::SENSITIVITY_AUTO if duet => 5,
            step => step,
        };
        for g in &mut c.gates {
            g.set_level(level_step);
        }
        let mut new: Vec<Frame> = Vec::new();
        let mut new2: Vec<Frame> = Vec::new();
        let mut xruns = 0;
        let mut level = 0.0;
        let start = self.start_ns.is_some();
        match &mut c.input {
            Input::Replay(r) => {
                if c.live.is_none() {
                    c.live = Live::new(r.rate, 0.0, lat).ok();
                    judge(c.live.as_mut());
                    if duet {
                        c.live2 = Live::new(r.rate, 0.0, lat).ok();
                        judge(c.live2.as_mut());
                    }
                    if self.record_wav.is_some() && !start {
                        self.recorder = Some(usn_core::record::Recorder::new(r.rate, 0.0));
                    }
                }
                if std::mem::take(&mut c.takeover) && song_s < f64::MAX {
                    r.due(song_s); // the new microphone hears from now on
                    if c.live.as_mut().is_some_and(|l| l.switch(r.rate, song_s, lat).is_err()) {
                        godot_warn!("usn: microphone rate unsupported");
                    }
                    if let Some(l2) = c.live2.as_mut() {
                        let _ = l2.switch(r.rate, song_s, lat);
                    }
                }
                if let Some(l) = c.live.as_mut() {
                    let rate = r.rate;
                    let due = r.due(song_s);
                    level = rms(due);
                    if let Some(rec) = self.recorder.as_mut() {
                        rec.push(due);
                    }
                    self.diag.samples += due.len() as u64;
                    let mut gated = due.to_vec();
                    l.hear(due, vocals_gain);
                    c.gates[0].apply(rate, &mut gated);
                    new.extend_from_slice(l.push(&gated));
                    // a WAV microphone has one lane: the second singer hears the same, unless a
                    // test gives the second singer a WAV of their own
                    if let Some(l2) = c.live2.as_mut() {
                        let due2 = match c.replay2.as_mut() {
                            Some(r2) => r2.due(song_s).to_vec(),
                            None => due.to_vec(),
                        };
                        let mut gated = due2.clone();
                        l2.hear(&due2, vocals_gain);
                        c.gates[1].apply(rate, &mut gated);
                        new2.extend_from_slice(l2.push(&gated));
                    }
                }
            }
            #[cfg(feature = "device")]
            Input::Device { input, tail, tail2, stamp_tail, stamps, stamps_lost } => {
                if self.capture_log.is_some() && !start {
                    *stamps_lost += input.shared.stamps.drain(stamp_tail, stamps);
                }
                if c.takeover {
                    if let (Some(co), Some(oo)) = (input.shared.origin_ns(), self.clock.origin_ns()) {
                        let paused = self.clock.paused_ns();
                        let origin = (co as f64 - oo as f64 - paused as f64) / 1e9;
                        let stalled_at = (!start && self.clock.stalled()).then_some(song_s);
                        if c.live.as_mut().is_some_and(|l| l.take_over(input.shared.rate, origin, lat, stalled_at).is_err()) {
                            godot_warn!("usn: microphone rate unsupported");
                        }
                        if let Some(l2) = c.live2.as_mut() {
                            let _ = l2.take_over(input.shared.rate, origin, lat, stalled_at);
                        }
                        (c.takeover, c.paused_ns) = (false, paused);
                    } else {
                        return; // no samples yet
                    }
                }
                if c.live.is_none() {
                    let oo = if start { Some(0) } else { self.clock.origin_ns() };
                    if let (Some(co), Some(oo)) = (input.shared.origin_ns(), oo) {
                        let origin = if start { 0.0 } else { (co as f64 - oo as f64) / 1e9 };
                        c.live = Live::new(input.shared.rate, origin, lat).ok();
                        judge(c.live.as_mut());
                        if duet {
                            c.live2 = Live::new(input.shared.rate, origin, lat).ok();
                            judge(c.live2.as_mut());
                        }
                        if self.record_wav.is_some() && !start {
                            self.recorder = Some(usn_core::record::Recorder::new(input.shared.rate, origin));
                        }
                    }
                }
                // the second singer's lane: the same timeline steps as the first one
                if let Some(l2) = c.live2.as_mut().filter(|_| c.live.is_some()) {
                    let mut buf = Vec::new();
                    let lost = input.shared.ring2.drain(tail2, &mut buf);
                    if lost > 0 {
                        new2.extend_from_slice(l2.gap(lost));
                    }
                    if !start && self.clock.stalled() {
                        l2.discard(buf.len() as u64);
                    } else {
                        let paused = self.clock.paused_ns();
                        if !start && paused > c.paused_ns {
                            new2.extend_from_slice(l2.resume((paused - c.paused_ns) as f64 / 1e9));
                        }
                        l2.hear(&buf, vocals_gain);
                        c.gates[1].apply(input.shared.rate, &mut buf);
                        new2.extend_from_slice(l2.push(&buf));
                    }
                }
                if let Some(l) = c.live.as_mut() {
                    let mut buf = Vec::new();
                    let lost = input.shared.ring.drain(tail, &mut buf);
                    if lost > 0 {
                        if let Some(rec) = self.recorder.as_mut() {
                            rec.flag("overrun");
                        }
                        input.shared.report_xrun();
                        new.extend_from_slice(l.gap(lost));
                    }
                    level = rms(&buf);
                    self.diag.samples += buf.len() as u64;
                    self.diag.lost += lost;
                    if !start && self.clock.stalled() {
                        l.discard(buf.len() as u64);
                        if let Some(rec) = self.recorder.as_mut() {
                            rec.flag("stalled");
                        }
                        self.diag.discarded += buf.len() as u64;
                    } else {
                        let paused = self.clock.paused_ns();
                        if !start && paused > c.paused_ns {
                            if let Some(rec) = self.recorder.as_mut() {
                                rec.flag("paused");
                            }
                            new.extend_from_slice(l.resume((paused - c.paused_ns) as f64 / 1e9));
                            c.paused_ns = paused;
                        }
                        if let Some(rec) = self.recorder.as_mut() {
                            rec.push(&buf);
                        }
                        l.hear(&buf, vocals_gain);
                        c.gates[0].apply(input.shared.rate, &mut buf);
                        new.extend_from_slice(l.push(&buf));
                    }
                }
                xruns = input.shared.xruns();
            }
        }
        // shown pitch: what is already known to be speaker sound is not drawn either
        let shown = |live: Option<&Live>, f: &Frame| match live.is_some_and(|l| l.is_bleed(f)) {
            true => Frame { voiced: false, f0_hz: None, onset: false, ..*f },
            false => *f,
        };
        let latest = new.last().map(|f| shown(c.live.as_ref(), f));
        let latest2 = new2.last().map(|f| shown(c.live2.as_ref(), f));
        let pending = xruns.saturating_sub(c.xruns_logged);
        self.diag.xruns += pending;
        self.diag.peak = self.diag.peak.max(level);
        c.xruns_logged = xruns;
        let settled = c.settled();
        self.flush_t_play();
        for _ in 0..pending {
            self.log.emit(monotonic_ms(), &Event::Xrun { source: Source::Capture });
        }
        // after the xruns of its opening are logged, so that they stay before `t_play`
        if settled && self.clock.awaits_input() {
            self.clock.input_ready();
        }
        for f in &new {
            if f.onset {
                self.log.emit(monotonic_ms(), &Event::OnsetDetected { pos_ms: (f.t_s * 1000.0).round().max(0.0) as u64 });
            }
        }
        self.level = level;
        if let Some(f) = latest {
            self.latest_pitch = Some(f);
        }
        if let Some(f) = latest2 {
            self.latest_pitch2 = Some(f);
        }
        if start && new.iter().any(|f| f.voiced) {
            let fx = self.app.voiced();
            self.run_effects(fx);
        }
    }

    /// Live score: the rules over the frames captured so far, at most every `LIVE_SCORE_NS` while
    /// the song runs. The final score of the result screen is the same computation over all frames.
    fn update_live_points(&mut self, now_ns: u64) {
        for e in [self.live_score.poll(), self.live_score2.poll()].into_iter().filter_map(Result::err) {
            godot_error!("usn: live score: {e}");
        }
        if self.live_score.busy() || self.live_score2.busy()
            || !self.app.playing() || self.start_ns.is_some() || now_ns.saturating_sub(self.live_points_ns) < LIVE_SCORE_NS {
            return;
        }
        let (Some(song), Some(live)) = (self.song.as_ref(), self.capture.as_ref().and_then(|c| c.live.as_ref())) else { return };
        self.live_points_ns = now_ns;
        let frames = live.scored();
        let live2 = self.capture.as_ref().and_then(|c| c.live2.as_ref()).map(Live::scored);
        let (f0, f1) = self.side_frames(frames, live2);
        song.song.score_live_difficulty(&mut self.live_score, &f0, if self.app.setup.roster.open_mic { self.app.difficulty } else { self.app.setup.difficulties[self.app.setup.turn] });
        if let Some(f1) = f1 {
            song.song.score_live_difficulty(&mut self.live_score2, &f1, self.app.setup.difficulties[self.app.setup.partner().unwrap_or(self.app.setup.turn)]);
        }
    }

    /// The frames each side of the round is scored on: the first side's microphone channel, the second
    /// side's (none without a second channel). A Staffel scores each side on its own parts only, and
    /// on one microphone channel the second side takes its parts from the first one's frames (#832).
    fn side_frames(&self, first: Vec<Frame>, second: Option<Vec<Frame>>) -> (Vec<Frame>, Option<Vec<Frame>>) {
        let staffel = self.round_plan.as_ref().filter(|p| p.kind == usn_core::party::RoundType::Staffel);
        let Some(plan) = staffel else { return (first, second) };
        let second = usn_core::rounds::mask(second.as_ref().unwrap_or(&first), &plan.parts, 1);
        (usn_core::rounds::mask(&first, &plan.parts, 0), Some(second))
    }

    /// A Staffel is on: two sides score, whether the microphone is split or not.
    fn staffel(&self) -> bool {
        self.round_plan.as_ref().is_some_and(|p| p.kind == usn_core::party::RoundType::Staffel)
    }

    /// Start screen: capture the microphone for the wave line and the first sung note.
    fn start_idle_capture(&mut self) {
        self.start_ns = Some(monotonic_ns());
        self.start_capture();
        if self.capture.is_none() {
            self.start_ns = None;
        }
    }

    /// Stop the capture and write the frame log (`--usn-pitch-log`).
    fn stop_capture(&mut self) {
        if self.start_ns.take().is_some() {
            self.capture = None; // the start screen's capture writes no frame log
            self.level = 0.0;
            return;
        }
        // replay mode logs the whole WAV, so the log does not depend on when the song stopped
        let replay = matches!(self.capture.as_ref().map(|c| &c.input), Some(Input::Replay(_)));
        let song_s = if replay { f64::MAX } else { self.song_s() };
        self.pump_capture(song_s);
        let Some(c) = self.capture.take() else { return };
        self.write_take();
        #[cfg(feature = "device")]
        if let (Some(path), Input::Device { input, stamps, stamps_lost, .. }) = (self.capture_log.as_ref(), &c.input) {
            let text = usn_core::capture::capture_log(input.shared.rate, stamps, *stamps_lost + self.stamps_replaced);
            if let Err(e) = std::fs::write(path, text) {
                godot_error!("usn: cannot write capture log {}: {e}", path.display());
            }
        }
        if let Some(mut l) = c.live {
            self.keep_frames(&mut l);
        }
        if let Some(mut l) = c.live2 {
            self.performance2 = l.finish();
        }
    }

    /// `--usn-record-wav`: the take of the capture that just ended, with its `.json` sidecar.
    fn write_take(&mut self) {
        let (Some(rec), Some(path)) = (self.recorder.take(), self.record_wav.as_ref()) else { return };
        let (wav, doc) = rec.finish();
        let side = PathBuf::from(format!("{}.json", path.display()));
        // the sidecar goes last: its presence says the WAV is complete
        let out = std::fs::write(path, wav).and_then(|()| std::fs::write(&side, format!("{doc}\n")));
        if let Err(e) = out {
            godot_error!("usn: cannot write take {}: {e}", path.display());
        }
    }

    /// The frames of an ended capture: the performance to score and the frame log.
    fn keep_frames(&mut self, live: &mut Live) {
        self.performance = live.finish();
        let Some(path) = self.pitch_log.as_ref() else { return };
        if let Err(e) = std::fs::write(path, format!("{}\n", live.scored_log_json())) {
            godot_error!("usn: cannot write pitch log {}: {e}", path.display());
        }
    }

    #[cfg(feature = "device")]
    fn start_device(clock: &Arc<AudioClock>, mix: Option<Mix>, pick: &Pick, voice: Vec<usn_core::voice::Voice>) -> Result<Driver, String> {
        audio::start_device_voice(Arc::clone(clock), mix, pick, voice)
    }

    #[cfg(not(feature = "device"))]
    fn start_device(_: &Arc<AudioClock>, _: Option<Mix>, _: &Pick, _: Vec<usn_core::voice::Voice>) -> Result<Driver, String> {
        Err("built without feature device".into())
    }

    fn wheel_at(name: &str, choice: i64, max: i64) -> usn_core::highscore::Wheel {
        usn_core::highscore::Wheel::at(name, usize::try_from(choice).unwrap_or(0), usize::try_from(max).unwrap_or(0))
    }

    fn apply(&mut self, cmd: Command) -> Value {
        if let (Command::Start, Some(code)) = (&cmd, &self.song_error) {
            return json!({"ok": false, "error": code});
        }
        if matches!(cmd, Command::Start) && self.app.screen == Screen::Play && !self.app.session.is_some_and(|s| !s.ended()) {
            if let Some(voices) = self.song.as_ref().filter(|l| l.song.voice_count > 1).map(|l| l.song.choices) {
                if voices == [false, false] {
                    return json!({"ok": false, "error": "voice-unsupported"});
                }
                let fx = self.app.prompt_voice(voices);
                self.run_effects(fx);
                return json!({"ok": true});
            }
        }
        let (reply, fx) = self.app.dispatch(cmd);
        self.run_effects(fx);
        match reply {
            Reply::Ok => json!({"ok": true}),
            Reply::Err(code) => json!({"ok": false, "error": code}),
            Reply::State => json!({"ok": true, "state": self.state()}),
            Reply::Data(result) => json!({"ok": true, "result": result}),
        }
    }

    fn run_effects(&mut self, fx: Vec<Effect>) {
        for e in fx {
            match e {
                Effect::ScreenChanged(s) => {
                    if s != Screen::Start && self.start_ns.is_some() {
                        self.stop_capture();
                    }
                    if s == Screen::Settings {
                        let key = self.selected_mic_key();
                        self.use_mic_key(key);
                    }
                    self.emit(Event::Readiness { state: format!("screen.{}", s.id()) })
                }
                Effect::SetPlayers => {
                    if let Some(p) = self.prefs.as_mut() {
                        p.set_players(&self.app.setup.roster);
                        p.set_party(&self.app.party_store());
                    }
                }
                Effect::SetParty => {
                    if let Some(p) = self.prefs.as_mut() {
                        p.set_party(&self.app.party_store());
                    }
                }
                Effect::SetDevice(kind) => {
                    if let Some(p) = self.prefs.as_mut() {
                        p.set_device(kind, self.app.devices.chosen(kind));
                    }
                    if kind == Kind::Input {
                        let key = self.selected_mic_key();
                        self.use_mic_key(key);
                        if self.start_ns.is_some() {
                            self.stop_capture();
                            self.start_idle_capture();
                        }
                    }
                }
                Effect::SongSelected { song, rep } => {
                    let id = self.song.as_ref().map_or(song, |l| l.id.as_str());
                    self.emit(Event::TSel { song: id.into(), rep })
                }
                Effect::SongPicked { id, rep } => {
                    self.emit(Event::TSel { song: id.clone(), rep });
                    self.load_chosen(id);
                }
                Effect::SongLeft => {
                    self.song = None;
                    self.round_plan = None;
                    self.playback = None;
                }
                Effect::VoiceChosen(voice) => {
                    if let Some(song) = self.song.as_mut() {
                        if let Err(code) = song.song.select_voice(voice) { godot_error!("usn: voice {code}"); }
                    }
                }
                Effect::StartAudio => self.start_audio(),
                Effect::PauseAudio => {
                    // what was captured up to here still counts
                    self.pump_capture(self.song_s());
                    self.clock.set_paused(true);
                    self.latest_pitch = None;
                    self.latest_pitch2 = None;
                    self.level = 0.0;
                    self.emit(Event::Readiness { state: "session.pause".into() });
                }
                Effect::ResumeAudio => {
                    self.clock.set_paused(false);
                    self.emit(Event::Readiness { state: "session.resume".into() });
                }
                Effect::RestartAudio => {
                    // a fresh clock, playback state and capture; the discarded run leaves no log
                    self.capture = None;
                    self.driver = None;
                    self.emit(Event::Readiness { state: "session.restart".into() });
                    self.start_audio();
                }
                Effect::StopAudio => {
                    self.stop_capture();
                    self.live_score = LiveScore::default();
                    self.live_score2 = LiveScore::default();
                    self.driver = None;
                    self.t_play_pending.set(false);
                    self.write_trace();
                }
                Effect::SetLocale(l) => {
                    if let Some(p) = self.prefs.as_mut() {
                        p.set_locale(l);
                    }
                    self.effects.push_back(format!("locale:{l}"));
                }
                Effect::SetDifficulty(d) => {
                    if let Some(p) = self.prefs.as_mut() {
                        p.set_difficulty(d);
                    }
                }
                Effect::SetSongWishes(on) => {
                    if let Some(p) = self.prefs.as_mut() {
                        p.set_song_wishes(on);
                    }
                }
                Effect::SetWriteSongFiles(on) => {
                    if let Some(p) = self.prefs.as_mut() {
                        p.set_write_song_files(on);
                    }
                    self.app.songs.set_write_song_files(on);
                }
                Effect::SetOnlineLyrics(on) => {
                    if let Some(p) = self.prefs.as_mut() {
                        p.set_online_lyrics(on);
                    }
                    self.app.songs.set_online_lyrics(on);
                }
                Effect::SetStorageBudget(b) => {
                    if let Some(p) = self.prefs.as_mut() {
                        p.set_storage_budget(b);
                    }
                    self.app.songs.set_storage_budget(b);
                }
                Effect::SetSongVocals(v) => {
                    if let Some(p) = self.prefs.as_mut() {
                        p.set_song_vocals(v);
                    }
                }
                Effect::SetMicSensitivity(v) => {
                    if let Some(p) = self.prefs.as_mut() {
                        p.set_mic_sensitivity(v);
                    }
                }
                Effect::SetMicChannels(map) => {
                    if let Some(p) = self.prefs.as_mut() {
                        p.set_mic_channels(map);
                    }
                }
                Effect::SetVoiceLevel(v) => {
                    if let Some(p) = self.prefs.as_mut() {
                        p.set_voice_level(v);
                    }
                }
                Effect::SetVoicePreset(v) => {
                    if let Some(p) = self.prefs.as_mut() {
                        p.set_voice_preset(v);
                    }
                }
                Effect::SetOutputOffset(v) => {
                    if let Some(p) = self.prefs.as_mut() {
                        p.set_output_offset_ms(v);
                    }
                }
                Effect::SetPreviewVolume(v) => {
                    if let Some(p) = self.prefs.as_mut() {
                        p.set_preview_volume(v);
                    }
                }
                Effect::SetFolder(f) => {
                    if let Some(p) = self.prefs.as_mut() {
                        p.set_folder(&f);
                    }
                }
                Effect::SetDisplay(d) => {
                    if let Some(p) = self.prefs.as_mut() {
                        p.set_display(d);
                    }
                    self.effects.push_back("display".into());
                }
                Effect::StartCalibration => self.start_calibration(),
                Effect::StopCalibration => self.stop_calibration(),
                Effect::SetOffset(ms) => {
                    self.mic_latency_s = ms / 1000.0;
                    if let (Some(p), Some(label)) = (self.prefs.as_mut(), self.mic_key.clone()) {
                        p.set_offset_ms(&label, ms);
                    }
                }
                Effect::PickFolder => self.effects.push_back("pick-folder".into()),
                Effect::OpenUsdbAccount => self.effects.push_back("usdb-account".into()),
                Effect::Quit => self.effects.push_back("quit".into()),
            }
        }
        self.flush_prefs_events();
        self.flush_highscore_events();
        self.flush_collection_events();
    }

    /// Collection store problems become readiness events (`collections.*`).
    fn flush_collection_events(&mut self) {
        let mut events = self.app.collections.as_mut().map(|c| std::mem::take(&mut c.events)).unwrap_or_default();
        events.extend(self.app.keys.as_mut().map(|k| std::mem::take(&mut k.events)).unwrap_or_default());
        for state in events {
            self.emit(Event::Readiness { state });
        }
    }

    /// Highscore store problems become readiness events (`highscores.*`).
    fn flush_highscore_events(&mut self) {
        let events = self.app.highscores.as_mut().map(|h| std::mem::take(&mut h.events)).unwrap_or_default();
        for state in events {
            self.emit(Event::Readiness { state });
        }
    }

    /// Top list and name entry of the loaded song.
    fn highscores_value(&self) -> Option<Value> {
        Some(self.app.highscores.as_ref()?.view(&self.song.as_ref()?.song.key))
    }

    /// Read the song chosen in the list on a worker thread (the frame loop never waits for the
    /// disk, the audio callback never does I/O); `tick` takes the result.
    fn load_chosen(&mut self, id: String) {
        let (Some(root), Some(c)) = (self.app.folder.as_deref(), self.app.chosen.as_ref()) else { return };
        let dir = std::path::Path::new(root).join(&c.path);
        let prepared = c.txt.clone();
        let contour = c.contour.clone();
        // the key the song is sung in (#862): its notes, contour and audio move by it
        let semitones = self.app.song_key(&c.path);
        // an unprepared song sung along: its own audio and the lyric lines it has, no notes
        let sing_along = c.sing_along.then(|| {
            let e = self.app.songs.find(&c.path);
            (dir.clone(), e.map(|e| e.title.clone()).unwrap_or_default(), e.map(|e| e.artist.clone()).unwrap_or_default())
        });
        // online lyrics allowed (answered yes): the light lookup runs while the player confirms (#829)
        let lookup = Some(self.worker.clone()).filter(|w| self.app.online_lyrics && self.app.online_lyrics_asked && !w.is_empty());
        // a song without stems starts at once from its audio; the stems come later (#859)
        let store = self.app.songs.store().map(std::path::Path::to_path_buf);
        self.recent.retain(|p| *p != c.path);
        self.recent.insert(0, c.path.clone());
        // a Medley round: the excerpts of this song and of the others, joined into one song (#832)
        let medley: Option<Vec<PathBuf>> = (self.app.party_round() == Some(usn_core::party::RoundType::Medley)).then(|| {
            std::iter::once(&c.path).chain(self.app.medley_extra.iter().map(|e| &e.path)).map(|p| std::path::Path::new(root).join(p)).collect()
        });
        let (tx, rx) = channel();
        std::thread::spawn(move || {
            if let Some(dirs) = medley {
                let _ = tx.send(Self::load_medley(id, &dirs));
                return;
            }
            if let Some((audio_path, title, artist)) = sing_along {
                let loaded = usn_core::singalong::load(&audio_path, &title, &artist, RATE, lookup.as_deref()).map(|(song, audio, stem_fallback)| {
                    // a video of the file, or beside it, plays behind the lyrics as for any song (#821)
                    let video = usn_core::preview::video_of(audio_path.parent(), None, &audio_path);
                    Loaded { id, song, audio, stem_fallback, video, segments: Vec::new() }
                });
                let _ = tx.send(loaded.and_then(|l| Self::in_key(l, semitones)));
                return;
            }
            // a prepared song: its .txt from the store, the audio file from the library (ADR-0032)
            let loaded = match prepared {
                Some(txt) => Self::load_song(&txt.to_string_lossy(), Some(&dir.to_string_lossy()), contour.as_deref(), None),
                None => usn_core::songlist::txt_in(&dir)
                    .ok_or_else(|| "song-unreadable".to_string())
                    .and_then(|txt| Self::load_song(&txt.to_string_lossy(), None, contour.as_deref(), store.as_deref())),
            }
            .map(|l| Loaded { id, ..l })
            .and_then(|l| Self::in_key(l, semitones));
            let _ = tx.send(loaded);
        });
        self.loading = Some(rx);
    }

    /// The loaded song in the key `semitones` away from the original (#862): notes and contour
    /// move in the model, the audio is shifted once here, so the output callback plays it as it
    /// plays any song. Key 0 changes nothing: the original samples and model.
    fn in_key(mut l: Loaded, semitones: i8) -> Result<Loaded, String> {
        if semitones != 0 {
            l.song.transpose(semitones)?;
            l.audio = usn_core::shift::shift_mix(&l.audio, semitones);
        }
        Ok(l)
    }

    /// The Medley of the songs in `dirs` (song folders): one excerpt of each, decoded and joined one
    /// after the other. A song that cannot be read or has no excerpt is left out.
    fn load_medley(id: String, dirs: &[PathBuf]) -> Result<Loaded, String> {
        let mut builder = usn_core::rounds::MedleyBuilder::default();
        for dir in dirs {
            let Some(txt) = usn_core::songlist::txt_in(dir) else { continue };
            let Ok(bytes) = std::fs::read(&txt) else { continue };
            let Ok(loaded) = Self::load_song(&txt.to_string_lossy(), None, None, None) else { continue };
            builder.add(&bytes, &loaded.audio);
        }
        let medley = builder.finish()?;
        Ok(Loaded { id, song: medley.song, audio: medley.audio, stem_fallback: None, video: None, segments: medley.segments })
    }

    /// A finished load of the chosen song: play it, or stay on the list with the error code.
    fn poll_loading(&mut self) {
        let Some(res) = self.loading.as_ref().and_then(|rx| rx.try_recv().ok()) else { return };
        self.loading = None;
        match res {
            Ok(l) if self.app.loading => {
                let voices = (l.song.voice_count > 1).then_some(l.song.choices);
                self.round_plan = self.app.party_round().map(|kind| RoundPlan {
                    kind,
                    parts: if matches!(kind, usn_core::party::RoundType::Staffel | usn_core::party::RoundType::Blind) {
                        usn_core::rounds::split_parts(&l.song.lines, &l.song.line_ends)
                    } else {
                        Vec::new()
                    },
                    segments: l.segments.clone(),
                });
                self.song = Some(l);
                self.song_error = None;
                let fx = self.app.song_loaded_with_voices(voices);
                if self.app.load_error.is_some() || self.app.screen == Screen::Result {
                    self.song = None;
                }
                self.run_effects(fx);
            }
            Ok(_) => {} // aborted while loading
            Err(code) => {
                godot_warn!("usn: song {code}");
                self.app.load_failed(&code);
                self.emit(Event::Readiness { state: "songs.load-failed".into() });
            }
        }
    }

    /// Preference problems become readiness events (`prefs.*`); nothing else leaves the module.
    fn flush_prefs_events(&mut self) {
        let events = self.prefs.as_mut().map(|p| std::mem::take(&mut p.events)).unwrap_or_default();
        for state in events {
            self.emit(Event::Readiness { state });
        }
    }

    fn write_trace(&self) {
        let (Some(path), Some(text)) = (&self.trace_path, self.playback.as_ref().and_then(Playback::trace)) else { return };
        if let Err(e) = std::fs::write(path, text) {
            godot_error!("usn: cannot write presentation trace {}: {e}", path.display());
        }
    }

    /// Read a song: classic .txt -> song model, then its audio into memory at the clock rate.
    /// `contour`: the reference contour of a song the game prepared (the origin selects the scoring
    /// mode, ADR-0034); the store entry's own `song.txt` finds its contour itself. `stems_store`: a song
    /// without its own stems takes the ones stored there, else plays from its audio file at once (#859);
    /// it never waits for a separation.
    fn load_song(txt: &str, audio: Option<&str>, contour: Option<&std::path::Path>, stems_store: Option<&std::path::Path>) -> Result<Loaded, String> {
        let bytes = std::fs::read(txt).map_err(|_| "song-unreadable".to_string())?;
        let mut song = Song::from_txt(&bytes)?;
        // the origin of the song selects the scoring mode: a prepared store entry is scored by its contour
        if let Some(contour) = contour.map(std::path::Path::to_path_buf).or_else(|| usn_core::prepare::stored_contour(std::path::Path::new(txt))) {
            let text = std::fs::read_to_string(contour).map_err(|_| "song-unreadable".to_string())?;
            song.set_contour(&text)?;
        }
        let audio_path = audio.map(PathBuf::from).unwrap_or_else(|| {
            std::path::Path::new(txt).parent().unwrap_or(std::path::Path::new(".")).join(&song.audio)
        });
        // stems lie beside the `.txt` (store or song folder)
        let mut stems = song.stems.clone().map(|s| s.map(|s| std::path::Path::new(txt).parent().unwrap_or(std::path::Path::new(".")).join(s)));
        if audio.is_none() {
            stems = usn_core::stems::available(stems, &audio_path, stems_store);
        }
        let (audio, stem_fallback) = decode::load_song(&audio_path, stems.each_ref().map(Option::as_deref), RATE)?;
        // path-independent id without title or file name (event log carries no free text)
        let h = bytes.iter().fold(0xcbf29ce484222325u64, |h, b| (h ^ u64::from(*b)).wrapping_mul(0x100000001b3));
        let video = usn_core::preview::video_of(std::path::Path::new(txt).parent(), Some(&song), &audio_path);
        Ok(Loaded { id: format!("song-{h:016x}"), song, audio, stem_fallback, video, segments: Vec::new() })
    }

    /// Worker command of song preparation: `USN_PREP_CMD` (split at spaces), else the launcher
    /// `bin/usn-prep` that build.sh installs into the Godot project (path from the scene). Models
    /// come from `USN_MODEL_DIR`, else `<data dir>/models`.
    fn worker_cmd(launcher: Option<&str>) -> Option<Vec<String>> {
        let cmd: Vec<String> = match std::env::var("USN_PREP_CMD") {
            Ok(c) => c.split_whitespace().map(String::from).collect(),
            Err(_) => vec![launcher.filter(|l| std::path::Path::new(l).is_file())?.to_string()],
        };
        (!cmd.is_empty()).then_some(cmd)
    }

    /// Command of the song wishes helper `usn-wishd` (#833): `USN_WISH_CMD` (split at spaces), else the
    /// program the scene found beside the game; `USN_WISH_BIND` and `USN_WISH_PORT` (test hooks)
    /// pass the address and port to it.
    fn wish_cmd(helper: Option<&str>) -> Option<Vec<String>> {
        let mut cmd: Vec<String> = match std::env::var("USN_WISH_CMD") {
            Ok(c) => c.split_whitespace().map(String::from).collect(),
            Err(_) => vec![helper.filter(|h| std::path::Path::new(h).is_file())?.to_string()],
        };
        if cmd.is_empty() {
            return None;
        }
        for (var, flag) in [("USN_WISH_BIND", "--bind"), ("USN_WISH_PORT", "--port")] {
            if let Ok(v) = std::env::var(var) {
                cmd.extend([flag.to_string(), v]);
            }
        }
        Some(cmd)
    }

    /// [`Self::worker_cmd`] with the model folder.
    fn prep_cmd(models: &std::path::Path, launcher: Option<&str>) -> Option<Vec<String>> {
        let mut cmd = Self::worker_cmd(launcher)?;
        cmd.extend(["--model-dir".to_string(), models.to_string_lossy().into_owned()]);
        Some(cmd)
    }

    /// The song list state for the presentation layer.
    fn songs_value(&self) -> Value {
        let mut v = self.app.songs.to_json(self.app.chosen.as_ref());
        v["key_pick"] = self.app.key_pick_json();
        if let Some(rows) = v["rows"].as_array_mut() {
            for r in rows {
                let key = r["path"].as_str().map_or(0, |p| self.app.song_key(p));
                r["key"] = json!(key);
            }
        }
        // record and last sung of the focused song: its file is read on the first look only
        if let Some(row) = v["rows"].as_array_mut().and_then(|rows| rows.iter_mut().find(|r| r["focus"] == true)) {
            if let Some(path) = row["path"].as_str().map(str::to_string) {
                row["facts"] = self.app.song_facts(&path);
            }
        }
        v
    }

    /// Background stems (#859): while nothing plays or loads and no preparation runs, make the stems
    /// of classic songs without them, one worker at a time; a starting song ends the worker.
    fn pump_stems(&mut self) {
        if std::mem::take(&mut self.app.stems_retry) {
            self.background.retry();
        }
        self.app.stems = self.background.census();
        let focused = self.app.songs.focused_path().map(String::from);
        match (&self.focus_seen, &focused) {
            (Some((p, _)), Some(f)) if p == f => {}
            (_, Some(f)) => self.focus_seen = Some((f.clone(), std::time::Instant::now())),
            _ => self.focus_seen = None,
        }
        let idle = self.app.screen != Screen::Play && !self.app.loading && self.loading.is_none() && !self.app.songs.preparing();
        let sep = self.app.songs.separator();
        if sep.is_none() && !self.background.running() {
            return;
        }
        let Some(root) = self.app.folder.clone() else { return };
        let dwelt = self.focus_seen.as_ref().filter(|(_, t)| t.elapsed() >= usn_core::stems::FOCUS_DWELL).map(|(p, _)| p.clone());
        let (songs, recent, evening) = (&self.app.songs, &self.recent, self.app.evening_ids());
        let made = self.background.poll(idle, sep.as_ref(), || {
            let folders = songs.classic_folders(std::path::Path::new(&root));
            let all: Vec<String> = folders.iter().map(|(p, _)| p.clone()).collect();
            let by: std::collections::HashMap<_, _> = folders.into_iter().collect();
            let (order, wanted) = usn_core::stems::ordered(&evening, dwelt.as_deref(), recent, &all);
            // the wanted songs lead the list: a full store only gets their stems (#863)
            let wanted = order[..wanted].iter().filter(|p| by.contains_key(*p)).count();
            (order.into_iter().filter_map(|p| by.get(&p).cloned().map(|d| (p, d))).collect(), wanted)
        });
        // the stems of a song were made: the store budget holds again before the next one is made
        if let Some(path) = made {
            self.background.full = self.app.stems_made(&path);
        }
    }

    /// The song on the play screen is sung without preparation: how many lyric lines it has and
    /// where their times come from; null for a normal song.
    fn sing_along_value(&self) -> Value {
        match self.song.as_ref().and_then(|l| l.song.sing_along) {
            Some(s) => json!({"lines": s.lines, "source": s.source.map(|s| s.id()), "synced": s.lines > 0}),
            None => Value::Null,
        }
    }

    fn score_value(&self) -> Option<Value> {
        Self::score_of(self.app.score.as_ref())
    }

    fn score_of(score: Option<&score::Score>) -> Option<Value> {
        score.map(|s| {
            json!({"rules": score::RULES_ID, "rule": s.rule(), "difficulty": s.difficulty, "mode": s.mode(), "points": s.points, "note_points": s.note_points, "line_bonus": s.line_bonus, "pitch_percent": s.pitch_percent, "notes": s.notes, "best_line": s.best_line, "streak": s.streak})
        })
    }

    fn state(&self) -> Value {
        let r = self.clock.read(monotonic_ns());
        json!({
            "schema": "usn.state/0",
            "screen": self.app.screen.id(),
            "focus": self.app.items().get(self.app.focus).copied(),
            "settings": self.app.settings_json(),
            "calibration": self.app.calibration_json(),
            "locale": self.app.locale,
            "players": self.app.players_view(),
            "party": self.app.party_view(),
            "difficulty": self.app.difficulty,
            "write_song_files": self.app.write_song_files,
            "song_wishes": self.app.song_wishes,
            "wishes": self.app.wishes_json(),
            "wish_qr": self.app.wish_qr(),
            "wish_queue": self.app.queue_json(),
            "online_lyrics": self.app.online_lyrics,
            "online_lyrics_asked": self.app.online_lyrics_asked,
            "lyrics_question": self.app.lyrics_question,
            "storage_budget": self.app.storage_budget,
            "storage": self.app.storage.as_ref().map(usn_core::app::Storage::json),
            "song_vocals": self.app.song_vocals,
            "mic_channels": self.app.mic_channels,
            "mic_sensitivity": self.app.mic_sensitivity,
            "preview_volume": self.app.preview_volume,
            "voice_level": self.app.voice_level,
            "voice_preset": self.app.voice_preset,
            "output_offset_ms": self.app.output_offset_ms,
            "preview": self.preview.as_ref().map(|(p, d)| {
                let mut v = p.to_json();
                v["backend"] = json!(d.backend);
                v
            }),
            "preview_video": self.video.as_ref().map(|(b, _)| b.to_json()),
            "play_video": self.stage.as_ref().map(|(s, _)| s.to_json()),
            "video_placement": self.app.display.video.id(),
            "folder": self.app.folder,
            "playing": self.app.playing(),
            "session": self.app.session.map(|s| s.name()),
            "song": self.song.as_ref().map(|l| json!({"id": l.id, "lines": l.song.lines.len(), "notes": l.song.note_count(),
                "audio_frames": l.audio.base.frames(), "key": l.song.semitones(),
                "audio_bytes": std::iter::once(&l.audio.base).chain(&l.audio.vocals).map(|p| std::mem::size_of_val(p.samples.as_slice())).sum::<usize>(),
                "stems": l.audio.vocals.is_some()})),
            "voice": self.song.as_ref().map(|l| l.song.player.as_str()),
            "sing_along": self.sing_along_value(),
            "song_error": self.song_error,
            "load_error": self.app.load_error,
            "playing_song": self.song.as_ref().filter(|_| self.app.playing()).map(|l| l.id.as_str()),
            "score": self.score_value(),
            "live_points": self.live_score.points(),
            "round": self.round_value(),
            "duet": (self.duet || self.staffel()).then(|| json!({"score2": Self::score_of(self.app.score2.as_ref()), "live_points2": self.live_score2.points()})),
            "highscores": self.highscores_value(),
            "collections": self.app.collections.as_ref().map(Collections::view),
            "evening": self.app.evening_json(),
            "songs": self.songs_value(),
            "devices": self.app.devices.to_json(),
            "selected_song": self.app.chosen.as_ref().map(|c| c.id.as_str()),
            "frames": self.frames,
            "audio_backend": self.driver.as_ref().map(|d| d.backend),
            "clock_ms": Reading::ms(r.interpolated_frames, RATE),
            "xruns": self.clock.xruns(),
            "mic": self.capture.as_ref().map(|c| json!({
                "source": match c.input {
                    Input::Replay(_) if c.injected.is_some() => "injected",
                    Input::Replay(_) => "replay",
                    #[cfg(feature = "device")]
                    Input::Device { .. } => "device",
                },
                "device": self.mic_key,
                "frames": c.live.as_ref().map_or(0, |l| l.frames().len()),
            })),
            "events": self.log.count(),
        })
    }

    fn write_measure(&mut self) {
        let Some(m) = self.measure.take() else { return };
        let stats = platform::process_stats();
        let doc = json!({
            "schema": "usn.measure/0",
            "audio_backend": self.driver.as_ref().map(|d| d.backend),
            "audio_device": self.driver.as_ref().map(|d| d.device.clone()),
            "rate": RATE,
            "run_s_requested": (m.until_ns - m.started_ns) as f64 / 1e9,
            "xruns": self.clock.xruns(),
            "summary": m.rec.summary(RATE),
            "process": stats.map(|s| json!({"rss_kib": s.rss_kib, "peak_rss_kib": s.peak_rss_kib, "cpu_ms": s.cpu_ms})),
        });
        if let Err(e) = std::fs::write(&m.out, format!("{doc}\n")) {
            godot_error!("usn: cannot write measurement {}: {e}", m.out.display());
        }
    }
}

#[godot_api]
impl UsnApp {
    /// Parse user args (after `--`): `--usn-config-dir=PATH` (preferences; default per-user config dir), `--usn-control`, `--usn-event-log=PATH`, `--usn-audio=auto|null|device`,
    /// `--usn-measure=SECONDS`, `--usn-measure-out=PATH`,
    /// `--usn-song=TXT`, `--usn-song-audio=FILE`, `--usn-present-trace=PATH`,
    /// `--usn-mic=WAV|device|device:NAME|off`, `--usn-mic-latency-ms=MS`, `--usn-pitch-log=PATH`,
    /// `--usn-capture-log=PATH`, `--usn-record-wav=PATH` (dry 48 kHz mono take of the song plus `PATH.json`, DS-REC-I), `--usn-devices=FILE` (test hook: an injected device list instead of the audio system),
    /// `--usn-skip-start` (begin at the menu), `--usn-scan-delay-ms=N` (test hook: the library scan starts N ms late),
    /// `--usn-data-dir=PATH` (prepared songs and models; default the config dir when given, else the per-user data dir),
    /// `--usn-prep-launcher=PATH` (set by the scene: the installed song preparation worker),
    /// `--usn-wish-helper=PATH` (set by the scene: the song wishes helper `usn-wishd`, started only while the setting is on).
    #[func]
    fn configure(&mut self, args: PackedStringArray) {
        let args: Vec<String> = args.as_slice().iter().map(|s| s.to_string()).collect();
        let path = arg(&args, "--usn-event-log").map(PathBuf::from).unwrap_or_else(|| {
            platform::state_dir().join("events").join(format!("{}.jsonl", std::process::id()))
        });
        match EventLog::to_file(&path, monotonic_ms()) {
            Ok(l) => self.log = Arc::new(l),
            Err(e) => godot_error!("usn: event log {}: {e}", path.display()),
        }
        if let Some(txt) = arg(&args, "--usn-song") {
            match Self::load_song(txt, arg(&args, "--usn-song-audio"), None, None) {
                Ok(l) => self.song = Some(l),
                Err(code) => {
                    godot_error!("usn: song {code}");
                    self.song_error = Some(code);
                }
            }
        }
        self.trace_path = arg(&args, "--usn-present-trace").map(PathBuf::from);
        self.pitch_log = arg(&args, "--usn-pitch-log").map(PathBuf::from);
        self.capture_log = arg(&args, "--usn-capture-log").map(PathBuf::from);
        self.record_wav = arg(&args, "--usn-record-wav").map(PathBuf::from);
        self.mic_latency_s = arg(&args, "--usn-mic-latency-ms").and_then(|v| v.parse::<f64>().ok()).unwrap_or(0.0) / 1000.0;
        let mic_flag = arg(&args, "--usn-mic");
        match mic_flag {
            None | Some("off") => {}
            Some("device") => self.mic = Some(MicConfig::Device(None)),
            Some(name) if name.starts_with("device:") => self.mic = Some(MicConfig::Device(Some(name["device:".len()..].to_string()))),
            Some(wav) => match std::fs::read(wav).map_err(|_| "audio-unreadable").and_then(|b| Pcm::parse(&b)) {
                Ok(p) => self.mic = Some(MicConfig::Wav(Arc::new(p))),
                Err(code) => godot_error!("usn: microphone wav {code}"),
            },
        }
        if let Some(wav) = arg(&args, "--usn-mic2") {
            match std::fs::read(wav).map_err(|_| "audio-unreadable").and_then(|b| Pcm::parse(&b)) {
                Ok(p) => self.mic2 = Some(Arc::new(p)),
                Err(code) => godot_error!("usn: second microphone wav {code}"),
            }
        }
        if let Some(a) = arg(&args, "--usn-audio") {
            self.audio_pref = a.to_string();
        }
        if args.iter().any(|a| a == "--usn-control") {
            let (tx, rx) = channel();
            std::thread::spawn(move || {
                for line in std::io::stdin().lines().map_while(Result::ok) {
                    if tx.send(line).is_err() {
                        break;
                    }
                }
            });
            self.control = Some(rx);
        }
        if let (Some(secs), Some(out)) = (arg(&args, "--usn-measure"), arg(&args, "--usn-measure-out")) {
            if let Ok(s) = secs.parse::<f64>() {
                let now = monotonic_ns();
                self.measure = Some(Measure {
                    until_ns: now + (s * 1e9) as u64,
                    out: out.into(),
                    rec: Recorder::default(),
                    started_ns: now,
                });
            }
        }
        let dir = arg(&args, "--usn-config-dir").map(PathBuf::from).unwrap_or_else(platform::config_dir);
        // an isolated configuration (test runs) keeps its product log beside it, never the player's
        let state = arg(&args, "--usn-config-dir").map(PathBuf::from).unwrap_or_else(platform::state_dir);
        self.product_log = state.join("product.log");
        let prefs = Prefs::open(&dir);
        self.app = App::with_prefs(prefs.locale(), prefs.folder());
        self.app.display = prefs.display();
        self.app.setup.load(prefs.players().clone());
        if let Some(text) = prefs.party() {
            self.app.load_party(text);
        }
        self.app.difficulty = usn_core::app::DIFFICULTIES.iter().find(|d| **d == prefs.difficulty()).copied().unwrap_or("normal");
        self.app.write_song_files = prefs.write_song_files();
        self.app.song_wishes = prefs.song_wishes();
        self.app.online_lyrics = prefs.online_lyrics();
        self.app.online_lyrics_asked = prefs.online_lyrics_asked();
        self.app.storage_budget = prefs.storage_budget();
        self.app.songs.set_storage_budget(prefs.storage_budget());
        self.app.song_vocals = prefs.song_vocals();
        self.app.set_mic_channels(prefs.mic_channels());
        self.app.mic_sensitivity = prefs.mic_sensitivity();
        self.app.preview_volume = prefs.preview_volume();
        self.app.voice_level = prefs.voice_level();
        self.app.voice_preset = prefs.voice_preset();
        self.app.output_offset_ms = prefs.output_offset_ms();
        self.app.songs.set_index_dir(dir.join("library-index"));
        self.app.songs.set_write_song_files(prefs.write_song_files());
        self.app.songs.set_online_lyrics(prefs.online_lyrics());
        // an isolated configuration (test runs) keeps its prepared songs beside it
        let data = arg(&args, "--usn-data-dir")
            .map(PathBuf::from)
            .or_else(|| arg(&args, "--usn-config-dir").map(PathBuf::from))
            .unwrap_or_else(platform::data_dir);
        self.worker = Self::worker_cmd(arg(&args, "--usn-prep-launcher")).unwrap_or_default();
        // song wishes (#833): the helper process only runs while the setting is on (default off)
        self.app.wishes.set_command(Self::wish_cmd(arg(&args, "--usn-wish-helper")).unwrap_or_default());
        self.app.apply_song_wishes();
        // a measurement run prepares nothing: a resumed queue would load the machine
        if arg(&args, "--usn-measure").is_none() {
            let models = std::env::var_os("USN_MODEL_DIR").filter(|d| !d.is_empty()).map(PathBuf::from).unwrap_or_else(|| data.join("models"));
            self.app.songs.set_preparation(data.join("prepared"), Self::prep_cmd(&models, arg(&args, "--usn-prep-launcher")));
            self.app.songs.set_model_dir(&models);
        }
        self.latency_flag = arg(&args, "--usn-mic-latency-ms").is_some();
        self.app.offset_ms = self.mic_latency_s * 1000.0;
        // an injected list replaces the audio system; `--usn-audio=null` alone touches no device
        let source = match arg(&args, "--usn-devices") {
            Some(p) => DeviceSource::Injected(p.into()),
            None if self.audio_pref != "null" && cfg!(feature = "device") => DeviceSource::System,
            None => DeviceSource::None,
        };
        // a measurement run captures only when `--usn-mic` asks for it
        let measuring = arg(&args, "--usn-measure").is_some();
        let env = |name| std::env::var(name).ok().filter(|_| source != DeviceSource::None);
        let mic_env = env("USN_MIC_DEVICE").filter(|_| mic_flag.is_none());
        let out_env = env("USN_AUDIO_DEVICE");
        if mic_flag.is_none() && !measuring && source != DeviceSource::None {
            self.mic = Some(MicConfig::Chosen);
        }
        self.app.devices = Devices::new(source);
        self.app.devices.override_with(Kind::Input, mic_flag.is_some() || measuring, mic_env);
        self.app.devices.override_with(Kind::Output, false, out_env);
        for kind in Kind::ALL {
            self.app.devices.restore(kind, prefs.device(kind).cloned());
        }
        self.app.devices.refresh();
        if let Some(ms) = arg(&args, "--usn-scan-delay-ms").and_then(|v| v.parse().ok()) {
            self.app.scan_delay = std::time::Duration::from_millis(ms);
        }
        self.prefs = Some(prefs);
        let key = self.selected_mic_key();
        self.use_mic_key(key);
        self.app.highscores = Some(Highscores::open(&dir));
        self.app.collections = Some(Collections::open(&dir));
        self.app.keys = Some(usn_core::keys::SongKeys::open(&dir));
        self.flush_prefs_events();
        self.flush_highscore_events();
        self.flush_collection_events();
        if args.iter().any(|a| a == "--usn-skip-start" || a.starts_with("--usn-measure=")) {
            self.app.skip_start();
        }
        self.emit(Event::Readiness { state: format!("screen.{}", self.app.screen.id()) });
        if self.app.screen == Screen::Start {
            self.start_idle_capture();
        }
    }

    /// The user chose a song folder in the scene's dialog (same command as the control interface).
    /// Prototype player voice (#760): move the live slider by `delta` steps (0..=10); returns
    /// the new step.
    #[func]
    fn voice_step(&mut self, delta: i64) -> i64 {
        let step = self.voice_ctl.nudge(delta.clamp(-10, 10) as i32);
        self.save_voice(step as u8, self.voice_ctl.preset() as u8);
        i64::from(step)
    }

    /// Prototype (#760): switch the effect preset by `delta` (wraps); returns the new index.
    #[func]
    fn voice_preset(&mut self, delta: i64) -> i64 {
        let p = self.voice_ctl.cycle_preset(delta.clamp(-8, 8) as i32);
        self.save_voice(self.voice_ctl.step() as u8, p as u8);
        p as i64
    }

    /// Prototype (#760): howl (feedback) detections of the running song.
    #[func]
    fn voice_howl_hits(&self) -> i64 {
        i64::from(self.voice_ctl.howl_hits.load(std::sync::atomic::Ordering::Relaxed))
    }

    /// Player voice (#760) overlay data: slider step, original vocals level (null without stems),
    /// own voice level in dB over the vocal stem (null when off), effect preset index and count.
    #[func]
    fn voice_info(&self) -> GString {
        let step = self.voice_ctl.step();
        let (orig, own) = usn_core::voice::mix_at(step);
        let stems = self.song.as_ref().is_some_and(|l| l.audio.vocals.is_some());
        json!({
            "step": step,
            "steps": usn_core::voice::STEPS,
            "orig_pct": stems.then(|| (orig * 100.0).round() as i64),
            "own_db": own.map(|d| (d * 10.0).round() / 10.0),
            "preset": self.voice_ctl.preset(),
            "presets": usn_core::voicefx::PRESETS.len(),
        })
        .to_string()
        .as_str()
        .into()
    }

    #[func]
    fn choose_folder(&mut self, path: GString) {
        self.last_input_ms = Some(monotonic_ms());
        self.apply(Command::Folder(path.to_string()));
    }

    /// Filter of the song list from the filter panel: the JSON of the control command `filter`
    /// (`{"artist": [...], "genre": [...], "edition": [...], "tag": [...], "language": [...], "decade": [...]}`).
    #[func]
    fn set_filter(&mut self, json: GString) {
        self.last_input_ms = Some(monotonic_ms());
        let Ok(Value::Object(mut v)) = serde_json::from_str(&json.to_string()) else { return };
        v.insert("cmd".into(), json!("filter"));
        if let Ok(c) = control::parse(&Value::Object(v).to_string()) {
            self.apply(c);
        }
    }

    /// A command on collections from the collection panel: the JSON of the control commands
    /// `list-*`, `show-collection` and `evening-start`; the reply is the control reply (`{"ok": ...}`) as JSON.
    #[func]
    fn collection_command(&mut self, json: GString) -> GString {
        self.last_input_ms = Some(monotonic_ms());
        let reply = match control::parse(&json.to_string()) {
            Ok(c @ (Command::List(_) | Command::ShowCollection(_) | Command::EveningStart(_))) => self.apply(c),
            _ => json!({"ok": false, "error": "invalid-command"}),
        };
        reply.to_string().as_str().into()
    }

    /// The collection panel as JSON (see `usn_core::app::App::collections_view`).
    #[func]
    fn collections_json(&self) -> GString {
        self.app.collections_view().to_string().as_str().into()
    }

    /// The singing evening in progress and what its result screen offers (see
    /// `usn_core::app::App::evening_json`).
    #[func]
    fn evening_json(&self) -> GString {
        self.app.evening_json().to_string().as_str().into()
    }

    /// The character wheel of a name of up to `max` characters at position `choice`:
    /// `{name, choice, wheel}` as the wheel of the player screen.
    #[func]
    fn wheel_json(&self, name: GString, choice: i64, max: i64) -> GString {
        Self::wheel_at(&name.to_string(), choice, max).view().to_string().as_str().into()
    }

    /// The wheel position after turning forward or back.
    #[func]
    fn wheel_turn(&self, name: GString, choice: i64, max: i64, forward: bool) -> i64 {
        let mut w = Self::wheel_at(&name.to_string(), choice, max);
        w.turn(forward);
        w.choice() as i64
    }

    /// Confirm the chosen wheel position: `{name, done, error}`.
    #[func]
    fn wheel_confirm(&self, name: GString, choice: i64, max: i64) -> GString {
        let mut w = Self::wheel_at(&name.to_string(), choice, max);
        let r = w.confirm();
        json!({"name": w.name, "done": r == Ok(true), "error": r.err()}).to_string().as_str().into()
    }

    /// UI input (same commands as the control interface). `name`: navigate|page|sort|group|type|erase|
    /// keyboard|select|start|pause|resume|restart|abort|quit; `dir` is the direction, for `type` the typed character.
    #[func]
    fn input(&mut self, name: GString, dir: GString) {
        self.last_input_ms = Some(monotonic_ms());
        let cmd = match (name.to_string().as_str(), dir.to_string().as_str()) {
            ("navigate", "up") => Command::Navigate(Dir::Up),
            ("navigate", "left") => Command::Navigate(Dir::Left),
            ("navigate", "right") => Command::Navigate(Dir::Right),
            ("navigate", _) => Command::Navigate(Dir::Down),
            ("select", _) => Command::Select,
            ("page", "up") => Command::Page(Dir::Up),
            ("page", _) => Command::Page(Dir::Down),
            ("sort", _) => Command::Sort,
            ("group", _) => Command::Group(None),
            ("rescan", _) => Command::Rescan,
            ("surprise", _) => Command::Surprise,
            ("export", _) => Command::Export,
            ("key", _) => Command::Key(None),
            ("next-singer", _) => Command::NextSinger,
            ("players", _) => Command::Players,
            ("cancel", _) => Command::Cancel,
            ("type", c) => match c.chars().next() {
                Some(c) => Command::Search(Search::Type(c)),
                None => return,
            },
            ("erase", _) => Command::Search(Search::Erase),
            ("keyboard", _) => Command::Search(Search::Keyboard),
            ("start", _) => Command::Start,
            ("pause", _) => Command::Pause,
            ("resume", _) => Command::Resume,
            ("restart", _) => Command::Restart,
            ("abort", _) => Command::Abort,
            ("quit", _) => Command::Quit,
            _ => return,
        };
        self.apply(cmd);
    }

    /// Call once per rendered frame: control commands, `t_play`, xruns, measurement sampling.
    /// Returns true when the measurement has finished and the scene should quit.
    #[func]
    fn tick(&mut self) -> bool {
        let lines: Vec<String> = self.control.as_ref().map(|rx| rx.try_iter().collect()).unwrap_or_default();
        for line in lines {
            self.last_input_ms = Some(monotonic_ms());
            let reply = match control::parse(&line) {
                Ok(c) => self.apply(c),
                Err(e) => json!({"ok": false, "error": e.code()}),
            };
            println!("{reply}");
        }
        self.frames += 1;
        self.watch_devices();
        usn_core::prepare::set_play_active(self.app.playing());
        self.poll_loading();
        self.pump_stems();
        self.pump_preview();
        let play_s = self.song_s();
        self.pump_stage(play_s);
        if let Some(state) = self.app.poll_songs() {
            self.emit(Event::Readiness { state: state.into() });
        }
        let fx = self.app.poll_party();
        self.run_effects(fx);
        self.flush_collection_events();
        let now = monotonic_ns();
        let r = self.clock.read(now);
        let song_s = match self.start_ns {
            Some(t0) => now.saturating_sub(t0) as f64 / 1e9,
            None => r.interpolated_frames as f64 / f64::from(RATE),
        };
        self.pump_capture(song_s);
        self.update_live_points(now);
        self.poll_calibration(song_s);
        self.flush_t_play();
        for _ in self.xruns_logged..self.clock.xruns() {
            self.emit(Event::Xrun { source: Source::Playback });
        }
        self.xruns_logged = self.clock.xruns();
        let mut done = false;
        if let Some(m) = self.measure.as_mut() {
            m.rec.push(Sample { t_ns: now, audio_frames: r.frames, interpolated_frames: r.interpolated_frames });
            done = now >= m.until_ns;
        }
        if done {
            self.write_measure();
        }
        done
    }

    /// Display refresh rate in Hz for the presentation trace grid (ignored when not positive).
    #[func]
    fn set_refresh_hz(&mut self, hz: f64) {
        if hz > 1.0 {
            self.period_ms = 1000.0 / hz;
        }
    }

    /// Timeline of the playing song at the audio clock time as JSON (usn-timeline response, see
    /// its docs); empty when no song plays. Call once per rendered frame before the draw.
    #[func]
    fn frame_json(&mut self) -> GString {
        let (Some(pb), true) = (self.playback.as_mut(), self.app.playing()) else { return GString::new() };
        let r = self.clock.read(monotonic_ns());
        if let Some(o) = self.clock.origin_ns() {
            pb.set_song_origin_ms(o as f64 / 1e6);
        }
        let now_ms = monotonic_ns().saturating_sub(self.clock.paused_ns()) as f64 / 1e6;
        // show what is audible, not what was handed to the device (#762)
        let out_lat_s = usn_core::voice::OUTPUT_LATENCY_NS.load(std::sync::atomic::Ordering::Relaxed).min(200_000_000) as f64 / 1e9
            + f64::from(self.app.output_offset_ms) / 1000.0;
        match pb.frame(r.interpolated_frames as f64 / f64::from(RATE) - out_lat_s, now_ms) {
            Ok(f) => f.as_str().into(),
            Err(e) => {
                godot_error!("usn: timeline: {e}");
                GString::new()
            }
        }
    }

    /// Report that the frame is now presented: event `ui_presented` for the last input, the
    /// presentation events and trace of the playing song (also ends the song at its end).
    #[func]
    fn presented(&mut self) {
        self.flush_t_play(); // before the events of this presentation
        // while the song stands still nothing new is presented; the trace leaves pauses out
        if let (Some(pb), false) = (self.playback.as_mut(), self.clock.stalled()) {
            if let Some(f) = self.latest_pitch.filter(|f| f.voiced) {
                pb.pitch_visible(f.t_s);
            }
            let now_ms = monotonic_ns().saturating_sub(self.clock.paused_ns()) as f64 / 1e6;
            for ev in pb.presented(now_ms) {
                self.log.emit(monotonic_ms(), &ev);
            }
            // a microphone delivers the sound of a song time only its latency later
            let tail_ms = match self.capture {
                Some(_) => self.mic_latency_s * 1000.0 + f64::from(self.app.output_offset_ms) + CAPTURE_TAIL_MS,
                None => 0.0,
            };
            if pb.drained(now_ms, tail_ms) && self.app.playing() && self.app.sing_along() {
                // sung along without notes: no score and no result, back to the list
                self.emit(Event::Readiness { state: "song.end".into() });
                let fx = self.app.sing_along_ended();
                self.run_effects(fx);
            } else if pb.drained(now_ms, tail_ms) && self.app.playing() {
                self.emit(Event::Readiness { state: "song.end".into() });
                let fx = self.app.song_ended();
                self.run_effects(fx);
                let song = self.song.as_ref().map(|l| &l.song);
                // a model the rules reject scores nothing (and so never enters a highscore)
                let (frames0, frames1) = self.side_frames(self.performance.clone(), Some(self.performance2.clone()).filter(|_| self.duet));
                let result = song.map(|s| s.score_difficulty(&frames0, if self.app.setup.roster.open_mic { self.app.difficulty } else { self.app.setup.difficulties[self.app.setup.turn] })).transpose().unwrap_or_else(|e| {
                    godot_error!("usn: score: {e}");
                    None
                });
                if let (Some(s), Some(r)) = (song, result.as_ref()) {
                    if r.points == 0 {
                        let takeover = self.capture.as_ref().is_some_and(|c| c.takeover);
                        let line = format!(
                            "usn {}: song ended without points: {}; {}",
                            env!("CARGO_PKG_VERSION"),
                            s.frame_report(&self.performance),
                            self.diag.report(takeover, self.mic_latency_s)
                        );
                        godot_warn!("{line}");
                        if let Err(e) = append_product_log(&self.product_log, &line) {
                            godot_error!("usn: cannot write product log {}: {e}", self.product_log.display());
                        }
                    }
                }
                // the duet partner is scored by the same rules over the second lane
                let result2 = song.zip(frames1.as_deref()).and_then(|(s, f)| s.score_difficulty(f, self.app.setup.difficulties[self.app.setup.partner().unwrap_or(self.app.setup.turn)]).map_err(|e| godot_error!("usn: score: {e}")).ok());
                let fx = self.app.show_duet_result(result.unwrap_or_default(), result2, song.map(|s| s.key.as_str()));
                self.run_effects(fx);
            }
        }
        if let Some(t) = self.last_input_ms.take() {
            self.emit(Event::UiPresented { input_t_ms: t });
        }
    }

    /// Newest live pitch frame as JSON `{t_s, voiced, midi, confidence}` (`midi` is the
    /// fractional MIDI note of f0, 60 = C4 = classic row 0; null when unvoiced); empty without capture.
    #[func]
    fn pitch_json(&self) -> GString {
        let Some(f) = self.latest_pitch else { return GString::new() };
        let midi = f.f0_hz.map(|hz| 69.0 + 12.0 * (hz / 440.0).log2());
        json!({"t_s": f.t_s, "voiced": f.voiced, "midi": midi, "confidence": f.confidence}).to_string().as_str().into()
    }

    /// Points earned so far in the song that plays; -1 when none are known (no song, no capture).
    #[func]
    fn live_points(&self) -> i64 {
        self.live_score.points().map_or(-1, i64::from)
    }

    /// True while two players sing the song at once (duet).
    #[func]
    fn duet(&self) -> bool {
        self.duet || self.staffel()
    }

    /// How the party round being sung is cut up, as JSON `{type, parts: [{first_line, start_s,
    /// end_s}], segments: [[start_s, end_s]]}`; empty outside a Staffel, Blind or Medley round.
    #[func]
    fn round_json(&self) -> GString {
        match self.round_value() {
            Value::Null => GString::new(),
            v => v.to_string().as_str().into(),
        }
    }

    fn round_value(&self) -> Value {
        let Some(p) = self.round_plan.as_ref().filter(|p| p.kind != usn_core::party::RoundType::Duell) else { return Value::Null };
        json!({"type": p.kind.id(),
            "parts": p.parts.iter().map(|q| json!({"first_line": q.first_line, "start_s": q.start_s, "end_s": q.end_s})).collect::<Vec<_>>(),
            "segments": p.segments.iter().map(|(a, b)| json!([a, b])).collect::<Vec<_>>()})
    }

    /// [`Self::pitch_json`] of the second singer of a duet; empty outside a duet.
    #[func]
    fn pitch2_json(&self) -> GString {
        let Some(f) = self.latest_pitch2.filter(|_| self.duet) else { return GString::new() };
        let midi = f.f0_hz.map(|hz| 69.0 + 12.0 * (hz / 440.0).log2());
        json!({"t_s": f.t_s, "voiced": f.voiced, "midi": midi, "confidence": f.confidence}).to_string().as_str().into()
    }

    /// [`Self::live_points`] of the second singer of a duet.
    #[func]
    fn live_points2(&self) -> i64 {
        self.live_score2.points().filter(|_| self.duet || self.staffel()).map_or(-1, i64::from)
    }

    /// [`Self::score_json`] of the second singer of a duet; empty without one.
    #[func]
    fn score2_json(&self) -> GString {
        Self::score_of(self.app.score2.as_ref()).map_or_else(GString::new, |v| v.to_string().as_str().into())
    }

    /// RMS level (0..1) of the newest captured microphone samples; 0 without capture.
    #[func]
    fn level(&self) -> f64 {
        f64::from(self.level)
    }

    /// True while a microphone capture runs (the start screen then invites singing).
    #[func]
    fn listening(&self) -> bool {
        self.capture.is_some()
    }

    /// Score of the song just sung as JSON `{rules, rule, points, note_points, line_bonus,
    /// pitch_percent, notes}`;
    /// empty when there is none.
    #[func]
    fn score_json(&self) -> GString {
        self.score_value().map_or_else(GString::new, |v| v.to_string().as_str().into())
    }

    /// Top list and name entry of the loaded song as JSON (see `usn_core::highscore`); empty
    /// without a song.
    #[func]
    fn highscores_json(&self) -> GString {
        self.highscores_value().map_or_else(GString::new, |v| v.to_string().as_str().into())
    }

    /// Player setup, turn and screen cursor as JSON (see `usn_core::players`).
    #[func]
    fn players_json(&self) -> GString {
        self.app.players_view().to_string().as_str().into()
    }

    /// The party evening (phase, pairing, table, podium) as JSON; empty without one.
    #[func]
    fn party_json(&self) -> GString {
        let v = self.app.party_view();
        if v.is_null() { GString::new() } else { v.to_string().as_str().into() }
    }

    /// Localized name of a team without one; `%d` is the team number.
    #[func]
    fn set_default_team_name(&mut self, template: GString) {
        self.app.setup.default_team_name = template.to_string();
    }

    /// Localized name of a player without one; `%d` is the player number.
    #[func]
    fn set_default_name(&mut self, template: GString) {
        self.app.setup.default_name = template.to_string();
    }

    #[func]
    fn entering_name(&self) -> bool {
        self.app.entering_name()
    }

    /// The on-screen keyboard of the song list is open: it takes all four directions.
    #[func]
    fn keyboard_open(&self) -> bool {
        self.app.songs.keyboard_open()
    }

    /// Effects for the scene: `locale:<id>`, `pick-folder`, `display` (render scale or glow
    /// changed) and `quit`.
    #[func]
    fn take_effects(&mut self) -> PackedStringArray {
        self.effects.drain(..).map(|s| GString::from(s.as_str())).collect()
    }

    #[func]
    fn screen(&self) -> GString {
        self.app.screen.id().into()
    }

    /// Song list state (status, focus, page of rows, chosen id) as JSON for the list view.
    #[func]
    fn songs_json(&self) -> GString {
        self.songs_value().to_string().as_str().into()
    }

    #[func]
    fn items(&self) -> PackedStringArray {
        self.app.items().iter().map(|s| GString::from(*s)).collect()
    }

    /// Device lists, choices and fallback as JSON (see `usn_core::devices`).
    #[func]
    fn devices_json(&self) -> GString {
        self.app.devices.to_json().to_string().as_str().into()
    }

    /// Calibration state as JSON `{phase, offset_ms, proposed_ms, spread_ms, reason, cues_s}`.
    #[func]
    fn calibration_json(&self) -> GString {
        self.app.calibration_json().to_string().as_str().into()
    }

    /// Settings topics, the lit topic and whether the focus is in its column, as JSON.
    #[func]
    fn settings_json(&self) -> GString {
        self.app.settings_json().to_string().as_str().into()
    }

    #[func]
    fn focus(&self) -> i64 {
        self.app.focus as i64
    }

    #[func]
    fn locale(&self) -> GString {
        self.app.locale.into()
    }

    /// Share of the window resolution the scene renders at, in % (UID-F5): 100 native, below
    /// upscaled with FSR 1.0.
    #[func]
    fn render_scale(&self) -> i64 {
        i64::from(self.app.display.render_scale)
    }

    /// Stored glow level (UID-F2): `full` or `reduced`; the `--usn-glow` flag of the scene wins.
    #[func]
    fn glow(&self) -> GString {
        if self.app.display.glow_reduced { "reduced" } else { "full" }.into()
    }

    /// Stored difficulty: `easy`, `normal` or `hard`.
    #[func]
    fn difficulty(&self) -> GString {
        self.app.difficulty.into()
    }

    /// The song wishes as JSON (see `usn_core::app::App::wishes_json`).
    #[func]
    fn wishes_json(&self) -> GString {
        self.app.wishes_json().to_string().as_str().into()
    }

    /// The QR code of the wish address (#834) as one string of `0`/`1` per row, top to bottom; empty
    /// while the helper does not serve.
    #[func]
    fn wish_qr(&self) -> PackedStringArray {
        self.app.wish_qr().iter().map(|r| GString::from(r.as_str())).collect()
    }

    /// The queue the phone page shows, as JSON (see `usn_core::app::App::queue_json`).
    #[func]
    fn queue_json(&self) -> GString {
        self.app.queue_json().to_string().as_str().into()
    }

    /// `library.write_song_files`: prepared songs are also written into the song folder.
    #[func]
    fn write_song_files(&self) -> bool {
        self.app.write_song_files
    }

    /// `library.online_lyrics`: the preparation may look lyrics up at LRCLIB (#612).
    #[func]
    fn online_lyrics(&self) -> bool {
        self.app.online_lyrics
    }

    /// The one-time question about the online lyrics lookup is on show (PFS-53).
    #[func]
    fn lyrics_question(&self) -> bool {
        self.app.lyrics_question
    }

    /// `library.online_lyrics` holds an answer.
    #[func]
    fn online_lyrics_asked(&self) -> bool {
        self.app.online_lyrics_asked
    }

    /// Answer the question: 1 yes, 0 no, -1 close it without an answer.
    #[func]
    fn answer_lyrics_question(&mut self, answer: i64) {
        self.last_input_ms = Some(monotonic_ms());
        self.apply(Command::LyricsAnswer(match answer { 1 => Some(true), 0 => Some(false), _ => None }));
    }

    /// `library.storage_budget` in bytes; -1: no budget, nothing is evicted (DR-HW08).
    #[func]
    fn storage_budget(&self) -> i64 {
        self.app.storage_budget.and_then(|b| i64::try_from(b).ok()).unwrap_or(-1)
    }

    /// The dialog of the `free-space` row as JSON (`budget`, `plan`, `names`, `error`, `done`), or
    /// an empty string while it is closed.
    #[func]
    fn storage_json(&self) -> GString {
        GString::from(self.app.storage.as_ref().map_or_else(String::new, |s| s.json().to_string()).as_str())
    }

    /// The USDB account in the OS secret store, asked of the worker: JSON `{"status", "user"}`
    /// with status stored | session | not-stored | no-secret-service | unavailable. Never the password.
    #[func]
    fn usdb_account_status(&self) -> GString {
        let s = usdbaccount::status(&self.worker);
        GString::from(json!({"status": s.id(), "user": s.user()}).to_string().as_str())
    }

    /// Store or replace the USDB account; the password goes to the worker on standard input and is
    /// kept nowhere here. False when the worker or the secret store refused.
    #[func]
    fn usdb_account_set(&self, user: GString, password: GString) -> bool {
        usdbaccount::set(&self.worker, &user.to_string(), &password.to_string())
    }

    /// Remove the stored USDB account; false when the worker or the secret store refused.
    #[func]
    fn usdb_account_forget(&self) -> bool {
        usdbaccount::forget(&self.worker)
    }

    /// The song selection's video background (issue #614): the RGB8 bytes of a frame that became
    /// due since the last call (empty: none; its size: `preview_video_size`).
    #[func]
    fn preview_video_frame(&mut self) -> PackedByteArray {
        let Some(f) = self.video.as_mut().and_then(|(bg, _)| bg.take_new()) else { return PackedByteArray::new() };
        self.video_size = Vector2i::new(f.width as i32, f.height as i32);
        PackedByteArray::from(f.rgb.as_slice())
    }

    /// The play screen's video (issue #821): the RGB8 bytes of a frame that became due since the
    /// last call (empty: none; its size: `play_video_size`).
    #[func]
    fn play_video_frame(&mut self) -> PackedByteArray {
        let Some(f) = self.stage.as_mut().and_then(|(s, _)| s.take_new()) else { return PackedByteArray::new() };
        self.video_size = Vector2i::new(f.width as i32, f.height as i32);
        PackedByteArray::from(f.rgb.as_slice())
    }

    /// Size of the frame `play_video_frame` returned last.
    #[func]
    fn play_video_size(&self) -> Vector2i {
        self.video_size
    }

    /// Opacity of the play screen's video: 0 without one, before its first frame, or when it failed.
    #[func]
    fn play_video_alpha(&self) -> f64 {
        self.stage.as_ref().map_or(0.0, |(s, _)| s.alpha())
    }

    /// Placement of the video on the play screen (UID-V1): `full`, `frame` or `off`.
    #[func]
    fn video_placement(&self) -> GString {
        self.app.display.video.id().into()
    }

    /// The play screen's video state as JSON (`state.play_video` of the control interface).
    #[func]
    fn play_video_json(&self) -> GString {
        self.stage.as_ref().map_or(Value::Null, |(s, _)| s.to_json()).to_string().as_str().into()
    }

    /// Size of the frame `preview_video_frame` returned last.
    #[func]
    fn preview_video_size(&self) -> Vector2i {
        self.video_size
    }

    /// Opacity of the video background over the cover (0: the cover only).
    #[func]
    fn preview_video_alpha(&self) -> f64 {
        self.video.as_ref().map_or(0.0, |(bg, _)| bg.alpha())
    }

    /// The video background's state as JSON (`state.preview_video` of the control interface).
    #[func]
    fn preview_video_json(&self) -> GString {
        self.video.as_ref().map_or(Value::Null, |(bg, _)| bg.to_json()).to_string().as_str().into()
    }

    /// `audio.preview_volume`: volume of the song preview in %, 0 = off.
    #[func]
    fn preview_volume(&self) -> i64 {
        i64::from(self.app.preview_volume)
    }

    /// `audio.mic_sensitivity` (1..=10).
    #[func]
    fn mic_sensitivity(&self) -> i64 {
        i64::from(self.app.mic_sensitivity)
    }

    /// Scoring threshold of the current sensitivity in dBFS.
    #[func]
    fn mic_sensitivity_db(&self) -> f64 {
        f64::from(usn_core::capture::sensitivity_db(self.app.mic_sensitivity))
    }

    /// Live keys while singing: step the microphone sensitivity by `delta`; returns the new level.
    #[func]
    fn mic_sensitivity_step(&mut self, delta: i64) -> i64 {
        let fx = self.app.nudge_mic_sensitivity(delta.clamp(-10, 10) as i32);
        self.run_effects(fx);
        i64::from(self.app.mic_sensitivity)
    }

    /// `audio.mic_left` (0) / `audio.mic_right` (1): player of that microphone channel, 0 = unused.
    #[func]
    fn mic_channel(&self, index: i64) -> i64 {
        i64::from(self.app.mic_channels[usize::from(index == 1)])
    }

    /// `audio.voice_level` (#767): player voice slider step at song start, 0..=10.
    #[func]
    fn voice_level(&self) -> i64 {
        i64::from(self.app.voice_level)
    }

    /// `audio.voice_preset` (#767): player voice effect preset index.
    #[func]
    fn voice_preset_saved(&self) -> i64 {
        i64::from(self.app.voice_preset)
    }

    /// `audio.output_offset_ms` (#767): manual output offset in ms.
    #[func]
    fn output_offset_ms(&self) -> i64 {
        i64::from(self.app.output_offset_ms)
    }

    /// `audio.song_vocals`: level of the vocals stem in %.
    #[func]
    fn song_vocals(&self) -> i64 {
        i64::from(self.app.song_vocals)
    }

    #[func]
    fn folder(&self) -> GString {
        self.app.folder.as_deref().unwrap_or("").into()
    }

    #[func]
    fn playing(&self) -> bool {
        self.app.playing()
    }

    /// The sing session is paused: the pause overlay is open.
    #[func]
    fn paused(&self) -> bool {
        self.app.paused()
    }

    /// Audio clock in milliseconds (interpolated between callbacks, capped at one buffer).
    #[func]
    fn clock_ms(&self) -> i64 {
        Reading::ms(self.clock.read(monotonic_ns()).interpolated_frames, RATE) as i64
    }

    /// The key (-6..=6 semitones) the loaded song is sung in; 0 without a song or in its original key.
    #[func]
    fn song_key(&self) -> i64 {
        self.song.as_ref().map_or(0, |l| i64::from(l.song.semitones()))
    }

    /// `{lines, source, synced}` when the song on the play screen is sung without preparation, else empty.
    #[func]
    fn sing_along_json(&self) -> GString {
        match self.sing_along_value() {
            Value::Null => GString::new(),
            v => v.to_string().as_str().into(),
        }
    }

    #[func]
    fn song_loaded(&self) -> bool {
        self.song.is_some()
    }

    /// Catalogued error code when `--usn-song` could not be loaded, else empty.
    #[func]
    fn song_error(&self) -> GString {
        self.song_error.as_deref().unwrap_or("").into()
    }

    /// Code why the song chosen in the list could not be loaded, else empty.
    #[func]
    fn load_error(&self) -> GString {
        self.app.load_error.as_deref().unwrap_or("").into()
    }

    #[func]
    fn backend(&self) -> GString {
        self.driver.as_ref().map(|d| d.backend).unwrap_or("none").into()
    }

    #[func]
    fn xruns(&self) -> i64 {
        self.clock.xruns() as i64
    }

    /// Stop audio and flush on exit.
    #[func]
    fn shutdown(&mut self) {
        self.write_measure();
        self.write_trace();
        self.stop_calibration();
        self.stop_capture();
        self.preview = None;
        self.video = None;
        self.stage = None;
        self.driver = None;
    }
}
