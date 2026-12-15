// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! The store: lists, membership, facets, rescan, atomic persistence, damaged-store handling.
//! Mirrors the prototype assumptions C-1..C-7 of tools/src/usn/collect.py.

use crate::fold::fold;
use crate::json::{self, Json};
use std::collections::BTreeMap;
use std::fs::{self, File};
use std::io::Write;
use std::path::{Path, PathBuf};

pub const SCHEMA: &str = "usn.collections/0";
/// Facet names (C-4).
pub const FACETS: [&str; 4] = ["artist", "genre", "language", "decade"];

/// Failure of one operation; `name` is the reason code of the suite or a store-level code.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Reason {
    BadKind,
    NameEmpty,
    NameTaken,
    NoSuchList,
    NoSuchSong,
    AlreadyMember,
    NotMember,
    BadPosition,
    KindMismatch,
    BadFacet,
    StoreDamaged,
    WriteFailed,
    UnknownOp,
}

impl Reason {
    pub fn name(self) -> &'static str {
        match self {
            Self::BadKind => "BAD_KIND",
            Self::NameEmpty => "NAME_EMPTY",
            Self::NameTaken => "NAME_TAKEN",
            Self::NoSuchList => "NO_SUCH_LIST",
            Self::NoSuchSong => "NO_SUCH_SONG",
            Self::AlreadyMember => "ALREADY_MEMBER",
            Self::NotMember => "NOT_MEMBER",
            Self::BadPosition => "BAD_POSITION",
            Self::KindMismatch => "KIND_MISMATCH",
            Self::BadFacet => "BAD_FACET",
            Self::StoreDamaged => "STORE_DAMAGED",
            Self::WriteFailed => "WRITE_FAILED",
            Self::UnknownOp => "UNKNOWN_OP",
        }
    }
}

impl Reason {
    /// Code of the control interface (`error` of a failed command): the reason name in kebab case.
    pub fn code(self) -> &'static str {
        match self {
            Self::BadKind => "bad-kind",
            Self::NameEmpty => "name-empty",
            Self::NameTaken => "name-taken",
            Self::NoSuchList => "no-such-list",
            Self::NoSuchSong => "no-such-song",
            Self::AlreadyMember => "already-member",
            Self::NotMember => "not-member",
            Self::BadPosition => "bad-position",
            Self::KindMismatch => "kind-mismatch",
            Self::BadFacet => "bad-facet",
            Self::StoreDamaged => "store-damaged",
            Self::WriteFailed => "write-failed",
            Self::UnknownOp => "unknown-op",
        }
    }
}

type Res<T> = Result<T, Reason>;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Kind {
    Collection,
    Evening,
}

impl Kind {
    pub fn name(self) -> &'static str {
        match self {
            Kind::Collection => "collection",
            Kind::Evening => "evening",
        }
    }
}

#[derive(Debug, Clone, PartialEq)]
pub struct Song {
    artist: Option<String>,
    genre: Option<String>,
    language: Option<String>,
    decade: Option<i64>,
    pub missing: bool,
}

/// Facet value as a group key: a folded string or a decade.
#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord)]
pub enum Key {
    Text(String),
    Decade(i64),
}

fn text_facet(v: &Option<String>) -> Option<Key> {
    v.as_ref().map(|s| Key::Text(fold(s)))
}

impl Song {
    fn key(&self, facet: &str) -> Option<Key> {
        match facet {
            "artist" => text_facet(&self.artist),
            "genre" => text_facet(&self.genre),
            "language" => text_facet(&self.language),
            _ => self.decade.map(Key::Decade),
        }
    }
}

fn blank_to_none(v: Option<&Json>) -> Option<String> {
    let s = match v {
        Some(Json::Str(s)) => s.trim().to_string(),
        Some(Json::Num(n, true)) => format!("{}", *n as i64),
        _ => return None,
    };
    (!s.is_empty()).then_some(s)
}

/// Decade of a year (C-4): an integer or an all-digit string; anything else is missing.
fn decade_of(v: Option<&Json>) -> Option<i64> {
    let y = match v {
        Some(Json::Num(n, true)) if n.abs() < 1e15 => *n as i64,
        Some(Json::Str(s)) => {
            let t = s.trim();
            if t.is_empty() || t.len() > 15 || !t.bytes().all(|b| b.is_ascii_digit()) {
                return None;
            }
            t.parse().ok()?
        }
        _ => return None,
    };
    Some(y.div_euclid(10) * 10)
}

/// One song of a library scan as the product hands it over: the library entry key and the
/// facet values (blank = missing). The title is not kept.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Scan {
    pub id: String,
    pub artist: String,
    pub genre: String,
    pub language: String,
    pub year: Option<i64>,
}

impl Scan {
    fn into_song(self) -> (String, Song) {
        let text = |s: String| Some(s.trim().to_string()).filter(|s| !s.is_empty());
        let song = Song {
            artist: text(self.artist),
            genre: text(self.genre),
            language: text(self.language),
            decade: self.year.map(|y| y.div_euclid(10) * 10),
            missing: false,
        };
        (self.id, song)
    }
}

impl Song {
    /// From a rescan entry: `None` without a text id.
    fn from_scan(raw: &Json) -> Option<(String, Song)> {
        let Some(Json::Str(id)) = raw.get("id") else { return None };
        Some((
            id.clone(),
            Song {
                artist: blank_to_none(raw.get("artist")),
                genre: blank_to_none(raw.get("genre")),
                language: blank_to_none(raw.get("language")),
                decade: decade_of(raw.get("year")),
                missing: false,
            },
        ))
    }
}

#[derive(Debug, Clone, PartialEq)]
pub struct List {
    pub kind: Kind,
    pub name: String,
    pub items: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Default)]
struct State {
    songs: BTreeMap<String, Song>,
    lists: BTreeMap<String, List>,
    next: u64,
}

pub struct Store {
    path: PathBuf,
    state: State,
    damaged: bool,
}

// ---- persistence ----------------------------------------------------------------------

fn opt_str(v: &Option<String>) -> String {
    v.as_ref().map_or("null".into(), |s| json::quote(s))
}

fn serialize(st: &State) -> String {
    let songs: Vec<String> = st
        .songs
        .iter()
        .map(|(id, s)| {
            format!(
                "{}: {{\"artist\": {}, \"decade\": {}, \"genre\": {}, \"language\": {}, \"missing\": {}}}",
                json::quote(id),
                opt_str(&s.artist),
                s.decade.map_or("null".into(), |d| d.to_string()),
                opt_str(&s.genre),
                opt_str(&s.language),
                s.missing
            )
        })
        .collect();
    let lists: Vec<String> = st
        .lists
        .iter()
        .map(|(id, l)| {
            let items: Vec<String> = l.items.iter().map(|i| json::quote(i)).collect();
            format!(
                "{}: {{\"items\": [{}], \"kind\": \"{}\", \"name\": {}}}",
                json::quote(id),
                items.join(", "),
                l.kind.name(),
                json::quote(&l.name)
            )
        })
        .collect();
    format!(
        "{{\"lists\": {{{}}}, \"next\": {}, \"schema\": \"{SCHEMA}\", \"songs\": {{{}}}}}",
        lists.join(", "),
        st.next,
        songs.join(", ")
    )
}

fn opt_text(v: Option<&Json>) -> Result<Option<String>, ()> {
    match v {
        Some(Json::Null) => Ok(None),
        Some(Json::Str(s)) if !s.is_empty() && s.trim() == s => Ok(Some(s.clone())),
        _ => Err(()),
    }
}

fn parse_state(doc: &Json) -> Result<State, ()> {
    if doc.get("schema") != Some(&Json::Str(SCHEMA.into())) {
        return Err(());
    }
    let (Some(Json::Obj(songs)), Some(Json::Obj(lists))) = (doc.get("songs"), doc.get("lists")) else {
        return Err(());
    };
    let Some(Json::Num(next, true)) = doc.get("next") else { return Err(()) };
    if !(0.0..1e15).contains(next) {
        return Err(());
    }
    let mut st = State { next: *next as u64, ..State::default() };
    for (id, s) in songs {
        let decade = match s.get("decade") {
            Some(Json::Null) => None,
            Some(Json::Num(n, true)) if n.abs() < 1e15 && (*n as i64) % 10 == 0 => Some(*n as i64),
            _ => return Err(()),
        };
        let Some(Json::Bool(missing)) = s.get("missing") else { return Err(()) };
        let song = Song {
            artist: opt_text(s.get("artist"))?,
            genre: opt_text(s.get("genre"))?,
            language: opt_text(s.get("language"))?,
            decade,
            missing: *missing,
        };
        if st.songs.insert(id.clone(), song).is_some() {
            return Err(());
        }
    }
    for (id, l) in lists {
        let num = id.strip_prefix('L').and_then(|d| d.parse::<u64>().ok()).ok_or(())?;
        let kind = match l.get("kind") {
            Some(Json::Str(k)) if k == "collection" => Kind::Collection,
            Some(Json::Str(k)) if k == "evening" => Kind::Evening,
            _ => return Err(()),
        };
        let (Some(Json::Str(name)), Some(Json::Arr(raw))) = (l.get("name"), l.get("items")) else {
            return Err(());
        };
        let mut items = Vec::new();
        for i in raw {
            match i {
                Json::Str(s) if st.songs.contains_key(s) => items.push(s.clone()),
                _ => return Err(()),
            }
        }
        let mut sorted = items.clone();
        sorted.sort();
        sorted.dedup();
        let dup = sorted.len() != items.len();
        let bad = name.trim() != name || name.is_empty() || num >= st.next || (dup && kind == Kind::Collection);
        let list = List { kind, name: name.clone(), items };
        if bad || st.lists.insert(id.clone(), list).is_some() {
            return Err(());
        }
    }
    let mut names: Vec<String> = st.lists.values().map(|l| fold(&l.name)).collect();
    names.sort();
    names.dedup();
    if names.len() != st.lists.len() {
        return Err(());
    }
    Ok(st)
}

fn load(path: &Path) -> Result<State, ()> {
    if !path.exists() {
        return Ok(State { next: 1, ..State::default() });
    }
    let text = String::from_utf8(fs::read(path).map_err(|_| ())?).map_err(|_| ())?;
    parse_state(&json::parse(&text).map_err(|_| ())?)
}

/// Atomic commit (C-6): create the directory, write `<path>.tmp`, fsync, rename over the store, fsync the directory.
fn commit(path: &Path, st: &State) -> std::io::Result<()> {
    let mut tmp = path.as_os_str().to_owned();
    tmp.push(".tmp");
    let tmp = PathBuf::from(tmp);
    let result = (|| {
        if let Some(dir) = path.parent().filter(|d| !d.as_os_str().is_empty()) {
            fs::create_dir_all(dir)?;
        }
        let mut f = File::create(&tmp)?;
        f.write_all(serialize(st).as_bytes())?;
        f.flush()?;
        f.sync_all()?;
        drop(f);
        fs::rename(&tmp, path)
    })();
    if result.is_err() {
        let _ = fs::remove_file(&tmp);
        return result;
    }
    if let Some(dir) = path.parent() {
        let dir = if dir.as_os_str().is_empty() { Path::new(".") } else { dir };
        if let Ok(d) = File::open(dir) {
            let _ = d.sync_all();
        }
    }
    Ok(())
}

// ---- operations -----------------------------------------------------------------------

fn clean_name(st: &State, name: &str, own: Option<&str>) -> Res<String> {
    let name = name.trim();
    if name.is_empty() {
        return Err(Reason::NameEmpty);
    }
    let key = fold(name);
    let taken = st.lists.iter().any(|(c, l)| Some(c.as_str()) != own && fold(&l.name) == key);
    if taken {
        return Err(Reason::NameTaken);
    }
    Ok(name.to_string())
}

fn list_mut<'a>(st: &'a mut State, cid: &str) -> Res<&'a mut List> {
    st.lists.get_mut(cid).ok_or(Reason::NoSuchList)
}

fn position(p: Option<i64>, len: usize, inclusive: bool) -> Res<usize> {
    match p {
        Some(p) if p >= 0 && (p as usize) < len + usize::from(inclusive) => Ok(p as usize),
        _ => Err(Reason::BadPosition),
    }
}

impl Store {
    /// Opens the store file; an unreadable, malformed or invalid file marks it damaged. The
    /// file is never modified by opening.
    pub fn open(path: &Path) -> Store {
        match load(path) {
            Ok(state) => Store { path: path.into(), state, damaged: false },
            Err(()) => Store { path: path.into(), state: State::default(), damaged: true },
        }
    }

    fn ok(&self) -> Res<()> {
        if self.damaged {
            Err(Reason::StoreDamaged)
        } else {
            Ok(())
        }
    }

    /// Runs `f` on a copy, commits it, then swaps it in; a failure leaves memory and file as they were.
    fn apply<T>(&mut self, f: impl FnOnce(&mut State) -> Res<T>) -> Res<T> {
        self.ok()?;
        let mut new = self.state.clone();
        let out = f(&mut new)?;
        commit(&self.path, &new).map_err(|_| Reason::WriteFailed)?;
        self.state = new;
        Ok(out)
    }

    pub fn create(&mut self, kind: Option<&str>, name: &str) -> Res<String> {
        self.apply(|st| {
            let kind = match kind {
                Some("collection") => Kind::Collection,
                Some("evening") => Kind::Evening,
                _ => return Err(Reason::BadKind),
            };
            let name = clean_name(st, name, None)?;
            let cid = format!("L{:04}", st.next);
            st.next += 1;
            st.lists.insert(cid.clone(), List { kind, name, items: Vec::new() });
            Ok(cid)
        })
    }

    pub fn rename(&mut self, cid: &str, name: &str) -> Res<()> {
        self.apply(|st| {
            list_mut(st, cid)?;
            let name = clean_name(st, name, Some(cid))?;
            list_mut(st, cid)?.name = name;
            Ok(())
        })
    }

    pub fn delete(&mut self, cid: &str) -> Res<()> {
        self.apply(|st| st.lists.remove(cid).map(|_| ()).ok_or(Reason::NoSuchList))
    }

    pub fn add(&mut self, cid: &str, song: &str, pos: Option<i64>, has_pos: bool) -> Res<()> {
        self.apply(|st| {
            let known = st.songs.contains_key(song);
            let l = list_mut(st, cid)?;
            if l.kind == Kind::Collection && has_pos {
                return Err(Reason::KindMismatch);
            }
            if !known {
                return Err(Reason::NoSuchSong);
            }
            if l.kind == Kind::Collection {
                if l.items.iter().any(|i| i == song) {
                    return Err(Reason::AlreadyMember);
                }
                l.items.push(song.to_string());
            } else {
                let at = if has_pos { position(pos, l.items.len(), true)? } else { l.items.len() };
                l.items.insert(at, song.to_string());
            }
            Ok(())
        })
    }

    pub fn remove(&mut self, cid: &str, song: &str) -> Res<()> {
        self.apply(|st| {
            let l = list_mut(st, cid)?;
            let at = l.items.iter().position(|i| i == song).ok_or(Reason::NotMember)?;
            l.items.remove(at);
            Ok(())
        })
    }

    pub fn remove_at(&mut self, cid: &str, pos: Option<i64>) -> Res<()> {
        self.apply(|st| {
            let l = list_mut(st, cid)?;
            if l.kind != Kind::Evening {
                return Err(Reason::KindMismatch);
            }
            let at = position(pos, l.items.len(), false)?;
            l.items.remove(at);
            Ok(())
        })
    }

    pub fn reorder(&mut self, cid: &str, src: Option<i64>, dst: Option<i64>) -> Res<()> {
        self.apply(|st| {
            let l = list_mut(st, cid)?;
            if l.kind != Kind::Evening {
                return Err(Reason::KindMismatch);
            }
            let n = l.items.len();
            let (s, d) = (position(src, n, false), position(dst, n, false));
            let (s, d) = (s?, d?);
            let item = l.items.remove(s);
            l.items.insert(d, item);
            Ok(())
        })
    }

    /// `(song id, missing)` in list order; collections sorted by id.
    pub fn members(&self, cid: &str) -> Res<Vec<(String, bool)>> {
        self.ok()?;
        let l = self.state.lists.get(cid).ok_or(Reason::NoSuchList)?;
        let mut items = l.items.clone();
        if l.kind == Kind::Collection {
            items.sort();
        }
        Ok(items
            .into_iter()
            .map(|i| {
                let m = self.state.songs.get(&i).is_some_and(|s| s.missing);
                (i, m)
            })
            .collect())
    }

    /// `(name, kind, count)` in creation order.
    pub fn lists(&self) -> Res<Vec<(String, Kind, usize)>> {
        self.ok()?;
        Ok(self.state.lists.values().map(|l| (l.name.clone(), l.kind, l.items.len())).collect())
    }

    /// Upserts the scanned songs and marks every other catalogue song missing (C-5).
    pub fn rescan(&mut self, songs: &[Json]) -> Res<()> {
        self.rescan_songs(songs.iter().filter_map(Song::from_scan).collect())
    }

    /// Same as [`Store::rescan`] for the scan of the product. The file is written only when the
    /// catalogue changed, so a scan that finds the same library costs no write.
    pub fn rescan_scan(&mut self, songs: Vec<Scan>) -> Res<()> {
        self.rescan_songs(songs.into_iter().map(Scan::into_song).collect())
    }

    fn rescan_songs(&mut self, scanned: Vec<(String, Song)>) -> Res<()> {
        self.ok()?;
        let mut new = self.state.clone();
        for s in new.songs.values_mut() {
            s.missing = true;
        }
        new.songs.extend(scanned);
        if new == self.state {
            return Ok(());
        }
        commit(&self.path, &new).map_err(|_| Reason::WriteFailed)?;
        self.state = new;
        Ok(())
    }

    /// True when the store file could not be used; every operation then fails with
    /// `StoreDamaged` and the file is left as it is.
    pub fn damaged(&self) -> bool {
        self.damaged
    }

    /// `(list id, name, kind, count)` in creation order.
    pub fn lists_with_ids(&self) -> Res<Vec<(String, String, Kind, usize)>> {
        self.ok()?;
        Ok(self.state.lists.iter().map(|(id, l)| (id.clone(), l.name.clone(), l.kind, l.items.len())).collect())
    }

    /// Number of songs the catalogue knows (present and missing).
    pub fn song_count(&self) -> usize {
        self.state.songs.len()
    }

    /// Present songs matching all facets (`None` value = the missing value), sorted ids.
    pub fn filter(&self, facets: &[(String, Option<Key>)]) -> Res<Vec<String>> {
        self.ok()?;
        if facets.iter().any(|(f, _)| !FACETS.contains(&f.as_str())) {
            return Err(Reason::BadFacet);
        }
        Ok(self
            .state
            .songs
            .iter()
            .filter(|(_, s)| !s.missing && facets.iter().all(|(f, v)| s.key(f) == *v))
            .map(|(id, _)| id.clone())
            .collect())
    }

    /// Ids per facet key, keys ascending, the missing value last (`None`).
    pub fn group(&self, by: &str) -> Res<Vec<(Option<Key>, Vec<String>)>> {
        self.ok()?;
        if !FACETS.contains(&by) {
            return Err(Reason::BadFacet);
        }
        let mut groups: BTreeMap<Option<Key>, Vec<String>> = BTreeMap::new();
        for (id, s) in self.state.songs.iter().filter(|(_, s)| !s.missing) {
            groups.entry(s.key(by)).or_default().push(id.clone());
        }
        // Option orders None first; the contract wants it last.
        let mut out: Vec<_> = groups.into_iter().collect();
        let first_missing = out.first().is_some_and(|(k, _)| k.is_none());
        out.rotate_left(usize::from(first_missing));
        Ok(out)
    }
}

/// Facet filter value from a request (C-4): null is the missing value, text folds, a decade
/// is an integer; any other type matches nothing.
pub fn facet_value(facet: &str, v: &Json) -> Option<Key> {
    const NOTHING: &str = "\u{0}no-match";
    match (facet, v) {
        (_, Json::Null) => None,
        ("decade", Json::Num(n, true)) => Some(Key::Decade(*n as i64)),
        ("decade", _) => Some(Key::Text(NOTHING.into())),
        (_, Json::Str(s)) => {
            let t = s.trim();
            (!t.is_empty()).then(|| Key::Text(fold(t)))
        }
        (_, Json::Num(n, true)) => Some(Key::Text(format!("{}", *n as i64))),
        _ => Some(Key::Text(NOTHING.into())),
    }
}
