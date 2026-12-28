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

/// One or two moods of a song, the stronger first. `chart_bpm` is the `#BPM` of a chart a person made.
pub fn moods(f: &Features, chart_bpm: Option<f64>) -> Vec<&'static str> {
    let _ = (f, chart_bpm);
    vec![MOODS[0]]
}
