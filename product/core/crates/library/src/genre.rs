// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Genre of a song without `#GENRE` (issue #861): taken from the other songs of the same artist in
//! the library (folded artist), then, only when the caller holds one, from an online answer per
//! artist. The song's own `#GENRE` always wins; nothing here writes a file.

use std::collections::BTreeMap;

use crate::fold::fold;
use crate::Entry;

/// Where a derived genre comes from.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Source {
    /// The most common genre of the artist's other songs in the library.
    Artist,
    /// The artist's tags of the online lookup (MusicBrainz, through the helper process).
    Online,
}

impl Source {
    pub fn id(self) -> &'static str {
        match self {
            Source::Artist => "artist",
            Source::Online => "online",
        }
    }
}

/// Result of [`derive`].
#[derive(Debug, Default, PartialEq, Eq)]
pub struct Derived {
    /// Per entry: how its genre was derived; `None` for a song with its own genre or none found.
    pub source: Vec<Option<Source>>,
    /// Artists (first spelling) still without any genre, one per folded artist, sorted: what an
    /// online lookup can still resolve.
    pub unresolved: Vec<String>,
}

/// The song's own `#GENRE`; empty values do not count.
fn has_genre(e: &Entry) -> bool {
    e.meta.genre.iter().any(|g| !g.trim().is_empty())
}

/// Fill the empty `meta.genre` of `entries`: first from the artist's other songs, then from
/// `online` (folded artist -> genres). An entry without artist stays as it is.
pub fn derive(entries: &mut [Entry], online: &BTreeMap<String, Vec<String>>) -> Derived {
    // folded artist -> folded genre -> (count, first spelling)
    let mut seen: BTreeMap<String, BTreeMap<String, (usize, String)>> = BTreeMap::new();
    for e in entries.iter().filter(|e| has_genre(e) && !e.artist.trim().is_empty()) {
        let by_genre = seen.entry(fold(e.artist.trim())).or_default();
        let mut mine: Vec<String> = Vec::new();
        for g in e.meta.genre.iter().map(|g| g.trim()).filter(|g| !g.is_empty()) {
            let key = fold(g);
            if !mine.contains(&key) {
                by_genre.entry(key.clone()).or_insert_with(|| (0, g.to_string())).0 += 1;
                mine.push(key);
            }
        }
    }
    let top = |a: &str| -> Option<String> {
        // most songs wins; equal counts fall back to the folded name, so the pick is stable
        seen.get(a)?.iter().max_by(|x, y| x.1 .0.cmp(&y.1 .0).then_with(|| y.0.cmp(x.0))).map(|(_, (_, g))| g.clone())
    };
    let mut out = Derived { source: vec![None; entries.len()], unresolved: Vec::new() };
    let mut open: BTreeMap<String, String> = BTreeMap::new();
    for (i, e) in entries.iter_mut().enumerate() {
        let artist = e.artist.trim();
        if has_genre(e) || artist.is_empty() {
            continue;
        }
        let key = fold(artist);
        if let Some(g) = top(&key) {
            e.meta.genre = vec![g];
            out.source[i] = Some(Source::Artist);
        } else if let Some(g) = online.get(&key).filter(|g| !g.is_empty()) {
            e.meta.genre = g.clone();
            out.source[i] = Some(Source::Online);
        } else {
            open.entry(key).or_insert_with(|| artist.to_string());
        }
    }
    out.unresolved = open.into_values().collect();
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::Meta;

    fn song(artist: &str, genre: &[&str]) -> Entry {
        let meta = Meta { genre: genre.iter().map(|g| g.to_string()).collect(), ..Meta::default() };
        Entry { path: format!("{artist}/{}", genre.join(",")), valid: true, reasons: vec![], artist: artist.into(), title: "t".into(), cover: String::new(), meta, audio_only: false }
    }

    #[test]
    fn the_most_common_genre_of_the_folded_artist_is_taken_and_marked() {
        let mut e = vec![song("Beyoncé", &["Pop"]), song("BEYONCE", &["pop"]), song("Beyonce", &["R&B"]), song("beyoncé", &[])];
        let d = derive(&mut e, &BTreeMap::new());
        assert_eq!(e[3].meta.genre, ["Pop"]);
        assert_eq!(d.source, [None, None, None, Some(Source::Artist)]);
        assert!(d.unresolved.is_empty());
    }

    #[test]
    fn an_own_genre_always_wins_and_equal_counts_pick_the_same_genre_every_time() {
        let mut e = vec![song("A", &["Rock"]), song("A", &["Blues"]), song("A", &["Soul"])];
        let before = e.clone();
        assert_eq!(derive(&mut e, &BTreeMap::new()).source, [None, None, None]);
        assert_eq!(e, before);
        e.push(song("a", &[]));
        derive(&mut e, &BTreeMap::new());
        assert_eq!(e[3].meta.genre, ["Blues"]);
    }

    #[test]
    fn online_answers_fill_only_artists_the_library_cannot_and_the_rest_stays_open() {
        let mut e = vec![song("Known", &["Pop"]), song("known", &[]), song("Lone Star", &[]), song("Lone star", &[]), song("Nobody", &[]), song("", &[])];
        let online = BTreeMap::from([(fold("Lone Star"), vec!["Country".to_string()]), (fold("Known"), vec!["Jazz".to_string()])]);
        let d = derive(&mut e, &online);
        assert_eq!(d.source, [None, Some(Source::Artist), Some(Source::Online), Some(Source::Online), None, None]);
        assert_eq!((e[1].meta.genre.clone(), e[2].meta.genre.clone()), (vec!["Pop".to_string()], vec!["Country".to_string()]));
        assert_eq!(d.unresolved, ["Nobody"]);
    }
}
