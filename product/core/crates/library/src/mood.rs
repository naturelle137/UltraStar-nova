// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Moods of a song (#865, #914, ADR-0865): five moods, one or two per song. A weighted sum over
//! the audio features, the genre, the words of the chart and, when the Whisper base
//! model is installed, the encoder embedding of `usn-prep mood-features`. The weights ([`crate::mood_weights`])
//! are fitted on labelled songs of ADR-0865.

use std::collections::HashSet;

use crate::mood_weights::{Weights, EMBEDDING, PLAIN, WORDS_MEAN, WITH_EMBEDDING};

/// The five moods, in the order the filter lists them.
pub const MOODS: [&str; 5] = ["energetic", "calm", "romantic", "rebellious", "happy"];
/// A song has at most this many moods.
pub const MAX_PER_SONG: usize = 2;
/// Length of the encoder embedding.
pub const EMBEDDING_LEN: usize = 512;
/// Number of word counts of [`words`].
pub const WORDS_LEN: usize = 8;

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

/// Genre families of the weights: a song is in each one whose words its genre names; the last
/// column marks a song without genre.
const GENRES: [&[&str]; 11] = [
    &["pop"],
    &["rock", "grunge", "new wave", "indie", "alternative", "britpop"],
    &["metal", "punk", "hard", "core", "emo"],
    &["schlager", "volks", "party", "karneval", "ballermann", "mallorca", "apr"],
    &["ballad", "singer", "acoustic", "chanson", "liedermacher", "easy"],
    &["dance", "disco", "electro", "house", "techno", "trance", "edm", "synth", "euro"],
    &["rap", "hip"],
    &["soul", "r&b", "rnb", "funk", "blues", "jazz", "gospel"],
    &["reggae", "ska", "latin", "dancehall"],
    &["folk", "country"],
    &["soundtrack", "musical", "disney", "film", "anime", "christmas", "kinder", "child", "tv"],
];
/// Number of genre columns: the families and "none".
pub const GENRE_LEN: usize = GENRES.len() + 1;

/// Small German and English word lists: love, sadness, rebellion, party, joy, strength.
const LEXICON: [&str; 6] = [
    "love loving lover heart kiss baby darling forever together arms hold touch liebe lieben liebst liebt herz küss küssen kuss schatz arm zusammen für immer dich dir mein amor",
    "cry cried crying tears lonely alone goodbye gone miss lost pain hurt broken sorry sad wein weinen tränen allein einsam abschied vorbei fehlst vermiss verloren schmerz traurig nie",
    "fight war hell death die dead blood kill hate rage burn riot break rules against enemy fuck shit damn devil kampf kämpfen krieg hölle tod tot blut hass hasse wut brennt gegen feind scheiße verdammt teufel",
    "dance dancing party tonight night move body floor music beat shake jump club tanz tanzen tanzt feiern party nacht heute musik hände bier trinken alle",
    "happy sun sunshine summer fun smile free good beautiful day glücklich glück sonne sommer spaß lachen lacht frei schön gut tag leben",
    "power strong rise hero win fire run never stop alive champion stand macht stark held sieg feuer lauf los nie zurück",
];

/// The sung words of a chart: syllables joined at spaces and line ends.
fn sung_words(txt: &str) -> String {
    let (mut text, mut word) = (String::new(), String::new());
    let mut end = |word: &mut String| {
        if !word.is_empty() {
            text.push_str(word);
            text.push(' ');
            word.clear();
        }
    };
    for line in txt.lines() {
        if line.starts_with([':', '*', 'F', 'R', 'G']) {
            // kind, start, length, pitch, syllable (which keeps its own spaces)
            let Some(syllable) = line.splitn(5, ' ').nth(4) else { continue };
            if syllable.starts_with(' ') {
                end(&mut word);
            }
            word.extend(syllable.trim().chars().filter(|c| *c != '~'));
            if syllable.ends_with(' ') {
                end(&mut word);
            }
        } else if line.starts_with('-') {
            end(&mut word);
        }
    }
    end(&mut word);
    text
}

/// Counts of the chart's words: the share of each word list, the share of different words and the
/// logarithm of the number of words. `None` for a chart without words.
pub fn words(txt: &str) -> Option<[f64; WORDS_LEN]> {
    let text = sung_words(txt).to_lowercase();
    let all: Vec<&str> = text.split(|c: char| !matches!(c, 'a'..='z' | 'ä' | 'ö' | 'ü' | 'ß')).filter(|w| !w.is_empty()).collect();
    if all.is_empty() {
        return None;
    }
    let n = all.len() as f64;
    let mut out = [0.0; WORDS_LEN];
    for (share, list) in out.iter_mut().zip(LEXICON) {
        let list: HashSet<&str> = list.split(' ').collect();
        *share = all.iter().filter(|w| list.contains(**w)).count() as f64 / n;
    }
    out[6] = all.iter().collect::<HashSet<_>>().len() as f64 / n;
    out[7] = n.ln();
    Some(out)
}

/// The genre columns of a song's genres.
pub fn genre_columns(genre: &[String]) -> [f64; GENRE_LEN] {
    let text = genre.join(" ").to_lowercase();
    let mut out = [0.0; GENRE_LEN];
    for (column, names) in out.iter_mut().zip(GENRES) {
        *column = f64::from(u8::from(names.iter().any(|n| text.contains(n))));
    }
    out[GENRE_LEN - 1] = f64::from(u8::from(text.trim().is_empty()));
    out
}

/// The tempo between 70 and 180 BPM: charts often write the double (or half) of the felt one.
pub fn tempo(f: &Features, chart_bpm: Option<f64>) -> f64 {
    let mut bpm = chart_bpm.filter(|b| b.is_finite() && *b > 0.0).unwrap_or(f.tempo_bpm);
    if !(bpm.is_finite() && bpm > 0.0) {
        return 132.0;
    }
    while bpm >= 180.0 {
        bpm /= 2.0;
    }
    while bpm < 70.0 {
        bpm *= 2.0;
    }
    bpm
}

/// What is known about one song.
#[derive(Debug, Clone, Copy)]
pub struct Song<'a> {
    pub features: &'a Features,
    /// `#BPM` of a chart a person made.
    pub chart_bpm: Option<f64>,
    pub genre: &'a [String],
    pub words: Option<&'a [f64; WORDS_LEN]>,
    pub embedding: Option<&'a [f32]>,
}

/// One or two moods of a song, the stronger first.
pub fn moods(song: &Song) -> Vec<&'static str> {
    let f = song.features;
    let audio = [f.loudness_db, f.dynamics_db, f.centroid_hz, f.high_share, f.onset_rate, f.flux, f.mode, tempo(f, song.chart_bpm), f.pulse];
    let (genre, words) = (genre_columns(song.genre), song.words.unwrap_or(&WORDS_MEAN));
    let embedding = song.embedding.filter(|e| e.len() == EMBEDDING_LEN);
    let w: &Weights = if embedding.is_some() { &WITH_EMBEDDING } else { &PLAIN };
    let dot = |a: &[f64], b: &[f64]| a.iter().zip(b).map(|(a, b)| a * b).sum::<f64>();
    let mut ranked: Vec<(f64, &str)> = MOODS
        .iter()
        .enumerate()
        .map(|(m, mood)| {
            let heard = embedding.map_or(0.0, |e| e.iter().zip(&EMBEDDING[m]).map(|(x, w)| f64::from(*x) * f64::from(*w)).sum());
            let score = w.bias[m] + dot(&w.audio[m], &audio) + dot(&w.genre[m], &genre) + dot(&w.words[m], words) + heard;
            (score.max(0.01), *mood)
        })
        .collect();
    ranked.sort_by(|a, b| b.0.total_cmp(&a.0));
    // a second mood only when it comes close to the first: no filter becomes a catch-all
    let second = (ranked[1].0 / ranked[0].0 >= w.second).then_some(ranked[1].1);
    std::iter::once(ranked[0].1).chain(second).collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    /// An ordinary song: every value in the middle of the labelled songs.
    fn ordinary() -> Features {
        Features { loudness_db: -16.4, dynamics_db: 11.9, centroid_hz: 2256.0, high_share: 0.1, onset_rate: 3.8, flux: 0.295, mode: 0.03, tempo_bpm: 131.0, pulse: 0.5 }
    }

    fn song<'a>(features: &'a Features, genre: &'a [String], embedding: Option<&'a [f32]>) -> Song<'a> {
        Song { features, chart_bpm: None, genre, words: None, embedding }
    }

    #[test]
    fn a_song_has_one_or_two_different_moods_the_stronger_first() {
        let pop = ["Pop".to_string()];
        for onset in [0.5, 2.0, 3.8, 5.0, 9.0] {
            for centre in [500.0, 1800.0, 2300.0, 4000.0] {
                let f = Features { onset_rate: onset, centroid_hz: centre, ..ordinary() };
                for genre in [&[][..], &pop[..]] {
                    let embedding = [0.1f32; EMBEDDING_LEN];
                    for e in [None, Some(&embedding[..])] {
                        let m = moods(&song(&f, genre, e));
                        assert!((1..=MAX_PER_SONG).contains(&m.len()) && m.iter().all(|x| MOODS.contains(x)), "{m:?}");
                        assert!(m.len() == 1 || m[0] != m[1], "{m:?}");
                    }
                }
            }
        }
    }

    #[test]
    fn sound_genre_and_embedding_move_the_mood() {
        let quiet = Features { loudness_db: -26.0, dynamics_db: 20.0, centroid_hz: 1300.0, high_share: 0.02, onset_rate: 2.5, flux: 0.25, ..ordinary() };
        assert_eq!(moods(&song(&quiet, &[], None))[0], "calm");
        let metal = ["Heavy Metal".to_string()];
        let harsh = Features { loudness_db: -9.0, dynamics_db: 7.0, high_share: 0.25, mode: -0.3, ..ordinary() };
        assert_eq!(moods(&song(&harsh, &metal, None))[0], "rebellious");
        // an embedding along a mood's weights brings that mood to the front
        let f = ordinary();
        for (m, mood) in MOODS.iter().enumerate() {
            let e: Vec<f32> = EMBEDDING[m].iter().map(|w| w * 2000.0).collect();
            assert_eq!(moods(&song(&f, &[], Some(&e)))[0], *mood);
        }
        // one of another length is none at all
        assert_eq!(moods(&song(&f, &[], Some(&[1.0; 3]))), moods(&song(&f, &[], None)));
    }

    #[test]
    fn the_words_are_the_sung_syllables_of_the_chart() {
        let chart = "#TITLE:Love love\n: 0 2 0 Lie\n: 2 2 0 be\n: 4 2 0 ~\n: 6 2 0  dich\n- 9\n* 10 2 0 tanz\nF 12 2 0  la~ \nE\n";
        assert_eq!(sung_words(chart), "Liebe dich tanz la ");
        let w = words(chart).unwrap();
        // "liebe" and "dich" of the love list, "tanz" of the party list, four different words
        assert_eq!((w[0], w[3], w[6], w[7]), (0.5, 0.25, 1.0, 4f64.ln()));
        assert_eq!(words("#TITLE:Love\nE\n"), None);
    }

    #[test]
    fn a_song_is_in_every_genre_family_its_genre_names() {
        let columns = |g: &[&str]| {
            let c = genre_columns(&g.iter().map(|s| s.to_string()).collect::<Vec<_>>());
            (0..GENRE_LEN).filter(|i| c[*i] == 1.0).collect::<Vec<_>>()
        };
        assert_eq!(columns(&["Pop-Punk"]), [0, 2]);
        assert_eq!(columns(&["Deutscher Schlager", "Disco"]), [3, 5]);
        assert_eq!(columns(&[]), [GENRE_LEN - 1]);
        assert!(columns(&["Polka"]).is_empty());
    }

    #[test]
    fn the_chart_tempo_counts_before_the_measured_one_and_is_folded() {
        let f = ordinary();
        assert_eq!(tempo(&f, None), 131.0);
        assert_eq!(tempo(&f, Some(96.0)), 96.0);
        assert_eq!(tempo(&f, Some(384.0)), 96.0);
        assert_eq!(tempo(&f, Some(48.0)), 96.0);
        assert_eq!(tempo(&f, Some(0.0)), 131.0);
        assert_eq!(tempo(&Features { tempo_bpm: 0.0, ..f }, None), 132.0);
    }
}
