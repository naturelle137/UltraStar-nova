// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Moods of a song from cheap audio features (#865, ADR-0046): five moods, one or two per song.
//! The features come from `usn-prep mood-features`; the rules here are the whole mapping.

/// The five moods, in the order the filter lists them.
pub const MOODS: [&str; 5] = ["energetic", "calm", "romantic", "rebellious", "happy"];
/// A song has at most this many moods.
pub const MAX_PER_SONG: usize = 2;

/// What `usn-prep mood-features` measured (schema `usn.mood-features/1`).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Features {
    pub loudness_db: f64,
    pub dynamics_db: f64,
    pub centroid_hz: f64,
    pub high_share: f64,
    pub onset_rate: f64,
    pub flux: f64,
    /// Positive: major, negative: minor.
    pub mode: f64,
    pub tempo_bpm: f64,
    pub pulse: f64,
}

/// The measured values the rules weigh, in the order of [`RULES`]: each with the middle and the
/// spread of the tuning sample (ADR-0046), so that 0 is an ordinary song and 1 clearly above.
const SCALE: [(f64, f64); 8] = [
    (-16.092, 3.645),    // loudness, dB
    (12.404, 4.504),     // dynamics, dB
    (2261.692, 438.778), // spectral centre of mass, Hz (brightness)
    (0.099, 0.049),      // share of the energy above 2 kHz
    (3.804, 0.674),      // onsets per second
    (0.293, 0.027),      // spectral flux
    (0.032, 0.141),      // major (positive) against minor
    (131.893, 23.911),   // tempo, BPM
];

/// Per mood: the weight of each value of [`SCALE`], then the bias. Fitted on 150 labelled songs of
/// ADR-0046 (rare moods weighted up); the test sample was never seen.
const RULES: [[f64; 9]; 5] = [
    // loud  dyn    bright high   onsets flux   major  bpm    bias
    [-0.03, -0.10, 0.04, 0.09, 0.11, 0.04, 0.23, 0.00, 0.20],    // energetic
    [-0.04, 0.17, -0.42, -0.27, -0.12, -0.18, 0.01, -0.09, 0.00], // calm
    [0.11, 0.20, 0.17, -0.28, -0.17, -0.12, 0.00, -0.04, 0.07],   // romantic
    [0.17, -0.11, 0.15, 0.47, -0.15, -0.05, -0.30, 0.15, -0.60],  // rebellious
    [-0.20, -0.16, 0.05, -0.00, 0.33, 0.31, 0.06, -0.01, 0.34],   // happy
];

/// A second mood counts when its score is this close to the first.
const SECOND_WITHIN: f64 = 1.5;

/// The tempo between 70 and 180 BPM: charts often write the double (or half) of the felt one.
pub fn tempo(f: &Features, chart_bpm: Option<f64>) -> f64 {
    let mut bpm = chart_bpm.filter(|b| b.is_finite() && *b > 0.0).unwrap_or(f.tempo_bpm);
    if !(bpm.is_finite() && bpm > 0.0) {
        return SCALE[7].0;
    }
    while bpm >= 180.0 {
        bpm /= 2.0;
    }
    while bpm < 70.0 {
        bpm *= 2.0;
    }
    bpm
}

/// One or two moods of a song, the stronger first. `chart_bpm` is the `#BPM` of a chart a person made.
pub fn moods(f: &Features, chart_bpm: Option<f64>) -> Vec<&'static str> {
    let values = [f.loudness_db, f.dynamics_db, f.centroid_hz, f.high_share, f.onset_rate, f.flux, f.mode, tempo(f, chart_bpm)];
    let score = |rule: &[f64; 9]| values.iter().zip(SCALE).zip(rule).map(|((v, (mid, spread)), w)| w * (v - mid) / spread).sum::<f64>() + rule[8];
    let mut ranked: Vec<(f64, &str)> = RULES.iter().zip(MOODS).map(|(r, m)| (score(r), m)).collect();
    ranked.sort_by(|a, b| b.0.total_cmp(&a.0));
    let second = (ranked[0].0 - ranked[1].0 < SECOND_WITHIN).then_some(ranked[1].1);
    std::iter::once(ranked[0].1).chain(second).collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    /// An ordinary song: every value in the middle of the tuning sample.
    fn ordinary() -> Features {
        Features { loudness_db: -16.4, dynamics_db: 11.9, centroid_hz: 2256.0, high_share: 0.1, onset_rate: 3.8, flux: 0.295, mode: 0.03, tempo_bpm: 131.0, pulse: 0.5 }
    }

    fn first(f: Features) -> &'static str {
        moods(&f, None)[0]
    }

    #[test]
    fn each_kind_of_sound_has_its_mood() {
        let quiet = Features { dynamics_db: 20.0, centroid_hz: 1300.0, high_share: 0.02, onset_rate: 2.5, flux: 0.25, ..ordinary() };
        assert_eq!(first(quiet), "calm");
        let lively = Features { onset_rate: 5.5, flux: 0.36, tempo_bpm: 100.0, ..ordinary() };
        assert_eq!(first(lively), "happy");
        let harsh = Features { loudness_db: -9.0, dynamics_db: 7.0, high_share: 0.3, mode: -0.4, onset_rate: 2.8, tempo_bpm: 172.0, ..ordinary() };
        assert_eq!(first(harsh), "rebellious");
    }

    #[test]
    fn a_song_has_one_or_two_different_moods_the_stronger_first() {
        for onset in [0.5, 2.0, 3.8, 5.0, 9.0] {
            for centre in [500.0, 1800.0, 2300.0, 4000.0] {
                let m = moods(&Features { onset_rate: onset, centroid_hz: centre, ..ordinary() }, None);
                assert!((1..=MAX_PER_SONG).contains(&m.len()) && m.iter().all(|x| MOODS.contains(x)), "{m:?}");
                assert!(m.len() == 1 || m[0] != m[1], "{m:?}");
            }
        }
        // far ahead of the next one: a single mood
        assert_eq!(moods(&Features { onset_rate: 9.0, flux: 0.45, ..ordinary() }, None), ["happy"]);
    }

    #[test]
    fn the_chart_tempo_counts_before_the_measured_one_and_is_folded() {
        let f = ordinary();
        assert_eq!(tempo(&f, None), 131.0);
        assert_eq!(tempo(&f, Some(96.0)), 96.0);
        assert_eq!(tempo(&f, Some(384.0)), 96.0);
        assert_eq!(tempo(&f, Some(48.0)), 96.0);
        assert_eq!(tempo(&f, Some(0.0)), 131.0);
        assert_eq!(tempo(&Features { tempo_bpm: 0.0, ..f }, None), SCALE[7].0);
    }
}
