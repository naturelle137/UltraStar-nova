// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! GDExtension boundary (ADR-0028): the `UsnApp` node owns the product core for a Godot scene.
//! GDScript only renders state and forwards input; the audio clock, event log, state machine and
//! control interface are Rust. No user-facing text crosses this boundary, only ids (DR-IF15).

use godot::prelude::*;
use serde_json::{json, Value};
use std::collections::VecDeque;
use std::path::PathBuf;
use std::sync::mpsc::{channel, Receiver};
use std::sync::Arc;
use usn_core::app::{App, Effect, Reply};
use usn_core::audio::{self, Driver, RATE};
use usn_core::clock::{AudioClock, Reading};
use usn_core::control::{self, Command, Dir};
use usn_core::eventlog::{Event, EventLog, Source};
use usn_core::measure::{Recorder, Sample};
use usn_core::platform::{self, monotonic_ms, monotonic_ns};
use usn_core::prefs::Prefs;
use usn_core::playback::Playback;
use usn_core::song::Song;
use usn_core::wav::Pcm;

struct UsnExt;

#[gdextension]
unsafe impl ExtensionLibrary for UsnExt {}

#[derive(GodotClass)]
#[class(base=Node)]
struct UsnApp {
    base: Base<Node>,
    app: App,
    prefs: Option<Prefs>,
    clock: Arc<AudioClock>,
    log: Arc<EventLog>,
    driver: Option<Driver>,
    audio_pref: String,
    control: Option<Receiver<String>>,
    effects: VecDeque<String>,
    t_play_pending: bool,
    xruns_logged: u64,
    last_input_ms: Option<u64>,
    measure: Option<Measure>,
    song: Option<Loaded>,
    song_error: Option<String>,
    playback: Option<Playback>,
    trace_path: Option<PathBuf>,
    period_ms: f64,
    frames: u64,
}

/// A song read from disk at startup, before any playback: the audio callback never does I/O.
struct Loaded {
    id: String,
    song: Song,
    pcm: Arc<Pcm>,
}

struct Measure {
    until_ns: u64,
    out: PathBuf,
    rec: Recorder,
    started_ns: u64,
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
            app: App::default(),
            prefs: None,
            clock: Arc::new(AudioClock::new(RATE)),
            log: Arc::new(log),
            driver: None,
            audio_pref: "auto".into(),
            control: None,
            effects: VecDeque::new(),
            t_play_pending: false,
            xruns_logged: 0,
            last_input_ms: None,
            measure: None,
            song: None,
            song_error: None,
            playback: None,
            trace_path: None,
            period_ms: usn_core::playback::DEFAULT_PERIOD_MS,
            frames: 0,
        }
    }
}

impl UsnApp {
    fn emit(&self, ev: Event) {
        self.log.emit(monotonic_ms(), &ev);
    }

    fn start_audio(&mut self) {
        let pcm = self.song.as_ref().map(|l| Arc::clone(&l.pcm));
        let clock = Arc::new(AudioClock::new(RATE));
        let driver = match self.audio_pref.as_str() {
            "null" => Ok(audio::start_null(Arc::clone(&clock))),
            _ => Self::start_device(&clock, pcm).or_else(|e| {
                if self.audio_pref == "device" {
                    Err(e)
                } else {
                    godot_warn!("usn: no audio device ({e}); using null driver");
                    Ok(audio::start_null(Arc::clone(&clock)))
                }
            }),
        };
        match driver {
            Ok(d) => {
                self.clock = clock;
                self.xruns_logged = 0;
                self.t_play_pending = true;
                self.driver = Some(d);
                self.playback = self.song.as_ref().map(|l| {
                    let mut p = Playback::new(l.song.clone());
                    p.set_period_ms(self.period_ms);
                    p
                });
            }
            Err(e) => godot_error!("usn: audio start failed: {e}"),
        }
    }

    #[cfg(feature = "device")]
    fn start_device(clock: &Arc<AudioClock>, pcm: Option<Arc<Pcm>>) -> Result<Driver, String> {
        audio::start_device(Arc::clone(clock), pcm)
    }

    #[cfg(not(feature = "device"))]
    fn start_device(_: &Arc<AudioClock>, _: Option<Arc<Pcm>>) -> Result<Driver, String> {
        Err("built without feature device".into())
    }

    fn apply(&mut self, cmd: Command) -> Value {
        if let (Command::Start, Some(code)) = (&cmd, &self.song_error) {
            return json!({"ok": false, "error": code});
        }
        let (reply, fx) = self.app.dispatch(cmd);
        self.run_effects(fx);
        match reply {
            Reply::Ok => json!({"ok": true}),
            Reply::Err(code) => json!({"ok": false, "error": code}),
            Reply::State => json!({"ok": true, "state": self.state()}),
        }
    }

    fn run_effects(&mut self, fx: Vec<Effect>) {
        for e in fx {
            match e {
                Effect::ScreenChanged(s) => {
                    self.emit(Event::Readiness { state: format!("screen.{}", s.id()) })
                }
                Effect::SongSelected { song, rep } => {
                    let id = self.song.as_ref().map_or(song, |l| l.id.as_str());
                    self.emit(Event::TSel { song: id.into(), rep })
                }
                Effect::SongPicked { id, rep } => self.emit(Event::TSel { song: id, rep }),
                Effect::StartAudio => self.start_audio(),
                Effect::StopAudio => {
                    self.driver = None;
                    self.t_play_pending = false;
                    self.write_trace();
                }
                Effect::SetLocale(l) => {
                    if let Some(p) = self.prefs.as_mut() {
                        p.set_locale(l);
                    }
                    self.effects.push_back(format!("locale:{l}"));
                }
                Effect::SetFolder(f) => {
                    if let Some(p) = self.prefs.as_mut() {
                        p.set_folder(&f);
                    }
                }
                Effect::PickFolder => self.effects.push_back("pick-folder".into()),
                Effect::Quit => self.effects.push_back("quit".into()),
            }
        }
        self.flush_prefs_events();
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

    /// Read the song once at startup: classic .txt -> song model, then its audio into memory.
    fn load_song(txt: &str, audio: Option<&str>) -> Result<Loaded, String> {
        let bytes = std::fs::read(txt).map_err(|_| "song-unreadable".to_string())?;
        let song = Song::from_txt(&bytes)?;
        let audio_path = audio.map(PathBuf::from).unwrap_or_else(|| {
            std::path::Path::new(txt).parent().unwrap_or(std::path::Path::new(".")).join(&song.audio)
        });
        let pcm = Pcm::parse(&std::fs::read(audio_path).map_err(|_| "audio-unreadable".to_string())?)?;
        // path-independent id without title or file name (event log carries no free text)
        let h = bytes.iter().fold(0xcbf29ce484222325u64, |h, b| (h ^ u64::from(*b)).wrapping_mul(0x100000001b3));
        Ok(Loaded { id: format!("song-{h:016x}"), song, pcm: Arc::new(pcm) })
    }

    fn state(&self) -> Value {
        let r = self.clock.read(monotonic_ns());
        json!({
            "schema": "usn.state/0",
            "screen": self.app.screen.id(),
            "focus": self.app.screen.items().get(self.app.focus).copied(),
            "locale": self.app.locale,
            "folder": self.app.folder,
            "playing": self.app.playing,
            "song": self.song.as_ref().map(|l| json!({"id": l.id, "lines": l.song.lines.len(), "notes": l.song.note_count()})),
            "song_error": self.song_error,
            "songs": self.app.songs.to_json(self.app.chosen.as_ref()),
            "selected_song": self.app.chosen.as_ref().map(|c| c.id.as_str()),
            "frames": self.frames,
            "audio_backend": self.driver.as_ref().map(|d| d.backend),
            "clock_ms": Reading::ms(r.interpolated_frames, RATE),
            "xruns": self.clock.xruns(),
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
    /// `--usn-song=TXT`, `--usn-song-audio=WAV`, `--usn-present-trace=PATH`,
    /// `--usn-scan-delay-ms=N` (test hook: the library scan starts N ms late).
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
            match Self::load_song(txt, arg(&args, "--usn-song-audio")) {
                Ok(l) => self.song = Some(l),
                Err(code) => {
                    godot_error!("usn: song {code}");
                    self.song_error = Some(code);
                }
            }
        }
        self.trace_path = arg(&args, "--usn-present-trace").map(PathBuf::from);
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
        let prefs = Prefs::open(&dir);
        self.app = App::with_prefs(prefs.locale(), prefs.folder());
        if let Some(ms) = arg(&args, "--usn-scan-delay-ms").and_then(|v| v.parse().ok()) {
            self.app.scan_delay = std::time::Duration::from_millis(ms);
        }
        self.prefs = Some(prefs);
        self.flush_prefs_events();
        self.emit(Event::Readiness { state: "screen.menu".into() });
    }

    /// The user chose a song folder in the scene's dialog (same command as the control interface).
    #[func]
    fn choose_folder(&mut self, path: GString) {
        self.last_input_ms = Some(monotonic_ms());
        self.apply(Command::Folder(path.to_string()));
    }

    /// UI input (same commands as the control interface). `name`: navigate|page|sort|select|start|abort|quit.
    #[func]
    fn input(&mut self, name: GString, dir: GString) {
        self.last_input_ms = Some(monotonic_ms());
        let cmd = match (name.to_string().as_str(), dir.to_string().as_str()) {
            ("navigate", "up") => Command::Navigate(Dir::Up),
            ("navigate", _) => Command::Navigate(Dir::Down),
            ("select", _) => Command::Select,
            ("page", "up") => Command::Page(Dir::Up),
            ("page", _) => Command::Page(Dir::Down),
            ("sort", _) => Command::Sort,
            ("start", _) => Command::Start,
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
        if let Some(state) = self.app.poll_songs() {
            self.emit(Event::Readiness { state: state.into() });
        }
        let now = monotonic_ns();
        let r = self.clock.read(now);
        if self.t_play_pending && r.frames > 0 {
            self.t_play_pending = false;
            self.emit(Event::TPlay);
        }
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
        let (Some(pb), true) = (self.playback.as_mut(), self.app.playing) else { return GString::new() };
        let r = self.clock.read(monotonic_ns());
        if let Some(o) = self.clock.origin_ns() {
            pb.set_song_origin_ms(o as f64 / 1e6);
        }
        match pb.frame(r.interpolated_frames as f64 / f64::from(RATE)) {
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
        if let Some(pb) = self.playback.as_mut() {
            let now_ms = monotonic_ns() as f64 / 1e6;
            for ev in pb.presented(now_ms) {
                self.log.emit(monotonic_ms(), &ev);
            }
            if pb.ended() && self.app.playing {
                self.emit(Event::Readiness { state: "song.end".into() });
                let fx = self.app.song_ended();
                self.run_effects(fx);
            }
        }
        if let Some(t) = self.last_input_ms.take() {
            self.emit(Event::UiPresented { input_t_ms: t });
        }
    }

    /// Effects for the scene: `locale:<id>`, `pick-folder` and `quit`.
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
        self.app.songs.to_json(self.app.chosen.as_ref()).to_string().as_str().into()
    }

    #[func]
    fn items(&self) -> PackedStringArray {
        self.app.screen.items().iter().map(|s| GString::from(*s)).collect()
    }

    #[func]
    fn focus(&self) -> i64 {
        self.app.focus as i64
    }

    #[func]
    fn locale(&self) -> GString {
        self.app.locale.into()
    }

    #[func]
    fn folder(&self) -> GString {
        self.app.folder.as_deref().unwrap_or("").into()
    }

    #[func]
    fn playing(&self) -> bool {
        self.app.playing
    }

    /// Audio clock in milliseconds (interpolated between callbacks, capped at one buffer).
    #[func]
    fn clock_ms(&self) -> i64 {
        Reading::ms(self.clock.read(monotonic_ns()).interpolated_frames, RATE) as i64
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
        self.driver = None;
    }
}
