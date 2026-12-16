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
//! - `group_by` (WP-M5-04, product only): the view is ordered by the group key (folded, years by decade
//!   numerically, missing value last) and keeps the sort or the ranking inside a group; `jump_group` selects
//!   the first song of the next or previous group; `sort`, `narrow`, `update` and a regroup keep the selection.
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
    /// Primary genre (the first one of the header); grouping by genre uses it.
    pub genre: Option<String>,
    pub added: Option<i64>,
}

/// What the list is grouped by (WP-M5-04): the group operation of the collections suite
/// (ascending folded key, the missing value last). A song is in exactly one group, so a song with
/// several genres or languages is listed under the first one.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Group {
    Artist,
    Genre,
    Language,
    Decade,
}

impl Group {
    pub const ALL: [Group; 4] = [Group::Artist, Group::Genre, Group::Language, Group::Decade];

    pub fn parse(s: &str) -> Option<Group> {
        Group::ALL.into_iter().find(|g| g.id() == s)
    }

    pub fn id(self) -> &'static str {
        match self {
            Group::Artist => "artist",
            Group::Genre => "genre",
            Group::Language => "language",
            Group::Decade => "decade",
        }
    }

    /// The next grouping in the cycle none, artist, genre, language, decade, none.
    pub fn next(now: Option<Group>) -> Option<Group> {
        match now {
            None => Some(Group::Artist),
            Some(Group::Artist) => Some(Group::Genre),
            Some(Group::Genre) => Some(Group::Language),
            Some(Group::Language) => Some(Group::Decade),
            Some(Group::Decade) => None,
        }
    }
}

/// One group of the view: its display value (`None`: the songs without a value), the number of
/// songs and the position of its first song in the view.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Section {
    pub label: Option<String>,
    pub count: usize,
    pub start: usize,
}

fn group_key(e: &Entry, g: Group) -> Option<Key> {
    let text = |v: &Option<String>| {
        v.as_deref().map(str::trim).filter(|s| !s.is_empty()).map(|s| Key::Text(fold::fold(s)))
    };
    match g {
        Group::Artist => text(&e.artist),
        Group::Genre => text(&e.genre),
        Group::Language => text(&e.language),
        Group::Decade => e.year.map(|y| Key::Number(y.div_euclid(10) * 10)),
    }
}

/// Display value of the group of `e`: the text as written, the first year of a decade.
fn group_label(e: &Entry, g: Group) -> Option<String> {
    let text = |v: &Option<String>| v.as_deref().map(str::trim).filter(|s| !s.is_empty()).map(String::from);
    match g {
        Group::Artist => text(&e.artist),
        Group::Genre => text(&e.genre),
        Group::Language => text(&e.language),
        Group::Decade => e.year.map(|y| (y.div_euclid(10) * 10).to_string()),
    }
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
    group: Option<Group>,
    sections: Vec<Section>,
    /// Per position of the view: index into `sections`.
    section_of: Vec<usize>,
}

impl Browse {
    pub fn new(entries: Vec<Entry>, field: Field, desc: bool, page: usize) -> Result<Browse, String> {
        if page < 1 {
            return Err("page must be >= 1".into());
        }
        let mut b = Browse {
            page, field, desc, entries: Vec::new(), view: Vec::new(), selected: None, hits: None, ranked: false, held: None,
            group: None, sections: Vec::new(), section_of: Vec::new(),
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
        self.regroup();
    }

    /// Order the view by group (stable: inside a group the order of the sort or the ranking stays)
    /// and rebuild the sections.
    fn regroup(&mut self) {
        self.sections.clear();
        self.section_of.clear();
        let Some(g) = self.group else { return };
        let (mut have, missing): (Vec<_>, Vec<_>) =
            self.view.drain(..).map(|e| (group_key(&e, g), e)).partition(|(k, _)| k.is_some());
        have.sort_by(|a, b| a.0.cmp(&b.0));
        let mut last: Option<Option<Key>> = None;
        for (k, e) in have.into_iter().chain(missing) {
            if last.as_ref() != Some(&k) {
                self.sections.push(Section { label: group_label(&e, g), count: 0, start: self.view.len() });
                last = Some(k);
            }
            let at = self.sections.len() - 1;
            self.sections[at].count += 1;
            self.section_of.push(at);
            self.view.push(e);
        }
    }

    /// Group the view by `group` (`None`: no groups, the plain order). The selection stays.
    pub fn group_by(&mut self, group: Option<Group>) {
        self.group = group;
        self.review();
    }

    pub fn grouping(&self) -> Option<Group> {
        self.group
    }

    /// The groups of the view in order; empty without a grouping.
    pub fn sections(&self) -> &[Section] {
        &self.sections
    }

    /// Index of the group that holds view position `pos`.
    pub fn section_at(&self, pos: usize) -> Option<usize> {
        self.section_of.get(pos).copied()
    }

    /// Select the first song of the next (`forward`) or previous group; wraps like the arrows.
    /// False without a grouping or a selection.
    pub fn jump_group(&mut self, forward: bool) -> bool {
        let n = self.sections.len();
        let Some(i) = self.pos().and_then(|p| self.section_at(p)) else { return false };
        let target = if forward { (i + 1) % n } else { (i + n - 1) % n };
        self.go(self.sections[target].start);
        true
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
        Entry { path: path.into(), title: Some(title.into()), artist: None, year: None, language: None, genre: None, added: None }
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

    fn g(path: &str, artist: &str, genre: &str, year: Option<i64>) -> Entry {
        let some = |v: &str| (!v.is_empty()).then(|| v.to_string());
        Entry { artist: some(artist), genre: some(genre), year, language: None, ..e(path, path) }
    }

    fn library() -> Vec<Entry> {
        vec![
            g("p1", "Zebra", "Pop", Some(1985)),
            g("p2", "Ärzte", "Rock", Some(1999)),
            g("p3", "", "", None),
            g("p4", "abba", "pop", Some(1979)),
            g("p5", "Zebra", "Rock", Some(2003)),
        ]
    }

    #[test]
    fn grouping_orders_by_the_folded_key_with_the_missing_value_last_and_lists_every_song_once() {
        let mut b = Browse::new(library(), Field::Title, false, 10).unwrap();
        b.group_by(Some(Group::Artist));
        assert_eq!(b.view(), vec!["p4", "p2", "p1", "p5", "p3"], "abba, Ärzte (a), Zebra twice, none");
        let s = b.sections();
        assert_eq!(s.iter().map(|s| (s.label.as_deref(), s.count, s.start)).collect::<Vec<_>>(),
            vec![(Some("abba"), 1, 0), (Some("Ärzte"), 1, 1), (Some("Zebra"), 2, 2), (None, 1, 4)]);
        b.group_by(Some(Group::Genre));
        assert_eq!(b.view(), vec!["p1", "p4", "p2", "p5", "p3"], "one group for Pop and pop, the sort inside");
        assert_eq!(b.sections().len(), 3);
        b.group_by(Some(Group::Decade));
        assert_eq!(b.view(), vec!["p4", "p1", "p2", "p5", "p3"]);
        assert_eq!(b.sections().iter().map(|s| s.label.clone()).collect::<Vec<_>>(),
            vec![Some("1970".into()), Some("1980".into()), Some("1990".into()), Some("2000".into()), None]);
        b.group_by(Some(Group::Language));
        assert_eq!((b.view().len(), b.sections().len(), b.sections()[0].label.clone()), (5, 1, None));
        b.group_by(None);
        assert_eq!((b.sections().len(), b.view()), (0, vec!["p1", "p2", "p3", "p4", "p5"]));
    }

    #[test]
    fn group_jump_selects_the_first_song_of_the_next_group_and_wraps() {
        let mut b = Browse::new(library(), Field::Title, false, 10).unwrap();
        assert!(!b.jump_group(true), "no grouping, no jump");
        b.group_by(Some(Group::Artist));
        assert_eq!(b.selected(), Some("p1"), "the selection stays on regrouping");
        assert!(b.jump_group(true));
        assert_eq!(b.selected(), Some("p3"), "Zebra is followed by the songs without an artist");
        b.jump_group(true);
        assert_eq!(b.selected(), Some("p4"), "wraps to the first group");
        b.jump_group(false);
        assert_eq!(b.selected(), Some("p3"), "and back to the last");
        b.jump_group(false);
        assert_eq!(b.selected(), Some("p1"), "start of the group before");
        b.sort(Field::Title, true);
        assert_eq!(b.selected(), Some("p1"));
        b.narrow(Some(vec!["p5".into(), "p2".into()]));
        assert_eq!((b.view(), b.sections().len()), (vec!["p2", "p5"], 2));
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
