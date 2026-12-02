// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Microphone latency calibration (ML-C18, DR-INT07, UID-S6): the cue track played during a run,
//! the estimate from cue and response times (`usn-latcal`) and the phase the settings screen
//! shows. No text, no device access: the host plays the cues, captures and feeds the onsets back.

use crate::audio::RATE;
use crate::wav::Pcm;

/// Number of beeps of one run and the gap between them (above the estimator's minimum period).
pub const CUE_COUNT: usize = 10;
pub const CUE_PERIOD_S: f64 = 0.8;
pub const FIRST_CUE_S: f64 = 0.5;
pub const BEEP_S: f64 = 0.12;
pub const BEEP_HZ: f64 = 880.0;
const BEEP_GAIN: f32 = 0.5;
/// The run ends this long after the last cue (room for the latest response).
const TAIL_S: f64 = 0.7;
/// Largest offset the preferences store accepts.
pub const MAX_OFFSET_MS: f64 = 1000.0;

/// Song time of every cue in seconds.
pub fn cues_s() -> Vec<f64> {
    (0..CUE_COUNT).map(|i| FIRST_CUE_S + CUE_PERIOD_S * i as f64).collect()
}

/// Song time at which a run is complete.
pub fn end_s() -> f64 {
    FIRST_CUE_S + CUE_PERIOD_S * (CUE_COUNT - 1) as f64 + TAIL_S
}

/// The cue track: sine beeps at the cue times, silence between.
pub fn cue_track() -> Pcm {
    let mut samples = vec![0.0f32; (end_s() * f64::from(RATE)) as usize];
    for c in cues_s() {
        let from = (c * f64::from(RATE)) as usize;
        for (k, s) in samples[from..].iter_mut().take((BEEP_S * f64::from(RATE)) as usize).enumerate() {
            let t = k as f64 / f64::from(RATE);
            *s = BEEP_GAIN * (std::f64::consts::TAU * BEEP_HZ * t).sin() as f32;
        }
    }
    Pcm { rate: RATE, channels: 1, samples }
}

#[derive(Debug, Clone, PartialEq)]
pub enum Phase {
    Idle,
    Running,
    /// Estimate the player may accept: offset and spread in ms.
    Proposed { offset_ms: f64, spread_ms: f64 },
    /// Reason code (estimator reason or `no-microphone`, `out-of-range`).
    Failed(&'static str),
}

impl Phase {
    pub fn id(&self) -> &'static str {
        match self {
            Phase::Idle => "idle",
            Phase::Running => "running",
            Phase::Proposed { .. } => "proposed",
            Phase::Failed(_) => "failed",
        }
    }
}

/// Outcome of a run from the onsets the capture saw (song time, latency 0).
pub fn evaluate(responses_s: &[f64]) -> Phase {
    let r = usn_latcal::estimate(&cues_s(), responses_s);
    match (r.accepted, r.offset_ms) {
        (true, Some(o)) if o.abs() <= MAX_OFFSET_MS => {
            Phase::Proposed { offset_ms: o, spread_ms: r.spread_ms.unwrap_or(0.0) }
        }
        (true, _) => Phase::Failed("out-of-range"),
        _ => Phase::Failed(r.reason),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use usn_pitch::detector::Detector;

    /// Onsets the YIN detector reports for the cue track delayed by `delay_s`.
    fn onsets(delay_s: f64) -> Vec<f64> {
        let t = cue_track();
        let lead = vec![0.0; (delay_s * f64::from(RATE)) as usize];
        let mut d = Detector::new(RATE).unwrap();
        d.push(&lead);
        d.push(&t.samples);
        std::iter::from_fn(|| d.pull()).filter(|f| f.onset).map(|f| f.t_s).collect()
    }

    #[test]
    fn delayed_cue_track_gives_the_delay_back() {
        for delay in [0.0, 0.12, 0.25] {
            let Phase::Proposed { offset_ms, .. } = evaluate(&onsets(delay)) else { panic!("{delay}") };
            assert!((offset_ms - delay * 1000.0).abs() <= 20.0, "{delay}: {offset_ms}");
        }
    }

    #[test]
    fn silence_and_noise_are_refused() {
        assert_eq!(evaluate(&[]), Phase::Failed("too_few"));
        let scattered: Vec<f64> = (0..10).map(|i| 0.5 + 0.8 * i as f64 + [0.0, 0.3, 0.1, 0.35, 0.05, 0.25, 0.2, 0.33, 0.12, 0.28][i]).collect();
        assert!(matches!(evaluate(&scattered), Phase::Failed(_)));
    }

    #[test]
    fn track_covers_every_cue() {
        let t = cue_track();
        assert!(t.samples.len() as f64 / f64::from(RATE) >= cues_s()[CUE_COUNT - 1] + BEEP_S);
    }
}
