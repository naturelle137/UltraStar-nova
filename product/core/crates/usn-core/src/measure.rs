// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Recorder and summary for the integration measurement (WP-M1-52): per-rendered-frame samples of
//! the audio clock, taken by the Godot scene through the gdext boundary. Pure arithmetic so the
//! summary is unit-tested on synthetic series; what the numbers mean is stated in the evidence
//! report, not here.

use serde_json::{json, Value};

#[derive(Debug, Clone, Copy)]
pub struct Sample {
    /// Monotonic ns at the time of the read (in the render thread, `_process`).
    pub t_ns: u64,
    pub audio_frames: u64,
    pub interpolated_frames: u64,
}

#[derive(Debug, Default)]
pub struct Recorder {
    pub samples: Vec<Sample>,
}

fn pct(sorted: &[f64], p: f64) -> f64 {
    if sorted.is_empty() {
        return 0.0;
    }
    let i = ((sorted.len() - 1) as f64 * p).round() as usize;
    sorted[i]
}

fn dist(v: &mut [f64]) -> Value {
    v.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let mean = if v.is_empty() { 0.0 } else { v.iter().sum::<f64>() / v.len() as f64 };
    json!({"mean": mean, "p50": pct(v, 0.5), "p95": pct(v, 0.95), "p99": pct(v, 0.99), "max": pct(v, 1.0)})
}

impl Recorder {
    pub fn push(&mut self, s: Sample) {
        self.samples.push(s);
    }

    /// Summary over samples taken while audio was running (`audio_frames > 0`).
    pub fn summary(&self, rate: u32) -> Value {
        let run: Vec<&Sample> = self.samples.iter().filter(|s| s.audio_frames > 0).collect();
        let rate = f64::from(rate);
        if run.len() < 2 {
            return json!({"valid": false, "reason": "fewer than 2 samples with running audio", "samples": run.len()});
        }
        let first = run[0];
        let last = run[run.len() - 1];
        let mut dt: Vec<f64> = run.windows(2).map(|w| (w[1].t_ns - w[0].t_ns) as f64 / 1e6).collect();
        let backwards = run.windows(2).filter(|w| w[1].interpolated_frames < w[0].interpolated_frames).count();
        let wall_s = (last.t_ns - first.t_ns) as f64 / 1e9;
        let audio_s = (last.audio_frames - first.audio_frames) as f64 / rate;
        // Least-squares slope of delivered frames over monotonic time: callback granularity
        // (one buffer) averages out, unlike last-minus-first.
        let n = run.len() as f64;
        let xs: Vec<f64> = run.iter().map(|s| (s.t_ns - first.t_ns) as f64 / 1e9).collect();
        let ys: Vec<f64> = run.iter().map(|s| (s.audio_frames - first.audio_frames) as f64).collect();
        let (mx, my) = (xs.iter().sum::<f64>() / n, ys.iter().sum::<f64>() / n);
        let sxx: f64 = xs.iter().map(|x| (x - mx) * (x - mx)).sum();
        let sxy: f64 = xs.iter().zip(&ys).map(|(x, y)| (x - mx) * (y - my)).sum();
        let drift_ppm = if sxx > 0.0 { (sxy / sxx / rate - 1.0) * 1e6 } else { 0.0 };
        let mut err: Vec<f64> = run
            .iter()
            .map(|s| {
                let clock_ms = (s.interpolated_frames - first.interpolated_frames) as f64 / rate * 1e3;
                let wall_ms = (s.t_ns - first.t_ns) as f64 / 1e6;
                (clock_ms - wall_ms).abs()
            })
            .collect();
        json!({
            "valid": true,
            "samples": run.len(),
            "wall_s": wall_s,
            "audio_s": audio_s,
            "frame_interval_ms": dist(&mut dt),
            "clock_backwards": backwards,
            "drift_ppm_vs_monotonic": drift_ppm,
            "clock_minus_wall_abs_ms": dist(&mut err),
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn series(n: u64, drift: f64) -> Recorder {
        let mut r = Recorder::default();
        for i in 0..n {
            let t_ns = 1_000_000_000 + i * 16_666_667;
            let f = ((t_ns - 1_000_000_000) as f64 / 1e9 * 48_000.0 * (1.0 + drift)) as u64 + 1;
            r.push(Sample { t_ns, audio_frames: f, interpolated_frames: f });
        }
        r
    }

    #[test]
    fn ideal_series_has_zero_drift_and_no_backwards_steps() {
        let s = series(600, 0.0).summary(48_000);
        assert_eq!(s["valid"], true);
        assert_eq!(s["clock_backwards"], 0);
        assert!(s["drift_ppm_vs_monotonic"].as_f64().unwrap().abs() < 5.0);
        assert!((s["frame_interval_ms"]["p50"].as_f64().unwrap() - 16.67).abs() < 0.01);
    }

    #[test]
    fn injected_drift_is_recovered() {
        let s = series(600, 100e-6).summary(48_000);
        assert!((s["drift_ppm_vs_monotonic"].as_f64().unwrap() - 100.0).abs() < 5.0);
    }

    #[test]
    fn backwards_clock_is_counted_and_short_series_is_invalid() {
        let mut r = series(10, 0.0);
        r.samples[5].interpolated_frames = 1;
        // sample 5 is lower than sample 4: exactly one backwards step
        assert_eq!(r.summary(48_000)["clock_backwards"], 1);
        assert_eq!(Recorder::default().summary(48_000)["valid"], false);
    }
}
