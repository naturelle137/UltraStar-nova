// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Synthetic signals only (no corpus, no media).

use std::f64::consts::TAU;
use usn_pitch::{analyze, stream, wav, Detector, Frame, DELAY_S};

const SR: u32 = 44_100;

fn gen(secs: f64, mut f: impl FnMut(f64) -> f64) -> Vec<f32> {
    (0..(secs * f64::from(SR)) as usize).map(|i| f(i as f64 / f64::from(SR)) as f32).collect()
}

fn sine(hz: f64, amp: f64) -> impl Fn(f64) -> f64 {
    move |t| amp * (TAU * hz * t).sin()
}

/// Frame whose centre of analysis lies at song time `t`.
fn at(frames: &[Frame], t: f64) -> &Frame {
    frames.iter().min_by(|a, b| (a.t_s - t).abs().total_cmp(&(b.t_s - t).abs())).unwrap()
}

fn cents(a: f64, b: f64) -> f64 {
    1200.0 * (a / b).log2()
}

#[test]
fn steady_tone_is_voiced_and_in_tune() {
    let fr = analyze(&gen(1.0, sine(220.0, 0.5)), SR).unwrap();
    assert!((99..=101).contains(&fr.len()));
    for f in &fr[3..] {
        assert!(f.voiced && cents(f.f0_hz.unwrap(), 220.0).abs() < 5.0, "{f:?}");
        assert!(f.confidence > 0.9);
    }
    assert!(fr[3..].iter().all(|f| !f.onset));
}

#[test]
fn sine_sweep_follows_the_frequency() {
    // 150 Hz -> 600 Hz exponential sweep over 2 s: f(t) = 150 * 4^(t/2).
    let phase = |t: f64| TAU * 150.0 * 2.0 / 4f64.ln() * (4f64.powf(t / 2.0) - 1.0);
    let fr = analyze(&gen(2.0, |t| 0.5 * phase(t).sin()), SR).unwrap();
    for t in [0.3, 0.6, 1.0, 1.4, 1.7] {
        let f = at(&fr, t);
        let want = 150.0 * 4f64.powf(t / 2.0); // stamp = window centre
        assert!(f.voiced, "t={t}");
        assert!(cents(f.f0_hz.unwrap(), want).abs() < 60.0, "t={t} got {:?} want {want}", f.f0_hz);
    }
}

#[test]
fn vibrato_stays_voiced_within_the_modulation_range() {
    // 330 Hz, +-50 cents at 5.5 Hz.
    let dev = 50.0 / 1200.0 * std::f64::consts::LN_2;
    let ph = |t: f64| TAU * 330.0 * t + 330.0 * dev / 5.5 * (1.0 - (TAU * 5.5 * t).cos());
    let fr = analyze(&gen(1.5, |t| 0.4 * ph(t).sin()), SR).unwrap();
    for f in &fr[3..] {
        assert!(f.voiced && cents(f.f0_hz.unwrap(), 330.0).abs() < 120.0, "{f:?}");
    }
    let (lo, hi) = fr[3..].iter().fold((f64::MAX, 0.0f64), |(l, h), f| (l.min(f.f0_hz.unwrap()), h.max(f.f0_hz.unwrap())));
    assert!(hi / lo > 1.01, "modulation visible: {lo}..{hi}");
}

#[test]
fn silence_is_unvoiced() {
    let fr = analyze(&vec![0.0; SR as usize], SR).unwrap();
    assert!(fr.iter().all(|f| !f.voiced && f.f0_hz.is_none() && f.confidence == 0.0 && !f.onset));
}

#[test]
fn noise_is_mostly_unvoiced() {
    let mut x: u64 = 0x2545_F491_4F6C_DD1D;
    let noise = gen(2.0, |_| {
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        0.5 * ((x >> 11) as f64 / (1u64 << 53) as f64 * 2.0 - 1.0)
    });
    let fr = analyze(&noise, SR).unwrap();
    let voiced = fr.iter().filter(|f| f.voiced).count();
    assert!(voiced * 20 <= fr.len(), "{voiced} of {} voiced", fr.len());
}

#[test]
fn octave_pair_is_not_confused() {
    let mut s = gen(0.6, sine(220.0, 0.5));
    s.extend(gen(0.6, sine(440.0, 0.5)));
    let fr = analyze(&s, SR).unwrap();
    for (t, want) in [(0.3, 220.0), (0.9, 440.0)] {
        let f = at(&fr, t);
        assert!(f.voiced && cents(f.f0_hz.unwrap(), want).abs() < 10.0, "t={t} {f:?}");
    }
}

#[test]
fn onset_marks_unvoiced_to_voiced_only() {
    let mut s = vec![0.0; (0.3 * f64::from(SR)) as usize];
    s.extend(gen(0.5, sine(262.0, 0.5)));
    s.extend(vec![0.0; (0.3 * f64::from(SR)) as usize]);
    let fr = analyze(&s, SR).unwrap();
    assert_eq!(fr.iter().filter(|f| f.onset).count(), 1);
    assert!(fr.iter().filter(|f| f.onset).all(|f| f.voiced));
}

#[test]
fn streaming_equals_offline_for_any_chunking() {
    let mut s = gen(0.5, sine(196.0, 0.5));
    s.extend(gen(0.5, sine(311.0, 0.3)));
    for sr in [SR, 48_000, 22_050, 11_025, 16_000] {
        let want = analyze(&s, sr).unwrap();
        for chunk in [1usize, 7, 441, 1000, 4096, s.len()] {
            let mut det = Detector::new(sr).unwrap();
            let mut got = Vec::new();
            for c in s.chunks(chunk) {
                det.push(c);
                while let Some(f) = det.pull() {
                    got.push(f);
                }
            }
            assert_eq!(got, want, "sr={sr} chunk={chunk}");
        }
    }
}

#[test]
fn frame_count_and_grid_match_the_contract() {
    for sr in [8_000u32, 11_025, 16_000, 44_100, 48_000] {
        let n = (0.77 * f64::from(sr)) as usize;
        let fr = analyze(&vec![0.0; n], sr).unwrap();
        let want = (n as f64 / f64::from(sr) * 100.0).floor() as i64;
        assert!((fr.len() as i64 - want).abs() <= 1, "sr={sr}");
        for (i, f) in fr.iter().enumerate() {
            assert!((f.t_s - ((i + 1) as f64 / 100.0 - DELAY_S)).abs() < 1e-9);
        }
    }
}

#[test]
fn output_is_deterministic_and_valid_json_stream() {
    let s = gen(0.5, sine(220.0, 0.5));
    let a = stream::to_json(&analyze(&s, SR).unwrap());
    assert_eq!(a, stream::to_json(&analyze(&s, SR).unwrap()));
    let doc = usn_pitch::json::parse(&a).unwrap();
    assert_eq!(usn_pitch::validate::validate(&doc, Some(0.5)), Vec::<&str>::new());
}

#[test]
fn malformed_input_errors_without_panic() {
    assert!(Detector::new(0).is_err() && Detector::new(7_999).is_err() && Detector::new(u32::MAX).is_err());
    let good = wav::write_pcm16(&gen(0.1, sine(220.0, 0.5)), SR);
    for len in 0..good.len().min(120) {
        let _ = wav::parse(&good[..len]);
    }
    let mut bad = good.clone();
    bad[22] = 0; // zero channels
    bad[23] = 0;
    assert!(wav::parse(&bad).is_err());
    assert!(wav::parse(b"RIFF\xff\xff\xff\xffWAVEdata\xff\xff\xff\xff").is_err());
    let mut det = Detector::new(SR).unwrap();
    det.push(&[f32::NAN, f32::INFINITY, -f32::INFINITY, 1e30]);
    det.push(&vec![f32::NAN; 5000]);
    while det.pull().is_some() {}
    // truncated data chunk is read as far as it goes
    let mut cut = good;
    cut.truncate(cut.len() - 3);
    assert!(wav::parse(&cut).is_ok());
}

#[test]
fn wav_roundtrip_through_the_reader() {
    let s = gen(0.2, sine(220.0, 0.5));
    let w = wav::parse(&wav::write_pcm16(&s, SR)).unwrap();
    assert_eq!(w.sample_rate, SR);
    assert_eq!(w.samples.len(), s.len());
    assert!(w.samples.iter().zip(&s).all(|(a, b)| (a - b).abs() < 1e-3));
}

#[test]
fn replay_command_and_ops_adapter_are_byte_identical_on_two_runs() {
    use std::io::Write;
    use std::process::{Command, Stdio};
    let exe = env!("CARGO_BIN_EXE_usn-pitch");
    let dir = std::env::temp_dir().join(format!("usn-pitch-det-{}", std::process::id()));
    std::fs::create_dir_all(&dir).unwrap();
    let path = dir.join("in.wav");
    std::fs::write(&path, wav::write_pcm16(&gen(0.5, sine(220.0, 0.5)), SR)).unwrap();
    let run = || Command::new(exe).arg(&path).output().unwrap();
    let (a, b) = (run(), run());
    assert!(a.status.success() && !a.stdout.is_empty());
    assert_eq!(a.stdout, b.stdout);
    // The command emits the product MPM stream: 100 Hz frame grid, MPM delay.
    let doc = usn_pitch::json::parse(std::str::from_utf8(&a.stdout).unwrap()).unwrap();
    let parsed = wav::parse(&std::fs::read(&path).unwrap()).unwrap();
    let want = usn_pitch::stream::to_json(&analyze(&parsed.samples, parsed.sample_rate).unwrap());
    assert_eq!(std::str::from_utf8(&a.stdout).unwrap().trim_end(), want);
    assert!(usn_pitch::validate::validate(&doc, Some(0.5)).is_empty());
    let ops = || {
        let mut c = Command::new(exe).arg("--ops").stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().unwrap();
        c.stdin.take().unwrap().write_all(br#"{"op": "validate", "input": {}}"#).unwrap();
        c.wait_with_output().unwrap()
    };
    assert_eq!(ops().stdout, ops().stdout);
    std::fs::remove_dir_all(&dir).ok();
}
