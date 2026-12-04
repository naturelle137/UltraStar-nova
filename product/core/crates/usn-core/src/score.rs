// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! The product score: scoring rules v0 (DR-IF08, `usn-scoring`) over the song model, the sung
//! voice and the calibrated pitch frames (song time after latency compensation, DR-IF07). The
//! frames enter the rules as the same `usn.pitch-track/0` numbers the pitch log holds, so a
//! logged performance replays to the same result.

use usn_codec::json::{self, Json};
use usn_pitch::Frame;
pub use usn_scoring::{RULES_ID, RULE_VERSION};

#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Score {
    pub points: u32,
    pub note_points: u32,
    pub line_bonus: u32,
    /// Earned share of the weighted ticks, whole percent.
    pub pitch_percent: u32,
    /// Notes the rules score (freestyle notes are not).
    pub notes: u32,
}

/// Score `voice` of the song model JSON against `frames`.
pub fn score(model: &str, voice: &str, frames: &[Frame]) -> Result<Score, String> {
    let track = usn_scoring::load_track(&usn_loop::track_json(frames))?;
    let out = json::parse(&usn_scoring::score(model, &track, Some(voice))?)?;
    let num = |k: &str| match out.get(k) {
        Some(Json::Num(n, _)) => Ok(*n),
        _ => Err(format!("score result without {k}")),
    };
    let notes = match out.get("notes") {
        Some(Json::Arr(n)) => n.iter().filter(|n| !matches!(n.get("status"), Some(Json::Str(s)) if s == "unscored")).count(),
        _ => return Err("score result without notes".into()),
    };
    let (earned, max) = (num("earned_weight")?, num("max_weight")?);
    Ok(Score {
        points: num("total")? as u32,
        note_points: num("note_points")? as u32,
        line_bonus: num("line_bonus")? as u32,
        pitch_percent: if max > 0.0 { (100.0 * earned / max).round() as u32 } else { 0 },
        notes: notes as u32,
    })
}
