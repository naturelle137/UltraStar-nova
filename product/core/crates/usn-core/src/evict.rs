// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Cache eviction of the preparation store (DR-HW08, ADR-0042): the player gives prepared songs a
//! byte budget, and the results of the songs used longest ago go first.
//!
//! The policy is that of the reference `usn.cachepolicy` / `usn.cachereal` (same order, same
//! reasons, same `missing_bytes` for entries that are neither stems nor wanted; the parity fixture `tests/fixtures/cache-eviction/parity.json` is
//! checked on both sides). An entry is a store directory `<store>/<key>/`; its size is the sum of
//! its files. Last use and the audio file of an entry are in `<store>/usage.json`, written
//! atomically; an entry without a record counts as unreferenced. An eviction writes
//! `<store>/evict.journal.json` first, renames each entry to `.evict-<key>` (atomic: a reader
//! sees the entry whole or gone, never half deleted) and removes it; an interrupted run is
//! finished by the next one. Deletion happens only for a real directory directly inside the store,
//! never through a symlink; the store holds neither source audio nor song folders.
//!
//! Stems (#863): an entry that holds only the stems of a classic song (`stems::SCHEMA`) is cheap to
//! make again and goes before a prepared song. An entry of a song the player wants - on the evening
//! list (guest wishes land there) or played recently ([`RECENT_PLAYED`]) - goes last.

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
/// How many of the songs played last count as recently played (their entries go last).
pub const RECENT_PLAYED: usize = 100;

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
    /// The entry holds only the stems of a classic song (`stems::SCHEMA`).
    pub stems: bool,
    /// The song is on the evening list or was played recently: its entry is the last to go.
    pub wanted: bool,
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
            // unwanted stems, unwanted prepared songs, wanted stems, wanted prepared songs
            (2 + 2 * u8::from(self.wanted) + u8::from(!self.stems), LRU)
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Item {
    pub key: String,
    pub size: u64,
    pub reason: &'static str,
    /// The entry holds only stems.
    pub stems: bool,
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

    /// How many of the planned entries are stems only, and their bytes.
    pub fn stems(&self) -> (usize, u64) {
        self.evict.iter().filter(|i| i.stems).fold((0, 0), |(n, b), i| (n + 1, b + i.size))
    }

    pub fn json(&self) -> Value {
        json!({"budget": self.budget, "total_bytes": self.total_bytes, "after_bytes": self.after_bytes,
               "freed_bytes": self.freed(), "attainable": self.attainable, "missing_bytes": self.missing_bytes,
               "stems": {"count": self.stems().0, "bytes": self.stems().1},
               "evict": self.evict.iter().map(|i| json!({"key": i.key, "size": i.size, "reason": i.reason})).collect::<Vec<_>>()})
    }
}

/// Pure: the ordered eviction list that brings the sum of all entries (protected ones included)
/// under `budget`. Order: outdated, then failed or unreferenced, then least recently used with
/// stems before prepared songs and wanted songs last (see [`Entry::rank`]); ties by key. Eviction stops as soon as the total fits.
pub fn plan(entries: &[Entry], budget: u64) -> Plan {
    let total: u64 = entries.iter().map(|e| e.size).sum();
    let mut cands: Vec<&Entry> = entries.iter().filter(|e| !e.protected()).collect();
    cands.sort_by(|a, b| a.rank().0.cmp(&b.rank().0).then(a.last_use.total_cmp(&b.last_use)).then(a.key.cmp(&b.key)));
    let (mut evict, mut left) = (Vec::new(), total);
    for e in cands {
        if left <= budget {
            break;
        }
        evict.push(Item { key: e.key.clone(), size: e.size, reason: e.rank().1, stems: e.stems });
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
pub struct Usage(BTreeMap<String, Record>, BTreeMap<String, f64>);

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
        let played = v["played"].as_object().into_iter().flatten().filter(|(k, _)| is_key(k)).filter_map(|(k, t)| Some((k.clone(), t.as_f64().filter(|t| t.is_finite())?)));
        let played = played.collect();
        let map = v["entries"].as_object().into_iter().flatten().filter(|(k, _)| is_key(k)).filter_map(|(k, r)| {
            Some((k.clone(), Record { last_use: r["last_use"].as_f64().filter(|t| t.is_finite())?, audio: r["audio"].as_str().map(PathBuf::from), pinned: r["pinned"].as_bool() == Some(true) }))
        });
        Usage(map.collect(), played)
    }

    fn save(&self, store: &Path) {
        let entries: serde_json::Map<String, Value> = self.0.iter().map(|(k, r)| (k.clone(), json!({"last_use": r.last_use, "audio": r.audio, "pinned": r.pinned}))).collect();
        write_atomic(store, USAGE, &json!({"schema": USAGE_SCHEMA, "entries": entries, "played": self.1}).to_string());
    }

    pub fn get(&self, key: &str) -> Option<&Record> {
        self.0.get(key)
    }

    /// Keys of the [`RECENT_PLAYED`] songs played last.
    pub fn recently_played(&self) -> std::collections::HashSet<&str> {
        let mut by_time: Vec<(&String, &f64)> = self.1.iter().collect();
        by_time.sort_by(|a, b| b.1.total_cmp(a.1).then(a.0.cmp(b.0)));
        by_time.into_iter().take(RECENT_PLAYED).map(|(k, _)| k.as_str()).collect()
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

/// Record that the song whose audio file has the key `key` was played now (it may have no entry
/// yet: its stems are made later). A store that does not exist is not created.
pub fn played(store: &Path, key: &str) {
    played_at(store, key, now());
}

pub fn played_at(store: &Path, key: &str, at: f64) {
    if !is_key(key) || !store.is_dir() {
        return;
    }
    let _guard = USAGE_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let mut usage = Usage::load(store);
    usage.1.insert(key.to_string(), at);
    // the record does not grow without bound: only the songs that count are kept
    let keep: Vec<String> = usage.recently_played().into_iter().map(String::from).collect();
    usage.1.retain(|k, _| keep.contains(k));
    usage.save(store);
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

/// `(of another pipeline version, holds only stems)` of an entry; `None`: it is damaged.
fn pipeline_state(dir: &Path) -> Option<(bool, bool)> {
    let rec: Value = serde_json::from_slice(&std::fs::read(dir.join("prep.json")).ok()?).ok()?;
    Some((rec["pipeline"].as_str()? != prepare::PIPELINE, rec["schema"] == crate::stems::SCHEMA))
}

/// Bytes the stems-only entries of the store use (the background separation, #863).
pub fn stems_bytes(store: &Path) -> u64 {
    let mut total = 0;
    for e in std::fs::read_dir(store).into_iter().flatten().flatten() {
        let path = e.path();
        if e.file_name().to_str().is_some_and(is_key) && std::fs::symlink_metadata(&path).is_ok_and(|m| m.is_dir()) && pipeline_state(&path).is_some_and(|s| s.1) {
            total += dir_size(&path);
        }
    }
    total
}

/// What the game knows about the songs of the store beyond the store itself.
#[derive(Debug, Default, Clone)]
pub struct Context {
    /// Keys of songs that are queued, preparing, in use or classic.
    pub owners: HashMap<String, Owner>,
    /// Keys of the songs on the evening list (the entries of recently played songs are told by the
    /// store's own record).
    pub wanted: std::collections::HashSet<String>,
}

/// The store entries, with their size, last use and owner. A symlink or a file in the store is no
/// entry (it is never counted and never deleted).
pub fn entries(store: &Path, ctx: &Context) -> Vec<Entry> {
    let usage = Usage::load(store);
    let recent = usage.recently_played();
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
        out.push(Entry {
            key: key.to_string(),
            size: dir_size(&path),
            last_use: rec.map_or(0.0, |r| r.last_use),
            outdated: state.is_some_and(|s| s.0),
            owner,
            pinned: rec.is_some_and(|r| r.pinned),
            stems: state.is_some_and(|s| s.1),
            wanted: ctx.wanted.contains(key) || recent.contains(key),
        });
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
#[path = "../../../../tests/evict_unit.rs"]
mod tests;
