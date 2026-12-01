// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Event kinds of schema-v0.json: encode to one JSON line, decode with schema checks.

use crate::json::{self, Json};

pub const SCHEMA: &str = "usn.eventlog/0";
const MAX_INT: f64 = 9_007_199_254_740_992.0; // 2^53

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Source {
    Capture,
    Playback,
}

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

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Entry {
    pub t_ms: u64,
    pub event: Event,
}

/// `^[A-Za-z0-9._-]{1,64}$` (EL-NO-TEXT).
pub fn is_id(s: &str) -> bool {
    (1..=64).contains(&s.len()) && s.bytes().all(|b| b.is_ascii_alphanumeric() || matches!(b, b'.' | b'_' | b'-'))
}

impl Event {
    pub fn kind(&self) -> &'static str {
        match self {
            Event::LogStart => "log_start",
            Event::TSel { .. } => "t_sel",
            Event::TPlay => "t_play",
            Event::LineShown { .. } => "line_shown",
            Event::NoteShown { .. } => "note_shown",
            Event::OnsetDetected { .. } => "onset_detected",
            Event::Xrun { .. } => "xrun",
            Event::Readiness { .. } => "readiness",
            Event::PrepChunkDone { .. } => "prep_chunk_done",
            Event::UiPresented { .. } => "ui_presented",
        }
    }

    /// Field values the schema bounds: ids, minima, 2^53.
    pub fn check(&self) -> Result<(), String> {
        let ints: &[(&str, u64, u64)] = match self {
            Event::TSel { rep, .. } => &[("rep", *rep, 1)],
            Event::LineShown { line, first_note_ms } => &[("line", *line, 1), ("first_note_ms", *first_note_ms, 0)],
            Event::NoteShown { line, note } => &[("line", *line, 1), ("note", *note, 1)],
            Event::OnsetDetected { pos_ms } => &[("pos_ms", *pos_ms, 0)],
            Event::PrepChunkDone { chunk } => &[("chunk", *chunk, 0)],
            Event::UiPresented { input_t_ms } => &[("input_t_ms", *input_t_ms, 0)],
            _ => &[],
        };
        for (name, v, min) in ints {
            if *v < *min || *v as f64 >= MAX_INT {
                return Err(format!("{name}: out of range"));
            }
        }
        match self {
            Event::TSel { song: s, .. } | Event::Readiness { state: s } if !is_id(s) => Err("not an id".into()),
            _ => Ok(()),
        }
    }
}

impl Entry {
    /// The line without its newline.
    pub fn to_line(&self) -> String {
        let mut o = format!("{{\"t_ms\":{},\"kind\":\"{}\"", self.t_ms, self.event.kind());
        match &self.event {
            Event::LogStart => o.push_str(&format!(",\"schema\":\"{SCHEMA}\"")),
            Event::TSel { song, rep } => o.push_str(&format!(",\"song\":{},\"rep\":{rep}", json::quote(song))),
            Event::TPlay => {}
            Event::LineShown { line, first_note_ms } => o.push_str(&format!(",\"line\":{line},\"first_note_ms\":{first_note_ms}")),
            Event::NoteShown { line, note } => o.push_str(&format!(",\"line\":{line},\"note\":{note}")),
            Event::OnsetDetected { pos_ms } => o.push_str(&format!(",\"pos_ms\":{pos_ms}")),
            Event::Xrun { source } => o.push_str(match source {
                Source::Capture => ",\"source\":\"capture\"",
                Source::Playback => ",\"source\":\"playback\"",
            }),
            Event::Readiness { state } => o.push_str(&format!(",\"state\":{}", json::quote(state))),
            Event::PrepChunkDone { chunk } => o.push_str(&format!(",\"chunk\":{chunk}")),
            Event::UiPresented { input_t_ms } => o.push_str(&format!(",\"input_t_ms\":{input_t_ms}")),
        }
        o.push('}');
        o
    }

    /// Schema check of one parsed line; every violation is a message.
    pub fn from_json(j: &Json) -> Result<Entry, String> {
        let Json::Obj(fields) = j else { return Err("$: not an object".into()) };
        let Some(Json::Str(kind)) = j.get("kind") else { return Err("$.kind: missing or not a string".into()) };
        let extra: &[&str] = match kind.as_str() {
            "log_start" => &["schema"],
            "t_sel" => &["song", "rep"],
            "t_play" => &[],
            "line_shown" => &["line", "first_note_ms"],
            "note_shown" => &["line", "note"],
            "onset_detected" => &["pos_ms"],
            "xrun" => &["source"],
            "readiness" => &["state"],
            "prep_chunk_done" => &["chunk"],
            "ui_presented" => &["input_t_ms"],
            _ => return Err("$.kind: unknown event kind".into()),
        };
        for (k, _) in fields {
            if k != "t_ms" && k != "kind" && !extra.contains(&k.as_str()) {
                return Err(format!("unexpected property {k:?}"));
            }
        }
        let int = |key: &str, min: u64| -> Result<u64, String> {
            match j.get(key) {
                Some(Json::Num(v, true)) if *v >= min as f64 && *v < MAX_INT => Ok(*v as u64),
                Some(_) => Err(format!("{key}: not an integer in range")),
                None => Err(format!("missing {key}")),
            }
        };
        let id = |key: &str| -> Result<String, String> {
            match j.get(key) {
                Some(Json::Str(s)) if is_id(s) => Ok(s.clone()),
                Some(_) => Err(format!("{key}: not an id")),
                None => Err(format!("missing {key}")),
            }
        };
        let event = match kind.as_str() {
            "log_start" => match j.get("schema") {
                Some(Json::Str(s)) if s == SCHEMA => Event::LogStart,
                _ => return Err("schema: must equal usn.eventlog/0".into()),
            },
            "t_sel" => Event::TSel { song: id("song")?, rep: int("rep", 1)? },
            "t_play" => Event::TPlay,
            "line_shown" => Event::LineShown { line: int("line", 1)?, first_note_ms: int("first_note_ms", 0)? },
            "note_shown" => Event::NoteShown { line: int("line", 1)?, note: int("note", 1)? },
            "onset_detected" => Event::OnsetDetected { pos_ms: int("pos_ms", 0)? },
            "xrun" => match j.get("source") {
                Some(Json::Str(s)) if s == "capture" => Event::Xrun { source: Source::Capture },
                Some(Json::Str(s)) if s == "playback" => Event::Xrun { source: Source::Playback },
                _ => return Err("source: not capture|playback".into()),
            },
            "readiness" => Event::Readiness { state: id("state")? },
            "prep_chunk_done" => Event::PrepChunkDone { chunk: int("chunk", 0)? },
            _ => Event::UiPresented { input_t_ms: int("input_t_ms", 0)? },
        };
        Ok(Entry { t_ms: int("t_ms", 0)?, event })
    }
}
