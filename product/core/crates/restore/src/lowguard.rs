// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Low-band guard of the speaker path: one dynamic gain on the band below ~160 Hz, driven by the
//! low band's energy relative to the voice band (300 Hz - 3 kHz):
//!
//! - fast part (plosives "p/b/t", handling thumps, breath blasts): the ratio jumps far above its
//!   running baseline within milliseconds -> cut up to 24 dB, attack 0.5 ms, release 60 ms, for
//!   at most 150 ms per burst;
//! - slow part (proximity effect: a directional capsule close to the mouth boosts the bass): the
//!   baseline above `PROX_REF_DB` -> cut of 70 % of the excess, up to 12 dB, over ~0.4 s.
//!   Reference: an unprocessed voice at ~15 cm; produced vocal stems lie at -14..-25 dB, loud
//!   SingStar takes sung at the mouth at about -1 dB (median of 10 ms blocks).
//!
//! The cut is a low shelf at 200 Hz (coefficients follow the gain every 16 samples); with no cut
//! the output equals the input sample for sample. Zero latency.

use crate::{coef, db, Biquad, Kind};

const SPLIT_HZ: f32 = 160.0;
/// Corner of the low shelf that applies the cut.
const SHELF_HZ: f32 = 200.0;
/// Baseline low/voice ratio (dB) a voice has at a normal distance (~10-15 cm).
pub const PROX_REF_DB: f32 = -8.0;
const PROX_MAX_DB: f32 = 12.0;
/// A burst longer than this is no plosive (a low note, a bass-heavy voice): the cut is released.
const BURST_MAX_S: f32 = 0.15;
const BURST_MARGIN_DB: f32 = 8.0;
const BURST_MAX_DB: f32 = 24.0;
const MIN_LEVEL_DB: f32 = -50.0;

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct LowGuardStats {
    /// Samples with a plosive/thump cut of more than 6 dB.
    pub burst_samples: u64,
    /// Current proximity cut (dB, >= 0).
    pub prox_db: f32,
    pub total_samples: u64,
}

#[derive(Clone, Debug)]
pub struct LowGuard {
    rate: f32,
    lo: Biquad,
    mid: [Biquad; 2],
    e_lo: f32,
    e_mid: f32,
    env_att: f32,
    env_rel: f32,
    base_db: f32,
    base_k: f32,
    prox_db: f32,
    prox_k: f32,
    burst_db: f32,
    b_att: f32,
    b_rel: f32,
    base_fall_k: f32,
    shelf: Biquad,
    cut: f32,
    k: u32,
    burst_age: u32,
    pub stats: LowGuardStats,
}

impl LowGuard {
    pub fn new(rate: u32) -> Self {
        let r = rate as f32;
        Self {
            rate: r,
            lo: Biquad::new(Kind::Lp, r, SPLIT_HZ, std::f32::consts::FRAC_1_SQRT_2, 0.0),
            mid: [Biquad::new(Kind::Hp, r, 300.0, 0.707, 0.0), Biquad::new(Kind::Lp, r, 3000.0, 0.707, 0.0)],
            e_lo: 0.0,
            e_mid: 0.0,
            env_att: coef(0.5, r),
            env_rel: coef(30.0, r),
            base_db: PROX_REF_DB,
            base_k: 1.0 - coef(600.0, r),
            base_fall_k: 1.0 - coef(150.0, r),
            shelf: Biquad::new(Kind::LowShelf, r, SHELF_HZ, 0.6, 0.0),
            cut: 0.0,
            k: 0,
            burst_age: 0,
            prox_db: 0.0,
            prox_k: 1.0 - coef(400.0, r),
            burst_db: 0.0,
            b_att: coef(0.5, r),
            b_rel: coef(60.0, r),
            stats: LowGuardStats::default(),
        }
    }

    #[inline]
    fn env(e: f32, p: f32, att: f32, rel: f32) -> f32 {
        let c = if p > e { att } else { rel };
        crate::flush(c * e + (1.0 - c) * p)
    }

    #[inline]
    pub fn run(&mut self, x: f32) -> f32 {
        self.run_ahead(x, x)
    }

    /// `ahead`: the detector input, a few milliseconds ahead of `x` (the declipper's look-ahead
    /// in [`crate::MonitorFront`]), so the cut is in place when the first low-frequency
    /// half-wave of a plosive arrives.
    #[inline]
    pub fn run_ahead(&mut self, ahead: f32, x: f32) -> f32 {
        let lo = self.lo.run(ahead);
        let m0 = self.mid[0].run(ahead);
        let m = self.mid[1].run(m0);
        self.e_lo = Self::env(self.e_lo, lo * lo, self.env_att, self.env_rel);
        self.e_mid = Self::env(self.e_mid, m * m, self.env_att, self.env_rel);
        let level = db(self.e_lo + self.e_mid);
        let ratio = db(self.e_lo) - db(self.e_mid);
        let mut burst_tgt = 0.0;
        if level > MIN_LEVEL_DB {
            let excess = ratio - self.base_db - BURST_MARGIN_DB;
            if excess > 0.0 {
                self.burst_age += 1;
                if (self.burst_age as f32) < BURST_MAX_S * self.rate {
                    burst_tgt = (excess * 1.5).min(BURST_MAX_DB);
                }
            } else {
                self.burst_age = 0;
            }
            // the baseline rises slowly (a 20 ms burst moves it by a fraction of a dB, a voice
            // that stays bass-heavy is learned within a second) and falls faster
            let r = ratio.clamp(-30.0, 20.0);
            let k = if r > self.base_db { self.base_k } else { self.base_fall_k };
            self.base_db += (r - self.base_db) * k;
        }
        let prox_tgt = (0.7 * (self.base_db - PROX_REF_DB)).clamp(0.0, PROX_MAX_DB);
        self.prox_db = crate::flush(self.prox_db + (prox_tgt - self.prox_db) * self.prox_k);
        let c = if burst_tgt > self.burst_db { self.b_att } else { self.b_rel };
        self.burst_db = crate::flush(c * self.burst_db + (1.0 - c) * burst_tgt);
        let cut = self.prox_db + self.burst_db;
        self.k += 1;
        if self.k >= 16 {
            self.k = 0;
            if (cut - self.cut).abs() > 0.05 {
                self.cut = if cut < 0.05 { 0.0 } else { cut };
                self.shelf.set(Kind::LowShelf, self.rate, SHELF_HZ, 0.6, -self.cut);
            }
        }
        self.stats.total_samples += 1;
        if self.burst_db > 6.0 {
            self.stats.burst_samples += 1;
        }
        self.stats.prox_db = self.prox_db;
        let y = self.shelf.run(x);
        if self.cut == 0.0 { x } else { y }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::testsig::{rms, voice};

    #[test]
    fn a_voice_at_normal_distance_passes_unchanged() {
        let x = voice(48_000.0, 4.0, 220.0, 0.4, 40.0);
        let mut g = LowGuard::new(48_000);
        let y: Vec<f32> = x.iter().map(|v| g.run(*v)).collect();
        let err = rms(&y.iter().zip(&x).map(|(a, b)| a - b).collect::<Vec<_>>());
        assert!(err < 0.02 * rms(&x), "{err}");
        assert!(g.stats.burst_samples < 480, "{:?}", g.stats);
    }

    #[test]
    fn a_plosive_thump_is_cut_and_the_voice_after_it_is_not() {
        let rate = 48_000.0;
        let v = voice(rate, 3.0, 220.0, 0.3, 30.0);
        let mut x = v.clone();
        // "p": 40 Hz-ish decaying pressure pulse of large amplitude at 1.5 s
        let at = 72_000;
        for i in 0..2400 {
            let t = i as f32 / rate;
            x[at + i] += 0.8 * (-t / 0.012).exp() * (std::f32::consts::TAU * 45.0 * t).sin();
        }
        let mut g = LowGuard::new(48_000);
        const AHEAD: usize = 144; // as behind the declipper
        let y: Vec<f32> = (0..x.len()).map(|i| g.run_ahead(x[(i + AHEAD).min(x.len() - 1)], x[i])).collect();
        // what is left of the thump below 100 Hz (the voice's own fundamental at 220 Hz is
        // briefly shelved too and does not count): output minus the voice alone, low-passed
        let w = at..at + 2400;
        let low = |a: &[f32], b: &[f32]| {
            let mut f = Biquad::new(Kind::Lp, rate, 100.0, 0.707, 0.0);
            let d: Vec<f32> = a.iter().zip(b).map(|(p, q)| f.run(p - q)).collect();
            rms(&d[w.clone()])
        };
        let (thump_in, thump_out) = (low(&x, &v), low(&y, &v));
        assert!(thump_out < 0.35 * thump_in, "{thump_out} vs {thump_in}");
        let tail = at + 24_000..at + 48_000;
        let err = rms(&y[tail.clone()].iter().zip(&x[tail.clone()]).map(|(a, b)| a - b).collect::<Vec<_>>());
        assert!(err < 0.05 * rms(&x[tail]), "{err}");
    }

    #[test]
    fn a_bass_heavy_close_voice_gets_a_proximity_cut() {
        let rate = 48_000.0;
        // strong fundamental at 120 Hz (close mic) over a weak voice band
        let x: Vec<f32> = (0..48_000 * 4)
            .map(|i| {
                let t = i as f32 / rate;
                0.5 * (std::f32::consts::TAU * 120.0 * t).sin() + 0.05 * (std::f32::consts::TAU * 960.0 * t).sin()
            })
            .collect();
        let mut g = LowGuard::new(48_000);
        x.iter().for_each(|v| {
            g.run(*v);
        });
        assert!(g.stats.prox_db > 5.0, "{:?}", g.stats);
    }
}
