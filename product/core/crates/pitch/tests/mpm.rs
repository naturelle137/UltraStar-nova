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
