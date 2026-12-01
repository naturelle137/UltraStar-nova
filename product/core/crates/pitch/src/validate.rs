// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Stream rules of the frames conformance suite (tests/conformance/frames-cases/): `validate`
//! and `to-track` over arbitrary JSON, following the prototype assumptions P-1..P-6 documented in
//! tools/src/usn/frames.py (jitter tolerance 1 ms, dropped frame from 1.5 periods).

use crate::json::{float, quote, Json};

const SCHEMA: &str = "usn.pitch-frames/0";
const TOL_S: f64 = 0.001;
const TOP_KEYS: [&str; 4] = ["schema", "frame_rate_hz", "algorithmic_delay_s", "frames"];
const FRAME_KEYS: [&str; 5] = ["t_s", "voiced", "f0_hz", "confidence", "onset"];

fn num(v: &Json) -> Option<f64> {
    match v {
        Json::Num(n, _) => Some(*n),
        _ => None,
    }
}

fn keys_are(v: &Json, want: &[&str]) -> bool {
    match v {
        Json::Obj(o) => o.len() == want.len() && want.iter().all(|k| v.get(k).is_some()),
        _ => false,
    }
}

/// Reason codes, first occurrence per code, in order of detection; empty = valid.
pub fn validate(stream: &Json, wav_duration_s: Option<f64>) -> Vec<&'static str> {
    let mut reasons: Vec<&'static str> = Vec::new();
    let mut bad = |code: &'static str| {
        if !reasons.contains(&code) {
            reasons.push(code);
        }
    };
    if !keys_are(stream, &TOP_KEYS) {
        bad("RC-FR-FIELDS");
        return reasons;
    }
    let get = |k: &str| stream.get(k).expect("keys checked");
    if get("schema") != &Json::Str(SCHEMA.into()) {
        bad("RC-FR-SCHEMA");
    }
    let rate = num(get("frame_rate_hz")).filter(|r| *r > 0.0);
    if rate.is_none() {
        bad("RC-FR-RATE");
    }
    let delay = num(get("algorithmic_delay_s")).filter(|d| *d >= 0.0);
    if delay.is_none() {
        bad("RC-FR-DELAY");
    }
    let schema_ok = get("schema") == &Json::Str(SCHEMA.into());
    let Json::Arr(frames) = get("frames") else {
        bad("RC-FR-TYPE");
        return reasons;
    };
    let grid = match (rate, delay) {
        (Some(r), Some(d)) if schema_ok => Some((1.0 / r, d, r)),
        _ => None,
    };
    let mut prev: Option<f64> = None;
    for (i, f) in frames.iter().enumerate() {
        if !keys_are(f, &FRAME_KEYS) {
            bad("RC-FR-FIELDS");
            continue;
        }
        let field = |k: &str| f.get(k).expect("keys checked");
        let Some(t) = num(field("t_s")) else {
            bad("RC-FR-TYPE");
            continue;
        };
        let (voiced, onset) = (field("voiced"), field("onset"));
        if !matches!(voiced, Json::Bool(_)) || !matches!(onset, Json::Bool(_)) {
            bad("RC-FR-TYPE");
        }
        if !num(field("confidence")).is_some_and(|c| (0.0..=1.0).contains(&c)) {
            bad("RC-FR-CONFIDENCE");
        }
        let f0 = field("f0_hz");
        if voiced == &Json::Bool(false) && f0 != &Json::Null {
            bad("RC-FR-UNVOICED-F0");
        } else if voiced == &Json::Bool(true) && !num(f0).is_some_and(|v| v > 0.0) {
            bad("RC-FR-VOICED-NO-F0");
        }
        if let Some(p) = prev {
            if t <= p {
                bad("RC-FR-TIME-ORDER");
            } else if let Some((period, _, _)) = grid {
                if t - p >= 1.5 * period {
                    bad("RC-FR-DROPPED");
                }
            }
        }
        if let Some((period, d, _)) = grid {
            let off = t - ((i + 1) as f64 * period - d);
            if off.abs() > TOL_S {
                bad(if i == 0 { "RC-FR-DELAY" } else { "RC-FR-JITTER" });
            }
        }
        prev = Some(t);
    }
    if let (Some((_, _, r)), Some(dur)) = (grid, wav_duration_s) {
        let want = (dur * r).floor();
        if (frames.len() as f64 - want).abs() > 1.0 {
            bad("RC-FR-COUNT");
        }
    }
    reasons
}

/// `usn.pitch-track/0` JSON for a valid stream, else the first reason code.
pub fn to_track(stream: &Json) -> Result<String, &'static str> {
    if let Some(first) = validate(stream, None).first() {
        return Err(first);
    }
    let Some(Json::Arr(frames)) = stream.get("frames") else { return Err("RC-FR-TYPE") };
    let rows: Vec<String> = frames
        .iter()
        .map(|f| {
            let t = num(f.get("t_s").expect("valid")).expect("valid");
            let c = num(f.get("confidence").expect("valid")).expect("valid");
            let f0 = match (f.get("voiced"), f.get("f0_hz").and_then(num)) {
                (Some(Json::Bool(true)), Some(v)) => float(v),
                _ => "null".into(),
            };
            format!("[{},{f0},{}]", float(t), float(c))
        })
        .collect();
    Ok(format!("{{\"schema\":\"usn.pitch-track/0\",\"frames\":[{}]}}", rows.join(",")))
}

/// One conformance op: `{"op": ..., "input": {...}}` -> result JSON text.
pub fn run_op(doc: &Json) -> Result<String, String> {
    let input = doc.get("input").ok_or("missing input")?;
    let stream = input.get("stream").ok_or("missing stream")?;
    match doc.get("op") {
        Some(Json::Str(op)) if op == "validate" => {
            let dur = input.get("wav_duration_s").and_then(num);
            let codes: Vec<String> = validate(stream, dur).iter().map(|c| format!("{{\"code\":{}}}", quote(c))).collect();
            Ok(format!("{{\"reasons\":[{}]}}", codes.join(",")))
        }
        Some(Json::Str(op)) if op == "to-track" => Ok(match to_track(stream) {
            Ok(t) => format!("{{\"track\":{t}}}"),
            Err(code) => format!("{{\"error\":{}}}", quote(code)),
        }),
        _ => Err("unknown op".into()),
    }
}
