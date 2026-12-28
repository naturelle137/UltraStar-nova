// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Filters of the song list by artist, genre, edition, tag, language, decade and mood (PFS-32, WP-M5-04, #865). Values are
//! compared case- and accent-folded and whole (not as parts). A song has several genres,
//! tags and languages; a filter lists several wanted values per facet. Within a facet one
//! match is enough, a song must pass every facet that lists values. No filter keeps all songs.

use std::collections::{BTreeMap, BTreeSet};

use crate::fold::fold;
use crate::mood::MOODS;
use crate::Entry;

#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Filter {
    pub artist: Vec<String>,
    pub genre: Vec<String>,
    pub edition: Vec<String>,
    pub tag: Vec<String>,
    pub language: Vec<String>,
    /// First year of each wanted decade (1980 for 1980..=1989).
    pub decade: Vec<i32>,
    /// Mood ids ([`crate::mood::MOODS`]).
    pub mood: Vec<String>,
}

fn any(wanted: &[String], have: &[String]) -> bool {
    wanted.is_empty() || {
        let have: Vec<String> = have.iter().map(|h| fold(h)).collect();
        wanted.iter().any(|w| have.contains(&fold(w.trim())))
    }
}

/// Decade (first year) of `year`; floors for years before 0.
pub fn decade(year: i32) -> i32 {
    year.div_euclid(10) * 10
}

/// The values present in `entries` per facet, for the filter choice: display form of the first
/// spelling found, de-duplicated by folding, sorted by folded value; decades ascending.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Facets {
    pub artist: Vec<String>,
    pub genre: Vec<String>,
    pub edition: Vec<String>,
    pub tag: Vec<String>,
    pub language: Vec<String>,
    pub decade: Vec<i32>,
    /// The mood ids present, in the order of [`crate::mood::MOODS`].
    pub mood: Vec<String>,
}

impl Facets {
    pub fn of(entries: &[Entry]) -> Facets {
        fn add(map: &mut BTreeMap<String, String>, v: &str) {
            let v = v.trim();
            if !v.is_empty() {
                map.entry(fold(v)).or_insert_with(|| v.to_string());
            }
        }
        let mut maps: [BTreeMap<String, String>; 5] = Default::default();
        let mut decades = BTreeSet::new();
        for e in entries {
            let m = &e.meta;
            add(&mut maps[4], &e.artist);
            m.genre.iter().for_each(|v| add(&mut maps[0], v));
            add(&mut maps[1], &m.edition);
            m.tags.iter().for_each(|v| add(&mut maps[2], v));
            m.language.iter().for_each(|v| add(&mut maps[3], v));
            decades.extend(m.year.map(decade));
        }
        let [genre, edition, tag, language, artist] = maps.map(|m| m.into_values().collect());
        let mood = MOODS.iter().filter(|m| entries.iter().any(|e| e.meta.mood.iter().any(|x| x == *m))).map(|m| m.to_string()).collect();
        Facets { artist, genre, edition, tag, language, decade: decades.into_iter().collect(), mood }
    }
}

impl Filter {
    pub fn is_empty(&self) -> bool {
        *self == Filter::default()
    }

    pub fn matches(&self, e: &Entry) -> bool {
        let m = &e.meta;
        any(&self.artist, std::slice::from_ref(&e.artist))
            && any(&self.genre, &m.genre)
            && any(&self.edition, std::slice::from_ref(&m.edition))
            && any(&self.tag, &m.tags)
            && any(&self.language, &m.language)
            && any(&self.mood, &m.mood)
            && (self.decade.is_empty() || m.year.is_some_and(|y| self.decade.contains(&decade(y))))
    }

    /// Paths of the matching songs, in the order of `entries`.
    pub fn apply(&self, entries: &[Entry]) -> Vec<String> {
        entries.iter().filter(|e| self.matches(e)).map(|e| e.path.clone()).collect()
    }
}
