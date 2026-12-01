// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! YIN pitch detector with a push/pull interface.
//!
//! Frame i analyses the window of `WINDOW_S` ending at sample round((i + 1) * rate / 50) and is
//! stamped `(i + 1) / 50 - DELAY_S` (usn.frames P-1): the estimate describes the window centre,
//! half a window before its end, hence `DELAY_S = WINDOW_S / 2`. Samples before the start of the
//! input count as zero.

use std::collections::VecDeque;

pub const RATE_HZ: u32 = 50;
pub const WINDOW_S: f64 = 0.04;
pub const DELAY_S: f64 = WINDOW_S / 2.0;
pub const F0_MIN_HZ: f64 = 60.0;
pub const F0_MAX_HZ: f64 = 1100.0;
/// Absolute YIN threshold on the normalised difference function.
const THRESHOLD: f64 = 0.15;
/// Window RMS (full scale 1.0) below which a frame is unvoiced without running YIN.
const SILENCE_RMS: f64 = 0.003;
/// Sample rates the detector accepts: the window must hold two periods of `F0_MIN_HZ`.
pub const MIN_SAMPLE_RATE: u32 = 8_000;
pub const MAX_SAMPLE_RATE: u32 = 384_000;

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
        let tau_max = ((sr / F0_MIN_HZ).ceil() as usize).min(window / 2);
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
        let rms = (x.iter().map(|v| v * v).sum::<f64>() / x.len() as f64).sqrt();
        if rms < SILENCE_RMS {
            return (None, 0.0);
        }
        let h = self.window - self.tau_max; // integration length
        let d = &mut self.scratch;
        d[0] = 0.0;
        for tau in 1..=self.tau_max {
            let mut s = 0.0;
            for j in 0..h {
                let e = x[j] - x[j + tau];
                s += e * e;
            }
            d[tau] = s;
        }
        // Cumulative mean normalised difference, in place.
        let mut run = 0.0;
        d[0] = 1.0;
        for tau in 1..=self.tau_max {
            let raw = d[tau];
            run += raw;
            d[tau] = if run > 0.0 { raw * tau as f64 / run } else { 1.0 };
        }
        let mut tau = self.tau_min;
        let mut found = None;
        while tau < self.tau_max {
            if d[tau] < THRESHOLD {
                while tau + 1 < self.tau_max && d[tau + 1] < d[tau] {
                    tau += 1;
                }
                found = Some(tau);
                break;
            }
            tau += 1;
        }
        let Some(t) = found else { return (None, 0.0) };
        let (a, b, c) = (d[t - 1], d[t], d[t + 1]);
        let denom = a - 2.0 * b + c;
        let shift = if denom > 1e-12 { (0.5 * (a - c) / denom).clamp(-1.0, 1.0) } else { 0.0 };
        let period = t as f64 + shift;
        let f0 = f64::from(self.rate) / period;
        (Some(f0), (1.0 - b).clamp(0.0, 1.0))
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
