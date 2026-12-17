// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Presentation timing trace v0 (DR-IF09): validator and TL-K7 display offset and drift.
//!
//! Pure: no I/O, no clock. Trace format, PC codes and prototype assumptions follow
//! tools/src/usn/presentcontract.py and tests/conformance/present-trace/README.md. Results are
//! validator output only; they make no claim about a renderer or hardware (no maturity credit).

pub mod contract;
pub mod json;

use json::Json;
use std::collections::HashSet;

pub const FRAME_TOL_MS: f64 = 0.5;
/// Audio-to-marker match window (s), one-to-one nearest (syncdrop P-5).
const WINDOW_S: f64 = 0.4;

/// A violation: PC code and 1-based line number.
pub type Violation = (&'static str, usize);

fn num(v: Option<&Json>) -> Option<f64> {
    match v {
        Some(Json::Num(n, _)) => Some(*n),
        _ => None,
    }
}

/// Integer-valued field as the Python reference sees it (bool counts as int).
fn int(v: Option<&Json>) -> Option<f64> {
    match v {
        Some(Json::Num(n, true)) => Some(*n),
        Some(Json::Bool(b)) => Some(f64::from(u8::from(*b))),
        _ => None,
    }
}

fn on_frame(t: f64, origin: f64, period: f64, tol: f64) -> bool {
    let k = ((t - origin) / period).round();
    (t - origin - k * period).abs() <= tol
}

struct Header {
    period: f64,
    origin: f64,
    song_origin: f64,
    notes: f64,
    lines: f64,
}

fn header(ev: &Json) -> Option<Header> {
    let zero = |v: Option<&Json>| matches!(v, Some(Json::Num(n, _)) if *n == 0.0) || v == Some(&Json::Bool(false));
    let period = num(ev.get("frame_period_ms"))?;
    let ok = zero(ev.get("version")) && ev.get("clock") == Some(&Json::Str("monotonic_ms".into())) && period > 0.0;
    let (origin, song_origin) = (num(ev.get("frame_origin_ms"))?, num(ev.get("song_origin_ms"))?);
    let (notes, lines) = (int(ev.get("notes"))?, int(ev.get("lines"))?);
    (ok && notes >= 0.0 && lines >= 0.0).then_some(Header { period, origin, song_origin, notes, lines })
}

/// Violations of a whole trace (may repeat a (code, line) pair).
pub fn validate(text: &str, tolerance_ms: f64) -> Vec<Violation> {
    let mut out: Vec<Violation> = Vec::new();
    let mut head: Option<Header> = None;
    let mut seen: [HashSet<u64>; 2] = [HashSet::new(), HashSet::new()];
    let (mut last_t, mut end_line, mut last_line, mut n) = (None::<f64>, None::<usize>, 0, 0);
    let body = text.strip_suffix('\n').unwrap_or(text);
    for (i, raw) in body.split('\n').enumerate() {
        n = i + 1;
        let Ok(ev) = json::parse(raw) else {
            out.push(("PC-JSON", n));
            continue;
        };
        let kind = match ev.get("kind") {
            Some(Json::Str(k)) => k.as_str(),
            _ => "",
        };
        if !matches!(kind, "header" | "note_start" | "line_start" | "pitch_update" | "end") {
            out.push(("PC-KIND", n));
            continue;
        }
        if kind == "header" {
            match header(&ev) {
                Some(h) if head.is_none() && n == 1 => head = Some(h),
                _ => out.push(("PC-JSON", n)),
            }
            continue;
        }
        let Some(h) = &head else {
            out.push(("PC-JSON", n));
            continue;
        };
        let Some(t) = num(ev.get("t_ms")) else {
            out.push(("PC-JSON", n));
            continue;
        };
        if end_line.is_some() {
            out.push(("PC-END", n));
        }
        if last_t.is_some_and(|l| t < l) {
            out.push(("PC-CLOCK", n));
        }
        last_t = Some(last_t.map_or(t, |l| l.max(t)));
        last_line = n;
        if kind == "end" {
            if end_line.is_some() {
                out.push(("PC-END", n));
            }
            end_line = end_line.or(Some(n));
            continue;
        }
        if !on_frame(t, h.origin, h.period, tolerance_ms) {
            out.push(("PC-FRAME", n));
        }
        let slot = match kind {
            "note_start" => 0,
            "line_start" => 1,
            _ => continue,
        };
        let key = if slot == 0 { "note" } else { "line" };
        match (int(ev.get(key)), num(ev.get("song_ms"))) {
            (Some(idx), Some(_)) => {
                if !seen[slot].insert(idx.to_bits()) {
                    out.push(("PC-NOTE-DUP", n));
                }
            }
            _ => out.push(("PC-JSON", n)),
        }
    }
    let Some(h) = head else {
        out.push(("PC-JSON", n.max(1)));
        return out;
    };
    match end_line {
        None => out.push(("PC-END", n.max(1))),
        Some(e) if e != last_line => out.push(("PC-END", e)),
        _ => {}
    }
    for (slot, count) in [(0, h.notes), (1, h.lines)] {
        let in_range = seen[slot].iter().filter(|b| (0.0..count).contains(&f64::from_bits(**b))).count() as f64;
        // every index in 0..count present, none outside (all located at line 1)
        if in_range < count || seen[slot].len() as f64 > in_range {
            out.push(("PC-NOTE-MISSING", 1));
        }
    }
    out
}

/// Outcome of TL-K7 over a trace.
pub enum Tlk7 {
    Invalid(Vec<Violation>),
    Result {
        verdict: &'static str,
        offsets_ms: Vec<f64>,
        missing: Vec<usize>,
        max_abs_offset_ms: Option<f64>,
        slope_ms_per_min: Option<f64>,
        accumulated_drift_ms: Option<f64>,
        uncertainty_ms: f64,
    },
}

/// Nearest observed time per expected marker within the window, one-to-one (syncdrop P-5).
fn matched(expected: &[f64], observed: &[f64]) -> Vec<Option<f64>> {
    let mut used = vec![false; observed.len()];
    expected
        .iter()
        .map(|e| {
            let best = (0..observed.len())
                .filter(|&j| !used[j] && (observed[j] - e).abs() <= WINDOW_S)
                .min_by(|&a, &b| (observed[a] - e).abs().total_cmp(&(observed[b] - e).abs()));
            best.map(|j| {
                used[j] = true;
                observed[j]
            })
        })
        .collect()
}

fn round3(v: f64) -> f64 {
    (v * 1000.0).round() / 1000.0
}

/// TL-K7 over a trace; each note is shown at its own logged time (never matched by value, so a late
/// presentation is an offset, not a missing note); audio onsets in s on the trace clock; `level` "F" or "Q".
pub fn tl_k7(text: &str, audio_onsets_s: &[f64], level: &str, tolerance_ms: f64) -> Result<Tlk7, String> {
    let (lo, hi) = match level {
        "F" => (-185.0, 90.0),
        "Q" => (-125.0, 45.0),
        _ => return Err("level must be F or Q".into()),
    };
    let errs = validate(text, tolerance_ms);
    if !errs.is_empty() {
        return Ok(Tlk7::Invalid(errs));
    }
    let body = text.strip_suffix('\n').unwrap_or(text);
    let rows: Vec<Json> = body.split('\n').map(|l| json::parse(l).map_err(|e| e.to_string())).collect::<Result<_, _>>()?;
    let h = header(&rows[0]).ok_or("header")?;
    let mut notes: Vec<(f64, f64, f64)> = Vec::new(); // (note, song_ms, t_ms)
    for ev in &rows[1..] {
        if ev.get("kind") == Some(&Json::Str("note_start".into())) {
            let f = |k| num(ev.get(k)).ok_or("note field");
            notes.push((f("note")?, f("song_ms")?, f("t_ms")?));
        }
    }
    notes.sort_by(|a, b| a.0.total_cmp(&b.0));
    let expected: Vec<f64> = notes.iter().map(|n| (h.song_origin + n.1) / 1000.0).collect();
    let shown: Vec<f64> = notes.iter().map(|n| n.2 / 1000.0).collect();
    let mut audio = audio_onsets_s.to_vec();
    audio.sort_by(f64::total_cmp);
    let (a, o) = (matched(&expected, &audio), shown.iter().map(|y| Some(*y)).collect::<Vec<_>>());
    let (mut ts, mut offsets_ms, mut missing) = (Vec::new(), Vec::new(), Vec::new());
    for (i, ((e, x), y)) in expected.iter().zip(&a).zip(&o).enumerate() {
        match (x, y) {
            (Some(x), Some(y)) => {
                ts.push(*e);
                offsets_ms.push(round3((y - x) * 1000.0));
            }
            _ => missing.push(i),
        }
    }
    let (mut slope, mut drift) = (None, None);
    if ts.len() >= 2 && ts[ts.len() - 1] > ts[0] {
        let m = ts.len() as f64;
        let (tm, om) = (ts.iter().sum::<f64>() / m, offsets_ms.iter().sum::<f64>() / m);
        let sxy: f64 = ts.iter().zip(&offsets_ms).map(|(t, v)| (t - tm) * (v - om)).sum();
        let sxx: f64 = ts.iter().map(|t| (t - tm).powi(2)).sum();
        let s = sxy / sxx;
        slope = Some(s * 60.0);
        drift = Some(s.abs() * (ts[ts.len() - 1] - ts[0]));
    }
    let verdict = if !missing.is_empty() || offsets_ms.is_empty() {
        "incomplete"
    } else if offsets_ms.iter().all(|v| (lo..=hi).contains(v)) {
        "pass"
    } else {
        "fail"
    };
    let max_abs_offset_ms = offsets_ms.iter().map(|v| v.abs()).reduce(f64::max);
    let all = offsets_ms.iter().chain(&slope).chain(&drift).chain(&max_abs_offset_ms);
    if all.chain(Some(&h.period)).any(|v| !v.is_finite()) {
        return Err("result out of numeric range".into());
    }
    Ok(Tlk7::Result {
        verdict,
        offsets_ms,
        missing,
        max_abs_offset_ms,
        slope_ms_per_min: slope,
        accumulated_drift_ms: drift,
        uncertainty_ms: round3(h.period),
    })
}
