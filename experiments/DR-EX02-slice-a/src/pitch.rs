// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Simplest classical live pitch: normalised autocorrelation with parabolic peak interpolation.

pub const WINDOW: usize = 2048;
pub const HOP: usize = 480; // 10 ms at 48 kHz

/// Returns f0 in Hz, or None when unvoiced (low energy or weak periodicity).
pub fn estimate(frame: &[f32], sr: f32) -> Option<f32> {
    let n = frame.len();
    let energy: f32 = frame.iter().map(|x| x * x).sum();
    if energy / (n as f32) < 1e-5 {
        return None;
    }
    let (lo, hi) = ((sr / 800.0) as usize, (sr / 70.0) as usize);
    let mut best = (0usize, 0.0f32);
    let mut acf = vec![0.0f32; hi + 2];
    for lag in lo.saturating_sub(1)..=hi + 1 {
        let (mut num, mut e1, mut e2) = (0.0f32, 0.0f32, 0.0f32);
        for i in 0..n - lag {
            num += frame[i] * frame[i + lag];
            e1 += frame[i] * frame[i];
            e2 += frame[i + lag] * frame[i + lag];
        }
        acf[lag] = num / (e1 * e2).sqrt().max(1e-9);
    }
    for lag in lo..=hi {
        if acf[lag] > best.1 && acf[lag] >= acf[lag - 1] && acf[lag] >= acf[lag + 1] {
            best = (lag, acf[lag]);
        }
    }
    // octave guard: prefer the shortest lag whose peak is within 7 % of the global maximum
    for lag in lo..best.0 {
        if acf[lag] >= 0.93 * best.1 && acf[lag] >= acf[lag - 1] && acf[lag] >= acf[lag + 1] {
            best = (lag, acf[lag]);
            break;
        }
    }
    if best.1 < 0.8 {
        return None;
    }
    let l = best.0;
    let (a, b, c) = (acf[l - 1], acf[l], acf[l + 1]);
    let d = a - 2.0 * b + c;
    let off = if d.abs() > 1e-9 { 0.5 * (a - c) / d } else { 0.0 };
    Some(sr / (l as f32 + off))
}

pub fn cents(f: f32, reference: f32) -> f32 {
    1200.0 * (f / reference).log2()
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn sine_220_found() {
        let sr = 48000.0;
        let x: Vec<f32> = (0..WINDOW).map(|i| (6.2831853 * 220.0 * i as f32 / sr).sin() * 0.5).collect();
        let f = estimate(&x, sr).unwrap();
        assert!(cents(f, 220.0).abs() < 5.0, "{f}");
    }
    #[test]
    fn silence_is_unvoiced() {
        assert!(estimate(&vec![0.0; WINDOW], 48000.0).is_none());
    }
}
