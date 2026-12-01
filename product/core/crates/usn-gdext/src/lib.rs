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
        }
    }
}

impl UsnApp {
    fn emit(&self, ev: Event) {
        self.log.emit(monotonic_ms(), &ev);
    }

    fn start_audio(&mut self) {
        let clock = Arc::new(AudioClock::new(RATE));
        let driver = match self.audio_pref.as_str() {
            "null" => Ok(audio::start_null(Arc::clone(&clock))),
            _ => Self::start_device(&clock).or_else(|e| {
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
            }
            Err(e) => godot_error!("usn: audio start failed: {e}"),
        }
    }

    #[cfg(feature = "device")]
    fn start_device(clock: &Arc<AudioClock>) -> Result<Driver, String> {
        audio::start_device(Arc::clone(clock))
    }

    #[cfg(not(feature = "device"))]
    fn start_device(_: &Arc<AudioClock>) -> Result<Driver, String> {
        Err("built without feature device".into())
    }

    fn apply(&mut self, cmd: Command) -> Value {
        let (reply, fx) = self.app.dispatch(cmd);
        for e in fx {
            match e {
                Effect::ScreenChanged(s) => {
                    self.emit(Event::Readiness { state: format!("screen.{}", s.id()) })
                }
                Effect::SongSelected { song, rep } => {
                    self.emit(Event::TSel { song: song.into(), rep })
                }
                Effect::StartAudio => self.start_audio(),
                Effect::StopAudio => {
                    self.driver = None;
                    self.t_play_pending = false;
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
        match reply {
            Reply::Ok => json!({"ok": true}),
            Reply::Err(code) => json!({"ok": false, "error": code}),
            Reply::State => json!({"ok": true, "state": self.state()}),
        }
    }

    /// Preference problems become readiness events (`prefs.*`); nothing else leaves the module.
    fn flush_prefs_events(&mut self) {
        let events = self.prefs.as_mut().map(|p| std::mem::take(&mut p.events)).unwrap_or_default();
        for state in events {
            self.emit(Event::Readiness { state });
        }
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
    /// `--usn-measure=SECONDS`, `--usn-measure-out=PATH`.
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

    /// UI input (same commands as the control interface). `name`: navigate|select|start|abort|quit.
    #[func]
    fn input(&mut self, name: GString, dir: GString) {
        self.last_input_ms = Some(monotonic_ms());
        let cmd = match (name.to_string().as_str(), dir.to_string().as_str()) {
            ("navigate", "up") => Command::Navigate(Dir::Up),
            ("navigate", _) => Command::Navigate(Dir::Down),
            ("select", _) => Command::Select,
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

    /// Report that the input at `last_input_ms` is now presented (event `ui_presented`).
    #[func]
    fn presented(&mut self) {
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
        self.driver = None;
    }
}
