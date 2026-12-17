// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Dry microphone take (DS-REC-I, VM-07, issue #758): what the capture heard during one song, as
//! 48 kHz mono 16-bit WAV, with the song time of its first sample. Nothing of the scoring enters:
//! the samples are the ones the pitch detector gets, before any latency correction, and the take
//! does not depend on what the screen shows. The result is a plain WAV plus a lyric-free JSON
//! sidecar (`usn.record/1`) that `usn-dsreci` registers in its take manifest.
//!
//! A take that is not one unbroken stretch of microphone samples (pause, lost samples, replaced
//! microphone, stall) is flagged `clean: false` with the reasons; the registering tool rejects it.

use crate::decode::Resampler;
use serde_json::{json, Value};

/// Sample rate of a take.
pub const RATE: u32 = 48_000;

pub struct Recorder {
    resampler: Option<Resampler>,
    pcm: Vec<i16>,
    /// Song time of the first capture sample (negative: the capture began before song time 0).
    origin_s: f64,
    issues: Vec<&'static str>,
}

fn to_i16(x: f32) -> i16 {
    (x * 32767.0).round().clamp(-32768.0, 32767.0) as i16
}

impl Recorder {
    /// `rate`: capture rate of the mono samples pushed; `origin_s`: song time of the first one.
    pub fn new(rate: u32, origin_s: f64) -> Self {
        let resampler = (rate != RATE && rate > 0).then(|| Resampler::new(rate, RATE, 1));
        Self { resampler, pcm: Vec::new(), origin_s, issues: Vec::new() }
    }

    pub fn push(&mut self, mono: &[f32]) {
        match self.resampler.as_mut() {
            Some(r) => {
                r.push(mono);
                self.pcm.extend(r.take().into_iter().map(to_i16));
            }
            None => self.pcm.extend(mono.iter().copied().map(to_i16)),
        }
    }

    /// Mark the take as broken; the first report of each reason counts.
    pub fn flag(&mut self, issue: &'static str) {
        if !self.issues.contains(&issue) {
            self.issues.push(issue);
        }
    }

    /// The WAV bytes and the sidecar document. The WAV starts at song time 0 minus `song_start_s`:
    /// a capture that began after song time 0 is padded with silence so that `song_start_s` is
    /// never negative.
    pub fn finish(mut self) -> (Vec<u8>, Value) {
        if let Some(r) = self.resampler.take() {
            self.pcm.extend(r.finish().into_iter().map(to_i16));
        }
        let lead = if self.origin_s > 0.0 { (self.origin_s * f64::from(RATE)).round() as usize } else { 0 };
        let start_s = if self.origin_s > 0.0 { 0.0 } else { -self.origin_s };
        if lead > 0 {
            self.pcm.splice(0..0, std::iter::repeat_n(0, lead));
        }
        let doc = json!({
            "schema": "usn.record/1",
            "rate": RATE,
            "channels": 1,
            "samples": self.pcm.len(),
            "song_start_s": start_s,
            "padded_s": lead as f64 / f64::from(RATE),
            "clean": self.issues.is_empty(),
            "issues": self.issues,
        });
        (crate::wav::encode(RATE, 1, &self.pcm), doc)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::wav::Pcm;

    fn sine(rate: u32, secs: f64) -> Vec<f32> {
        (0..(f64::from(rate) * secs) as usize)
            .map(|i| 0.5 * (2.0 * std::f64::consts::PI * 440.0 * i as f64 / f64::from(rate)).sin() as f32)
            .collect()
    }

    #[test]
    fn the_samples_come_back_unchanged_at_48_khz() {
        let x = sine(48_000, 0.5);
        let mut r = Recorder::new(48_000, -0.35);
        r.push(&x[..1000]);
        r.push(&x[1000..]);
        let (wav, doc) = r.finish();
        let p = Pcm::parse(&wav).unwrap();
        assert_eq!((p.rate, p.channels, p.samples.len()), (48_000, 1, x.len()));
        assert!(p.samples.iter().zip(&x).all(|(a, b)| (a - b).abs() < 1.0 / 16_000.0));
        assert_eq!(doc["song_start_s"], 0.35);
        assert_eq!(doc["clean"], true);
        assert_eq!(doc["schema"], "usn.record/1");
    }

    #[test]
    fn another_rate_is_resampled_to_48_khz_keeping_the_duration() {
        let mut r = Recorder::new(44_100, 0.0);
        for c in sine(44_100, 2.0).chunks(441) {
            r.push(c);
        }
        let (wav, doc) = r.finish();
        let p = Pcm::parse(&wav).unwrap();
        assert_eq!(p.rate, 48_000);
        assert_eq!(p.samples.len(), 96_000);
        assert_eq!(doc["samples"], 96_000);
    }

    #[test]
    fn a_capture_after_song_time_zero_is_padded_so_the_start_is_exact() {
        let mut r = Recorder::new(48_000, 0.5);
        r.push(&[0.25; 480]);
        let (wav, doc) = r.finish();
        let p = Pcm::parse(&wav).unwrap();
        assert_eq!(p.samples.len(), 24_000 + 480);
        assert!(p.samples[..24_000].iter().all(|s| *s == 0.0));
        assert_eq!((doc["song_start_s"].as_f64(), doc["padded_s"].as_f64()), (Some(0.0), Some(0.5)));
    }

    #[test]
    fn a_broken_take_is_flagged_once_per_reason() {
        let mut r = Recorder::new(48_000, 0.0);
        r.flag("paused");
        r.flag("paused");
        r.flag("overrun");
        let (_, doc) = r.finish();
        assert_eq!(doc["clean"], false);
        assert_eq!(doc["issues"], json!(["paused", "overrun"]));
    }

    #[test]
    fn peaks_clip_instead_of_wrapping() {
        let mut r = Recorder::new(48_000, 0.0);
        r.push(&[2.0, -2.0]);
        let (wav, _) = r.finish();
        assert_eq!(&wav[44..48], &[0xff, 0x7f, 0x00, 0x80]);
    }
}
