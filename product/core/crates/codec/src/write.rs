// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Song model v0 (JSON) -> classic `.txt` (UTF-8, `#VERSION:1.1.0`, absolute beats, LF; KPI-16).

use crate::json;
use crate::model::{self, Model, Note};

const MIDI_C4: i64 = 60;

fn kind_char(kind: &str) -> &'static str {
    match kind {
        "golden" => "*",
        "freestyle" => "F",
        "rap" => "R",
        "rap-golden" => "G",
        _ => ":",
    }
}

/// Shortest plain decimal: 120.0 -> "120", 1370.5 -> "1370.5".
fn num(v: f64) -> String {
    let r: f64 = format!("{v:.9}").parse().unwrap_or(v);
    if r == r.trunc() && r.abs() < 1e15 { format!("{}", r as i64) } else { format!("{r}") }
}

/// Write a song model v0 given as JSON text. Err for invalid JSON or an invalid model.
pub fn write(model_json: &str) -> Result<Vec<u8>, String> {
    let m: Model = model::verify(&json::parse(model_json)?)?;
    let t = &m.timing;
    let beat_s = t.beat_s.unwrap_or(f64::NAN);
    let gap_s = t.gap_s;
    let beat = |seconds: f64| -> i64 { ((seconds - gap_s) / beat_s).round_ties_even() as i64 };
    let mut out: Vec<String> = vec!["#VERSION:1.1.0".into()];
    let mut tag = |k: &str, v: Option<String>| {
        if let Some(v) = v {
            out.push(format!("#{k}:{v}"));
        }
    };
    tag("TITLE", m.title.clone());
    tag("ARTIST", m.artist.clone());
    tag("LANGUAGE", m.language.clone());
    tag("YEAR", m.year.map(|y| y.to_string()));
    tag("GENRE", m.genre.clone());
    tag("EDITION", m.edition.clone());
    tag("TAGS", (!m.tags.is_empty()).then(|| m.tags.join(",")));
    tag("CREATOR", m.creator.clone());
    tag("PROVIDEDBY", m.provided_by.clone());
    tag("AUDIO", Some(m.audio.clone()));
    tag("INSTRUMENTAL", m.accompaniment.clone());
    tag("VOCALS", m.vocals.clone());
    tag("VIDEO", m.video.clone());
    tag("COVER", m.cover.clone());
    tag("BPM", t.bpm.map(num));
    tag("GAP", Some(num(gap_s * 1000.0)));
    tag("START", t.start_s.map(num));
    tag("END", t.end_s.map(|e| num(e * 1000.0)));
    tag("VIDEOGAP", t.video_gap_s.map(num));
    tag("PREVIEWSTART", t.preview_start_s.map(num));
    if let Some((a, b)) = t.medley {
        tag("MEDLEYSTARTBEAT", Some(beat(a).to_string()));
        tag("MEDLEYENDBEAT", Some(beat(b).to_string()));
    }
    let start = |n: &Note| n.start_beat.unwrap_or_else(|| beat(n.start_s));
    let length = |n: &Note| n.duration_beat.unwrap_or_else(|| ((n.duration_s / beat_s).round_ties_even() as i64).max(1));
    let multi = m.voices.len() > 1;
    for voice in &m.voices {
        if multi {
            out.push(voice.id.clone());
        }
        for (i, line) in voice.lines.iter().enumerate() {
            if i > 0 {
                if let Some(last) = voice.lines[i - 1].last() {
                    out.push(format!("- {}", start(last).saturating_add(length(last))));
                }
            }
            for n in line {
                let p = n.pitch - MIDI_C4 as f64;
                let pitch = if n.pitch_int || p == p.trunc() { format!("{}", p as i64) } else { format!("{p}") };
                out.push(format!("{} {} {} {} {}", kind_char(&n.kind), start(n), length(n), pitch, n.text));
            }
        }
    }
    out.push("E".into());
    Ok((out.join("\n") + "\n").into_bytes())
}
