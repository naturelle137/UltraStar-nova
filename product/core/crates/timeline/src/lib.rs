// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Song timeline (DR-SUB04, ML-C1): a pure function from song model, voice, song time and
//! look-ahead window to what is on screen. No clock, no state: the output depends on the inputs
//! only, so seeking backwards equals a fresh call. Pure Rust, no Godot dependency (ADR-0028).
//!
//! Request (one JSON object): `{"model": <song model v0>, "voice": <index or id>, "time_s": f,
//! "window_s": f, "fallback_end_s": f}`; `voice` defaults to 0, `window_s` must be > 0, `time_s` may be negative,
//! `fallback_end_s` is optional.
//!
//! Response: `{"voice", "time_s", "window_s", "line", "next_line", "line_progress", "syllable",
//! "sung_fraction", "notes", "song_end", "song_duration_s", "sung_prefix"}`; `line`/`next_line` are `{"index","start_s","end_s",
//! "text"}` or null; `syllable` is `{"line","index","text"}` or null; `notes` lists the visible
//! notes `{"line","index","x","width","pitch","row","kind","text","active"}`.
//!
//! Assumptions (the specs leave these open):
//! - Time axis is seconds (`start_s`, `duration_s`); beat fields and `timing.beat_s` are not used,
//!   so auto data with null beats works. `time_s` is song time on the audio clock (gap included).
//! - A line spans from its earliest note start to its latest note end; lines without notes are
//!   ignored for `line`/`next_line` (their index is still counted). A line is current for
//!   `start <= t < end`; in gaps, before the first line and after the last, `line` is null.
//!   `next_line` is the first line (document order) starting after `t`.
//! - The current syllable is the first note (document order) with `start <= t < end`; between
//!   notes it is null and `sung_fraction` is null. Otherwise `sung_fraction = (t - start) / duration`,
//!   in [0, 1] and monotonic in `t` while the syllable lasts. `syllable.prefix` is the
//!   preceding text on that line; `sung_prefix` is completed text, including during gaps.
//! - `line_progress` is the sung share of the current line's span `(t - start) / (end - start)`,
//!   in [0, 1), monotonic in `t` within the line; null when there is no current line.
//! - Visible notes overlap the open window `(t, t + window_s)`: `end > t` and `start < t + window_s`.
//!   `x = (start - t) / window_s` and `width = duration / window_s` are not clipped, so a note
//!   being sung has `x < 0`. `pitch` is the model value, `row = round(pitch) - 60` (classic pitch
//!   row, C4 = 0; halves round away from zero). Rap and freestyle notes are passed through with
//!   their `kind`; the renderer decides how to draw them. `active` marks the current syllable.
//! - The song end is `timing.end_s` when that is a number, else `fallback_end_s` when given (a
//!   caller passes the latest note end of all voices, so the chosen voice does not shorten a
//!   duet), else the latest note end of the voice.
//! - `song_duration_s` is the song end (0 without one); `song_end` is `t >=` the song end (true
//!   without one). A voice is selected by integer index or by `id`; an unknown voice is a request
//!   error.

use usn_codec::json::{self, float, quote, Json};

const NOTE_ROW_BASE: f64 = 60.0;

struct Note {
    start: f64,
    end: f64,
    pitch: f64,
    kind: String,
    text: String,
}

fn field<'a>(v: &'a Json, k: &str) -> Option<&'a Json> {
    match v {
        Json::Obj(m) => m.iter().rev().find(|(n, _)| n == k).map(|(_, v)| v),
        _ => None,
    }
}

fn number(v: &Json, k: &str, w: &str) -> Result<f64, String> {
    match field(v, k) {
        Some(Json::Num(n, _)) if n.is_finite() => Ok(*n),
        _ => Err(format!("{w}.{k}: expected finite number")),
    }
}

fn items<'a>(v: &'a Json, k: &str, w: &str) -> Result<&'a [Json], String> {
    match field(v, k) {
        Some(Json::Arr(a)) => Ok(a),
        _ => Err(format!("{w}.{k}: expected array")),
    }
}

fn parse_note(n: &Json, w: &str) -> Result<Note, String> {
    let start = number(n, "start_s", w)?;
    let dur = number(n, "duration_s", w)?;
    let text = match field(n, "text") {
        Some(Json::Str(s)) => s.clone(),
        _ => return Err(format!("{w}.text: expected string")),
    };
    let kind = match field(n, "kind") {
        Some(Json::Str(s)) => s.clone(),
        _ => "normal".to_string(),
    };
    Ok(Note { start, end: start + dur, pitch: number(n, "pitch", w)?, kind, text })
}

/// Lines of the selected voice (each a list of notes) and the optional `timing.end_s`.
fn select_voice(model: &Json, voice: Option<&Json>) -> Result<(usize, Vec<Vec<Note>>, Option<f64>), String> {
    let voices = items(model, "voices", "$")?;
    let idx = match voice {
        None | Some(Json::Null) => 0,
        Some(Json::Num(n, true)) if *n >= 0.0 && (*n as usize) < voices.len() => *n as usize,
        Some(Json::Str(id)) => voices
            .iter()
            .position(|v| matches!(field(v, "id"), Some(Json::Str(s)) if s == id))
            .ok_or_else(|| format!("unknown voice id {id:?}"))?,
        Some(_) => return Err("voice: not an existing voice index or id".into()),
    };
    let v = voices.get(idx).ok_or("model has no voices")?;
    let w = format!("$.voices[{idx}]");
    let mut lines = Vec::new();
    for (j, line) in items(v, "lines", &w)?.iter().enumerate() {
        let lw = format!("{w}.lines[{j}]");
        let notes = items(line, "notes", &lw)?;
        lines.push(notes.iter().enumerate().map(|(k, n)| parse_note(n, &format!("{lw}.notes[{k}]"))).collect::<Result<_, _>>()?);
    }
    let end_s = match field(model, "timing").and_then(|t| field(t, "end_s")) {
        Some(Json::Num(n, _)) if n.is_finite() => Some(*n),
        _ => None,
    };
    Ok((idx, lines, end_s))
}

fn span(line: &[Note]) -> Option<(f64, f64)> {
    line.iter().fold(None, |a, n| match a {
        None => Some((n.start, n.end)),
        Some((s, e)) => Some((s.min(n.start), e.max(n.end))),
    })
}

fn line_json(i: usize, line: &[Note], s: f64, e: f64) -> String {
    let text: String = line.iter().map(|n| n.text.as_str()).collect();
    format!("{{\"index\":{i},\"start_s\":{},\"end_s\":{},\"text\":{}}}", float(s), float(e), quote(&text))
}

fn clamp01(x: f64) -> f64 {
    if x.is_nan() { 0.0 } else { x.clamp(0.0, 1.0) }
}

/// Timeline for one voice at song time `t`; see the crate docs for the contract.
fn frame(lines: &[Vec<Note>], end_s: Option<f64>, t: f64, window: f64) -> (String, String, String, String, String, String, bool) {
    let spans: Vec<Option<(f64, f64)>> = lines.iter().map(|l| span(l)).collect();
    let cur = spans.iter().position(|s| s.is_some_and(|(a, b)| a <= t && t < b));
    let next = spans.iter().position(|s| s.is_some_and(|(a, _)| a > t));
    let describe = |i: Option<usize>| match i {
        Some(i) => {
            let (a, b) = spans[i].unwrap_or((0.0, 0.0));
            line_json(i, &lines[i], a, b)
        }
        None => "null".to_string(),
    };
    let progress = cur.map_or("null".to_string(), |i| {
        let (a, b) = spans[i].unwrap_or((0.0, 1.0));
        float(clamp01((t - a) / (b - a)))
    });
    let syl = lines.iter().enumerate().find_map(|(li, l)| l.iter().position(|n| n.start <= t && t < n.end).map(|k| (li, k)));
    let (syllable, fraction) = match syl {
        Some((li, k)) => {
            let n = &lines[li][k];
            (
                format!("{{\"line\":{li},\"index\":{k},\"text\":{},\"prefix\":{}}}", quote(&n.text), quote(&lines[li][..k].iter().map(|n| n.text.as_str()).collect::<String>())),
                float(clamp01((t - n.start) / (n.end - n.start))),
            )
        }
        None => ("null".to_string(), "null".to_string()),
    };
    let mut notes = Vec::new();
    for (li, l) in lines.iter().enumerate() {
        for (k, n) in l.iter().enumerate() {
            if n.end > t && n.start < t + window {
                let row = (n.pitch.round() - NOTE_ROW_BASE) as i64;
                notes.push(format!(
                    "{{\"line\":{li},\"index\":{k},\"x\":{},\"width\":{},\"pitch\":{},\"row\":{row},\"kind\":{},\"text\":{},\"active\":{}}}",
                    float((n.start - t) / window),
                    float((n.end - n.start) / window),
                    float(n.pitch),
                    quote(&n.kind),
                    quote(&n.text),
                    syl == Some((li, k)),
                ));
            }
        }
    }
    let last = lines.iter().flatten().map(|n| n.end).fold(f64::NEG_INFINITY, f64::max);
    let ended = t >= end_s.unwrap_or(last);
    (describe(cur), describe(next), progress, syllable, fraction, format!("[{}]", notes.join(",")), ended)
}

/// Handles one request text and returns the response text; `Err` for unreadable or invalid requests.
pub fn respond(text: &str) -> Result<String, String> {
    let req = json::parse(text)?;
    let model = field(&req, "model").ok_or("missing model")?;
    let t = number(&req, "time_s", "$")?;
    let window = number(&req, "window_s", "$")?;
    if window <= 0.0 {
        return Err("window_s: must be > 0".into());
    }
    let (idx, lines, end_s) = select_voice(model, field(&req, "voice"))?;
    let end_s = match field(&req, "fallback_end_s") {
        None => end_s,
        Some(_) => end_s.or(Some(number(&req, "fallback_end_s", "$")?)),
    };
    let (line, next, progress, syllable, fraction, notes, ended) = frame(&lines, end_s, t, window);
    let last = lines.iter().flatten().map(|n| n.end).fold(0.0_f64, f64::max);
    let song_duration = end_s.unwrap_or(last);
    let sung_prefix = lines.iter().find(|line| span(line).is_some_and(|(a, b)| a <= t && t < b))
        .map(|line| line.iter().take_while(|n| n.end <= t).map(|n| n.text.as_str()).collect::<String>())
        .unwrap_or_default();
    Ok(format!(
        "{{\"voice\":{idx},\"time_s\":{},\"window_s\":{},\"line\":{line},\"next_line\":{next},\"line_progress\":{progress},\"syllable\":{syllable},\"sung_fraction\":{fraction},\"notes\":{notes},\"song_end\":{ended},\"song_duration_s\":{},\"sung_prefix\":{}}}",
        float(t),
        float(window),
        float(song_duration),
        quote(&sung_prefix),
    ))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn note(s: f64, d: f64, p: f64, kind: &str, text: &str) -> String {
        format!("{{\"start_s\":{s},\"duration_s\":{d},\"pitch\":{p},\"kind\":\"{kind}\",\"text\":\"{text}\"}}")
    }

    fn req(voice: &str, t: f64) -> String {
        let l1 = format!("{{\"notes\":[{},{}]}}", note(1.0, 1.0, 60.0, "normal", "a"), note(2.0, 1.0, 64.0, "golden", "b"));
        let l2 = format!("{{\"notes\":[{}]}}", note(5.0, 2.0, 59.5, "rap", "c"));
        format!(
            "{{\"model\":{{\"timing\":{{\"end_s\":null}},\"voices\":[{{\"id\":\"p1\",\"lines\":[{l1},{l2}]}},{{\"id\":\"p2\",\"lines\":[]}}]}},\"voice\":{voice},\"time_s\":{t},\"window_s\":4}}"
        )
    }

    #[test]
    fn before_during_gap_after() {
        let r = respond(&req("0", -3.0)).unwrap();
        assert!(r.contains("\"line\":null") && r.contains("\"song_end\":false") && r.contains("\"next_line\":{\"index\":0"));
        let r = respond(&req("\"p1\"", 2.5)).unwrap();
        assert!(r.contains("\"sung_fraction\":0.5") && r.contains("\"line_progress\":0.75"));
        assert!(r.contains("\"prefix\":\"a\"") && r.contains("\"sung_prefix\":\"a\"") && r.contains("\"song_duration_s\":7.0"));
        assert!(r.contains("\"next_line\":{\"index\":1"));
        let r = respond(&req("0", 4.0)).unwrap();
        assert!(r.contains("\"line\":null") && r.contains("\"sung_fraction\":null"));
        let r = respond(&req("0", 7.0)).unwrap();
        assert!(r.contains("\"song_end\":true") && r.contains("\"notes\":[]"));
    }

    #[test]
    fn fallback_end_extends_a_voice_but_never_overrides_timing_end() {
        let with = |r: String| r.replace("\"window_s\":4", "\"window_s\":4,\"fallback_end_s\":9");
        let r = respond(&with(req("0", 8.0))).unwrap();
        assert!(r.contains("\"song_end\":false") && r.contains("\"song_duration_s\":9.0"), "{r}");
        assert!(respond(&with(req("0", 9.0))).unwrap().contains("\"song_end\":true"));
        let r = respond(&with(req("0", 3.0)).replace("\"end_s\":null", "\"end_s\":2")).unwrap();
        assert!(r.contains("\"song_end\":true") && r.contains("\"song_duration_s\":2.0"), "{r}");
    }

    #[test]
    fn geometry_and_rows() {
        let r = respond(&req("0", 5.0)).unwrap();
        assert!(r.contains("\"x\":0.0,\"width\":0.5,\"pitch\":59.5,\"row\":0"), "{r}");
        assert!(r.contains("\"kind\":\"rap\"") && r.contains("\"active\":true"));
    }

    #[test]
    fn empty_voice_and_errors_do_not_panic() {
        let r = respond(&req("1", 0.0)).unwrap();
        assert!(r.contains("\"song_end\":true"));
        for bad in [req("2", 0.0), req("-1", 0.0), req("1.5", 0.0), req("\"zz\"", 0.0), req("true", 0.0)] {
            assert!(respond(&bad).is_err(), "{bad}");
        }
        for bad in ["", "{", "[]", "{\"model\":1}", "{\"model\":{},\"time_s\":0,\"window_s\":1}", "{\"model\":{\"voices\":[{\"lines\":[{\"notes\":[{}]}]}]},\"time_s\":0,\"window_s\":1}",
            "{\"model\":{\"voices\":[]},\"time_s\":0,\"window_s\":0}", "{\"model\":{\"voices\":[]},\"time_s\":1e999,\"window_s\":1}"] {
            assert!(respond(bad).is_err(), "{bad}");
        }
    }

    #[test]
    fn same_inputs_same_output() {
        assert_eq!(respond(&req("0", 2.25)).unwrap(), respond(&req("0", 2.25)).unwrap());
    }
}
