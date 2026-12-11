// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
use usn_pitch::{mpm, stream, json, validate};

#[test]
fn known_synthetic_frames_and_streaming() {
    let sr = 48_000;
    for hz in [80.0, 220.0, 440.0, 900.0] {
        let samples: Vec<f32> = (0..sr / 4).map(|i| (0.5 * (std::f64::consts::TAU * hz * i as f64 / sr as f64).sin()) as f32).collect();
        let frames = mpm::analyze(&samples, sr).unwrap();
        assert!(frames[5..].iter().all(|f| f.voiced && (1200.0 * (f.f0_hz.unwrap() / hz).log2()).abs() < 5.0));
        let mut detector = mpm::Detector::new(sr).unwrap();
        let mut chunked = Vec::new();
        for chunk in samples.chunks(137) {
            detector.push(chunk);
            while let Some(frame) = detector.pull() { chunked.push(frame); }
        }
        assert_eq!(frames, chunked);
        let encoded = stream::with_timing(&frames, mpm::RATE_HZ, mpm::DELAY_S);
        assert!(validate::validate(&json::parse(&encoded).unwrap(), Some(0.25)).is_empty());
    }
    let silence = mpm::analyze(&vec![0.0; sr as usize / 4], sr).unwrap();
    assert!(silence.iter().all(|f| !f.voiced && f.f0_hz.is_none()));
}

/// A frame's f0 is the f0 at its `t_s` (TL-K4.S compares there): on a steady glide the mean
/// pitch error, expressed as time, is far below the 10 ms frame step at low and high pitches.
#[test]
fn estimate_describes_the_stamped_time() {
    let sr = 48_000.0_f64;
    let cents_per_s = 600.0;
    for start_hz in [90.0_f64, 220.0, 440.0] {
        let rate = std::f64::consts::LN_2 * cents_per_s / 1200.0;
        let samples: Vec<f32> = (0..sr as usize)
            .map(|i| (std::f64::consts::TAU * start_hz * ((rate * i as f64 / sr).exp() - 1.0) / rate))
            .map(|phase| (0.5 * phase.sin()) as f32)
            .collect();
        let lags: Vec<f64> = mpm::analyze(&samples, sr as u32)
            .unwrap()
            .iter()
            .skip(5)
            .filter_map(|f| f.f0_hz.map(|f0| f.t_s - 1200.0 * (f0 / start_hz).log2() / cents_per_s))
            .collect();
        assert!(lags.len() > 80, "{start_hz} Hz: {} voiced frames", lags.len());
        let lag_ms = 1000.0 * lags.iter().sum::<f64>() / lags.len() as f64;
        assert!(lag_ms.abs() < 1.0, "{start_hz} Hz: estimates lag their stamp by {lag_ms} ms");
    }
}
