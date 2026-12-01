// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Append-only product event log, schema `usn.eventlog/0` (DR-IF10 (a)); the schema and the
//! validator live in tests/conformance/eventlog/ and tools/src/usn/eventlog.py. One JSON object
//! per line, `t_ms` monotonic (never decreases), no free text.

use std::fs::OpenOptions;
use std::io::Write;
use std::path::Path;
use std::sync::Mutex;

pub const SCHEMA: &str = "usn.eventlog/0";

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Source {
    Capture,
    Playback,
}

/// Event kinds of schema v0. Ids (`song`, `state`) must match `^[A-Za-z0-9._-]{1,64}$`.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Event {
    LogStart,
    TSel { song: String, rep: u64 },
    TPlay,
    LineShown { line: u64, first_note_ms: u64 },
    NoteShown { line: u64, note: u64 },
    OnsetDetected { pos_ms: u64 },
    Xrun { source: Source },
    Readiness { state: String },
    PrepChunkDone { chunk: u64 },
    UiPresented { input_t_ms: u64 },
}

pub fn valid_id(s: &str) -> bool {
    (1..=64).contains(&s.len())
        && s.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'.' || b == b'_' || b == b'-')
}

impl Event {
    /// One line including the final newline; `None` if an id is invalid.
    pub fn to_line(&self, t_ms: u64) -> Option<String> {
        use serde_json::json;
        let v = match self {
            Event::LogStart => json!({"t_ms": t_ms, "kind": "log_start", "schema": SCHEMA}),
            Event::TSel { song, rep } if valid_id(song) => {
                json!({"t_ms": t_ms, "kind": "t_sel", "song": song, "rep": rep})
            }
            Event::TPlay => json!({"t_ms": t_ms, "kind": "t_play"}),
            Event::LineShown { line, first_note_ms } => {
                json!({"t_ms": t_ms, "kind": "line_shown", "line": line, "first_note_ms": first_note_ms})
            }
            Event::NoteShown { line, note } => {
                json!({"t_ms": t_ms, "kind": "note_shown", "line": line, "note": note})
            }
            Event::OnsetDetected { pos_ms } => {
                json!({"t_ms": t_ms, "kind": "onset_detected", "pos_ms": pos_ms})
            }
            Event::Xrun { source } => json!({"t_ms": t_ms, "kind": "xrun", "source": match source {
                Source::Capture => "capture",
                Source::Playback => "playback",
            }}),
            Event::Readiness { state } if valid_id(state) => {
                json!({"t_ms": t_ms, "kind": "readiness", "state": state})
            }
            Event::PrepChunkDone { chunk } => {
                json!({"t_ms": t_ms, "kind": "prep_chunk_done", "chunk": chunk})
            }
            Event::UiPresented { input_t_ms } => {
                json!({"t_ms": t_ms, "kind": "ui_presented", "input_t_ms": input_t_ms})
            }
            _ => return None,
        };
        Some(format!("{v}\n"))
    }
}

struct Inner {
    sink: Box<dyn Write + Send>,
    last_ms: u64,
    count: u64,
}

/// Thread-safe appender. `now_ms` comes from the platform monotonic clock; the log clamps it so
/// `t_ms` never decreases (EL-MONOTONIC).
pub struct EventLog {
    inner: Mutex<Inner>,
}

impl EventLog {
    pub fn new(sink: Box<dyn Write + Send>, now_ms: u64) -> Self {
        let log = Self { inner: Mutex::new(Inner { sink, last_ms: 0, count: 0 }) };
        log.emit(now_ms, &Event::LogStart);
        log
    }

    /// Append to a file (created if missing, never truncated).
    pub fn to_file(path: &Path, now_ms: u64) -> std::io::Result<Self> {
        if let Some(dir) = path.parent() {
            std::fs::create_dir_all(dir)?;
        }
        let f = OpenOptions::new().create(true).append(true).open(path)?;
        Ok(Self::new(Box::new(f), now_ms))
    }

    /// Returns the `t_ms` written, or `None` if the event was rejected (invalid id) or the sink failed.
    pub fn emit(&self, now_ms: u64, ev: &Event) -> Option<u64> {
        let mut g = self.inner.lock().ok()?;
        let t = now_ms.max(g.last_ms);
        let line = ev.to_line(t)?;
        g.sink.write_all(line.as_bytes()).ok()?;
        g.sink.flush().ok()?;
        g.last_ms = t;
        g.count += 1;
        Some(t)
    }

    pub fn count(&self) -> u64 {
        self.inner.lock().map(|g| g.count).unwrap_or(0)
    }
}

#[cfg(test)]
pub(crate) mod tests {
    use super::*;
    use std::sync::Arc;

    #[derive(Clone, Default)]
    pub struct Buf(pub Arc<Mutex<Vec<u8>>>);
    impl Write for Buf {
        fn write(&mut self, b: &[u8]) -> std::io::Result<usize> {
            self.0.lock().unwrap().extend_from_slice(b);
            Ok(b.len())
        }
        fn flush(&mut self) -> std::io::Result<()> {
            Ok(())
        }
    }
    impl Buf {
        pub fn lines(&self) -> Vec<String> {
            String::from_utf8(self.0.lock().unwrap().clone()).unwrap().lines().map(String::from).collect()
        }
    }

    #[test]
    fn first_line_is_log_start_and_every_line_ends_with_newline() {
        let b = Buf::default();
        let log = EventLog::new(Box::new(b.clone()), 7);
        log.emit(9, &Event::TPlay);
        let raw = String::from_utf8(b.0.lock().unwrap().clone()).unwrap();
        assert!(raw.ends_with('\n'));
        assert_eq!(b.lines()[0], r#"{"kind":"log_start","schema":"usn.eventlog/0","t_ms":7}"#);
        assert_eq!(b.lines()[1], r#"{"kind":"t_play","t_ms":9}"#);
    }

    #[test]
    fn t_ms_never_decreases() {
        let b = Buf::default();
        let log = EventLog::new(Box::new(b.clone()), 100);
        assert_eq!(log.emit(50, &Event::TPlay), Some(100));
        assert_eq!(log.emit(120, &Event::TPlay), Some(120));
        assert_eq!(log.emit(110, &Event::TPlay), Some(120));
    }

    #[test]
    fn invalid_ids_and_free_text_are_rejected() {
        let log = EventLog::new(Box::new(Buf::default()), 0);
        assert_eq!(log.emit(1, &Event::TSel { song: "has space".into(), rep: 1 }), None);
        assert_eq!(log.emit(1, &Event::Readiness { state: "".into() }), None);
        assert_eq!(log.emit(1, &Event::Readiness { state: "screen.menu".into() }), Some(1));
        assert_eq!(log.count(), 2); // log_start + the accepted one
    }

    #[test]
    fn all_schema_kinds_serialise() {
        let evs = [
            Event::TSel { song: "tone-440".into(), rep: 1 },
            Event::TPlay,
            Event::LineShown { line: 1, first_note_ms: 5 },
            Event::NoteShown { line: 1, note: 2 },
            Event::OnsetDetected { pos_ms: 3 },
            Event::Xrun { source: Source::Playback },
            Event::Xrun { source: Source::Capture },
            Event::Readiness { state: "ready".into() },
            Event::PrepChunkDone { chunk: 0 },
            Event::UiPresented { input_t_ms: 1 },
        ];
        for e in evs {
            assert!(e.to_line(1).is_some(), "{e:?}");
        }
    }
}
