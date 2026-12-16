// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! User collections and singing-evening lists of the app (ML-C8, DR-M23, FLD-34, FLD-36).
//! Storage is the `usn-collections` store (`collections.json`, atomic writes) in the settings
//! data directory, beside `settings.json` and `highscores.json`. A song is identified by its
//! library entry key, the folder path relative to the song folder (a plain audio file: the file
//! path); it is handed over by every finished library scan, which marks the songs it did not
//! find as missing and never drops them from a list. A damaged file is kept as it is: the store
//! is empty and refuses every command with `store-damaged` until the file is fixed or removed.
//! No user-facing text: only ids (DR-IF15).

use serde_json::{json, Value};
use std::path::{Path, PathBuf};
use usn_collections::json::{self as cjson, Json};
use usn_collections::{Key, Reason, Scan, Store};
use usn_library::Entry;

pub const FILE: &str = "collections.json";

/// One command on lists (control interface; the same commands serve the later UI).
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Cmd {
    /// The lists in creation order.
    Lists,
    Create { kind: Option<String>, name: String },
    Rename { list: Option<String>, name: String },
    Delete { list: Option<String> },
    /// `pos`: insert position of an evening list; `has_pos` tells an absent from an invalid one.
    Add { list: Option<String>, song: String, pos: Option<i64>, has_pos: bool },
    Remove { list: Option<String>, song: String },
    RemoveAt { list: Option<String>, pos: Option<i64> },
    Reorder { list: Option<String>, src: Option<i64>, dst: Option<i64> },
    Members { list: Option<String> },
    /// Present songs matching all facets (`artist`, `genre`, `language`, `decade`).
    Filter(Value),
    /// Present songs grouped by one facet.
    Group(String),
}

/// One collection for the song list and its panel: `members` are `(song id, missing)`.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CollectionView {
    pub id: String,
    pub name: String,
    pub members: Vec<(String, bool)>,
}

pub struct Collections {
    path: PathBuf,
    store: Store,
    /// Event ids (`collections.*`), drained by the host.
    pub events: Vec<String>,
}

impl std::fmt::Debug for Collections {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("Collections").field("path", &self.path).field("damaged", &self.store.damaged()).finish()
    }
}

fn key_json(k: &Option<Key>) -> Value {
    match k {
        None => Value::Null,
        Some(Key::Text(s)) => json!(s),
        Some(Key::Decade(d)) => json!(d),
    }
}

/// Library entry -> the store's view of a song.
fn scan_of(e: &Entry) -> Scan {
    let m = &e.meta;
    Scan {
        id: e.path.clone(),
        artist: e.artist.clone(),
        genre: m.genre.first().cloned().unwrap_or_default(),
        language: m.language.first().cloned().unwrap_or_default(),
        year: m.year.map(i64::from),
    }
}

impl Collections {
    /// Open the store in `dir`. Nothing is written; a damaged file stays untouched and is
    /// reported once as `collections.damaged`.
    pub fn open(dir: &Path) -> Collections {
        let path = dir.join(FILE);
        let store = Store::open(&path);
        let events = if store.damaged() { vec!["collections.damaged".to_string()] } else { Vec::new() };
        Collections { path, store, events }
    }

    pub fn damaged(&self) -> bool {
        self.store.damaged()
    }

    /// The finished library scan: songs found are present, all others missing. A store that
    /// cannot be written keeps its memory and file as they were and raises
    /// `collections.write-failed`.
    pub fn rescan(&mut self, entries: &[Entry]) {
        if self.store.damaged() {
            return;
        }
        if self.store.rescan_scan(entries.iter().map(scan_of).collect()).is_err() {
            self.events.push("collections.write-failed".into());
        }
    }

    /// `collections` of the state query: `status` is `ok` or `damaged`.
    pub fn view(&self) -> Value {
        let lists = self.store.lists_with_ids().map(|l| l.len()).unwrap_or(0);
        json!({"status": if self.store.damaged() { "damaged" } else { "ok" }, "lists": lists})
    }

    /// The collections (not the evening lists) with their members, in creation order; none for a
    /// damaged store.
    pub fn collections(&self) -> Vec<CollectionView> {
        self.views("collection")
    }

    /// The singing evening of the product: the first evening list in creation order, if any. The
    /// control interface may create more; the game works with this one (WP-M5-03).
    pub fn evening(&self) -> Option<CollectionView> {
        self.views("evening").into_iter().next()
    }

    fn views(&self, kind: &str) -> Vec<CollectionView> {
        let Ok(lists) = self.store.lists_with_ids() else { return Vec::new() };
        lists
            .into_iter()
            .filter(|(_, _, k, _)| k.name() == kind)
            .filter_map(|(id, name, _, _)| Some(CollectionView { members: self.store.members(&id).ok()?, id, name }))
            .collect()
    }

    fn id(list: &Option<String>) -> &str {
        list.as_deref().unwrap_or("")
    }

    /// Run one command; `Err` is the control error code. A failed command changes nothing.
    pub fn run(&mut self, cmd: &Cmd) -> Result<Value, &'static str> {
        self.exec(cmd).inspect_err(|&code| {
            if code == Reason::WriteFailed.code() {
                self.events.push("collections.write-failed".into());
            }
        })
    }

    fn exec(&mut self, cmd: &Cmd) -> Result<Value, &'static str> {
        let s = &mut self.store;
        let done = |r: Result<(), Reason>| r.map(|()| Value::Null).map_err(Reason::code);
        match cmd {
            Cmd::Lists => s
                .lists_with_ids()
                .map(|l| {
                    l.into_iter()
                        .map(|(id, name, kind, count)| json!({"id": id, "name": name, "kind": kind.name(), "count": count}))
                        .collect()
                })
                .map_err(Reason::code),
            Cmd::Create { kind, name } => s.create(kind.as_deref(), name).map(|id| json!({"id": id})).map_err(Reason::code),
            Cmd::Rename { list, name } => done(s.rename(Self::id(list), name)),
            Cmd::Delete { list } => done(s.delete(Self::id(list))),
            Cmd::Add { list, song, pos, has_pos } => done(s.add(Self::id(list), song, *pos, *has_pos)),
            Cmd::Remove { list, song } => done(s.remove(Self::id(list), song)),
            Cmd::RemoveAt { list, pos } => done(s.remove_at(Self::id(list), *pos)),
            Cmd::Reorder { list, src, dst } => done(s.reorder(Self::id(list), *src, *dst)),
            Cmd::Members { list } => s
                .members(Self::id(list))
                .map(|m| m.into_iter().map(|(id, missing)| json!({"id": id, "missing": missing})).collect())
                .map_err(Reason::code),
            Cmd::Filter(facets) => {
                let facets: Vec<(String, Option<Key>)> = match facets {
                    Value::Object(o) => o
                        .iter()
                        .map(|(f, v)| (f.clone(), usn_collections::facet_value(f, &cjson::parse(&v.to_string()).unwrap_or(Json::Null))))
                        .collect(),
                    _ => Vec::new(),
                };
                s.filter(&facets).map(|ids| json!(ids)).map_err(Reason::code)
            }
            Cmd::Group(by) => s
                .group(by)
                .map(|g| g.iter().map(|(k, ids)| json!({"key": key_json(k), "ids": ids})).collect())
                .map_err(Reason::code),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;
    use usn_library::Meta;

    fn scratch(tag: &str) -> PathBuf {
        let d = std::env::temp_dir().join(format!("usn-coll-{tag}-{}", std::process::id()));
        let _ = fs::remove_dir_all(&d);
        fs::create_dir_all(&d).unwrap();
        d
    }

    fn song(path: &str, artist: &str, genre: &[&str], year: Option<i32>) -> Entry {
        Entry {
            path: path.into(),
            valid: true,
            reasons: Vec::new(),
            artist: artist.into(),
            title: path.into(),
            cover: String::new(),
            meta: Meta { genre: genre.iter().map(|g| g.to_string()).collect(), year, ..Meta::default() },
            audio_only: false,
        }
    }

    fn create(c: &mut Collections, kind: &str, name: &str) -> String {
        let v = c.run(&Cmd::Create { kind: Some(kind.into()), name: name.into() }).unwrap();
        v["id"].as_str().unwrap().to_string()
    }

    #[test]
    fn a_vanished_song_stays_in_its_list_marked_missing_and_is_live_again() {
        let d = scratch("vanish");
        let mut c = Collections::open(&d);
        c.rescan(&[song("a/one", "A", &["Pop"], Some(1984)), song("b/two", "B", &[], None)]);
        let l = create(&mut c, "collection", "Favourites");
        for s in ["a/one", "b/two"] {
            c.run(&Cmd::Add { list: Some(l.clone()), song: s.into(), pos: None, has_pos: false }).unwrap();
        }
        c.rescan(&[song("b/two", "B", &[], None)]);
        let members = c.run(&Cmd::Members { list: Some(l.clone()) }).unwrap();
        assert_eq!(members, json!([{"id": "a/one", "missing": true}, {"id": "b/two", "missing": false}]));
        // restart: the list and the mark survive; the file comes back
        let mut c = Collections::open(&d);
        assert_eq!(c.run(&Cmd::Members { list: Some(l.clone()) }).unwrap(), members);
        c.rescan(&[song("a/one", "A", &["Pop"], Some(1984)), song("b/two", "B", &[], None)]);
        assert_eq!(
            c.run(&Cmd::Members { list: Some(l) }).unwrap(),
            json!([{"id": "a/one", "missing": false}, {"id": "b/two", "missing": false}])
        );
        fs::remove_dir_all(d).unwrap();
    }

    #[test]
    fn a_renamed_folder_is_a_new_song_and_the_old_member_stays_missing() {
        let d = scratch("rename");
        let mut c = Collections::open(&d);
        c.rescan(&[song("old name", "A", &[], None)]);
        let l = create(&mut c, "evening", "Friday");
        c.run(&Cmd::Add { list: Some(l.clone()), song: "old name".into(), pos: None, has_pos: false }).unwrap();
        c.rescan(&[song("new name", "A", &[], None)]);
        assert_eq!(c.run(&Cmd::Members { list: Some(l) }).unwrap(), json!([{"id": "old name", "missing": true}]));
        assert_eq!(c.run(&Cmd::Filter(json!({}))).unwrap(), json!(["new name"]));
        fs::remove_dir_all(d).unwrap();
    }

    #[test]
    fn an_unchanged_scan_writes_nothing() {
        let d = scratch("quiet");
        let mut c = Collections::open(&d);
        let songs = [song("a", "A", &["Pop"], Some(1990))];
        c.rescan(&songs);
        let first = fs::metadata(d.join(FILE)).unwrap().modified().unwrap();
        fs::remove_file(d.join(FILE)).unwrap();
        c.rescan(&songs);
        assert!(!d.join(FILE).exists(), "same library, no write (was {first:?})");
        fs::remove_dir_all(d).unwrap();
    }

    #[test]
    fn a_damaged_file_is_kept_reported_and_refuses_every_command() {
        let d = scratch("damaged");
        fs::write(d.join(FILE), "{ not json").unwrap();
        let mut c = Collections::open(&d);
        assert_eq!(c.events, ["collections.damaged"]);
        assert_eq!(c.view(), json!({"status": "damaged", "lists": 0}));
        assert_eq!(c.run(&Cmd::Create { kind: Some("collection".into()), name: "x".into() }), Err("store-damaged"));
        assert_eq!(c.run(&Cmd::Lists), Err("store-damaged"));
        c.rescan(&[song("a", "A", &[], None)]);
        assert_eq!(fs::read_to_string(d.join(FILE)).unwrap(), "{ not json");
        assert!(!d.join(format!("{FILE}.tmp")).exists());
        fs::remove_dir_all(d).unwrap();
    }

    #[test]
    fn the_store_creates_its_directory() {
        let d = scratch("mkdir").join("not/yet/there");
        let mut c = Collections::open(&d);
        assert_eq!(c.view(), json!({"status": "ok", "lists": 0}));
        create(&mut c, "collection", "First");
        assert!(d.join(FILE).is_file());
        fs::remove_dir_all(d.ancestors().nth(3).unwrap()).unwrap();
    }

    #[test]
    fn a_failed_command_changes_nothing() {
        let d = scratch("failed");
        let mut c = Collections::open(&d);
        c.rescan(&[song("a", "A", &[], None)]);
        let l = create(&mut c, "collection", "Mine");
        let before = fs::read(d.join(FILE)).unwrap();
        assert_eq!(c.run(&Cmd::Add { list: Some(l.clone()), song: "zzz".into(), pos: None, has_pos: false }), Err("no-such-song"));
        assert_eq!(c.run(&Cmd::Rename { list: Some(l), name: "  ".into() }), Err("name-empty"));
        assert_eq!(c.run(&Cmd::Delete { list: Some("L9999".into()) }), Err("no-such-list"));
        assert_eq!(fs::read(d.join(FILE)).unwrap(), before);
        fs::remove_dir_all(d).unwrap();
    }

    #[test]
    fn five_thousand_songs_and_fifty_lists_cost_milliseconds() {
        let d = scratch("scale");
        let mut c = Collections::open(&d);
        let songs: Vec<Entry> = (0..5000).map(|i| song(&format!("folder/{i:05}"), &format!("Artist {}", i % 300), &["Pop"], Some(1960 + (i % 60) as i32))).collect();
        let t = std::time::Instant::now();
        c.rescan(&songs);
        let first = t.elapsed();
        for n in 0..50 {
            let l = create(&mut c, if n % 2 == 0 { "collection" } else { "evening" }, &format!("List {n}"));
            for i in 0..10 {
                c.run(&Cmd::Add { list: Some(l.clone()), song: format!("folder/{:05}", (n * 97 + i * 13) % 5000), pos: None, has_pos: false }).unwrap();
            }
        }
        let t = std::time::Instant::now();
        c.rescan(&songs);
        let same = t.elapsed();
        let mut gone = songs.clone();
        gone.truncate(4990);
        let t = std::time::Instant::now();
        c.rescan(&gone);
        let changed = t.elapsed();
        eprintln!("rescan 5000 songs, 50 lists: first {first:?}, unchanged {same:?}, ten vanished {changed:?}");
        assert!(same < std::time::Duration::from_millis(100), "{same:?}");
        assert!(changed < std::time::Duration::from_millis(500), "{changed:?}");
        let reopened = Collections::open(&d);
        assert_eq!(reopened.view()["lists"], 50);
        fs::remove_dir_all(d).unwrap();
    }
}
