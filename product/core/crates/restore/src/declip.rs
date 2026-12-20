// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Streaming declipper with a fixed look-ahead.
//!
//! Detection: a clipped converter or preamp piles samples up just below one level (per polarity,
//! not necessarily full scale: the SingStar adapters clip at -5.7 dBFS after software gain, with
//! a drooping plateau). A leaky amplitude histogram per polarity (0.25 dB bins, ~4 s memory)
//! shows that pile-up as a top region far denser than the 1.5 dB below it; natural singing thins
//! out towards its peaks because its peak level moves from cycle to cycle and note to note.
//!
//! Repair: while clipping is detected, every run of samples above 93 % of the ceiling is replaced
//! by a cubic Hermite curve through the last good sample before and the first good sample after
//! the run, with the slopes found there (the short-gap case of Laguna & Lerch 2016; a voice peak
//! is close to a parabola over the 1-3 ms a run lasts). The curve never goes below the measured
//! value (the true signal was at least that large) and is capped at +9.5 dB over the ceiling.
//!
//! Runs longer than the look-ahead (default latency unchanged) are extrapolated: when a run
//! reaches the look-ahead, a linear predictor (autocorrelation LPC, order 24, ~5 ms of the
//! signal before the run) continues the signal sample by sample, so no sample leaves with the
//! plateau. When the run ends, the gap between the prediction and the first good sample is
//! blended out over the last samples of the run that have not left the buffer yet (raised
//! cosine); the same floor (measured value) and cap apply. Runs longer than `MAX_RUN_S` stay as
//! they are.

use crate::coef;

/// Look-ahead of the declipper: covers 99 % of the clip runs measured on loud SingStar takes.
pub const LOOKAHEAD_S: f32 = 0.003;
const BINS_PER_DB: f32 = 4.0;
const FLOOR_DB: f32 = -40.0;
const NB: usize = 184; // -40 .. +6 dBFS
const HIST_TAU_S: f32 = 4.0;
/// Count thresholds at 48 kHz; scaled with the rate (the histogram holds ~4 s of samples).
const MIN_TOP: f32 = 3.0;
const MIN_PILE: f32 = 150.0;
const RATIO_ON: f32 = 4.0;
const RATIO_OFF: f32 = 2.5;
const THRESHOLD: f32 = 0.93;
const CAP: f32 = 3.0;
const RING: usize = 1024;
/// Longest run that is extrapolated (the ring must still hold the history before it).
const MAX_RUN_S: f32 = 0.010;
const LPC_ORDER: usize = 24;
const LPC_WIN: usize = 256;

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct DeclipStats {
    /// Clip runs replaced by the cubic curve (within the look-ahead).
    pub repaired: u64,
    /// Clip runs longer than the look-ahead, replaced by the extrapolation.
    pub extrapolated: u64,
    /// Clip runs left as they were (longer than the extrapolation limit, or no usable history).
    pub too_long: u64,
    /// Samples replaced.
    pub samples: u64,
    /// Samples processed while clipping was detected.
    pub active_samples: u64,
    pub total_samples: u64,
}

/// Dot product with eight independent sums (vectorises without fast-math; fixed order, so the
/// result is the same for every call pattern).
#[inline]
fn dot(a: &[f32], b: &[f32]) -> f32 {
    let mut acc = [0f32; 8];
    let (ca, cb) = (a.chunks_exact(8), b.chunks_exact(8));
    let tail: f32 = ca.remainder().iter().zip(cb.remainder()).map(|(x, y)| x * y).sum();
    for (x, y) in ca.zip(cb) {
        for k in 0..8 {
            acc[k] += x[k] * y[k];
        }
    }
    acc.iter().sum::<f32>() + tail
}

#[derive(Clone, Copy, Debug)]
struct Long {
    a: u64,
    p: usize,
    coef: [f32; LPC_ORDER],
}

#[derive(Clone, Debug)]
pub struct Declipper {
    rate: f32,
    buf: Box<[f32; RING]>,
    n: u64,
    delay: usize,
    hist: [[f32; NB]; 2],
    decay: f32,
    block: usize,
    k: usize,
    /// `rate / 48 kHz`: scales MIN_TOP / MIN_PILE.
    scale: f32,
    /// Repair threshold per polarity while clipping is detected (0 = off).
    thr: [f32; 2],
    ceil: [f32; 2],
    /// Open run: (first index, polarity 0 = positive, 1 = negative).
    open: Option<(u64, usize)>,
    /// A run ended at this index (first sample back below); repaired once one more sample is in.
    pending: Option<(u64, u64, usize)>,
    /// An over-long run is being skipped until the signal falls below the threshold.
    skipping: bool,
    /// A run longer than the look-ahead is being extrapolated.
    long: Option<Long>,
    /// Measured samples of the extrapolated run (same slots as `buf`).
    orig: Box<[f32; RING]>,
    max_run: usize,
    stats: DeclipStats,
}

impl Declipper {
    pub fn new(rate: u32) -> Self {
        let r = rate as f32;
        let block = (rate / 100).max(1) as usize;
        Self {
            rate: r,
            buf: Box::new([0.0; RING]),
            n: 0,
            delay: ((r * LOOKAHEAD_S).round() as usize).clamp(8, RING / 2),
            hist: [[0.0; NB]; 2],
            decay: coef(HIST_TAU_S * 1000.0, r).powi(block as i32),
            block,
            k: 0,
            scale: r / 48_000.0,
            thr: [0.0; 2],
            ceil: [0.0; 2],
            open: None,
            pending: None,
            skipping: false,
            long: None,
            orig: Box::new([0.0; RING]),
            max_run: ((r * MAX_RUN_S).round() as usize).clamp(16, RING / 2 - 64),
            stats: DeclipStats::default(),
        }
    }

    pub fn delay(&self) -> usize {
        self.delay
    }

    pub fn stats(&self) -> DeclipStats {
        self.stats
    }

    /// Detected clip ceilings (positive, negative magnitude); 0 while no clipping is detected.
    pub fn ceilings(&self) -> [f32; 2] {
        [if self.thr[0] > 0.0 { self.ceil[0] } else { 0.0 }, if self.thr[1] > 0.0 { self.ceil[1] } else { 0.0 }]
    }

    #[inline]
    fn at(&self, i: u64) -> f32 {
        self.buf[(i as usize) & (RING - 1)]
    }

    #[inline]
    pub fn run(&mut self, x: f32) -> f32 {
        let i = self.n;
        self.buf[(i as usize) & (RING - 1)] = x;
        self.n += 1;
        self.learn(x);
        self.stats.total_samples += 1;
        if self.thr[0] > 0.0 || self.thr[1] > 0.0 {
            self.stats.active_samples += 1;
        }
        if let Some((a, b, p)) = self.pending {
            if i > b {
                self.pending = None;
                self.repair(a, b, p);
            }
        }
        let p = usize::from(x < 0.0);
        let above = self.thr[p] > 0.0 && x.abs() >= self.thr[p];
        if let Some(l) = self.long {
            if l.p == p && above {
                self.orig[(i as usize) & (RING - 1)] = x;
                if ((i - l.a) as usize) < self.max_run {
                    let v = self.predict(&l, i, x);
                    self.buf[(i as usize) & (RING - 1)] = v;
                } else {
                    self.abandon(&l, i);
                }
            } else {
                self.finish_long(&l, i);
            }
            return if i < self.delay as u64 { 0.0 } else { self.at(i - self.delay as u64) };
        }
        match self.open {
            Some((a, q)) => {
                if q == p && above {
                    if (i - a) as usize + 3 > self.delay {
                        self.open = None;
                        if !self.start_long(a, i, p) {
                            self.skipping = true;
                            self.stats.too_long += 1;
                        }
                    }
                } else {
                    self.open = None;
                    self.pending = Some((a, i, q));
                }
            }
            None => {
                if self.skipping {
                    self.skipping = above;
                } else if above && i >= 2 && self.pending.is_none() {
                    self.open = Some((i, p));
                }
            }
        }
        if i < self.delay as u64 {
            0.0
        } else {
            self.at(i - self.delay as u64)
        }
    }

    /// Start extrapolating the run a..=i (polarity p); false when there is no usable history.
    fn start_long(&mut self, a: u64, i: u64, p: usize) -> bool {
        if a < (LPC_WIN + LPC_ORDER) as u64 || self.n - a > 600 {
            return false;
        }
        let Some(coef) = self.lpc(a) else { return false };
        let l = Long { a, p, coef };
        for j in a..=i {
            let obs = self.at(j);
            self.orig[(j as usize) & (RING - 1)] = obs;
            let v = self.predict(&l, j, obs);
            self.buf[(j as usize) & (RING - 1)] = v;
        }
        self.long = Some(l);
        true
    }

    /// Prediction for sample `j` of the run from the samples before it (ring: history, then the
    /// extrapolated run), floored at the measured value `obs` and capped.
    fn predict(&self, l: &Long, j: u64, obs: f32) -> f32 {
        let y = self.guess(l, j);
        let cap = CAP * self.ceil[l.p].max(1e-3);
        if l.p == 0 {
            y.max(obs).min(cap)
        } else {
            y.min(obs).max(-cap)
        }
    }

    #[inline]
    fn guess(&self, l: &Long, j: u64) -> f32 {
        let at = |k: usize| self.buf[((j - 1 - k as u64) as usize) & (RING - 1)];
        let mut acc = [0f32; 4];
        for k in 0..LPC_ORDER {
            acc[k & 3] += l.coef[k] * at(k);
        }
        (acc[0] + acc[1]) + (acc[2] + acc[3])
    }

    /// Linear-prediction coefficients from the window before sample `a` (autocorrelation method,
    /// Hann window, Levinson-Durbin); `None` for a silent or degenerate history.
    fn lpc(&self, a: u64) -> Option<[f32; LPC_ORDER]> {
        let mut w = [0f32; LPC_WIN];
        for (k, v) in w.iter_mut().enumerate() {
            let h = 0.5 - 0.5 * (std::f32::consts::TAU * (k as f32 + 0.5) / LPC_WIN as f32).cos();
            *v = h * self.at(a - LPC_WIN as u64 + k as u64);
        }
        let mut r = [0f64; LPC_ORDER + 1];
        for (lag, rv) in r.iter_mut().enumerate() {
            *rv = f64::from(dot(&w[lag..], &w[..LPC_WIN - lag]));
        }
        if r[0] < 1e-6 {
            return None;
        }
        r[0] *= 1.0 + 1e-5;
        let mut c = [0f64; LPC_ORDER];
        let mut err = r[0];
        for m in 0..LPC_ORDER {
            let acc: f64 = r[m + 1] - (0..m).map(|k| c[k] * r[m - k]).sum::<f64>();
            let kk = acc / err;
            if !kk.is_finite() || kk.abs() >= 1.0 {
                return None;
            }
            let prev = c;
            c[m] = kk;
            for k in 0..m {
                c[k] = prev[k] - kk * prev[m - 1 - k];
            }
            err *= 1.0 - kk * kk;
            if err <= 0.0 {
                return None;
            }
        }
        let mut out = [0f32; LPC_ORDER];
        for (o, v) in out.iter_mut().zip(c) {
            *o = v as f32;
        }
        Some(out)
    }

    /// The run a..i ended at sample `i` (first good one): blend the prediction into it.
    fn finish_long(&mut self, l: &Long, i: u64) {
        self.long = None;
        let a = l.a;
        let guess = self.guess(l, i);
        let d = self.at(i) - guess;
        let len = (i - a) as usize;
        let span = len.min(self.delay.saturating_sub(2));
        let cap = CAP * self.ceil[l.p].max(1e-3);
        for t in 0..span {
            let j = i - span as u64 + t as u64;
            let wgt = 0.5 - 0.5 * (std::f32::consts::PI * (t + 1) as f32 / (span + 1) as f32).cos();
            let slot = (j as usize) & (RING - 1);
            let (e, obs) = (self.buf[slot], self.orig[slot]);
            let v = e + wgt * d;
            self.buf[slot] = if l.p == 0 { v.max(obs).min(cap) } else { v.min(obs).max(-cap) };
        }
        self.stats.extrapolated += 1;
        self.stats.samples += len as u64;
    }

    /// The run is longer than the extrapolation limit: give the unplayed part back as measured.
    fn abandon(&mut self, l: &Long, i: u64) {
        self.long = None;
        self.skipping = true;
        self.stats.too_long += 1;
        for j in l.a.max(i.saturating_sub(self.delay as u64))..=i {
            let slot = (j as usize) & (RING - 1);
            self.buf[slot] = self.orig[slot];
        }
    }

    fn learn(&mut self, x: f32) {
        let a = x.abs();
        if a > 1e-2 {
            let b = ((20.0 * a.log10() - FLOOR_DB) * BINS_PER_DB) as usize;
            self.hist[usize::from(x < 0.0)][b.min(NB - 1)] += 1.0;
        }
        self.k += 1;
        if self.k < self.block {
            return;
        }
        self.k = 0;
        for p in 0..2 {
            let h = &mut self.hist[p];
            h.iter_mut().for_each(|v| *v *= self.decay);
            let Some(top) = (14..NB).rev().find(|&b| h[b] >= MIN_TOP * self.scale) else {
                self.thr[p] = 0.0;
                continue;
            };
            // densest 0.5 dB within the top 1.5 dB (the very top is a thin fringe of overshoot
            // when the clipped signal was filtered or resampled afterwards)
            let (pk, pile) = (top - 5..=top).map(|b| (b, h[b] + h[b - 1])).fold((top, 0.0), |m, c| if c.1 > m.1 { c } else { m });
            let below = h[pk - 8..=pk - 3].iter().sum::<f32>() / 3.0;
            let was = self.thr[p] > 0.0;
            let on = if was { pile >= MIN_PILE * 0.5 * self.scale && pile >= RATIO_OFF * below } else { pile >= MIN_PILE * self.scale && pile >= RATIO_ON * below };
            if on {
                // repair from the lower edge of the pile-up on
                self.ceil[p] = 10f32.powf(((pk + 1) as f32 / BINS_PER_DB + FLOOR_DB) / 20.0);
                self.thr[p] = THRESHOLD * self.ceil[p];
            } else {
                self.thr[p] = 0.0;
            }
        }
        let _ = self.rate;
    }

    /// Replace samples a..b (exclusive) of polarity `p`; a-2, a-1, b, b+1 are intact.
    fn repair(&mut self, a: u64, b: u64, p: usize) {
        if a < 2 || self.n - a > self.delay as u64 + 1 {
            return;
        }
        let (pm, p0, p1, pp) = (self.at(a - 2), self.at(a - 1), self.at(b), self.at(b + 1));
        let t_len = (b - a + 1) as f32;
        let (m0, m1) = ((p0 - pm) * t_len, (pp - p1) * t_len);
        let cap = CAP * self.ceil[p].max(1e-3);
        for i in a..b {
            let t = (i - a + 1) as f32 / t_len;
            let (t2, t3) = (t * t, t * t * t);
            let y = (2.0 * t3 - 3.0 * t2 + 1.0) * p0 + (t3 - 2.0 * t2 + t) * m0 + (-2.0 * t3 + 3.0 * t2) * p1 + (t3 - t2) * m1;
            let obs = self.at(i);
            let v = if p == 0 { y.max(obs).min(cap) } else { y.min(obs).max(-cap) };
            self.buf[(i as usize) & (RING - 1)] = v;
        }
        self.stats.repaired += 1;
        self.stats.samples += b - a;
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::testsig::{hard_clip, rms, voice};

    fn run(x: &[f32]) -> (Vec<f32>, Declipper) {
        let mut d = Declipper::new(48_000);
        let mut y: Vec<f32> = x.iter().map(|v| d.run(*v)).collect();
        y.drain(..d.delay());
        (y, d)
    }

    #[test]
    fn natural_singing_is_left_alone() {
        for (f0, vib) in [(110.0, 50.0), (220.0, 30.0), (440.0, 60.0)] {
            let x = voice(48_000.0, 8.0, f0, 0.5, vib);
            let (y, d) = run(&x);
            let s = d.stats();
            assert!(s.active_samples < s.total_samples / 50, "{f0}: active {} of {}", s.active_samples, s.total_samples);
            let n = y.len();
            let err = rms(&y.iter().zip(&x[..n]).map(|(a, b)| a - b).collect::<Vec<_>>());
            assert!(err < 0.01 * rms(&x), "{f0}: {err}");
        }
    }

    #[test]
    fn hard_clipping_is_found_and_repaired_closer_to_the_original() {
        for (f0, level) in [(130.0, 0.35), (220.0, 0.3), (330.0, 0.4)] {
            let clean = voice(48_000.0, 8.0, f0, 0.9, 40.0);
            let clipped = hard_clip(&clean, level);
            let (y, d) = run(&clipped);
            let s = d.stats();
            assert!(s.repaired > 100, "{f0}: {s:?}");
            assert!((d.ceilings()[0] / level - 1.0).abs() < 0.1, "{:?}", d.ceilings());
            // judge the last 4 s (detection settled)
            let r = 48_000 * 4..y.len();
            let e_clip = rms(&clipped[r.clone()].iter().zip(&clean[r.clone()]).map(|(a, b)| a - b).collect::<Vec<_>>());
            let e_rep = rms(&y[r.clone()].iter().zip(&clean[r.clone()]).map(|(a, b)| a - b).collect::<Vec<_>>());
            assert!(e_rep < 0.75 * e_clip, "{f0}: repaired {e_rep} clipped {e_clip}");
        }
    }

    #[test]
    fn a_ceiling_below_full_scale_with_droop_is_found() {
        // SingStar-like: clip, then a first-order high-pass (droop) and software gain 0.52
        let clean = voice(48_000.0, 8.0, 160.0, 1.5, 40.0);
        let mut hp_state = (0.0f32, 0.0f32);
        let r = (-std::f32::consts::TAU * 4.0 / 48_000.0).exp();
        let x: Vec<f32> = hard_clip(&clean, 0.95)
            .iter()
            .map(|v| {
                let y = v - hp_state.0 + r * hp_state.1;
                hp_state = (*v, y);
                0.52 * y
            })
            .collect();
        let (_, d) = run(&x);
        assert!(d.stats().repaired > 200, "{:?}", d.stats());
    }

    /// Longest clip run (samples) of `x` clipped at `level` (both polarities).
    fn longest_run(x: &[f32], level: f32) -> usize {
        let (mut best, mut cur) = (0, 0);
        for v in x {
            cur = if v.abs() >= level * 0.999 { cur + 1 } else { 0 };
            best = best.max(cur);
        }
        best
    }

    #[test]
    fn runs_longer_than_the_lookahead_are_extrapolated_and_closer_to_the_original() {
        // plateaus of 3-5 ms: only voices up to about 150 Hz have a half period that long
        for (f0, level, vib) in [(110.0, 0.2, 40.0), (110.0, 0.12, 40.0), (150.0, 0.12, 50.0)] {
            let clean = voice(48_000.0, 10.0, f0, 0.9, vib);
            let clipped = hard_clip(&clean, level);
            let (y, d) = run(&clipped);
            let s = d.stats();
            assert!(longest_run(&clipped, level) > 144, "{f0}: test signal has no long run");
            assert!(s.extrapolated > 50, "{f0}: {s:?}");
            assert!(s.too_long * 20 < s.extrapolated + s.repaired, "{f0}: {s:?}");
            let r = 48_000 * 5..y.len();
            let err = |v: &[f32]| rms(&v[r.clone()].iter().zip(&clean[r.clone()]).map(|(a, b)| a - b).collect::<Vec<_>>());
            let (e_clip, e_rep) = (err(&clipped), err(&y));
            assert!(e_rep < 0.75 * e_clip, "{f0}: repaired {e_rep} clipped {e_clip} {s:?}");
        }
    }

    #[test]
    fn shorter_runs_of_higher_voices_stay_within_the_cubic_repair() {
        for (f0, level) in [(220.0, 0.1), (330.0, 0.1), (440.0, 0.1)] {
            let clean = voice(48_000.0, 8.0, f0, 0.9, 40.0);
            let clipped = hard_clip(&clean, level);
            let (y, d) = run(&clipped);
            let r = 48_000 * 4..y.len();
            let err = |v: &[f32]| rms(&v[r.clone()].iter().zip(&clean[r.clone()]).map(|(a, b)| a - b).collect::<Vec<_>>());
            assert!(err(&y) < 0.75 * err(&clipped), "{f0}: {:?}", d.stats());
            assert_eq!(d.stats().extrapolated + d.stats().too_long, 0, "{f0}");
        }
    }

    #[test]
    fn long_runs_are_chunking_independent() {
        let x = hard_clip(&voice(48_000.0, 6.0, 130.0, 0.9, 40.0), 0.12);
        let (whole, d) = run(&x);
        assert!(d.stats().extrapolated > 100);
        for chunk in [1usize, 3, 7, 317] {
            let mut d = Declipper::new(48_000);
            let mut y = Vec::new();
            for c in x.chunks(chunk) {
                y.extend(c.iter().map(|v| d.run(*v)));
            }
            y.drain(..d.delay());
            assert_eq!(whole, y, "chunk {chunk}");
        }
    }

    #[test]
    fn a_run_beyond_the_extrapolation_limit_is_left_as_measured() {
        let mut x = hard_clip(&voice(48_000.0, 6.0, 130.0, 0.9, 40.0), 0.12);
        // a 40 ms plateau at the ceiling in the settled part
        for v in x[48_000 * 4..48_000 * 4 + 1920].iter_mut() {
            *v = 0.12;
        }
        let (y, d) = run(&x);
        assert!(d.stats().too_long >= 1, "{:?}", d.stats());
        assert!(y.iter().all(|v| v.is_finite() && v.abs() <= 0.4));
    }
}
