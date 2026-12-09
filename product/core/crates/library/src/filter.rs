// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Filters of the song list by genre, edition, tag, language and decade (PFS-32). Values are
//! compared case- and accent-folded and whole (not as parts). A song has several genres,
//! tags and languages; a filter lists several wanted values per facet. Within a facet one
//! match is enough, a song must pass every facet that lists values. No filter keeps all songs.

use crate::fold::fold;
use crate::Entry;

#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Filter {
    pub genre: Vec<String>,
    pub edition: Vec<String>,
    pub tag: Vec<String>,
    pub language: Vec<String>,
    /// First year of each wanted decade (1980 for 1980..=1989).
    pub decade: Vec<i32>,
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

impl Filter {
    pub fn is_empty(&self) -> bool {
        *self == Filter::default()
    }

    pub fn matches(&self, e: &Entry) -> bool {
        let m = &e.meta;
        any(&self.genre, &m.genre)
            && any(&self.edition, std::slice::from_ref(&m.edition))
            && any(&self.tag, &m.tags)
            && any(&self.language, &m.language)
            && (self.decade.is_empty() || m.year.is_some_and(|y| self.decade.contains(&decade(y))))
    }

    /// Paths of the matching songs, in the order of `entries`.
    pub fn apply(&self, entries: &[Entry]) -> Vec<String> {
        entries.iter().filter(|e| self.matches(e)).map(|e| e.path.clone()).collect()
    }
}
