// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! MPM pitch detector with a push/pull interface.
//!
//! Frame i analyses the window of `WINDOW_S` ending at sample round((i + 1) * rate / 100) and is
//! stamped `(i + 1) / 100 - DELAY_S` (usn.frames P-1): the estimate describes the window centre,
//! half a window before its end, hence `DELAY_S = WINDOW_S / 2`. To make that true for every pitch,
//! each lag is evaluated on samples centred there (ADR-0031). Samples before the start of the input
//! count as zero.

use std::collections::VecDeque;

pub const RATE_HZ: u32 = 100;
pub const WINDOW_S: f64 = 2048.0 / 48000.0;
pub const DELAY_S: f64 = WINDOW_S / 2.0;
pub const F0_MIN_HZ: f64 = 70.0;
pub const F0_MAX_HZ: f64 = 1000.0;
const SILENCE_RMS: f64 = 0.001;
/// Sample rates the detector accepts: the window must hold two periods of `F0_MIN_HZ`.
pub const MIN_SAMPLE_RATE: u32 = 8_000;
pub const MAX_SAMPLE_RATE: u32 = 384_000;

/// One analysis frame of the DR-IF07 stream.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Frame {
    pub t_s: f64,
    pub voiced: bool,
    pub f0_hz: Option<f64>,
    pub confidence: f64,
    pub onset: bool,
}

pub struct Detector {
    rate: u32,
    window: usize,
    tau_min: usize,
    tau_max: usize,
    /// Samples from absolute index `base` on.
    buf: VecDeque<f32>,
    base: u64,
    next: u64,
    prev_voiced: bool,
    scratch: Vec<f64>,
}

impl Detector {
    /// `Err` if the sample rate is outside `MIN_SAMPLE_RATE..=MAX_SAMPLE_RATE`.
    pub fn new(sample_rate: u32) -> Result<Self, String> {
        if !(MIN_SAMPLE_RATE..=MAX_SAMPLE_RATE).contains(&sample_rate) {
            return Err(format!("sample rate {sample_rate} Hz outside {MIN_SAMPLE_RATE}..={MAX_SAMPLE_RATE}"));
        }
        let sr = f64::from(sample_rate);
        let window = (WINDOW_S * sr).round() as usize;
        let tau_min = ((sr / F0_MAX_HZ).floor() as usize).max(2);
        let tau_max = ((sr / F0_MIN_HZ).floor() as usize).min(window / 2);
        Ok(Self {
            rate: sample_rate,
            window,
            tau_min,
            tau_max,
            buf: VecDeque::new(),
            base: 0,
            next: 0,
            prev_voiced: false,
            scratch: vec![0.0; tau_max + 2],
        })
    }

    fn end_of(&self, i: u64) -> u64 {
        ((i + 1) * u64::from(self.rate) + u64::from(RATE_HZ) / 2) / u64::from(RATE_HZ)
    }

    /// Append samples (mono, full scale +-1.0); non-finite values count as 0.
    pub fn push(&mut self, samples: &[f32]) {
        self.buf.extend(samples.iter().map(|s| if s.is_finite() { *s } else { 0.0 }));
    }

    /// The next frame whose window is complete, if any.
    pub fn pull(&mut self) -> Option<Frame> {
        let end = self.end_of(self.next);
        if end > self.base + self.buf.len() as u64 {
            return None;
        }
        let start = end as i64 - self.window as i64;
        let win: Vec<f64> = (start..end as i64)
            .map(|k| if k < 0 { 0.0 } else { f64::from(self.buf[(k as u64 - self.base) as usize]) })
            .collect();
        let (f0, confidence) = self.estimate(&win);
        let voiced = f0.is_some();
        let frame = Frame {
            t_s: (self.next + 1) as f64 / f64::from(RATE_HZ) - DELAY_S,
            voiced,
            f0_hz: f0,
            confidence,
            onset: voiced && !self.prev_voiced,
        };
        self.prev_voiced = voiced;
        self.next += 1;
        // The next window starts at end_of(next) - window; drop what lies before it.
        let keep_from = self.end_of(self.next).saturating_sub(self.window as u64);
        while self.base < keep_from && !self.buf.is_empty() {
            self.buf.pop_front();
            self.base += 1;
        }
        Some(frame)
    }

    /// (f0 or None, confidence in [0, 1]).
    fn estimate(&mut self, x: &[f64]) -> (Option<f64>, f64) {
        let n = self.window - self.tau_max;
        // Lag tau compares the two stretches of `n` samples centred on the window centre
        // (`n + tau` samples from `(tau_max - tau) / 2` on), so every lag describes the time the
        // frame is stamped with.
        let mut squares = Vec::with_capacity(x.len() + 1);
        squares.push(0.0);
        for v in x {
            squares.push(squares.last().unwrap() + v * v);
        }
        let energy_at = |start: usize| squares[start + n] - squares[start];
        if (energy_at(self.tau_max / 2) / n as f64).sqrt() < SILENCE_RMS {
            return (None, 0.0);
        }
        let d = &mut self.scratch;
        for tau in 0..=self.tau_max {
            let s = (self.tau_max - tau) / 2;
            let corr: f64 = x[s..s + n].iter().zip(&x[s + tau..s + tau + n]).map(|(a, b)| a * b).sum();
            d[tau] = 2.0 * corr / (energy_at(s) + energy_at(s + tau)).max(1e-12);
        }
        let mut peaks = Vec::new();
        let mut i = 1;
        while i < self.tau_max && d[i] > 0.0 { i += 1; }
        while i < self.tau_max {
            if d[i] <= 0.0 && d[i + 1] > 0.0 {
                let mut j = i + 1;
                let mut best = j;
                while j < self.tau_max && d[j] > 0.0 {
                    if d[j] > d[best] { best = j; }
                    j += 1;
                }
                if best >= self.tau_min && best < self.tau_max { peaks.push(best); }
                i = j;
            } else { i += 1; }
        }
        let top = peaks.iter().map(|&p| d[p]).fold(0.0_f64, f64::max).clamp(0.0, 1.0);
        if top < 0.8 { return (None, top); }
        let t = *peaks.iter().find(|&&p| d[p] >= 0.93 * top).unwrap();
        let (a, b, c) = (d[t - 1], d[t], d[t + 1]);
        let den = a - 2.0 * b + c;
        let shift = if den.abs() > 1e-12 { (0.5 * (a - c) / den).clamp(-1.0, 1.0) } else { 0.0 };
        (Some(f64::from(self.rate) / (t as f64 + shift)), top)
    }

}

/// All frames of a complete mono buffer; same result as pushing it in any chunking.
pub fn analyze(samples: &[f32], sample_rate: u32) -> Result<Vec<Frame>, String> {
    let mut det = Detector::new(sample_rate)?;
    det.push(samples);
    let mut out = Vec::new();
    while let Some(f) = det.pull() {
        out.push(f);
    }
    Ok(out)
}
