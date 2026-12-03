// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Microphone latency calibration (ML-C18, DR-INT07, UID-S6): the cue track played during a run,
//! the estimate from cue and response times (`usn-latcal`) and the phase the settings screen
//! shows. Responses are amplitude onsets in the raw capture samples (sample resolution; beeps
//! picked up from the speaker and claps alike, which a pitch detector would miss or place on its
//! frame grid). No text, no device access: the host plays the cues and feeds the capture.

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
/// Sample magnitude (full scale 1.0) that counts as a response.
const ONSET_LEVEL: f32 = 0.05;
/// A new response needs this much time below [`ONSET_LEVEL`] before it.
const ONSET_QUIET_S: f64 = 0.25;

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

/// Response onsets in a mono capture stream.
pub struct Onsets {
    rate: f64,
    origin_s: f64,
    pos: u64,
    last_loud: Option<u64>,
    times_s: Vec<f64>,
}

impl Onsets {
    /// `origin_s`: song time of capture sample 0.
    pub fn new(rate: u32, origin_s: f64) -> Self {
        Self { rate: f64::from(rate.max(1)), origin_s, pos: 0, last_loud: None, times_s: Vec::new() }
    }

    pub fn push(&mut self, samples: &[f32]) {
        for s in samples {
            if s.abs() >= ONSET_LEVEL {
                if self.last_loud.is_none_or(|l| (self.pos - l) as f64 > ONSET_QUIET_S * self.rate) {
                    self.times_s.push(self.origin_s + self.pos as f64 / self.rate);
                }
                self.last_loud = Some(self.pos);
            }
            self.pos += 1;
        }
    }

    /// Samples lost in capture: time moves on.
    pub fn skip(&mut self, samples: u64) {
        self.pos += samples;
    }

    pub fn times_s(&self) -> &[f64] {
        &self.times_s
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

    /// Onsets heard when the capture is `signal` delayed by `delay_s`, fed in device-sized blocks.
    fn onsets(signal: &[f32], delay_s: f64) -> Vec<f64> {
        let mut all = vec![0.0; (delay_s * f64::from(RATE)).round() as usize];
        all.extend_from_slice(signal);
        let mut o = Onsets::new(RATE, 0.0);
        all.chunks(480).for_each(|c| o.push(c));
        o.times_s().to_vec()
    }

    #[test]
    fn delayed_cue_track_gives_the_delay_back_to_the_sample() {
        for delay in [0.0, 0.1234, 0.25] {
            let Phase::Proposed { offset_ms, .. } = evaluate(&onsets(&cue_track().samples, delay)) else { panic!("{delay}") };
            assert!((offset_ms - delay * 1000.0).abs() <= 0.05, "{delay}: {offset_ms}");
        }
    }

    #[test]
    fn unpitched_claps_are_heard() {
        let mut claps = vec![0.0f32; (end_s() * f64::from(RATE)) as usize];
        for c in cues_s() {
            let from = (c * f64::from(RATE)) as usize;
            for (k, s) in claps[from..from + 200].iter_mut().enumerate() {
                *s = if (k * 7919) % 13 < 6 { 0.4 } else { -0.3 };
            }
        }
        let Phase::Proposed { offset_ms, .. } = evaluate(&onsets(&claps, 0.2)) else { panic!() };
        assert!((offset_ms - 200.0).abs() <= 0.05, "{offset_ms}");
    }

    #[test]
    fn constant_loud_input_gives_one_onset_and_lost_samples_keep_time() {
        assert_eq!(onsets(&[0.5; 48_000], 0.0), [0.0]);
        let mut o = Onsets::new(RATE, 1.0);
        o.skip(u64::from(RATE));
        o.push(&[0.5]);
        assert_eq!(o.times_s(), [2.0]);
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
