// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! DR-IF10 contract tests and boundary scans for the product core (WP-M1-52).

use serde_json::Value;
use std::path::{Path, PathBuf};
use usn_core::app::{App, Screen};
use usn_core::clock::AudioClock;
use usn_core::control::{self, Command};
use usn_core::eventlog::{Event, EventLog, Source, SCHEMA};

fn repo() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../..")
}

fn rust_sources(dir: &Path, out: &mut Vec<PathBuf>) {
    for e in std::fs::read_dir(dir).unwrap() {
        let p = e.unwrap().path();
        if p.is_dir() {
            rust_sources(&p, out);
        } else if p.extension().is_some_and(|x| x == "rs") {
            out.push(p);
        }
    }
}

fn product_sources() -> Vec<PathBuf> {
    let mut v = Vec::new();
    rust_sources(&repo().join("product/core/crates"), &mut v);
    v
}

#[derive(Clone, Default)]
struct Buf(std::sync::Arc<std::sync::Mutex<Vec<u8>>>);
impl std::io::Write for Buf {
    fn write(&mut self, b: &[u8]) -> std::io::Result<usize> {
        self.0.lock().unwrap().extend_from_slice(b);
        Ok(b.len())
    }
    fn flush(&mut self) -> std::io::Result<()> {
        Ok(())
    }
}

/// Every emitted event matches its definition in tests/conformance/eventlog/schema-v0.json
/// (required keys present, no extra keys, const values equal). The full validator is
/// `usn-eventlog validate`, run against a real headless session by product/tests/test_headless.py.
#[test]
fn every_event_kind_matches_the_conformance_schema() {
    let schema: Value =
        serde_json::from_str(&std::fs::read_to_string(repo().join("tests/conformance/eventlog/schema-v0.json")).unwrap())
            .unwrap();
    let buf = Buf::default();
    let log = EventLog::new(Box::new(buf.clone()), 0);
    let evs = [
        Event::TSel { song: "tone-440".into(), rep: 1 },
        Event::TPlay,
        Event::LineShown { line: 1, first_note_ms: 0 },
        Event::NoteShown { line: 1, note: 1 },
        Event::OnsetDetected { pos_ms: 0 },
        Event::Xrun { source: Source::Capture },
        Event::Xrun { source: Source::Playback },
        Event::Readiness { state: "screen.menu".into() },
        Event::PrepChunkDone { chunk: 0 },
        Event::UiPresented { input_t_ms: 0 },
    ];
    for (i, e) in evs.iter().enumerate() {
        log.emit(i as u64, e).expect("accepted");
    }
    let text = String::from_utf8(buf.0.lock().unwrap().clone()).unwrap();
    assert!(text.ends_with('\n'));
    let mut seen = std::collections::BTreeSet::new();
    let mut last = 0;
    for (n, line) in text.lines().enumerate() {
        let v: Value = serde_json::from_str(line).unwrap();
        let kind = v["kind"].as_str().unwrap();
        if n == 0 {
            assert_eq!(kind, "log_start");
            assert_eq!(v["schema"], SCHEMA);
        }
        let def = &schema["$defs"][kind];
        assert!(def.is_object(), "kind {kind} not in schema");
        let props = def["properties"].as_object().unwrap();
        for k in v.as_object().unwrap().keys() {
            assert!(props.contains_key(k), "{kind}: extra key {k}");
        }
        for r in def["required"].as_array().unwrap() {
            assert!(v.get(r.as_str().unwrap()).is_some(), "{kind}: missing {r}");
        }
        for (k, p) in props {
            if let Some(c) = p.get("const") {
                assert_eq!(&v[k], c, "{kind}.{k}");
            }
        }
        let t = v["t_ms"].as_u64().unwrap();
        assert!(t >= last);
        last = t;
        seen.insert(kind.to_string());
    }
    let defined: std::collections::BTreeSet<String> =
        schema["$defs"].as_object().unwrap().keys().cloned().collect();
    assert_eq!(seen, defined, "product emits every kind of schema v0");
}

#[test]
fn schema_id_matches_the_validator() {
    let s = std::fs::read_to_string(repo().join("tests/conformance/eventlog/schema-v0.json")).unwrap();
    assert!(s.contains(SCHEMA));
}

#[test]
fn scripted_session_follows_the_user_flow() {
    let script = [
        r#"{"cmd":"folder","path":"/songs"}"#,
        r#"{"cmd":"navigate","dir":"down"}"#,
        r#"{"cmd":"select"}"#,
        r#"{"cmd":"setting","key":"locale","value":"en"}"#,
        r#"{"cmd":"state"}"#,
    ];
    let mut app = App::default();
    app.skip_start();
    for l in script {
        let cmd: Command = control::parse(l).unwrap();
        let (_, _) = app.dispatch(cmd);
    }
    assert_eq!(app.screen, Screen::Settings);
    assert_eq!(app.locale, "en");
    assert_eq!(app.folder.as_deref(), Some("/songs"));
}

/// Deterministic clock test: scripted callbacks with injected time, no device, no sleeping.
#[test]
fn clock_is_deterministic_for_a_scripted_callback_series() {
    let run = || {
        let c = AudioClock::new(48_000);
        let mut out = Vec::new();
        for i in 1..=100u64 {
            c.advance(480, i * 10_000_000);
            out.push(c.read(i * 10_000_000 + 3_000_000));
        }
        out
    };
    let (a, b) = (run(), run());
    assert_eq!(a, b);
    assert_eq!(a[99].frames, 48_000);
    assert_eq!(a[99].interpolated_frames, 48_000 + 144);
    assert!(a.windows(2).all(|w| w[1].interpolated_frames > w[0].interpolated_frames));
}

/// DR-IF16 / DR-AP07: OS-specific constructs only inside the platform layer.
#[test]
fn os_specific_code_is_only_in_the_platform_layer() {
    let forbidden = ["cfg(target_os", "cfg(unix", "cfg(windows", "target_family", "/proc/", "XDG_", "std::os::", "libc::"];
    let mut bad = Vec::new();
    for p in product_sources() {
        if p.components().any(|c| c.as_os_str() == "platform") {
            continue;
        }
        let text = std::fs::read_to_string(&p).unwrap();
        for f in forbidden {
            if text.contains(f) {
                bad.push(format!("{}: {f}", p.display()));
            }
        }
    }
    assert!(bad.is_empty(), "OS-specific code outside platform layer: {bad:?}");
}

/// DR-IF10 invariant: no network listener in the game. Static part; the runtime part (no inet socket in a
/// running headless process, also while the song wishes run) is product/tests/test_headless.py and
/// test_wishes.py. The one exception is the LAN helper of the song wishes (PFS-58, crate `wish`): a process
/// of its own that the game starts only while its setting is on. The game's crates must not use its code.
#[test]
fn product_sources_contain_no_network_api() {
    let forbidden = ["std::net", "TcpListener", "UdpSocket", "TcpStream", "tokio", "hyper", "reqwest", "WebSocket", "ENetMultiplayerPeer", "HTTPRequest"];
    let helper = repo().join("product/core/crates/wish");
    let mut bad = Vec::new();
    for p in product_sources() {
        if p.starts_with(&helper) {
            continue;
        }
        let text = std::fs::read_to_string(&p).unwrap();
        for f in forbidden {
            if text.contains(f) {
                bad.push(format!("{}: {f}", p.display()));
            }
        }
    }
    assert!(bad.is_empty(), "network API in product: {bad:?}");
    // the helper is a program the game starts, never a library it links
    for krate in std::fs::read_dir(repo().join("product/core/crates")).unwrap().map(|e| e.unwrap().path()) {
        if krate == helper {
            continue;
        }
        let manifest = std::fs::read_to_string(krate.join("Cargo.toml")).unwrap_or_default();
        assert!(!manifest.contains("usn-wish"), "{} links the helper of the song wishes", krate.display());
    }
}

fn core_src(name: &str) -> String {
    std::fs::read_to_string(repo().join("product/core/crates/usn-core/src").join(name)).unwrap()
}

/// DR-AP03: song time is the audio clock only. The playback and song modules take the song time
/// as an argument; they hold no clock, timer or sleep of their own.
#[test]
fn song_time_has_no_wall_clock_source() {
    for f in ["playback.rs", "song.rs"] {
        let text = core_src(f);
        for bad in ["Instant", "SystemTime", "monotonic_ns", "platform::", "sleep", "std::fs", "std::thread"] {
            assert!(!text.contains(bad), "{f} uses {bad}");
        }
    }
    // the output callback (audio.rs) reads decoded memory only: no file or network access
    assert!(!core_src("audio.rs").contains("std::fs"));
}

/// ADR-0028: consumers read only the song model. Only `song.rs` touches the classic codec; the
/// presentation side (playback) and the timeline see the model JSON.
#[test]
fn only_the_song_module_reads_the_classic_txt() {
    for f in ["playback.rs", "app.rs", "clock.rs", "audio.rs", "eventlog.rs", "wav.rs"] {
        let text = core_src(f);
        assert!(!text.contains("usn_codec::parse") && !text.contains("usn_codec::model"), "{f} reads the codec directly");
    }
    let gdext = std::fs::read_to_string(repo().join("product/core/crates/usn-gdext/src/lib.rs")).unwrap();
    assert!(!gdext.contains("usn_codec"), "the scene boundary reads the model through Song only");
}

/// Every DS-FIX fixture that is not a defect plays to its end through the model; defects are
/// refused with a catalogued code. The trace of a finished run is a valid presentation trace.
#[test]
fn ds_fix_fixtures_play_end_to_end_through_the_model() {
    use usn_core::playback::Playback;
    use usn_core::song::Song;
    let dir = repo().join("tests/fixtures/txt");
    let (mut played, mut refused) = (0, 0);
    for e in std::fs::read_dir(dir).unwrap() {
        let case = e.unwrap().path();
        let bytes = std::fs::read(case.join("input.txt")).unwrap();
        let name = case.file_name().unwrap().to_string_lossy().to_string();
        let song = match Song::from_txt(&bytes) {
            Ok(s) => s,
            Err(code) => {
                assert!(code.starts_with("RC-") || code == "model-invalid", "{name}: {code}");
                refused += 1;
                continue;
            }
        };
        let mut pb = Playback::new(song);
        let n = pb.song.note_count();
        let (mut t, mut now) = (0.0, 5_000.0);
        while !pb.ended() {
            pb.frame(t, now).unwrap();
            pb.presented(now);
            t += 1.0 / 60.0;
            now += 1000.0 / 60.0;
            assert!(t < 600.0, "{name}: never ends");
        }
        let trace = pb.trace().unwrap();
        assert_eq!(usn_presenttrace::validate(&trace, usn_presenttrace::FRAME_TOL_MS), vec![], "{name}");
        assert_eq!(trace.matches("\"note_start\"").count(), n, "{name}");
        played += 1;
    }
    assert!(played >= 10 && refused >= 5, "played {played}, refused {refused}");
}
