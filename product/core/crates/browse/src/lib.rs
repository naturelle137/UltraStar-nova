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
//! - `sort` and `update` (rescan) keep the selection; a vanished selection moves to the nearest
//!   later surviving entry of the old view, else the nearest earlier one, else none.

pub mod contract;
pub mod fold;
mod foldtab;
pub mod json;

use std::cmp::Ordering;
use std::collections::HashSet;

#[derive(Debug, Clone, PartialEq)]
pub struct Entry {
    pub path: String,
    pub title: Option<String>,
    pub artist: Option<String>,
    pub year: Option<i64>,
    pub language: Option<String>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Field {
    Title,
    Artist,
    Year,
    Language,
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
    Year(i64),
}

fn key(e: &Entry, field: Field) -> Option<Key> {
    let text = |v: &Option<String>| {
        v.as_deref().map(str::trim).filter(|s| !s.is_empty()).map(|s| Key::Text(fold::fold(s)))
    };
    match field {
        Field::Title => text(&e.title),
        Field::Artist => text(&e.artist),
        Field::Language => text(&e.language),
        Field::Year => e.year.map(Key::Year),
    }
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
        Key::Year(y) => y.to_string().chars().next()?,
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
}

impl Browse {
    pub fn new(entries: Vec<Entry>, field: Field, desc: bool, page: usize) -> Result<Browse, String> {
        if page < 1 {
            return Err("page must be >= 1".into());
        }
        let mut b = Browse { page, field, desc, entries: Vec::new(), view: Vec::new(), selected: None };
        b.set(entries)?;
        b.selected = b.view.first().map(|e| e.path.clone());
        Ok(b)
    }

    fn set(&mut self, entries: Vec<Entry>) -> Result<(), String> {
        let mut seen = HashSet::new();
        if !entries.iter().all(|e| seen.insert(e.path.as_str())) {
            return Err("duplicate entry path".into());
        }
        self.view = sort_entries(&entries, self.field, self.desc);
        self.entries = entries;
        Ok(())
    }

    pub fn view(&self) -> Vec<&str> {
        self.view.iter().map(|e| e.path.as_str()).collect()
    }

    pub fn selected(&self) -> Option<&str> {
        self.selected.as_deref()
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
        self.view = sort_entries(&self.entries, field, desc);
    }

    /// Rescan with the new full entry list; on error nothing changes.
    pub fn update(&mut self, entries: Vec<Entry>) -> Result<(), String> {
        let old: Vec<String> = self.view.iter().map(|e| e.path.clone()).collect();
        let i = self.pos();
        self.set(entries)?;
        let alive: HashSet<&str> = self.entries.iter().map(|e| e.path.as_str()).collect();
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
        Entry { path: path.into(), title: Some(title.into()), artist: None, year: None, language: None }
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
