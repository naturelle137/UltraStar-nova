// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Cache eviction of the preparation store (DR-HW08, ADR-0042): the player gives prepared songs a
//! byte budget, and the results of the songs used longest ago go first.
//!
//! The policy is that of the reference `usn.cachepolicy` / `usn.cachereal` (same order, same
//! reasons, same `missing_bytes`; the parity fixture `tests/fixtures/cache-eviction/parity.json` is
//! checked on both sides). An entry is a store directory `<store>/<key>/`; its size is the sum of
//! its files. Last use and the audio file of an entry are in `<store>/usage.json`, written
//! atomically; an entry without a record counts as unreferenced. An eviction writes
//! `<store>/evict.journal.json` first, renames each entry to `.evict-<key>` (atomic: a reader
//! sees the entry whole or gone, never half deleted) and removes it; an interrupted run is
//! finished by the next one. Deletion happens only for a real directory directly inside the store,
//! never through a symlink; the store holds neither source audio nor song folders.

use crate::prepare;
use serde_json::{json, Value};
use std::collections::{BTreeMap, HashMap};
use std::path::{Path, PathBuf};
use std::time::SystemTime;

const USAGE_SCHEMA: &str = "usn.store-usage/0";
const JOURNAL_SCHEMA: &str = "usn.store-evict/0";
pub const USAGE: &str = "usage.json";
pub const JOURNAL: &str = "evict.journal.json";
/// Prefix of an entry that is being removed.
pub const GONE: &str = ".evict-";

/// Reason an entry is evicted (the strings of the reference tooling).
pub const OUTDATED: &str = "outdated-version";
pub const FAILED: &str = "failed";
pub const UNREFERENCED: &str = "unreferenced";
pub const LRU: &str = "lru";

/// What the song an entry belongs to is doing (the reference `song_state`).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Owner {
    /// No record of the entry: whose it is is not known, it stays (as `usn.cachereal` does).
    Unknown,
    /// Waiting for the worker or running: never evicted.
    Queued,
    Preparing,
    /// The song folder holds the game's `.txt` and the entry is its contour: never evicted.
    Classic,
    /// The entry is damaged: evicted early.
    Failed,
    /// A prepared song of the library that is not in use.
    Ready,
}

impl Owner {
    /// The state names of `usn.readiness`; others are `Ready`.
    pub fn from_state(s: &str) -> Owner {
        match s {
            "queued" => Owner::Queued,
            "preparing" => Owner::Preparing,
            "classic-valid" | "classic-invalid" => Owner::Classic,
            "failed" => Owner::Failed,
            _ => Owner::Ready,
        }
    }

    fn protected(self) -> bool {
        matches!(self, Owner::Unknown | Owner::Queued | Owner::Preparing | Owner::Classic)
    }
}

/// One store entry as the policy sees it.
#[derive(Debug, Clone, PartialEq)]
pub struct Entry {
    pub key: String,
    pub size: u64,
    pub last_use: f64,
    /// Stored by another pipeline version.
    pub outdated: bool,
    /// `None`: no song is known for the entry.
    pub owner: Option<Owner>,
    pub pinned: bool,
}

impl Entry {
    fn protected(&self) -> bool {
        self.pinned || self.owner.is_some_and(Owner::protected)
    }

    fn rank(&self) -> (u8, &'static str) {
        if self.outdated {
            (0, OUTDATED)
        } else if self.owner == Some(Owner::Failed) {
            (1, FAILED)
        } else if self.owner.is_none() {
            (1, UNREFERENCED)
        } else {
            (2, LRU)
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Item {
    pub key: String,
    pub size: u64,
    pub reason: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Plan {
    pub budget: u64,
    pub total_bytes: u64,
    pub after_bytes: u64,
    pub evict: Vec<Item>,
    pub attainable: bool,
    pub missing_bytes: u64,
}

impl Plan {
    pub fn freed(&self) -> u64 {
        self.total_bytes - self.after_bytes
    }

    pub fn json(&self) -> Value {
        json!({"budget": self.budget, "total_bytes": self.total_bytes, "after_bytes": self.after_bytes,
               "freed_bytes": self.freed(), "attainable": self.attainable, "missing_bytes": self.missing_bytes,
               "evict": self.evict.iter().map(|i| json!({"key": i.key, "size": i.size, "reason": i.reason})).collect::<Vec<_>>()})
    }
}

/// Pure: the ordered eviction list that brings the sum of all entries (protected ones included)
/// under `budget`. Order: outdated, then failed or unreferenced, then least recently used; ties
/// by key. Eviction stops as soon as the total fits.
pub fn plan(entries: &[Entry], budget: u64) -> Plan {
    let total: u64 = entries.iter().map(|e| e.size).sum();
    let mut cands: Vec<&Entry> = entries.iter().filter(|e| !e.protected()).collect();
    cands.sort_by(|a, b| a.rank().0.cmp(&b.rank().0).then(a.last_use.total_cmp(&b.last_use)).then(a.key.cmp(&b.key)));
    let (mut evict, mut left) = (Vec::new(), total);
    for e in cands {
        if left <= budget {
            break;
        }
        evict.push(Item { key: e.key.clone(), size: e.size, reason: e.rank().1 });
        left -= e.size;
    }
    Plan { budget, total_bytes: total, after_bytes: left, evict, attainable: left <= budget, missing_bytes: left.saturating_sub(budget) }
}

/// A store key: 16 lower-case hex digits ([`prepare::key`]).
fn is_key(name: &str) -> bool {
    name.len() == 16 && name.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

fn now() -> f64 {
    SystemTime::now().duration_since(SystemTime::UNIX_EPOCH).map_or(0.0, |d| d.as_secs_f64())
}

/// `<store>/usage.json`: key -> last use, audio file, pin.
#[derive(Debug, Default, Clone, PartialEq)]
pub struct Usage(BTreeMap<String, Record>);

#[derive(Debug, Clone, PartialEq)]
pub struct Record {
    pub last_use: f64,
    pub audio: Option<PathBuf>,
    pub pinned: bool,
}

impl Usage {
    /// An absent, unreadable or foreign file is an empty record: it only costs the order.
    pub fn load(store: &Path) -> Usage {
        let Some(v) = std::fs::read(store.join(USAGE)).ok().and_then(|b| serde_json::from_slice::<Value>(&b).ok()) else { return Usage::default() };
        if v["schema"] != USAGE_SCHEMA {
            return Usage::default();
        }
        let map = v["entries"].as_object().into_iter().flatten().filter(|(k, _)| is_key(k)).filter_map(|(k, r)| {
            Some((k.clone(), Record { last_use: r["last_use"].as_f64().filter(|t| t.is_finite())?, audio: r["audio"].as_str().map(PathBuf::from), pinned: r["pinned"].as_bool() == Some(true) }))
        });
        Usage(map.collect())
    }

    fn save(&self, store: &Path) {
        let entries: serde_json::Map<String, Value> = self.0.iter().map(|(k, r)| (k.clone(), json!({"last_use": r.last_use, "audio": r.audio, "pinned": r.pinned}))).collect();
        write_atomic(store, USAGE, &json!({"schema": USAGE_SCHEMA, "entries": entries}).to_string());
    }

    pub fn get(&self, key: &str) -> Option<&Record> {
        self.0.get(key)
    }
}

fn write_atomic(store: &Path, name: &str, text: &str) -> bool {
    let tmp = store.join(format!(".{name}.tmp"));
    std::fs::write(&tmp, text).is_ok() && std::fs::rename(&tmp, store.join(name)).is_ok()
}

/// One writer of `usage.json` at a time within the process.
static USAGE_LOCK: std::sync::Mutex<()> = std::sync::Mutex::new(());

/// Give entries that have no record one, from what a scan found: the audio file that made them
/// and, as last use, the change time of the result (an entry from before the record existed).
pub fn adopt(store: &Path, items: &[(String, PathBuf)]) {
    let _guard = USAGE_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let mut usage = Usage::load(store);
    let before = usage.0.len();
    for (key, audio) in items.iter().filter(|(k, _)| is_key(k)) {
        if !usage.0.contains_key(key) {
            let at = std::fs::metadata(store.join(key).join("prep.json")).and_then(|m| m.modified()).ok().and_then(|t| t.duration_since(SystemTime::UNIX_EPOCH).ok()).map_or(0.0, |d| d.as_secs_f64());
            usage.0.insert(key.clone(), Record { last_use: at, audio: Some(audio.clone()), pinned: false });
        }
    }
    if usage.0.len() != before {
        usage.save(store);
    }
}

/// Record that the entry `key` was used (a song started from it, or prepared) now; `audio` is the
/// file it was made from. A store that does not exist is not created.
pub fn touch(store: &Path, key: &str, audio: Option<&Path>) {
    touch_at(store, key, audio, now());
}

pub fn touch_at(store: &Path, key: &str, audio: Option<&Path>, at: f64) {
    if !is_key(key) || !store.is_dir() {
        return;
    }
    let _guard = USAGE_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let mut usage = Usage::load(store);
    let old = usage.0.get(key).cloned();
    let record = Record { last_use: at, audio: audio.map(Path::to_path_buf).or_else(|| old.as_ref().and_then(|r| r.audio.clone())), pinned: old.is_some_and(|r| r.pinned) };
    usage.0.insert(key.to_string(), record);
    usage.save(store);
}

/// The key of the entry a file inside the store belongs to (`<store>/<key>/<file>`).
pub fn key_of(store: &Path, file: &Path) -> Option<String> {
    let dir = file.parent()?;
    let key = dir.file_name()?.to_str()?;
    (dir.parent()? == store && is_key(key)).then(|| key.to_string())
}

fn dir_size(dir: &Path) -> u64 {
    let mut total = 0;
    for e in std::fs::read_dir(dir).into_iter().flatten().flatten() {
        match e.metadata() {
            Ok(m) if m.is_dir() => total += dir_size(&e.path()),
            Ok(m) if m.is_file() => total += m.len(),
            _ => {}
        }
    }
    total
}

/// Whether the entry is of another pipeline version, or damaged (`None`).
fn pipeline_state(dir: &Path) -> Option<bool> {
    let rec: Value = serde_json::from_slice(&std::fs::read(dir.join("prep.json")).ok()?).ok()?;
    Some(rec["pipeline"].as_str()? != prepare::PIPELINE)
}

/// What the game knows about the songs of the store beyond the store itself.
#[derive(Debug, Default, Clone)]
pub struct Context {
    /// Keys of songs that are queued, preparing, in use or classic.
    pub owners: HashMap<String, Owner>,
}

/// The store entries, with their size, last use and owner. A symlink or a file in the store is no
/// entry (it is never counted and never deleted).
pub fn entries(store: &Path, ctx: &Context) -> Vec<Entry> {
    let usage = Usage::load(store);
    let mut out = Vec::new();
    for e in std::fs::read_dir(store).into_iter().flatten().flatten() {
        let (name, path) = (e.file_name(), e.path());
        let Some(key) = name.to_str().filter(|n| is_key(n)) else { continue };
        if !std::fs::symlink_metadata(&path).is_ok_and(|m| m.is_dir()) {
            continue;
        }
        let rec = usage.get(key);
        let state = pipeline_state(&path);
        let owner = ctx.owners.get(key).copied().or_else(|| match rec {
            None => Some(Owner::Unknown),
            Some(r) if classic(r.audio.as_deref()) => Some(Owner::Classic),
            Some(_) if state.is_none() => Some(Owner::Failed),
            Some(r) => known(key, r.audio.as_deref()).then_some(Owner::Ready),
        });
        out.push(Entry { key: key.to_string(), size: dir_size(&path), last_use: rec.map_or(0.0, |r| r.last_use), outdated: state == Some(true), owner, pinned: rec.is_some_and(|r| r.pinned) });
    }
    out.sort_by(|a, b| a.key.cmp(&b.key));
    out
}

/// The song folder of the audio file holds the `.txt` this game wrote from it: the entry is that
/// song's contour (ADR-0034), which scores it.
fn classic(audio: Option<&Path>) -> bool {
    audio.and_then(|a| a.parent()).and_then(crate::songlist::generated).is_some_and(|(_, made)| Some(made.as_path()) == audio)
}

/// The audio file of an entry is still the one that made it, or cannot be told because its folder
/// is not there (a drive that is not plugged in): a missing source is not a gone song.
fn known(key: &str, audio: Option<&Path>) -> bool {
    let Some(audio) = audio else { return false };
    match prepare::key(audio) {
        Some(k) => k == key,
        None => !audio.parent().is_some_and(Path::is_dir),
    }
}

pub fn plan_store(store: &Path, ctx: &Context, budget: u64) -> Plan {
    plan(&entries(store, ctx), budget)
}

/// Per-entry result of an apply.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Applied {
    pub key: String,
    /// `deleted`, `vanished` (already gone), `refused` (symlink, not a directory, protected now)
    /// or `failed` (the system refused; the entry is whole and the journal stays).
    pub status: &'static str,
}

/// Remove one entry; a rename first, so that a reader never sees half an entry.
fn remove(store: &Path, key: &str) -> &'static str {
    if !is_key(key) {
        return "refused";
    }
    let path = store.join(key);
    let meta = match std::fs::symlink_metadata(&path) {
        Ok(m) => m,
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => return "vanished",
        Err(_) => return "failed",
    };
    if !meta.is_dir() || meta.file_type().is_symlink() {
        return "refused";
    }
    // the real parent of the entry is the real store: nothing outside it is touched
    if path.canonicalize().ok().zip(store.canonicalize().ok()).is_none_or(|(p, s)| p.parent() != Some(s.as_path())) {
        return "refused";
    }
    let gone = store.join(format!("{GONE}{key}"));
    let _ = std::fs::remove_dir_all(&gone);
    if std::fs::rename(&path, &gone).is_err() {
        return "failed";
    }
    let _ = std::fs::remove_dir_all(&gone); // a leftover is removed by the next sweep
    "deleted"
}

/// Remove what an interrupted removal left.
pub fn sweep(store: &Path) {
    for e in std::fs::read_dir(store).into_iter().flatten().flatten() {
        let (name, path) = (e.file_name(), e.path());
        if name.to_string_lossy().starts_with(GONE) && std::fs::symlink_metadata(&path).is_ok_and(|m| m.is_dir()) {
            let _ = std::fs::remove_dir_all(path);
        }
    }
}

fn journal(store: &Path) -> Option<Vec<String>> {
    let v: Value = serde_json::from_slice(&std::fs::read(store.join(JOURNAL)).ok()?).ok()?;
    (v["schema"] == JOURNAL_SCHEMA).then(|| v["keys"].as_array().into_iter().flatten().filter_map(|k| k.as_str().map(String::from)).collect())
}

/// An unfinished eviction waits in the store.
pub fn pending(store: &Path) -> bool {
    store.join(JOURNAL).exists()
}

/// Finish an interrupted eviction: the entries of its journal that are still there and not
/// protected now are removed. Returns what was done.
pub fn resume(store: &Path, ctx: &Context) -> Vec<Applied> {
    sweep(store);
    let Some(keys) = journal(store) else {
        // an unreadable journal is dropped: the entries are whole, a new run plans again
        let _ = std::fs::remove_file(store.join(JOURNAL));
        return Vec::new();
    };
    let protected: Vec<String> = entries(store, ctx).into_iter().filter(Entry::protected).map(|e| e.key).collect();
    let keys: Vec<String> = keys.into_iter().filter(|k| !protected.contains(k)).collect();
    finish(store, &keys)
}

fn finish(store: &Path, keys: &[String]) -> Vec<Applied> {
    let applied: Vec<Applied> = keys.iter().map(|k| Applied { key: k.clone(), status: remove(store, k) }).collect();
    let mut usage = Usage::load(store);
    let before = usage.0.len();
    for a in applied.iter().filter(|a| matches!(a.status, "deleted" | "vanished")) {
        usage.0.remove(&a.key);
    }
    if usage.0.len() != before {
        usage.save(store);
    }
    if applied.iter().all(|a| matches!(a.status, "deleted" | "vanished")) {
        let _ = std::fs::remove_file(store.join(JOURNAL));
    }
    applied
}

/// Apply an eviction: an unfinished one first, then `plan_store`; the journal is written (and
/// synced) before the first removal. Returns the plan that was applied and the per-entry results.
pub fn apply_store(store: &Path, ctx: &Context, budget: u64) -> (Plan, Vec<Applied>) {
    let mut applied = resume(store, ctx);
    let plan = plan_store(store, ctx, budget);
    if plan.evict.is_empty() {
        return (plan, applied);
    }
    let keys: Vec<String> = plan.evict.iter().map(|i| i.key.clone()).collect();
    if !write_journal(store, &keys) {
        applied.extend(keys.iter().map(|k| Applied { key: k.clone(), status: "failed" }));
        return (plan, applied);
    }
    applied.extend(finish(store, &keys));
    (plan, applied)
}

fn write_journal(store: &Path, keys: &[String]) -> bool {
    use std::io::Write;
    let tmp = store.join(format!(".{JOURNAL}.tmp"));
    let text = json!({"schema": JOURNAL_SCHEMA, "keys": keys}).to_string();
    let ok = std::fs::File::create(&tmp).and_then(|mut f| f.write_all(text.as_bytes()).and_then(|()| f.sync_all())).is_ok();
    ok && std::fs::rename(&tmp, store.join(JOURNAL)).is_ok()
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::os::unix::fs::symlink;

    fn entry(key: &str, size: u64, last_use: f64, owner: Option<Owner>) -> Entry {
        Entry { key: key.into(), size, last_use, outdated: false, owner, pinned: false }
    }

    /// A store of synthetic entries `<key>/prep.json` + `song.txt` of `size` bytes.
    struct Env(PathBuf);

    impl Env {
        fn new(name: &str) -> Env {
            let d = std::env::temp_dir().join(format!("usn-evict-{}-{name}", std::process::id()));
            let _ = std::fs::remove_dir_all(&d);
            std::fs::create_dir_all(d.join("store")).unwrap();
            Env(d)
        }

        fn store(&self) -> PathBuf {
            self.0.join("store")
        }

        fn add(&self, key: &str, size: usize, pipeline: &str, last_use: f64) {
            let dir = self.store().join(key);
            std::fs::create_dir_all(&dir).unwrap();
            std::fs::write(dir.join("prep.json"), json!({"pipeline": pipeline}).to_string()).unwrap();
            let pad = size.saturating_sub(std::fs::metadata(dir.join("prep.json")).unwrap().len() as usize);
            std::fs::write(dir.join("song.txt"), vec![b'x'; pad]).unwrap();
            // the audio file of the entry: a file that exists, whose key differs, is a changed song
            let audio = self.0.join(format!("{key}.wav"));
            std::fs::write(&audio, b"x").unwrap();
            touch_at(&self.store(), key, Some(&audio), last_use);
        }

        fn keys(&self) -> Vec<String> {
            let mut v: Vec<String> = std::fs::read_dir(self.store()).unwrap().map(|e| e.unwrap().file_name().into_string().unwrap()).filter(|n| is_key(n)).collect();
            v.sort();
            v
        }
    }

    impl Drop for Env {
        fn drop(&mut self) {
            let _ = std::fs::remove_dir_all(&self.0);
        }
    }

    fn ctx(owners: &[(&str, Owner)]) -> Context {
        Context { owners: owners.iter().map(|(k, o)| ((*k).to_string(), *o)).collect() }
    }

    const A: &str = "000000000000000a";
    const B: &str = "000000000000000b";
    const C: &str = "000000000000000c";
    const D: &str = "000000000000000d";

    #[test]
    fn the_least_recently_used_go_first_and_eviction_stops_at_the_budget() {
        let e = [entry("b", 10, 5.0, Some(Owner::Ready)), entry("a", 10, 5.0, Some(Owner::Ready)), entry("c", 10, 1.0, Some(Owner::Ready))];
        let p = plan(&e, 15);
        assert_eq!(p.evict.iter().map(|i| (i.key.as_str(), i.reason)).collect::<Vec<_>>(), [("c", LRU), ("a", LRU)]);
        assert_eq!((p.total_bytes, p.after_bytes, p.attainable, p.missing_bytes), (30, 10, true, 0));
        assert!(plan(&e, 30).evict.is_empty());
    }

    #[test]
    fn outdated_then_failed_and_unreferenced_come_before_use_order() {
        let mut old = entry("o", 1, 9.0, Some(Owner::Ready));
        old.outdated = true;
        let e = [entry("r", 1, 0.0, Some(Owner::Ready)), entry("u", 1, 8.0, None), entry("f", 1, 7.0, Some(Owner::Failed)), old];
        let p = plan(&e, 0);
        assert_eq!(p.evict.iter().map(|i| (i.key.as_str(), i.reason)).collect::<Vec<_>>(), [("o", OUTDATED), ("f", FAILED), ("u", UNREFERENCED), ("r", LRU)]);
    }

    #[test]
    fn protected_entries_stay_and_an_unattainable_budget_is_reported() {
        let mut pinned = entry("p", 10, 0.0, Some(Owner::Ready));
        pinned.pinned = true;
        let e = [pinned, entry("q", 10, 0.0, Some(Owner::Queued)), entry("g", 10, 0.0, Some(Owner::Preparing)), entry("c", 10, 0.0, Some(Owner::Classic)), entry("x", 10, 3.0, Some(Owner::Ready))];
        let p = plan(&e, 0);
        assert_eq!(p.evict.iter().map(|i| i.key.as_str()).collect::<Vec<_>>(), ["x"]);
        assert_eq!((p.after_bytes, p.attainable, p.missing_bytes), (40, false, 40));
    }

    #[test]
    fn an_entry_is_the_directory_with_its_size_and_an_owner_from_its_audio() {
        let env = Env::new("scan");
        env.add(A, 100, prepare::PIPELINE, 10.0);
        env.add(B, 50, "usn-prep/0-old", 20.0);
        // a file and a symlink named like a key are no entries
        std::fs::write(env.store().join(C), b"file").unwrap();
        symlink(env.0.join("store"), env.store().join(D)).unwrap();
        // one without a record: whose it is is not known
        std::fs::create_dir_all(env.store().join("00000000000000e0")).unwrap();
        let es = entries(&env.store(), &ctx(&[]));
        let by: Vec<_> = es.iter().map(|e| (e.key.as_str(), e.size, e.outdated, e.owner)).collect();
        // the audio files exist with another key: their songs are gone (changed or replaced)
        assert_eq!(by, [(A, 100, false, None), (B, 50, true, None), ("00000000000000e0", 0, false, Some(Owner::Unknown))]);
        // a damaged one with a record is failed
        let audio = env.0.join("e0.wav");
        std::fs::write(&audio, b"x").unwrap();
        touch_at(&env.store(), "00000000000000e0", Some(&audio), 1.0);
        assert_eq!(entries(&env.store(), &ctx(&[]))[2].owner, Some(Owner::Failed));
        // a source whose folder is not there is not a gone song
        let usage = Usage::load(&env.store());
        assert_eq!(usage.get(A).unwrap().last_use, 10.0);
        touch_at(&env.store(), A, Some(&env.0.join("unplugged/x.wav")), 11.0);
        assert_eq!(entries(&env.store(), &ctx(&[]))[0].owner, Some(Owner::Ready));
    }

    #[test]
    fn apply_removes_the_planned_entries_oldest_first_and_keeps_the_rest() {
        let env = Env::new("apply");
        for (k, t) in [(A, 3.0), (B, 1.0), (C, 2.0)] {
            env.add(k, 100, prepare::PIPELINE, t);
        }
        let c = ctx(&[(A, Owner::Ready), (B, Owner::Ready), (C, Owner::Ready)]);
        let (plan, applied) = apply_store(&env.store(), &c, 200);
        assert_eq!(plan.evict.iter().map(|i| i.key.as_str()).collect::<Vec<_>>(), [B]);
        assert_eq!(applied, [Applied { key: B.into(), status: "deleted" }]);
        assert_eq!(env.keys(), [A, C]);
        assert!(!pending(&env.store()) && Usage::load(&env.store()).get(B).is_none());
        assert!(std::fs::read_dir(env.store()).unwrap().all(|e| !e.unwrap().file_name().to_string_lossy().starts_with(GONE)));
    }

    #[test]
    fn queued_preparing_and_classic_songs_are_never_removed() {
        let env = Env::new("protect");
        for k in [A, B, C, D] {
            env.add(k, 100, "usn-prep/0-old", 1.0);
        }
        let c = ctx(&[(A, Owner::Queued), (B, Owner::Preparing), (C, Owner::Classic)]);
        let (plan, applied) = apply_store(&env.store(), &c, 0);
        assert_eq!((plan.attainable, plan.missing_bytes), (false, 300));
        assert_eq!(applied, [Applied { key: D.into(), status: "deleted" }]);
        assert_eq!(env.keys(), [A, B, C]);
    }

    #[test]
    fn an_interrupted_apply_is_finished_by_the_next_run() {
        let env = Env::new("resume");
        for k in [A, B, C] {
            env.add(k, 100, prepare::PIPELINE, 1.0);
        }
        // the crash: the journal names A and B; A is gone, B is half removed (renamed), C is whole
        assert!(write_journal(&env.store(), &[A.into(), B.into()]));
        std::fs::remove_dir_all(env.store().join(A)).unwrap();
        std::fs::rename(env.store().join(B), env.store().join(format!("{GONE}{B}"))).unwrap();
        assert!(pending(&env.store()));
        let c = ctx(&[(A, Owner::Ready), (C, Owner::Ready)]);
        let (plan, applied) = apply_store(&env.store(), &c, u64::MAX);
        assert!(plan.evict.is_empty());
        assert_eq!(applied.iter().map(|a| (a.key.as_str(), a.status)).collect::<Vec<_>>(), [(A, "vanished"), (B, "vanished")]);
        assert_eq!(env.keys(), [C]);
        assert!(!pending(&env.store()) && !env.store().join(format!("{GONE}{B}")).exists());
    }

    #[test]
    fn the_resumed_run_keeps_a_song_that_became_protected_meanwhile() {
        let env = Env::new("resume-protected");
        env.add(A, 100, prepare::PIPELINE, 1.0);
        assert!(write_journal(&env.store(), &[A.into()]));
        let applied = resume(&env.store(), &ctx(&[(A, Owner::Queued)]));
        assert!(applied.is_empty());
        assert_eq!(env.keys(), [A]);
    }

    #[test]
    fn a_failed_removal_keeps_the_entry_whole_and_the_journal() {
        use std::os::unix::fs::PermissionsExt;
        let env = Env::new("failed");
        env.add(A, 100, prepare::PIPELINE, 1.0);
        let c = ctx(&[(A, Owner::Ready)]);
        // the store cannot be written: the rename fails (not for root: then the case is skipped)
        std::fs::set_permissions(env.store(), std::fs::Permissions::from_mode(0o500)).unwrap();
        let writable = std::fs::File::create(env.store().join("probe")).is_ok();
        let (_, applied) = apply_store(&env.store(), &c, 0);
        std::fs::set_permissions(env.store(), std::fs::Permissions::from_mode(0o700)).unwrap();
        if !writable {
            assert_eq!(applied, [Applied { key: A.into(), status: "failed" }]);
            assert_eq!(env.keys(), [A]);
        }
    }

    #[test]
    fn a_symlink_and_an_escaping_name_are_refused_never_followed() {
        let env = Env::new("escape");
        let outside = env.0.join("songs");
        std::fs::create_dir_all(&outside).unwrap();
        std::fs::write(outside.join("keep.wav"), b"audio").unwrap();
        symlink(&outside, env.store().join(A)).unwrap();
        assert_eq!(remove(&env.store(), A), "refused");
        assert_eq!(remove(&env.store(), "../songs"), "refused");
        assert_eq!(remove(&env.store(), ""), "refused");
        assert_eq!(remove(&env.store(), B), "vanished");
        assert!(outside.join("keep.wav").is_file());
        // a symlink inside an entry is removed as a link, its target stays
        env.add(C, 10, prepare::PIPELINE, 1.0);
        symlink(outside.join("keep.wav"), env.store().join(C).join("stem.flac")).unwrap();
        assert_eq!(remove(&env.store(), C), "deleted");
        assert!(outside.join("keep.wav").is_file());
        // the store itself is a symlink: entries are still directories inside its real path
        let link = env.0.join("store-link");
        symlink(env.store(), &link).unwrap();
        env.add(D, 10, prepare::PIPELINE, 1.0);
        assert_eq!(remove(&link, D), "deleted");
    }

    #[test]
    fn the_usage_record_survives_a_damaged_file_and_never_creates_the_store() {
        let env = Env::new("usage");
        touch(&env.0.join("nostore"), A, None);
        assert!(!env.0.join("nostore").exists());
        std::fs::write(env.store().join(USAGE), "{").unwrap();
        assert_eq!(Usage::load(&env.store()), Usage::default());
        touch_at(&env.store(), A, None, 5.0);
        touch_at(&env.store(), "../x", None, 5.0);
        assert_eq!(Usage::load(&env.store()).get(A).unwrap().last_use, 5.0);
        assert_eq!(key_of(&env.store(), &env.store().join(A).join("song.txt")).as_deref(), Some(A));
        assert_eq!(key_of(&env.store(), &env.0.join("song.txt")), None);
    }

    /// The reference scenarios (`usn.cachepolicy.plan`, same manifest format) give the same plan.
    #[test]
    fn the_plan_equals_the_plan_of_the_reference_tooling() {
        let fixture: Value = serde_json::from_str(include_str!("../../../../../tests/fixtures/cache-eviction/parity.json")).unwrap();
        for case in fixture["cases"].as_array().unwrap() {
            let current = case["current_stage_version"].as_str().unwrap();
            let entries: Vec<Entry> = case["entries"]
                .as_array()
                .unwrap()
                .iter()
                .map(|e| Entry {
                    key: e["key"].as_str().unwrap().into(),
                    size: e["size"].as_u64().unwrap(),
                    last_use: e["last_use"].as_f64().unwrap(),
                    outdated: e["stage_version"].as_str().unwrap() != current,
                    owner: e["song"].as_str().and(e["song_state"].as_str()).map(Owner::from_state),
                    pinned: e["pinned"].as_bool().unwrap(),
                })
                .collect();
            let p = plan(&entries, case["budget"].as_u64().unwrap());
            let want = &case["expected"];
            assert_eq!(p.json()["evict"], want["evict"], "{}", case["name"]);
            for k in ["total_bytes", "after_bytes", "attainable", "missing_bytes"] {
                assert_eq!(p.json()[k], want[k], "{} {k}", case["name"]);
            }
        }
    }
}
