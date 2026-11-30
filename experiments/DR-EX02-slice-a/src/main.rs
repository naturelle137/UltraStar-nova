// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! DR-EX02 slice A spike (Rust + Bevy + cpal/PipeWire + symphonia + fluent-rs). Disposable (ADR-0022).
//! Menu (controller-navigable, de/en) -> note highway at 1080p60 with live pitch -> JSON report.
mod audio;
mod i18n;
mod pitch;

use audio::{Audio, SR};
use bevy::prelude::*;
use bevy::window::{PresentMode, WindowResolution};
use serde_json::json;
use std::sync::atomic::Ordering::Relaxed;

const CURSOR_X: f32 = -600.0;
const PX_PER_S: f32 = 400.0;
const PX_PER_SEMI: f32 = 40.0;

struct Args {
    song: String,
    notes: String,
    report: String,
    locale: String,
    quantum: u32,
    in_match: Option<String>,
    at02_target: Option<String>,
    auto_start_s: Option<f32>,
    novsync: bool,
    stall_ms: u64,
}

fn args() -> Args {
    let mut a = Args { song: String::new(), notes: String::new(), report: "report.json".into(),
        locale: "en".into(), quantum: 0, in_match: None, at02_target: None, auto_start_s: None, novsync: false, stall_ms: 0 };
    let mut it = std::env::args().skip(1);
    while let Some(k) = it.next() {
        let mut v = || it.next().expect("value");
        match k.as_str() {
            "--song" => a.song = v(),
            "--notes" => a.notes = v(),
            "--report" => a.report = v(),
            "--locale" => a.locale = v(),
            "--quantum" => a.quantum = v().parse().unwrap(),
            "--in-match" => a.in_match = Some(v()),
            "--at02-target" => a.at02_target = Some(v()),
            "--auto-start-s" => a.auto_start_s = Some(v().parse().unwrap()),
            "--novsync" => a.novsync = true,
            "--stall-ms" => a.stall_ms = v().parse().unwrap(),
            _ => panic!("unknown arg {k}"),
        }
    }
    a
}

#[derive(Clone, Copy, PartialEq, Debug)]
enum Phase { Menu, Play, Done }

#[derive(Resource)]
struct Game {
    phase: Phase,
    sel: usize,
    cat: i18n::Catalog,
    audio: Audio,
    notes: Vec<(f32, f32, i32, f32)>, // start, end, semitone, f0
    song_len_s: f32,
    dts: Vec<f32>,
    events: Vec<(f64, String)>,
    wall: std::time::Instant,
    play_started: Option<std::time::Instant>,
    done_at: Option<f32>,
    args: Args,
    at02: Option<std::process::Child>,
    window_px: (u32, u32),
    scale: f32,
}

#[derive(Component)] struct NoteSprite(usize);
#[derive(Component)] struct Cursor;
#[derive(Component)] struct Title;
#[derive(Component)] struct Items;
#[derive(Component)] struct Hud;

fn main() {
    let a = args();
    let pcm = audio::decode_wav(&a.song);
    let song_len_s = pcm.len() as f32 / SR as f32;
    let audio = audio::start(pcm, a.quantum, a.in_match.as_deref(), a.stall_ms).unwrap_or_else(|e| {
        eprintln!("AUDIO START FAILED: {e}");
        std::process::exit(4)
    });
    let nj: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(&a.notes).unwrap()).unwrap();
    let notes = nj["notes"].as_array().unwrap().iter().map(|n| (
        n["start_s"].as_f64().unwrap() as f32, n["end_s"].as_f64().unwrap() as f32,
        n["pitch"].as_i64().unwrap() as i32, n["f0_hz"].as_f64().unwrap() as f32)).collect();
    let present = if a.novsync { PresentMode::AutoNoVsync } else { PresentMode::Fifo };
    let game = Game { phase: Phase::Menu, sel: 0, cat: i18n::Catalog::new(&a.locale), audio, notes, song_len_s,
        dts: vec![], events: vec![], wall: std::time::Instant::now(), play_started: None, done_at: None,
        args: a, at02: None, window_px: (0, 0), scale: 0.0 };
    App::new()
        .add_plugins(DefaultPlugins.set(WindowPlugin {
            primary_window: Some(Window {
                title: "UltraStar nova DR-EX02 slice A".into(),
                resolution: WindowResolution::new(1920, 1080).with_scale_factor_override(1.0),
                resizable: false,
                present_mode: present,
                ..default()
            }),
            ..default()
        }))
        .insert_resource(game)
        .insert_resource(ClearColor(Color::srgb(0.05, 0.05, 0.1)))
        .add_systems(Startup, setup)
        .add_systems(Update, (input, update).chain())
        .run();
}

fn txt(s: &str, size: f32, x: f32, y: f32) -> impl Bundle {
    (Text2d::new(s), TextFont { font_size: bevy::text::FontSize::Px(size), ..default() }, Transform::from_xyz(x, y, 2.0))
}

fn setup(mut commands: Commands, g: Res<Game>) {
    commands.spawn(Camera2d);
    for (i, n) in g.notes.iter().enumerate() {
        commands.spawn((NoteSprite(i),
            Sprite::from_color(Color::srgb(0.2, 0.6, 1.0), Vec2::new((n.1 - n.0) * PX_PER_S, 30.0)),
            Transform::from_xyz(5000.0, n.2 as f32 * PX_PER_SEMI, 0.0)));
    }
    commands.spawn((Cursor, Sprite::from_color(Color::srgb(1.0, 0.8, 0.1), Vec2::new(24.0, 24.0)),
        Transform::from_xyz(CURSOR_X, 5000.0, 1.0)));
    commands.spawn((Title, txt("", 48.0, 0.0, 300.0)));
    commands.spawn((Items, txt("", 40.0, 0.0, 0.0)));
    commands.spawn((Hud, txt("", 32.0, 0.0, -300.0)));
}

fn log(g: &mut Game, s: String) {
    let t = g.wall.elapsed().as_secs_f64();
    eprintln!("[{t:7.3}] {s}");
    g.events.push((t, s));
}

fn input(mut g: ResMut<Game>, mut stick: Local<f32>, pads: Query<(Entity, &Gamepad)>, new_pads: Query<&Gamepad, Added<Gamepad>>, keys: Res<ButtonInput<KeyCode>>) {
    for p in &new_pads { let n = p.vendor_id().zip(p.product_id()); log(&mut g, format!("gamepad connected {n:?}")); }
    if g.phase != Phase::Menu { return; }
    let mut up = keys.just_pressed(KeyCode::ArrowUp);
    let mut down = keys.just_pressed(KeyCode::ArrowDown);
    let mut ok = keys.just_pressed(KeyCode::Enter);
    let mut src = "keyboard";
    for (_, p) in &pads {
        if p.just_pressed(GamepadButton::DPadUp) { up = true; src = "gamepad"; }
        if p.just_pressed(GamepadButton::DPadDown) { down = true; src = "gamepad"; }
        if p.just_pressed(GamepadButton::South) { ok = true; src = "gamepad"; }
        let y = p.get(GamepadAxis::LeftStickY).unwrap_or(0.0); // Bevy: up is positive
        if y > 0.6 && *stick <= 0.6 { up = true; src = "gamepad-stick"; }
        if y < -0.6 && *stick >= -0.6 { down = true; src = "gamepad-stick"; }
        *stick = y;
    }
    if let Some(at) = g.args.auto_start_s {
        if g.wall.elapsed().as_secs_f32() > at { ok = true; g.sel = 0; src = "auto-start"; }
    }
    if up { g.sel = 0; log(&mut g, format!("input {src} up -> sel 0")); }
    if down { g.sel = 1; log(&mut g, format!("input {src} down -> sel 1")); }
    if ok {
        let sel = g.sel;
        log(&mut g, format!("input {src} confirm sel {sel}"));
        if g.sel == 1 {
            g.cat.toggle();
            let l = g.cat.locale().to_string();
            log(&mut g, format!("locale -> {l}"));
        } else {
            g.phase = Phase::Play;
            g.play_started = Some(std::time::Instant::now());
            let sh = g.audio.shared.clone();
            sh.go_in_samples.store(sh.in_samples.load(Relaxed), Relaxed);
            sh.go.store(true, Relaxed);
            if let Some(tgt) = g.args.at02_target.clone() {
                let c = std::process::Command::new("pw-play").args(["--target", &tgt, &g.args.song]).spawn();
                match c { Ok(ch) => { log(&mut g, format!("AT-02: pw-play pid {} -> {tgt}", ch.id())); g.at02 = Some(ch); }
                          Err(e) => log(&mut g, format!("AT-02 spawn failed: {e}")) }
            }
            log(&mut g, "play start".into());
        }
    }
}

fn update(mut g: ResMut<Game>, adapter: Option<Res<bevy::render::renderer::RenderAdapterInfo>>, mut logged: Local<bool>, time: Res<Time>, windows: Query<&Window>,
    mut notes: Query<(&NoteSprite, &mut Transform), (Without<Cursor>, Without<Title>, Without<Items>, Without<Hud>)>,
    mut cursor: Query<&mut Transform, (With<Cursor>, Without<NoteSprite>, Without<Title>, Without<Items>, Without<Hud>)>,
    mut texts: ParamSet<(Query<&mut Text2d, With<Title>>, Query<&mut Text2d, With<Items>>, Query<&mut Text2d, With<Hud>>)>,
    mut exit: MessageWriter<AppExit>,
) {
    if !*logged {
        if let Some(a) = adapter { *logged = true; log(&mut g, format!("render adapter: {} / {:?} / {}", a.name, a.backend, a.driver)); }
    }
    if let Ok(w) = windows.single() { g.window_px = (w.physical_width(), w.physical_height()); g.scale = w.scale_factor(); }
    let sh = g.audio.shared.clone();
    let t = sh.played_frames.load(Relaxed) as f32 / SR as f32;
    let f0 = f32::from_bits(sh.f0_bits.load(Relaxed));
    texts.p0().single_mut().map(|mut x| x.0 = g.cat.t("menu-title", &[])).ok();
    let (menu_txt, hud) = match g.phase {
        Phase::Menu => {
            let m = |i: usize, id: &str| format!("{} {}", if g.sel == i { ">" } else { " " }, g.cat.t(id, &[]));
            (format!("{}\n{}", m(0, "menu-start"), m(1, "menu-language")), String::new())
        }
        Phase::Play => {
            let ahead = g.notes.iter().filter(|n| n.0 > t && n.0 < t + 4.0).count() as i64;
            (String::new(), format!("{}   |   {}", g.cat.t("hud-notes", &[("n", ahead.into())]),
                g.cat.t("hud-pitch", &[("hz", format!("{f0:.1}").into())])))
        }
        Phase::Done => (g.cat.t("done", &[]), String::new()),
    };
    texts.p1().single_mut().map(|mut x| x.0 = menu_txt).ok();
    texts.p2().single_mut().map(|mut x| x.0 = hud).ok();
    if g.phase == Phase::Play {
        for (n, mut tr) in &mut notes {
            let (s, e, _, _) = g.notes[n.0];
            tr.translation.x = CURSOR_X + ((s + e) / 2.0 - t) * PX_PER_S;
        }
        if let Ok(mut c) = cursor.single_mut() {
            if f0 > 0.0 {
                c.translation.y = pitch::cents(f0, 261.6256) / 100.0 * PX_PER_SEMI;
            } else { c.translation.y = 5000.0; }
        }
        if sh.out_cb.load(Relaxed) > 0 { g.dts.push(time.delta_secs()); }
        if t > g.song_len_s + 0.5 {
            g.phase = Phase::Done;
            g.done_at = Some(g.wall.elapsed().as_secs_f32());
        }
    }
    if g.phase == Phase::Done && g.wall.elapsed().as_secs_f32() > g.done_at.unwrap() + 0.3 {
        write_report(&mut g);
        exit.write(AppExit::Success);
    }
}

fn pct(v: &[f32], p: f32) -> f32 { if v.is_empty() { 0.0 } else { v[((v.len() - 1) as f32 * p) as usize] } }

fn write_report(g: &mut Game) {
    let mut d: Vec<f32> = g.dts.iter().skip(30).copied().collect();
    let n = d.len();
    let mean = d.iter().sum::<f32>() / n.max(1) as f32;
    d.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let over_20ms = d.iter().filter(|x| **x > 0.020).count();
    let sh = &g.audio.shared;
    // Pitch diagnostic: voiced frames vs truth notes; scan a time lag (pw-play start + path latency).
    let frames: Vec<(f64, f32)> = sh.frames.lock().unwrap().iter().map(|(t, f)| (*t - pitch::WINDOW as f64 / SR as f64 / 2.0 - 0.0, *f)).collect();
    let go_t = sh.go_in_samples.load(Relaxed) as f64 / SR as f64;
    let truth = |t: f64| g.notes.iter().find(|n| t >= n.0 as f64 && t < n.1 as f64).map(|n| n.3);
    // score = fraction of compared voiced frames within 50 cents of the truth note
    let mut best = (-1.0f64, 0.0f64, 0usize, 0.0f64); // (within50, lag, compared, median |cents|)
    for lag_ms in (0..1500).step_by(5) {
        let lag = lag_ms as f64 / 1000.0;
        let mut errs: Vec<f64> = vec![];
        for (t, f) in &frames {
            if *f <= 0.0 { continue; }
            if let Some(r) = truth(*t - go_t - lag) { errs.push((pitch::cents(*f, r) as f64).abs()); }
        }
        if errs.len() < 20 { continue; }
        let w = errs.iter().filter(|e| **e <= 50.0).count() as f64 / errs.len() as f64;
        if w > best.0 {
            errs.sort_by(|a, b| a.partial_cmp(b).unwrap());
            best = (w, lag, errs.len(), errs[errs.len() / 2]);
        }
    }
    let voiced = frames.iter().filter(|f| f.1 > 0.0).count();
    let rss = std::fs::read_to_string("/proc/self/status").unwrap_or_default().lines()
        .find(|l| l.starts_with("VmHWM")).map(|l| l.to_string()).unwrap_or_default();
    let r = json!({
        "audio": { "info": sh_info(g), "out_callbacks": sh.out_cb.load(Relaxed), "in_callbacks": sh.in_cb.load(Relaxed),
            "xrun_events_backend": sh.xrun_events.load(Relaxed), "other_errors": sh.other_errors.load(Relaxed),
            "out_gap_events": sh.out_gap_events.load(Relaxed), "in_gap_events": sh.in_gap_events.load(Relaxed),
            "out_max_gap_us": sh.out_max_gap_us.load(Relaxed), "in_max_gap_us": sh.in_max_gap_us.load(Relaxed),
            "out_frames_per_cb_max": sh.out_frames_per_cb_max.load(Relaxed), "in_frames_per_cb_max": sh.in_frames_per_cb_max.load(Relaxed),
            "out_latency_us_last": sh.out_latency_us_last.load(Relaxed), "in_latency_us_last": sh.in_latency_us_last.load(Relaxed),
            "messages": sh.msgs.lock().unwrap().iter().take(20).cloned().collect::<Vec<_>>() },
        "pitch": { "frames": frames.len(), "voiced": voiced,
            "within_50_cents_at_best_lag": best.0, "median_abs_cents_at_best_lag": best.3,
            "best_lag_s": best.1, "compared_frames": best.2 },
        "render": { "window_px": g.window_px, "scale_factor": g.scale, "frames": n, "mean_frametime_ms": mean * 1e3,
            "p50_ms": pct(&d, 0.5) * 1e3, "p95_ms": pct(&d, 0.95) * 1e3, "p99_ms": pct(&d, 0.99) * 1e3,
            "max_ms": pct(&d, 1.0) * 1e3, "frames_over_20ms": over_20ms, "mean_fps": 1.0 / mean.max(1e-9) },
        "i18n_locale_final": g.cat.locale(), "events": g.events, "peak_rss": rss,
    });
    std::fs::write(&g.args.report, serde_json::to_string_pretty(&r).unwrap()).unwrap();
    if let Some(c) = g.at02.as_mut() { let _ = c.kill(); }
}

fn sh_info(g: &Game) -> Vec<String> { g.audio.info.clone() }
