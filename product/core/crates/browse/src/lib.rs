// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Sort and controller-navigable browse list of the product song list (ML-C7, DR-M15).
//!
//! Pure: no I/O, no clock. Behaviour mirrors the reference `usn.libbrowse` and the browse suite
//! (tests/conformance/browse):
//! - Text keys compare by [`fold::fold`]; leading articles are not stripped; years compare
//!   numerically; equal keys keep input order, also descending; missing values sort last.
//! - The selection is an entry path. `up`/`down` wrap, `page_up`/`page_down` clamp.
//! - `jump(letter)` selects the first entry of the initial-letter group, else of the next present
//!   group in view order; entries with missing values belong to no group.
//! - `narrow` limits the view to search hits (ranked, until `sort` is called); a selection that is
//!   still shown stays, else the first entry is selected; with no hit it is held for the next call.
//! - `Added` (time a song appeared in the library) is a product field outside the suite.
//! - `sort` and `update` (rescan) keep the selection; a vanished selection moves to the nearest
//!   later surviving entry of the old view, else the nearest earlier one, else none.

pub mod contract;
pub mod fold;
mod foldtab;
pub mod json;

use std::cmp::Ordering;
use std::collections::{HashMap, HashSet};

#[derive(Debug, Clone, PartialEq)]
pub struct Entry {
    pub path: String,
    pub title: Option<String>,
    pub artist: Option<String>,
    pub year: Option<i64>,
    pub language: Option<String>,
    pub added: Option<i64>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Field {
    Title,
    Artist,
    Year,
    Language,
    Added,
}

impl Field {
    pub fn parse(s: &str) -> Option<Field> {
        match s {
            "title" => Some(Field::Title),
            "artist" => Some(Field::Artist),
            "year" => Some(Field::Year),
            "language" => Some(Field::Language),
            _ => None,
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord)]
enum Key {
    Text(String),
    Number(i64),
}

fn key(e: &Entry, field: Field) -> Option<Key> {
    let text = |v: &Option<String>| {
        v.as_deref().map(str::trim).filter(|s| !s.is_empty()).map(|s| Key::Text(fold::fold(s)))
    };
    match field {
        Field::Title => text(&e.title),
        Field::Artist => text(&e.artist),
        Field::Language => text(&e.language),
        Field::Year => e.year.map(Key::Number),
        Field::Added => e.added.map(Key::Number),
    }
}

/// Incremental match: every word of `query` starts a word of `text` (folded; words end at
/// non-alphanumeric characters). A query without a word matches nothing.
pub fn word_prefix(query: &str, text: &str) -> bool {
    let (q, t) = (fold::fold(query), fold::fold(text));
    let words = |s: &str| s.split(|c: char| !c.is_alphanumeric()).filter(|w| !w.is_empty()).map(String::from).collect::<Vec<_>>();
    let (q, t) = (words(&q), words(&t));
    !q.is_empty() && q.iter().all(|w| t.iter().any(|x| x.starts_with(w.as_str())))
}

/// Entries in display order (stable; missing values last in both directions).
pub fn sort_entries(entries: &[Entry], field: Field, desc: bool) -> Vec<Entry> {
    let (mut have, missing): (Vec<_>, Vec<_>) =
        entries.iter().map(|e| (key(e, field), e)).partition(|(k, _)| k.is_some());
    have.sort_by(|a, b| if desc { b.0.cmp(&a.0) } else { a.0.cmp(&b.0) });
    have.into_iter().chain(missing).map(|(_, e)| e.clone()).collect()
}

/// Initial-letter group of an entry: first digit for years, folded first character for text
/// (`#` when not a letter); `None` for a missing value.
fn group(e: &Entry, field: Field) -> Option<char> {
    let c = match key(e, field)? {
        Key::Number(n) => n.to_string().chars().next()?,
        Key::Text(t) => {
            let c = t.chars().next()?;
            if c.is_alphabetic() { c } else { '#' }
        }
    };
    Some(c)
}

#[derive(Debug, Clone)]
pub struct Browse {
    page: usize,
    field: Field,
    desc: bool,
    entries: Vec<Entry>,
    view: Vec<Entry>,
    selected: Option<String>,
    /// Search hits, best first; `None` shows all entries.
    hits: Option<Vec<String>>,
    ranked: bool,
    /// Selection kept while the hits are empty.
    held: Option<String>,
}

impl Browse {
    pub fn new(entries: Vec<Entry>, field: Field, desc: bool, page: usize) -> Result<Browse, String> {
        if page < 1 {
            return Err("page must be >= 1".into());
        }
        let mut b = Browse {
            page, field, desc, entries: Vec::new(), view: Vec::new(), selected: None, hits: None, ranked: false, held: None,
        };
        b.set(entries)?;
        b.selected = b.view.first().map(|e| e.path.clone());
        Ok(b)
    }

    fn set(&mut self, entries: Vec<Entry>) -> Result<(), String> {
        let mut seen = HashSet::new();
        if !entries.iter().all(|e| seen.insert(e.path.as_str())) {
            return Err("duplicate entry path".into());
        }
        self.entries = entries;
        self.review();
        Ok(())
    }

    /// Rebuild the view from entries, hits and order.
    fn review(&mut self) {
        self.view = match &self.hits {
            None => sort_entries(&self.entries, self.field, self.desc),
            Some(hits) if self.ranked => {
                let by: HashMap<&str, &Entry> = self.entries.iter().map(|e| (e.path.as_str(), e)).collect();
                hits.iter().filter_map(|h| by.get(h.as_str()).map(|e| (*e).clone())).collect()
            }
            Some(hits) => {
                let keep: HashSet<&str> = hits.iter().map(String::as_str).collect();
                let shown: Vec<Entry> = self.entries.iter().filter(|e| keep.contains(e.path.as_str())).cloned().collect();
                sort_entries(&shown, self.field, self.desc)
            }
        };
    }

    /// Show only the search hits (entry paths, best first, shown in this order), or all entries
    /// in sort order for `None`.
    pub fn narrow(&mut self, hits: Option<Vec<String>>) {
        let want = self.selected.take().or_else(|| self.held.take());
        self.ranked = hits.is_some();
        self.hits = hits;
        self.review();
        if want.as_deref().is_some_and(|w| self.view.iter().any(|e| e.path == w)) {
            self.selected = want;
        } else {
            self.go(0);
            if self.view.is_empty() {
                self.held = want;
            }
        }
    }

    /// The view is in hit order (best match first).
    pub fn ranked(&self) -> bool {
        self.ranked
    }

    /// Return to hit order after a sort; without hits nothing changes.
    pub fn rank(&mut self) {
        if self.hits.is_some() {
            self.ranked = true;
            self.review();
        }
    }

    pub fn view(&self) -> Vec<&str> {
        self.view.iter().map(|e| e.path.as_str()).collect()
    }

    pub fn selected(&self) -> Option<&str> {
        self.selected.as_deref()
    }

    /// Focus `path` when it is in the view; false (focus unchanged) otherwise.
    pub fn select(&mut self, path: &str) -> bool {
        let found = self.view.iter().any(|e| e.path == path);
        if found {
            self.selected = Some(path.to_string());
        }
        found
    }

    fn pos(&self) -> Option<usize> {
        let s = self.selected.as_deref()?;
        self.view.iter().position(|e| e.path == s)
    }

    fn go(&mut self, i: usize) {
        self.selected = self.view.get(i).map(|e| e.path.clone());
    }

    fn step(&mut self, f: impl Fn(usize, usize) -> usize) {
        if let Some(i) = self.pos() {
            self.go(f(i, self.view.len()));
        }
    }

    pub fn down(&mut self) {
        self.step(|i, n| (i + 1) % n);
    }

    pub fn up(&mut self) {
        self.step(|i, n| (i + n - 1) % n);
    }

    pub fn page_down(&mut self) {
        let p = self.page;
        self.step(|i, n| i.saturating_add(p).min(n - 1));
    }

    pub fn page_up(&mut self) {
        let p = self.page;
        self.step(|i, _| i.saturating_sub(p));
    }

    pub fn jump(&mut self, letter: char) {
        let l = fold::fold(&letter.to_string()).chars().next().unwrap_or('#');
        let l = match self.field {
            Field::Year if l.is_ascii_digit() => l,
            Field::Year => '#',
            _ if l.is_alphabetic() => l,
            _ => '#',
        };
        let target = self.view.iter().find(|e| {
            group(e, self.field).is_some_and(|g| {
                g == l || (g != '#' && l != '#' && (g.cmp(&l) == Ordering::Greater) != self.desc)
            })
        });
        if let Some(e) = target {
            self.selected = Some(e.path.clone());
        }
    }

    pub fn sort(&mut self, field: Field, desc: bool) {
        self.field = field;
        self.desc = desc;
        self.ranked = false;
        self.review();
    }

    /// Rescan with the new full entry list; on error nothing changes.
    pub fn update(&mut self, entries: Vec<Entry>) -> Result<(), String> {
        let old: Vec<String> = self.view.iter().map(|e| e.path.clone()).collect();
        let i = self.pos();
        self.set(entries)?;
        let alive: HashSet<&str> = self.view.iter().map(|e| e.path.as_str()).collect();
        if self.selected.as_deref().is_some_and(|s| alive.contains(s)) {
            return Ok(());
        }
        self.selected = match i {
            Some(i) => old[i + 1..].iter().chain(old[..i].iter().rev()).find(|p| alive.contains(p.as_str())).cloned(),
            None => self.view.first().map(|e| e.path.clone()),
        };
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn e(path: &str, title: &str) -> Entry {
        Entry { path: path.into(), title: Some(title.into()), artist: None, year: None, language: None, added: None }
    }

    #[test]
    fn narrowing_keeps_or_holds_the_selection_and_sort_orders_the_hits() {
        let hits = |h: &[&str]| Some(h.iter().map(|s| s.to_string()).collect::<Vec<_>>());
        let mut b = Browse::new(vec![e("p1", "Cherry"), e("p2", "Apple"), e("p3", "Banana")], Field::Title, false, 10).unwrap();
        b.down();
        b.narrow(hits(&["p1", "p3", "gone"]));
        assert_eq!((b.selected(), b.view(), b.ranked()), (Some("p3"), vec!["p1", "p3"], true));
        b.sort(Field::Title, false);
        assert_eq!((b.selected(), b.view(), b.ranked()), (Some("p3"), vec!["p3", "p1"], false));
        b.rank();
        assert_eq!((b.selected(), b.view()), (Some("p3"), vec!["p1", "p3"]));
        b.narrow(hits(&[]));
        assert_eq!((b.selected(), b.view().len()), (None, 0));
        b.narrow(None);
        assert_eq!((b.selected(), b.view()), (Some("p3"), vec!["p2", "p3", "p1"]));
        b.narrow(hits(&["p1"]));
        assert_eq!(b.selected(), Some("p1"));
    }

    #[test]
    fn word_prefix_matches_the_words_being_typed() {
        assert!(word_prefix("sto riv", "River Stone"));
        assert!(word_prefix("tanz", "Die Tänzer"));
        assert!(!word_prefix("one", "River Stone"));
        assert!(!word_prefix(" - ", "River Stone"));
    }

    #[test]
    fn added_sorts_newest_first_when_descending() {
        let at = |path: &str, t| Entry { added: t, ..e(path, "T") };
        let v = sort_entries(&[at("a", Some(1)), at("b", None), at("c", Some(2))], Field::Added, true);
        assert_eq!(v.iter().map(|e| e.path.as_str()).collect::<Vec<_>>(), ["c", "a", "b"]);
    }

    #[test]
    fn empty_list_has_no_selection_and_moves_do_nothing() {
        let mut b = Browse::new(vec![], Field::Title, false, 10).unwrap();
        assert_eq!(b.selected(), None);
        b.down();
        b.up();
        b.page_down();
        b.page_up();
        b.jump('a');
        assert_eq!((b.selected(), b.view().len()), (None, 0));
        b.sort(Field::Year, true);
        b.update(vec![e("p1", "A")]).unwrap();
        assert_eq!(b.selected(), Some("p1"));
        b.update(vec![]).unwrap();
        assert_eq!(b.selected(), None);
    }

    #[test]
    fn selection_survives_sort_and_rescan() {
        let mut b = Browse::new(vec![e("p1", "Cherry"), e("p2", "Apple"), e("p3", "Banana")], Field::Title, false, 10).unwrap();
        b.down();
        assert_eq!(b.selected(), Some("p3"));
        b.sort(Field::Title, true);
        assert_eq!(b.selected(), Some("p3"));
        b.update(vec![e("p1", "Cherry"), e("p3", "Banana"), e("p4", "Date")]).unwrap();
        assert_eq!((b.selected(), b.view()), (Some("p3"), vec!["p4", "p1", "p3"]));
        b.update(vec![e("p1", "Cherry"), e("p4", "Date")]).unwrap();
        assert_eq!(b.selected(), Some("p1"));
    }

    #[test]
    fn rejects_bad_input() {
        assert!(Browse::new(vec![e("a", "x"), e("a", "y")], Field::Title, false, 10).is_err());
        assert!(Browse::new(vec![], Field::Title, false, 0).is_err());
        let mut b = Browse::new(vec![e("a", "x")], Field::Title, false, 1).unwrap();
        assert!(b.update(vec![e("a", "x"), e("a", "y")]).is_err());
        assert_eq!(b.view(), vec!["a"]);
    }
}
