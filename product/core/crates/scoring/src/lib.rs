// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Scoring rules v1 (DR-IF08, ADR-0034; v0 kept for the `--rules 0` vectors): song model v0 + pitch track -> score JSON. Normative text:
//! tests/conformance/scoring/SPEC.md. Pure Rust, std only, no Godot dependency (ADR-0028).

use usn_codec::json::{self, float, quote, Json};
use usn_codec::model;

/// The product rules (ADR-0034): rules v0 plus a per-note timing tolerance.
pub const RULES_ID: &str = "usn.scoring-rules/1";
pub const RULE_VERSION: &str = "1";
/// Schema of the persisted contour of a prepared song (`:auto`).
pub const CONTOUR_SCHEMA: &str = "usn.contour-ref/0";
const TIMING_TOLERANCE_S: f64 = 0.04;
const TIMING_STEP_S: f64 = 0.01;
const TOLERANCE: f64 = 1.0;
const MIN_CONFIDENCE: f64 = 0.5;
const MAX_FRAME_AGE_S: f64 = 0.05;
const FALLBACK_TICK_S: f64 = 0.05;
const NOTE_POINTS: i128 = 9000;
const LINE_BONUS_POINTS: i128 = 1000;
const EPS_S: f64 = 1e-9;
const MAX_TICKS_PER_NOTE: f64 = 1e7;

type R<T> = Result<T, String>;

/// Pitch track: parallel arrays of time, f0 (None = unvoiced) and confidence (null -> 1).
#[derive(Debug)]
pub struct Track {
    t: Vec<f64>,
    f0: Vec<Option<f64>>,
    conf: Vec<f64>,
}

impl Track {
    /// The track `semitones` higher (lower when negative): every f0 scaled by the frequency ratio.
    pub fn shifted(&self, semitones: f64) -> Track {
        let r = (semitones / 12.0).exp2();
        Track { t: self.t.clone(), f0: self.f0.iter().map(|f| f.map(|f| f * r)).collect(), conf: self.conf.clone() }
    }
}

fn num(v: &Json) -> Option<f64> {
    match v {
        Json::Num(n, _) if n.is_finite() => Some(*n),
        _ => None,
    }
}

pub fn load_track(text: &str) -> R<Track> {
    load(text, "usn.pitch-track/0")
}

/// A reference contour (`usn.contour-ref/0`, frames as in a pitch track): the per-tick target of
/// the contour mode (SPEC.md §Contour mode).
pub fn load_contour(text: &str) -> R<Track> {
    load(text, CONTOUR_SCHEMA)
}

fn load(text: &str, schema: &str) -> R<Track> {
    let j = json::parse(text)?;
    if j.get("schema") != Some(&Json::Str(schema.into())) {
        return Err(format!("track schema must be '{schema}'"));
    }
    let Some(Json::Arr(frames)) = j.get("frames") else { return Err("pitch track needs frames[]".into()) };
    let mut tr = Track { t: vec![], f0: vec![], conf: vec![] };
    for f in frames {
        let Json::Arr(f) = f else { return Err("frame must be an array".into()) };
        let [t, f0, c] = f.as_slice() else { return Err("frame must have 3 entries".into()) };
        let t = num(t).ok_or("frame time must be a finite number")?;
        if tr.t.last().is_some_and(|&l| t < l) {
            return Err("frame times must be non-decreasing".into());
        }
        let f0 = match f0 {
            Json::Null => None,
            v => Some(num(v).filter(|&x| x > 0.0).ok_or("f0_hz must be null or a positive number")?),
        };
        let c = match c {
            Json::Null => 1.0,
            v => num(v).filter(|x| (0.0..=1.0).contains(x)).ok_or("confidence must be null or within [0, 1]")?,
        };
        tr.t.push(t);
        tr.f0.push(f0);
        tr.conf.push(c);
    }
    Ok(tr)
}

struct Note {
    start_s: f64,
    duration_s: f64,
    pitch: f64,
    kind: String,
    conf: Option<f64>,
}

fn gcd(a: i128, b: i128) -> i128 {
    if b == 0 { a } else { gcd(b, a % b) }
}

/// floor(x + 1/2) for x = n/d (d > 0, n >= 0).
fn round_half_up(n: i128, d: i128) -> i128 {
    (2 * n + d) / (2 * d)
}

fn weight(kind: &str) -> i128 {
    match kind {
        "golden" | "rap-golden" => 2,
        "freestyle" => 0,
        _ => 1,
    }
}

fn ticks(n: &Note, tick_s: f64) -> R<Vec<f64>> {
    let k = (n.duration_s / tick_s).round_ties_even().max(1.0);
    if !(k <= MAX_TICKS_PER_NOTE) {
        return Err("note has too many ticks".into());
    }
    let k = k as usize;
    Ok((0..k).map(|i| n.start_s + (i as f64 + 0.5) * n.duration_s / k as f64).collect())
}

/// Score one voice (None = first) of the song model JSON against the track; returns the
/// result JSON text. Err = invalid song, voice or track (CLI exit 1).
pub fn score(song: &str, track: &Track, voice: Option<&str>) -> R<String> {
    score_rules(song, track, voice, RULE_VERSION)
}

/// Like [`score`] under rule version `rules` (`"0"` or `"1"`).
pub fn score_rules(song: &str, track: &Track, voice: Option<&str>, rules: &str) -> R<String> {
    score_mode(song, track, voice, rules, None)
}

/// Like [`score_rules`]; with `contour` the contour mode of a song the product prepared from plain
/// audio: the target of a tick is the reference pitch at its nominal centre, a tick without a
/// voiced reference leaves earned and maximum, and the result carries `mode` (SPEC.md).
pub fn score_mode(song: &str, track: &Track, voice: Option<&str>, rules: &str, contour: Option<&Track>) -> R<String> {
    score_impl(song, track, voice, rules, contour, TOLERANCE)
}

/// Score with a caller-selected pitch tolerance under rules v1.
pub fn score_mode_tolerance(song: &str, track: &Track, voice: Option<&str>, rules: &str, contour: Option<&Track>, tolerance: f64) -> R<String> {
    if rules != "1" || ![0.5, 1.0, 2.0].contains(&tolerance) {
        return Err("unsupported pitch tolerance".into());
    }
    score_impl(song, track, voice, rules, contour, tolerance)
}

fn score_impl(song: &str, track: &Track, voice: Option<&str>, rules: &str, contour: Option<&Track>, tolerance: f64) -> R<String> {
    let (rules_id, offsets): (&str, Vec<f64>) = match rules {
        "0" => ("usn.scoring-rules/0", vec![0.0]),
        "1" => {
            let k_max = (TIMING_TOLERANCE_S / TIMING_STEP_S).round() as i32;
            (RULES_ID, (-k_max..=k_max).map(|k| k as f64 * TIMING_STEP_S).collect())
        }
        _ => return Err(format!("unknown rule version {rules:?}")),
    };
    let j = json::parse(song)?;
    model::verify(&j).map_err(|e| format!("invalid song model: {e}"))?;
    let Some(Json::Arr(voices)) = j.get("voices") else { return Err("no voices".into()) };
    let id_of = |v: &Json| match v.get("id") {
        Some(Json::Str(s)) => s.clone(),
        _ => String::new(),
    };
    let vj = match voice {
        None => &voices[0],
        Some(id) => voices.iter().find(|v| id_of(v) == id).ok_or_else(|| format!("unknown voice {id:?}"))?,
    };
    let voice_id = id_of(vj);
    let beat_s = j.get("timing").and_then(|t| t.get("beat_s")).and_then(num);
    let tick_s = beat_s.unwrap_or(FALLBACK_TICK_S);
    let mut segments = vec![];
    if let Some(Json::Arr(ss)) = j.get("segments") {
        for s in ss {
            let g = |k: &str| s.get(k).and_then(num).ok_or("segment bounds must be finite");
            segments.push((g("start_s")?, g("end_s")?));
        }
    }
    let voiced_in = |tr: &Track, t: f64| -> Option<f64> {
        let i = tr.t.partition_point(|&x| x <= t + EPS_S).checked_sub(1)?;
        if t - tr.t[i] > MAX_FRAME_AGE_S || tr.conf[i] < MIN_CONFIDENCE {
            return None;
        }
        Some(69.0 + 12.0 * (tr.f0[i]? / 440.0).log2())
    };
    let voiced_midi = |t: f64| voiced_in(track, t);
    let mut unvoiced_ref = 0usize;

    let (mut notes_out, mut lines_out) = (vec![], vec![]);
    let (mut ex_ticks, mut ex_notes, mut unscored) = (0usize, 0usize, 0usize);
    let Some(Json::Arr(lines)) = vj.get("lines") else { return Err("no lines".into()) };
    for (li, lj) in lines.iter().enumerate() {
        let Some(Json::Arr(ns)) = lj.get("notes") else { return Err("no notes".into()) };
        let (mut earned, mut maximum) = (0i128, 0i128);
        for nj in ns {
            let f = |k: &str| nj.get(k).and_then(num).ok_or(format!("note.{k} must be finite"));
            let note = Note {
                start_s: f("start_s")?,
                duration_s: f("duration_s")?,
                pitch: f("pitch")?,
                kind: match nj.get("kind") {
                    Some(Json::Str(s)) => s.clone(),
                    _ => return Err("note.kind".into()),
                },
                conf: nj.get("confidence").and_then(num),
            };
            let w = weight(&note.kind);
            let rec = |status: &str, ticks: usize, hits: usize| {
                format!(
                    "{{\"line\":{li},\"start_s\":{},\"kind\":{},\"weight\":{w},\"status\":{},\"ticks\":{ticks},\"hits\":{hits}}}",
                    float(note.start_s),
                    quote(&note.kind),
                    quote(status)
                )
            };
            if w == 0 {
                unscored += 1;
                notes_out.push(rec("unscored", 0, 0));
                continue;
            }
            let centres = ticks(&note, tick_s)?;
            if note.conf.is_some_and(|c| c < MIN_CONFIDENCE) {
                ex_notes += 1;
                ex_ticks += centres.len();
                notes_out.push(rec("excluded", centres.len(), 0));
                continue;
            }
            // exclusion is decided on the nominal centres, never on the shifted ones
            let kept: Vec<f64> = centres.iter().copied().filter(|&t| !segments.iter().any(|&(a, b)| a <= t && t < b)).collect();
            ex_ticks += centres.len() - kept.len();
            // a tick and the pitch it is judged against; contour mode: the reference at the nominal
            // centre (never a shifted one), none voiced -> the tick leaves the maximum
            let targets: Vec<(f64, f64)> = match contour {
                Some(c) if !note.kind.starts_with("rap") => {
                    let t: Vec<_> = kept.iter().filter_map(|&t| voiced_in(c, t).map(|m| (t, m))).collect();
                    unvoiced_ref += kept.len() - t.len();
                    t
                }
                _ => kept.iter().map(|&t| (t, note.pitch)).collect(),
            };
            let n_ticks = targets.len();
            // one common offset for all ticks of the note: late/early is forgiven, short is not
            let hit = |t: f64, target: f64| {
                voiced_midi(t).is_some_and(|midi| {
                    let d = midi - target;
                    let d = d - 12.0 * (d / 12.0).round_ties_even();
                    note.kind.starts_with("rap") || d.abs() <= tolerance
                })
            };
            let hits = offsets.iter().map(|&o| targets.iter().filter(|&&(t, m)| hit(t + o, m)).count()).max().unwrap_or(0);
            let status = if n_ticks == 0 { "excluded" } else { "scored" };
            ex_notes += usize::from(n_ticks == 0);
            notes_out.push(rec(status, n_ticks, hits));
            earned += w * hits as i128;
            maximum += w * n_ticks as i128;
        }
        lines_out.push((earned, maximum));
    }

    let total_e: i128 = lines_out.iter().map(|l| l.0).sum();
    let total_m: i128 = lines_out.iter().map(|l| l.1).sum();
    let scored: Vec<_> = lines_out.iter().filter(|l| l.1 > 0).collect();
    let (note_pts, bonus) = if total_m > 0 {
        let np = round_half_up(NOTE_POINTS * total_e, total_m);
        // exact sum of earned_i / max_i; falls back to f64 only if i128 would overflow
        let mut sum = (0i128, 1i128);
        let mut exact = true;
        for &&(e, m) in &scored {
            let step = (|| {
                let d = sum.1.checked_mul(m)?;
                let n = sum.0.checked_mul(m)?.checked_add(e.checked_mul(sum.1)?)?;
                let g = gcd(n, d).max(1);
                Some((n / g, d / g))
            })();
            match step {
                Some(s) => sum = s,
                None => exact = false,
            }
        }
        let l = scored.len() as i128;
        let bonus = match (exact, sum.1.checked_mul(l)) {
            (true, Some(d)) => round_half_up(LINE_BONUS_POINTS * sum.0, d),
            _ => {
                let r: f64 = scored.iter().map(|&&(e, m)| e as f64 / m as f64).sum();
                (LINE_BONUS_POINTS as f64 * r / l as f64 + 0.5).floor() as i128
            }
        };
        (np, bonus)
    } else {
        (0, 0)
    };
    let lines: Vec<String> = lines_out
        .iter()
        .enumerate()
        .map(|(i, &(e, m))| {
            let ratio = if m > 0 { float((e as f64 / m as f64 * 1e6).round() / 1e6) } else { "null".into() };
            format!("{{\"line\":{i},\"earned\":{e},\"max\":{m},\"ratio\":{ratio}}}")
        })
        .collect();
    let mode = if contour.is_some() { format!("\"mode\":\"contour\",\"contour\":{{\"unvoiced_reference_ticks\":{unvoiced_ref}}},") } else { String::new() };
    Ok(format!(
        "{{{mode}\"rules\":{{\"id\":{},\"version\":{}}},\"params\":{{\"tolerance_semitones\":{},\"min_confidence\":{},\"max_frame_age_s\":{},\"fallback_tick_s\":{},\"max_points\":10000,\"note_points\":9000,\"line_bonus_points\":1000{}}},\"voice\":{},\"scorable\":{},\"total\":{},\"max_total\":10000,\"note_points\":{note_pts},\"line_bonus\":{bonus},\"earned_weight\":{total_e},\"max_weight\":{total_m},\"excluded\":{{\"notes\":{ex_notes},\"ticks\":{ex_ticks}}},\"unscored_notes\":{unscored},\"lines\":[{}],\"notes\":[{}]}}",
        quote(rules_id),
        quote(rules),
        float(tolerance),
        float(MIN_CONFIDENCE),
        float(MAX_FRAME_AGE_S),
        float(FALLBACK_TICK_S),
        if rules == "1" { format!(",\"timing_tolerance_s\":{},\"timing_step_s\":{}", float(TIMING_TOLERANCE_S), float(TIMING_STEP_S)) } else { String::new() },
        quote(&voice_id),
        total_m > 0,
        note_pts + bonus,
        lines.join(","),
        notes_out.join(",")
    ))
}
