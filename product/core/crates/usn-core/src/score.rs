// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! The product score: scoring rules v1 (DR-IF08, `usn-scoring`) over the song model, the sung
//! voice and the calibrated pitch frames (song time after latency compensation, DR-IF07). The
//! frames enter the rules as the same `usn.pitch-track/0` numbers the pitch log holds, so a
//! logged performance replays to the same result. A song the product prepared from plain audio is
//! scored in contour mode against its persisted reference contour (ADR-0034, SPEC.md).

use std::sync::Arc;
use std::thread::{self, JoinHandle};

use usn_codec::json::{self, Json};
use usn_pitch::Frame;
pub use usn_scoring::{RULES_ID, RULE_VERSION};

/// The reference contour of a prepared song, parsed once and shared with the live score thread.
pub type Contour = Arc<usn_scoring::Track>;

/// Highscore rule version of the contour mode: its rankings never mix with note scores (ADR-0034).
pub const CONTOUR_RULE: &str = "1-contour";

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Score {
    pub points: u32,
    pub note_points: u32,
    pub line_bonus: u32,
    /// Earned share of the weighted ticks, whole percent.
    pub pitch_percent: u32,
    /// Notes the rules score (freestyle notes are not).
    pub notes: u32,
    /// Scored in contour mode (a song prepared from plain audio); else against the note pitches.
    pub contour: bool,
    /// Best line of the song, whole percent of the line's weight (party mode).
    pub best_line: u32,
    /// Longest run of scored notes in a row of which at least half the ticks were hit (party mode).
    pub streak: u32,
    pub difficulty: &'static str,
}

impl Default for Score {
    fn default() -> Self { Self { points: 0, note_points: 0, line_bonus: 0, pitch_percent: 0, notes: 0, contour: false, best_line: 0, streak: 0, difficulty: "normal" } }
}

impl Score {
    /// Rule version this score belongs to for highscores: contour scores are kept apart.
    pub fn rule(&self) -> &'static str {
        if self.contour { CONTOUR_RULE } else { RULE_VERSION }
    }

    /// Scoring mode id of the result: `contour` or `notes`.
    pub fn mode(&self) -> &'static str {
        if self.contour { "contour" } else { "notes" }
    }
}

/// Score `voice` of the song model JSON against `frames`.
pub fn score(model: &str, voice: &str, frames: &[Frame], contour: Option<&Contour>) -> Result<Score, String> {
    score_difficulty(model, voice, frames, contour, "normal")
}

pub fn score_difficulty(model: &str, voice: &str, frames: &[Frame], contour: Option<&Contour>, difficulty: &'static str) -> Result<Score, String> {
    let tolerance = match difficulty { "easy" => 2.0, "normal" => 1.0, "hard" => 0.5, _ => return Err("invalid difficulty".into()) };
    let track = usn_scoring::load_track(&usn_loop::track_json(frames))?;
    let out = json::parse(&usn_scoring::score_mode_tolerance(model, &track, Some(voice), RULE_VERSION, contour.map(|c| &**c), tolerance)?)?;
    let num = |k: &str| match out.get(k) {
        Some(Json::Num(n, _)) => Ok(*n),
        _ => Err(format!("score result without {k}")),
    };
    let notes = match out.get("notes") {
        Some(Json::Arr(n)) => n.iter().filter(|n| !matches!(n.get("status"), Some(Json::Str(s)) if s == "unscored")).count(),
        _ => return Err("score result without notes".into()),
    };
    let (earned, max) = (num("earned_weight")?, num("max_weight")?);
    let best_line = match out.get("lines") {
        Some(Json::Arr(l)) => l.iter().filter_map(|l| match l.get("ratio") { Some(Json::Num(r, _)) => Some((r * 100.0).round() as u32), _ => None }).max().unwrap_or(0),
        _ => 0,
    };
    let streak = match out.get("notes") {
        Some(Json::Arr(n)) => n
            .iter()
            .filter(|n| matches!(n.get("status"), Some(Json::Str(s)) if s == "scored"))
            .fold((0u32, 0u32), |(run, best), n| {
                let g = |k: &str| match n.get(k) { Some(Json::Num(v, _)) => *v, _ => 0.0 };
                let run = if g("hits") * 2.0 >= g("ticks") && g("ticks") > 0.0 { run + 1 } else { 0 };
                (run, best.max(run))
            })
            .1,
        _ => 0,
    };
    Ok(Score {
        points: num("total")? as u32,
        note_points: num("note_points")? as u32,
        line_bonus: num("line_bonus")? as u32,
        pitch_percent: if max > 0.0 { (100.0 * earned / max).round() as u32 } else { 0 },
        notes: notes as u32,
        contour: contour.is_some(),
        best_line,
        streak,
        difficulty,
    })
}

/// The live score (#565), worked out beside the frame thread: scoring the whole take so far takes
/// tens of milliseconds late in a song (#597). One run at a time; dropping the value drops the
/// running one with its result.
#[derive(Default)]
pub struct LiveScore {
    points: Option<u32>,
    job: Option<JoinHandle<Result<Score, String>>>,
}

impl LiveScore {
    /// Points of the newest finished run.
    pub fn points(&self) -> Option<u32> {
        self.points
    }

    /// A run is not collected yet: [`LiveScore::start`] would be ignored.
    pub fn busy(&self) -> bool {
        self.job.is_some()
    }

    /// Score `voice` of `model` against `frames` in a thread of its own.
    pub fn start(&mut self, model: &str, voice: &str, frames: &[Frame], contour: Option<&Contour>, difficulty: &'static str) {
        if self.busy() {
            return;
        }
        let (model, voice, frames, contour) = (model.to_owned(), voice.to_owned(), frames.to_vec(), contour.cloned());
        self.job = Some(thread::spawn(move || score_difficulty(&model, &voice, &frames, contour.as_ref(), difficulty)));
    }

    /// Collect a finished run without waiting; call once per frame.
    pub fn poll(&mut self) -> Result<(), String> {
        let Some(job) = self.job.take_if(|j| j.is_finished()) else { return Ok(()) };
        self.points = Some(job.join().map_err(|_| "scoring panicked".to_string())??.points);
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::song::Song;

    #[test]
    fn the_live_score_is_worked_out_beside_the_calling_thread() {
        // a long take: 500 notes, ten minutes of frames at 100 per second
        let notes: String = (0..500).map(|i| format!(": {} 8 0 la\n", i * 10)).collect();
        let txt = format!("#VERSION:1.0.0\n#TITLE:T\n#ARTIST:A\n#AUDIO:x.wav\n#BPM:240\n#GAP:0\n{notes}E\n");
        let frames: Vec<_> = (0..60_000)
            .map(|i| usn_pitch::Frame { t_s: f64::from(i) * 0.01, voiced: true, f0_hz: Some(261.626), confidence: 1.0, onset: false })
            .collect();
        let song = Song::from_txt(txt.as_bytes()).unwrap();
        let t = std::time::Instant::now();
        let direct = song.score(&frames).unwrap();
        let direct_time = t.elapsed();

        let mut live = LiveScore::default();
        let t = std::time::Instant::now();
        song.score_live(&mut live, &frames);
        live.poll().unwrap();
        let caller_time = t.elapsed();
        assert!(caller_time < direct_time / 4, "caller waited {caller_time:?} of {direct_time:?}");
        assert!(live.busy());
        assert_eq!(live.points(), None);
        while live.busy() {
            live.poll().unwrap();
            std::thread::yield_now();
        }
        assert_eq!(live.points(), Some(direct.points));
        assert!(direct.points > 0);
    }
}
