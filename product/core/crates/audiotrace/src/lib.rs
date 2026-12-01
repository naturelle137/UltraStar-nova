// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Audio engine contract v0 trace validator (DR-IF06, DR-TV03; TL-K5, TL-K7).
//!
//! Trace format, prototype clock/event assumptions and the rule groups follow the suite in
//! tests/conformance/audio-trace and the module docstring of `tools/src/usn/audiocontract.py`.
//! Pure and std only; malformed input yields violations, never a panic. Output is validator
//! output only: no audio quality or latency claim.

pub mod json;

use json::Json;

/// Tolerance for clock comparisons (seconds).
const TOL: f64 = 0.001;
const FIELDS: [&str; 7] = [
    "device_s",
    "position_s",
    "derived_s",
    "capture_s",
    "reported_latency_s",
    "measured_latency_s",
    "offset_s",
];
const EVENTS: [&str; 5] = ["xrun", "discontinuity", "offset", "pause", "resume"];

pub const RULES: [&str; 6] = ["format", "clock", "pause-resume", "discontinuity", "xrun", "offset"];

/// Python `str.splitlines` line boundaries (the reference's line numbering).
fn split_lines(text: &str) -> Vec<&str> {
    let mut out = Vec::new();
    let mut start = 0;
    let mut chars = text.char_indices().peekable();
    while let Some((i, c)) = chars.next() {
        if matches!(c, '\n' | '\r' | '\u{b}' | '\u{c}' | '\u{1c}'..='\u{1e}' | '\u{85}' | '\u{2028}' | '\u{2029}') {
            out.push(&text[start..i]);
            start = i + c.len_utf8();
            if c == '\r' && matches!(chars.peek(), Some((_, '\n'))) {
                chars.next();
                start += 1;
            }
        }
    }
    if start < text.len() {
        out.push(&text[start..]);
    }
    out
}

fn num(row: &Json, key: &str) -> Option<f64> {
    match row.get(key) {
        Some(Json::Num(v, _)) if v.is_finite() => Some(*v),
        _ => None,
    }
}

struct Sample {
    device: f64,
    position: f64,
    capture: f64,
    offset: f64,
    xruns: f64,
    playing: bool,
}

/// Validate a complete trace; returns the sorted, deduplicated `(line, rule)` violations.
pub fn validate(text: &str) -> Vec<(usize, &'static str)> {
    let mut v: Vec<(usize, &'static str)> = Vec::new();
    let finish = |mut v: Vec<(usize, &'static str)>| {
        v.sort_unstable();
        v.dedup();
        v
    };
    if text.is_empty() {
        return vec![(1, "format")];
    }
    let lines = split_lines(text);
    if !text.ends_with('\n') {
        v.push((text.matches('\n').count() + 1, "format"));
    }
    let mut records: Vec<(usize, Json)> = Vec::new();
    for (i, raw) in lines.iter().enumerate() {
        match json::parse(raw) {
            Ok(obj @ Json::Obj(_)) => records.push((i + 1, obj)),
            _ => v.push((i + 1, "format")),
        }
    }
    let kind = |r: &Json| match r.get("kind") {
        Some(Json::Str(s)) => Some(s.clone()),
        _ => None,
    };
    let Some((1, start)) = records.first().filter(|(_, r)| kind(r).as_deref() == Some("start")) else {
        v.push((1, "format"));
        return finish(v);
    };
    let period = num(start, "period_s");
    let version_ok = matches!(start.get("version"), Some(Json::Num(x, true)) if *x == 0.0);
    match period {
        Some(p) if version_ok && p > 0.0 => {}
        _ => {
            v.push((1, "format"));
            return finish(v);
        }
    }
    let period = period.unwrap_or(0.0);
    if kind(&records[records.len() - 1].1).as_deref() != Some("end") {
        v.push((lines.len() + 1, "format"));
    }
    let mut previous: Option<Sample> = None;
    let mut samples = 0;
    for (index, (n, row)) in records.iter().enumerate().skip(1) {
        let n = *n;
        match kind(row).as_deref() {
            Some("end") => {
                if index != records.len() - 1 {
                    v.push((n, "format"));
                }
                continue;
            }
            Some("sample") => {}
            _ => {
                v.push((n, "format"));
                continue;
            }
        }
        samples += 1;
        let vals: Vec<Option<f64>> = FIELDS.iter().map(|k| num(row, k)).collect();
        let mut bad = vals.iter().any(Option::is_none);
        if bad {
            v.push((n, "format"));
        }
        let events: Option<Vec<&str>> = match row.get("events") {
            Some(Json::Arr(a)) => {
                let names: Option<Vec<&str>> = a
                    .iter()
                    .map(|e| match e {
                        Json::Str(s) => EVENTS.iter().copied().find(|x| x == s),
                        _ => None,
                    })
                    .collect();
                names.filter(|ns| ns.iter().enumerate().all(|(i, a)| !ns[..i].contains(a)))
            }
            _ => None,
        };
        if events.is_none() {
            v.push((n, "format"));
            bad = true;
        }
        let xruns = match row.get("xruns") {
            Some(Json::Num(x, true)) if *x >= 0.0 => Some(*x),
            _ => None,
        };
        let playing = match row.get("playing") {
            Some(Json::Bool(b)) => Some(*b),
            _ => None,
        };
        let (Some(xruns), Some(playing)) = (xruns, playing) else {
            v.push((n, "format"));
            previous = None;
            continue;
        };
        let (true, Some(events)) = (!bad, events) else {
            previous = None;
            continue;
        };
        let g: Vec<f64> = vals.into_iter().map(|x| x.unwrap_or(0.0)).collect();
        let (device, position, derived, capture, reported, measured, offset) =
            (g[0], g[1], g[2], g[3], g[4], g[5], g[6]);
        if reported < 0.0 || measured < 0.0 {
            v.push((n, "format"));
        }
        if (derived - position).abs() > TOL {
            v.push((n, "clock"));
        }
        let has = |e: &str| events.contains(&e);
        if let Some(p) = &previous {
            let dt = device - p.device;
            let dp = position - p.position;
            if dt < 0.0 || dp < -TOL || capture < p.capture {
                v.push((n, "clock"));
            }
            let changed = playing != p.playing;
            let expected = if playing { "resume" } else { "pause" };
            let seen = (has("pause"), has("resume"));
            let want = if !changed {
                (false, false)
            } else if expected == "resume" {
                (false, true)
            } else {
                (true, false)
            };
            if seen != want {
                v.push((n, "pause-resume"));
            }
            let jump = (dp - if p.playing { dt } else { 0.0 }).abs() > TOL;
            let capture_jump = p.playing && playing && (capture - p.capture - period).abs() > period / 2.0;
            if (jump || capture_jump) && !(has("discontinuity") || has("xrun")) {
                v.push((n, "discontinuity"));
            }
            let delta = xruns - p.xruns;
            if delta < 0.0 || (delta > 0.0) != has("xrun") {
                v.push((n, "xrun"));
            }
            if offset != p.offset && !has("offset") {
                v.push((n, "offset"));
            }
        }
        previous = Some(Sample { device, position, capture, offset, xruns, playing });
    }
    if samples < 2 {
        v.push((lines.len(), "format"));
    }
    finish(v)
}

/// The suite's response object for `validate` output.
pub fn report(text: &str) -> String {
    let found = validate(text);
    let items: Vec<String> =
        found.iter().map(|(n, r)| format!("{{\"line\":{n},\"rule\":{}}}", json::quote(r))).collect();
    format!("{{\"valid\":{},\"violations\":[{}]}}", found.is_empty(), items.join(","))
}
