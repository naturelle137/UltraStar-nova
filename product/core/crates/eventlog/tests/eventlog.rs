// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Writer round trip, truncation, TL-K2 and robustness. The language-neutral suite
//! (tests/conformance/eventlog-cases) runs through the CLI in tools/tests/test_rust_eventlog.py.

use usn_eventlog::{aggregate, read, sessions, tl_k2, Event, EventLog, Source, WriteError};

fn sample() -> Vec<u8> {
    let mut log = EventLog::start(Vec::new(), 1000).unwrap();
    log.append(2000, Event::TSel { song: "DS-A".into(), rep: 1 }).unwrap();
    log.append(2600, Event::TPlay).unwrap();
    log.append(2650, Event::LineShown { line: 1, first_note_ms: 6000 }).unwrap();
    log.append(2650, Event::NoteShown { line: 1, note: 1 }).unwrap();
    log.append(3000, Event::OnsetDetected { pos_ms: 400 }).unwrap();
    log.append(3100, Event::Xrun { source: Source::Capture }).unwrap();
    log.append(3200, Event::Readiness { state: "ready.v1".into() }).unwrap();
    log.append(3300, Event::PrepChunkDone { chunk: 0 }).unwrap();
    log.append(3400, Event::UiPresented { input_t_ms: 3390 }).unwrap();
    log.into_inner()
}

#[test]
fn written_log_is_valid_and_yields_tl_k2() {
    let bytes = sample();
    let text = String::from_utf8(bytes).unwrap();
    let r = read(&text);
    assert!(r.valid(), "{:?}", r.violations);
    assert_eq!(r.entries.len(), 10);
    let s = tl_k2(sessions(&r.entries)[0]);
    assert_eq!((s.tl_k2_ms, s.tl_k2_raw_ms), (Some(600), Some(6600))); // example-prompt.jsonl
    if let Ok(dir) = std::env::var("USN_EVENTLOG_OUT") {
        std::fs::write(std::path::Path::new(&dir).join("rust-written.jsonl"), &text).unwrap();
    }
}

#[test]
fn truncated_last_line_is_reported_at_its_own_number() {
    let text = String::from_utf8(sample()).unwrap();
    for cut in [1, 5, 20] {
        let cut_text = &text[..text.len() - cut];
        let r = read(cut_text);
        assert_eq!(r.lines().last(), Some(&10), "cut {cut}: {:?}", r.violations);
        assert!(r.lines().iter().all(|&n| n == 10));
    }
}

#[test]
fn writer_rejects_invalid_events_without_writing() {
    let mut log = EventLog::start(Vec::new(), 500).unwrap();
    for (t, e) in [
        (499, Event::TPlay),
        (600, Event::LogStart),
        (600, Event::TSel { song: "has space".into(), rep: 1 }),
        (600, Event::TSel { song: "DS-A".into(), rep: 0 }),
        (600, Event::Readiness { state: "x".repeat(65) }),
        (600, Event::LineShown { line: 0, first_note_ms: 0 }),
    ] {
        assert!(matches!(log.append(t, e), Err(WriteError::Invalid(_))));
    }
    assert!(log.append(500, Event::TPlay).is_ok());
}

#[test]
fn violations_per_rule() {
    let ok = "{\"t_ms\":1,\"kind\":\"log_start\",\"schema\":\"usn.eventlog/0\"}\n";
    let cases = [
        ("", vec![1]),
        ("{\"t_ms\":1,\"kind\":\"t_play\"}\n", vec![1]),
        (&format!("{ok}{{\"t_ms\":0,\"kind\":\"t_play\"}}\n"), vec![2]),
        (&format!("{ok}{{\"t_ms\":2,\"kind\":\"t_play\",\"x\":1}}\n"), vec![2]),
        (&format!("{ok}{{\"t_ms\":2,\"kind\":\"t_sel\",\"song\":\"A B\",\"rep\":1}}\n"), vec![2]),
        (&format!("{ok}{{\"t_ms\":2.0,\"kind\":\"t_play\"}}\n"), vec![2]),
        (&format!("{ok}\n"), vec![2]),
        (&format!("{ok}{{\"t_ms\":2,\"kind\":\"t_play\"}}"), vec![2]),
    ];
    for (text, lines) in cases {
        assert_eq!(read(text).lines(), lines, "{text:?}");
    }
}

#[test]
fn aggregate_uses_max_below_20_samples() {
    let a = aggregate(&[(Some(1000.0), Some(2000.0)), (None, None), (Some(3000.0), Some(4000.0))]);
    assert_eq!((a.n_sessions, a.n_defined), (3, 2));
    let t = a.tl_k2.unwrap();
    assert_eq!((t.median_s, t.p90_s, t.p90_is_max), (2.0, 3.0, true));
    let many: Vec<_> = (1..=20).map(|i| (Some(i as f64 * 1000.0), None)).collect();
    let t = aggregate(&many).tl_k2.unwrap();
    assert_eq!((t.p90_s, t.p90_is_max), (18.0, false));
    assert!(aggregate(&many).tl_k2_raw.is_none());
}

#[test]
fn no_panic_on_malformed_input() {
    let text = String::from_utf8(sample()).unwrap();
    for end in 0..text.len() {
        if text.is_char_boundary(end) {
            let r = read(&text[..end]);
            let _ = sessions(&r.entries).into_iter().map(tl_k2).count();
        }
    }
    for junk in ["\n", "\n\n", "{", "[]", "null\n", "{\"kind\":1}\n", "{\"t_ms\":99999999999999999999,\"kind\":\"t_play\"}\n", "\u{0}\n", "{\"kind\":\"t_sel\"}\n"] {
        assert!(!read(junk).valid(), "{junk:?}");
    }
    let mut bytes = text.into_bytes();
    for i in 0..bytes.len() {
        let old = bytes[i];
        bytes[i] = b'}';
        if let Ok(s) = std::str::from_utf8(&bytes) {
            let _ = read(s);
        }
        bytes[i] = old;
    }
}
