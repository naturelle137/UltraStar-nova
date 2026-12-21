// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Microphone input restoration (ADR-0043): repairs what the microphone hardware damaged before
//! anything listens to the signal. Two fronts share the blocks:
//!
//! - [`ScoreFront`] (scoring path): [`Declipper`], DC blocker, 60 Hz high-pass. It removes what is
//!   not the voice (offset, rumble, handling below the singing range) and undoes the hardware
//!   clipping of cheap microphones. It never looks at the chart: the pitch detector still measures
//!   what was sung, a bad microphone just stops costing points.
//! - [`MonitorFront`] (speaker path): [`Declipper`] and [`LowGuard`] (plosive and handling thump
//!   suppression plus proximity-effect compensation) before pitch correction and the vocal chain.
//!
//! Every block is causal, sample by sample, keeps its state, allocates nothing after construction
//! and gives the same output for any chunking (deterministic replay, DR-IF07).

mod biquad;
mod declip;
mod lowguard;
pub mod wav;

pub use biquad::{Biquad, Kind};
pub use declip::{Declipper, DeclipStats, LOOKAHEAD_S};
pub use lowguard::{LowGuard, LowGuardStats};

/// One-pole DC blocker (corner ~5 Hz at 48 kHz).
#[derive(Clone, Debug)]
pub struct DcBlock {
    r: f32,
    x1: f32,
    y1: f32,
}

impl DcBlock {
    pub fn new(rate: f32) -> Self {
        Self { r: (-std::f32::consts::TAU * 5.0 / rate).exp(), x1: 0.0, y1: 0.0 }
    }
    #[inline]
    pub fn run(&mut self, x: f32) -> f32 {
        let y = flush(x - self.x1 + self.r * self.y1);
        self.x1 = x;
        self.y1 = y;
        y
    }
}

/// High-pass corner of the scoring front: below the lowest scored pitch (`usn_pitch::F0_MIN_HZ`,
/// 70 Hz), above mains hum and most handling noise.
pub const SCORE_HP_HZ: f32 = 60.0;

/// Restoration in front of the pitch detector of the scoring path.
#[derive(Clone, Debug)]
pub struct ScoreFront {
    dc: DcBlock,
    hp: Biquad,
    declip: Declipper,
}

impl ScoreFront {
    pub fn new(rate: u32) -> Self {
        let r = rate as f32;
        Self { dc: DcBlock::new(r), hp: Biquad::new(Kind::Hp, r, SCORE_HP_HZ, std::f32::consts::FRAC_1_SQRT_2, 0.0), declip: Declipper::new(rate) }
    }
    /// Samples the output lags the input (the declipper's look-ahead).
    pub fn delay(&self) -> usize {
        self.declip.delay()
    }
    /// Restore `buf` in place (output delayed by [`ScoreFront::delay`] samples).
    pub fn process(&mut self, buf: &mut [f32]) {
        for x in buf.iter_mut() {
            let v = sanitize(*x);
            *x = self.hp.run(self.dc.run(self.declip.run(v)));
        }
    }
    pub fn stats(&self) -> DeclipStats {
        self.declip.stats()
    }
}

/// Restoration in front of the player-voice chain (speakers).
#[derive(Clone, Debug)]
pub struct MonitorFront {
    dc: DcBlock,
    dc_ahead: DcBlock,
    declip: Declipper,
    pub low: LowGuard,
}

impl MonitorFront {
    pub fn new(rate: u32) -> Self {
        Self { dc: DcBlock::new(rate as f32), dc_ahead: DcBlock::new(rate as f32), declip: Declipper::new(rate), low: LowGuard::new(rate) }
    }
    pub fn delay(&self) -> usize {
        self.declip.delay()
    }
    #[inline]
    pub fn run(&mut self, x: f32) -> f32 {
        let v = sanitize(x);
        let y = self.dc.run(self.declip.run(v));
        // the detector sees the undelayed input without offset (DC would read as bass)
        let a = self.dc_ahead.run(v);
        self.low.run_ahead(a, y)
    }
    pub fn declip_stats(&self) -> DeclipStats {
        self.declip.stats()
    }
}

/// Largest input magnitude the fronts accept (+24 dBFS): a corrupt buffer cannot overflow the
/// energy trackers.
pub const MAX_INPUT: f32 = 16.0;

#[inline]
pub(crate) fn sanitize(x: f32) -> f32 {
    if x.is_finite() {
        x.clamp(-MAX_INPUT, MAX_INPUT)
    } else {
        0.0
    }
}

/// Recursive state below this is set to zero: a decaying filter must not end in subnormal floats
/// (each costs ~100 cycles on x86 without FTZ, inside the audio callback).
#[inline]
pub(crate) fn flush(v: f32) -> f32 {
    if v.abs() < 1e-20 {
        0.0
    } else {
        v
    }
}

#[inline]
pub(crate) fn coef(ms: f32, rate: f32) -> f32 {
    if ms > 0.0 {
        (-1.0 / (ms * 1e-3 * rate)).exp()
    } else {
        0.0
    }
}

#[inline]
pub(crate) fn db(power: f32) -> f32 {
    10.0 * (power + 1e-12).log10()
}

#[cfg(test)]
pub(crate) mod testsig {
    /// Deterministic voice-like signal: harmonic series with formant-ish weights, 5.5 Hz vibrato
    /// of `vib_cents`, slow amplitude movement and a little noise. `f0` Hz, `amp` peak-ish level.
    pub fn voice(rate: f32, secs: f32, f0: f32, amp: f32, vib_cents: f32) -> Vec<f32> {
        let n = (rate * secs) as usize;
        let mut ph = 0.0f32;
        let mut seed = 12345u32;
        let w = [1.0, 0.7, 0.55, 0.35, 0.3, 0.2, 0.12, 0.08];
        (0..n)
            .map(|i| {
                let t = i as f32 / rate;
                let f = f0 * 2f32.powf(vib_cents / 1200.0 * (std::f32::consts::TAU * 5.5 * t).sin());
                ph += std::f32::consts::TAU * f / rate;
                let mut s = 0.0;
                for (k, wk) in w.iter().enumerate() {
                    s += wk * ((k + 1) as f32 * ph + k as f32 * 0.7).sin();
                }
                seed = seed.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
                let noise = (seed >> 9) as f32 / (1u32 << 23) as f32 - 0.5;
                let env = 0.8 + 0.2 * (std::f32::consts::TAU * 0.7 * t).sin();
                amp * env * s / 2.0 + 0.002 * noise
            })
            .collect()
    }

    pub fn hard_clip(x: &[f32], level: f32) -> Vec<f32> {
        x.iter().map(|v| v.clamp(-level, level)).collect()
    }

    pub fn rms(x: &[f32]) -> f32 {
        (x.iter().map(|v| v * v).sum::<f32>() / x.len().max(1) as f32).sqrt()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_score_front_is_chunking_independent_and_delays_by_its_lookahead() {
        let x = testsig::hard_clip(&testsig::voice(48_000.0, 3.0, 180.0, 0.9, 40.0), 0.3);
        let mut whole = x.clone();
        ScoreFront::new(48_000).process(&mut whole);
        let mut f = ScoreFront::new(48_000);
        let mut parts = Vec::new();
        for c in x.chunks(317) {
            let mut c = c.to_vec();
            f.process(&mut c);
            parts.extend(c);
        }
        assert_eq!(whole, parts);
        assert_eq!(f.delay(), (48_000.0 * LOOKAHEAD_S).round() as usize);
    }

    #[test]
    fn both_fronts_extrapolate_long_clip_runs_without_more_delay() {
        let x = testsig::hard_clip(&testsig::voice(48_000.0, 4.0, 120.0, 0.9, 40.0), 0.12);
        let mut whole = x.clone();
        let mut s = ScoreFront::new(48_000);
        s.process(&mut whole);
        assert!(s.stats().extrapolated > 50 && s.stats().too_long == 0, "{:?}", s.stats());
        assert_eq!(s.delay(), (48_000.0 * LOOKAHEAD_S).round() as usize);
        let mut f = ScoreFront::new(48_000);
        let mut parts = Vec::new();
        for c in x.chunks(3) {
            let mut c = c.to_vec();
            f.process(&mut c);
            parts.extend(c);
        }
        assert_eq!(whole, parts);
        let mut m = MonitorFront::new(48_000);
        let out: Vec<f32> = x.iter().map(|v| m.run(*v)).collect();
        assert!(m.declip_stats().extrapolated > 50 && m.declip_stats().too_long == 0);
        assert_eq!(m.delay(), s.delay());
        assert!(out.iter().all(|v| v.is_finite()));
    }

    #[test]
    fn the_score_front_removes_offset_and_rumble_but_keeps_the_singing_range() {
        let rate = 48_000.0;
        let tone = |f: f32| -> Vec<f32> { (0..48_000 * 2).map(|i| 0.2 * (std::f32::consts::TAU * f * i as f32 / rate).sin() + 0.1).collect() };
        let level = |f: f32| {
            let mut x = tone(f);
            ScoreFront::new(48_000).process(&mut x);
            testsig::rms(&x[48_000..]) / (0.2 / std::f32::consts::SQRT_2)
        };
        assert!(level(20.0) < 0.15, "rumble {}", level(20.0));
        assert!(level(82.0) > 0.7, "low E {}", level(82.0)); // lowest bass note still clearly there
        assert!(level(220.0) > 0.97);
    }

    #[test]
    fn silence_after_sound_ends_in_exact_zeros_and_corrupt_input_is_harmless() {
        let mut x = testsig::voice(48_000.0, 1.0, 200.0, 0.5, 30.0);
        x.extend(vec![0.0; 48_000 * 4]); // the 5 Hz DC blocker needs ~1.4 s to fall below 1e-20
        let mut s = ScoreFront::new(48_000);
        let mut y = x.clone();
        s.process(&mut y);
        assert_eq!(y[y.len() - 1000..].iter().filter(|v| **v != 0.0).count(), 0);
        let mut m = MonitorFront::new(48_000);
        let out: Vec<f32> = x.iter().map(|v| m.run(*v)).collect();
        assert_eq!(out[out.len() - 1000..].iter().filter(|v| **v != 0.0).count(), 0);
        let mut m = MonitorFront::new(48_000);
        for v in [1e20, f32::NAN, -1e30, f32::INFINITY].iter().cycle().take(4800) {
            m.run(*v);
        }
        let after: Vec<f32> = testsig::voice(48_000.0, 2.0, 200.0, 0.3, 30.0).iter().map(|v| m.run(*v)).collect();
        assert!(after.iter().all(|v| v.is_finite()) && m.low.stats.prox_db.is_finite());
    }

    #[test]
    fn an_offset_is_no_bass() {
        let mut m = MonitorFront::new(48_000);
        for v in testsig::voice(48_000.0, 4.0, 220.0, 0.01, 30.0) {
            m.run(v + 0.01);
        }
        assert!(m.low.stats.prox_db < 0.5, "{:?}", m.low.stats);
    }
}
