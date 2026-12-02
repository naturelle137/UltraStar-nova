// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Calibration-to-scoring loop (ML-C18, DR-INT07, DR-IF07): estimate the latency offset from cue
//! and response events, subtract an accepted offset from the pitch-frame times (a rejected
//! estimate applies 0), keep frames with `0 <= corrected_time < duration_s` and score the
//! uncorrected and the corrected take. Reference: `usn.calloop` (tools/src/usn/calloop.py).
//! Pure Rust, std only, no Godot dependency (ADR-0028). Never panics on malformed input.

use usn_codec::json::{self, float, quote, Json};

pub const BOUNDARY: &str = "0 <= corrected_time < duration_s";

/// Frames of a validated pitch track, shifted by `-offset_s` and clipped to `[0, duration_s)`,
/// as pitch-track JSON text.
fn shifted_track(frames: &[Json], offset_s: f64, duration_s: f64) -> String {
    let kept: Vec<String> = frames
        .iter()
        .filter_map(|f| {
            let Json::Arr(f) = f else { return None };
            let [Json::Num(t, _), f0, conf] = f.as_slice() else { return None };
            let t = t - offset_s;
            if !(0.0 <= t && t < duration_s) {
                return None;
            }
            let v = |j: &Json| match j {
                Json::Num(n, _) => float(*n),
                _ => "null".to_string(),
            };
            Some(format!("[{},{},{}]", float(t), v(f0), v(conf)))
        })
        .collect();
    format!("{{\"schema\":\"usn.pitch-track/0\",\"frames\":[{}]}}", kept.join(","))
}

/// One JSON record (same members as the reference). `Err`: invalid duration, song, voice,
/// track or events.
pub fn run(
    song: &str,
    track: &str,
    events: &[u8],
    duration_s: f64,
    voice: Option<&str>,
) -> Result<String, String> {
    if !duration_s.is_finite() || duration_s <= 0.0 {
        return Err("duration must be finite and positive".into());
    }
    usn_scoring::load_track(track)?;
    let Some(Json::Arr(frames)) = json::parse(track)?.get("frames").cloned() else {
        return Err("pitch track needs frames[]".into());
    };
    let (cues, responses) = usn_latcal::parse_events(events)?;
    let cal = usn_latcal::estimate(&cues, &responses);
    let offset_s = match cal.offset_ms {
        Some(ms) if cal.accepted => ms / 1000.0,
        _ => 0.0,
    };
    let evaluate = |offset: f64| -> Result<String, String> {
        let t = usn_scoring::load_track(&shifted_track(&frames, offset, duration_s))?;
        usn_scoring::score(song, &t, voice)
    };
    Ok(format!(
        "{{\"calibration\":{},\"applied_offset_ms\":{},\"boundary\":{},\"duration_s\":{},\"uncompensated\":{},\"compensated\":{}}}",
        cal.to_json(),
        float(offset_s * 1000.0),
        quote(BOUNDARY),
        float(duration_s),
        evaluate(0.0)?,
        evaluate(offset_s)?
    ))
}
