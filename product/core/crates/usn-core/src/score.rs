// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Naive score `naive-0` (WP-M1-57, technical debt TD-001): closes the playable loop until rules
//! v0/v1 enter the product (DR-N23, M2). Input: the notes of the sung voice and the live pitch
//! frames in song time (DR-IF07, unfolded). No calibration, no octave folding, no confidence gate.
//!
//! - pitch: every frame inside a pitched note counts; it is a hit when voiced and within
//!   [`TOLERANCE`] semitones of the note (rap notes: voiced is enough); freestyle notes are skipped.
//!   Pitch ratio = hits / frames over all scored notes.
//! - timing: a note is on time when its first hit frame lies within [`ON_TIME_S`] of the note
//!   start. Timing ratio = on-time notes / scored notes.
//! - points = round(10000 * (0.8 * pitch ratio + 0.2 * timing ratio)), 0..=10000.

use usn_pitch::Frame;

pub const RULE: &str = "naive-0";
pub const TOLERANCE: f64 = 1.0;
pub const ON_TIME_S: f64 = 0.3;
pub const MAX_POINTS: u32 = 10_000;

/// A note of the sung voice as the score needs it (song model v0: `pitch` is the MIDI note).
#[derive(Debug, Clone, PartialEq)]
pub struct Note {
    pub start_s: f64,
    pub duration_s: f64,
    pub pitch: f64,
    pub kind: String,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Score {
    pub points: u32,
    /// Share of frames inside the notes that were hits, whole percent.
    pub pitch_percent: u32,
    /// Share of notes with an on-time first hit, whole percent.
    pub timing_percent: u32,
    pub notes: u32,
}

fn percent(ratio: f64) -> u32 {
    (100.0 * ratio).round() as u32
}

pub fn naive(notes: &[Note], frames: &[Frame]) -> Score {
    let (mut inside, mut hits, mut scored, mut on_time) = (0u64, 0u64, 0u32, 0u32);
    for n in notes.iter().filter(|n| n.kind != "freestyle") {
        scored += 1;
        let end = n.start_s + n.duration_s;
        let rap = n.kind.starts_with("rap");
        let mut first_hit = None;
        for f in frames.iter().filter(|f| f.t_s >= n.start_s && f.t_s < end) {
            inside += 1;
            let hit = f.voiced
                && match f.f0_hz {
                    Some(hz) if !rap => (69.0 + 12.0 * (hz / 440.0).log2() - n.pitch).abs() <= TOLERANCE,
                    _ => rap,
                };
            if hit {
                hits += 1;
                first_hit.get_or_insert(f.t_s);
            }
        }
        on_time += u32::from(first_hit.is_some_and(|t| t - n.start_s <= ON_TIME_S));
    }
    let ratio = |a: f64, b: f64| if b > 0.0 { a / b } else { 0.0 };
    let (pitch, timing) = (ratio(hits as f64, inside as f64), ratio(f64::from(on_time), f64::from(scored)));
    Score {
        points: (f64::from(MAX_POINTS) * (0.8 * pitch + 0.2 * timing)).round() as u32,
        pitch_percent: percent(pitch),
        timing_percent: percent(timing),
        notes: scored,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn note(start_s: f64, pitch: f64, kind: &str) -> Note {
        Note { start_s, duration_s: 1.0, pitch, kind: kind.into() }
    }

    fn sung(t_s: f64, midi: f64) -> Frame {
        Frame { t_s, voiced: true, f0_hz: Some(440.0 * 2f64.powf((midi - 69.0) / 12.0)), confidence: 1.0, onset: false }
    }

    fn track(from: f64, midi: f64) -> Vec<Frame> {
        (0..50).map(|i| sung(from + f64::from(i) * 0.02, midi)).collect()
    }

    #[test]
    fn perfect_wrong_and_silent_order() {
        let notes = [note(0.0, 60.0, "normal"), note(1.0, 64.0, "golden")];
        let perfect: Vec<_> = track(0.0, 60.0).into_iter().chain(track(1.0, 64.0)).collect();
        let detuned: Vec<_> = track(0.0, 60.0).into_iter().chain(track(1.0, 67.0)).collect();
        let silent: Vec<Frame> = (0..100).map(|i| Frame { voiced: false, f0_hz: None, ..sung(f64::from(i) * 0.02, 60.0) }).collect();
        let (p, d, s) = (naive(&notes, &perfect), naive(&notes, &detuned), naive(&notes, &silent));
        assert_eq!((p.points, p.pitch_percent, p.timing_percent), (10_000, 100, 100));
        assert_eq!((d.points, d.pitch_percent, d.timing_percent), (5_000, 50, 50));
        assert_eq!((s.points, s.notes), (0, 2));
        assert_eq!(naive(&notes, &[]).points, 0);
    }

    #[test]
    fn late_first_hit_is_a_pitch_hit_but_not_on_time_and_freestyle_is_skipped() {
        let notes = [note(0.0, 60.0, "normal"), note(1.0, 50.0, "freestyle")];
        let late: Vec<_> = (0..50).map(|i| sung(f64::from(i) * 0.02, if i < 25 { 70.0 } else { 60.0 })).collect();
        let s = naive(&notes, &late);
        assert_eq!((s.notes, s.pitch_percent, s.timing_percent, s.points), (1, 50, 0, 4_000));
    }

    #[test]
    fn rap_counts_voiced_frames() {
        let s = naive(&[note(0.0, 0.0, "rap")], &track(0.0, 80.0));
        assert_eq!(s.points, 10_000);
    }
}
