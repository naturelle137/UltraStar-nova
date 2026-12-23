// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! The store: validation, idempotency, order, atomic persistence, damaged-store handling.
//! Mirrors the prototype assumptions H-1..H-7 of tools/src/usn/highscores.py.

use crate::json::{self, Json};
use crate::seal;
use std::fs::{self, File};
use std::io::Write;
use std::path::{Path, PathBuf};

/// Current schema: every entry carries a `seal` (PFS-31).
pub const SCHEMA: &str = "usn.highscores/1";
/// Former schema without seals; read once and sealed by [`Store::seal_file`].
const LEGACY_SCHEMA: &str = "usn.highscores/0";
const MAX_SCORE: f64 = 10000.0;
/// Largest integer an f64 holds exactly; larger timestamps are rejected (INVALID_FIELD).
const MAX_EXACT: f64 = 9_007_199_254_740_992.0;

#[derive(Debug, Clone, PartialEq)]
pub struct Entry {
    pub performance_id: String,
    pub song_hash: String,
    pub player: String,
    pub score: u32,
    pub rule_version: String,
    pub difficulty: Option<String>,
    pub excluded_share: f64,
    pub timestamp: u64,
}

impl Entry {
    /// Canonical field text the seal covers: all seven fields in fixed order, strings quoted.
    fn canonical(&self) -> String {
        let base = format!(
            "{},{},{},{},{},{},{}",
            json::quote(&self.performance_id),
            json::quote(&self.song_hash),
            json::quote(&self.player),
            self.score,
            json::quote(&self.rule_version),
            self.excluded_share,
            self.timestamp
        );
        match &self.difficulty { Some(d) => format!("{},{}", base, json::quote(d)), None => base }
    }

    fn seal(&self) -> String {
        seal::tag(SCHEMA, &self.canonical())
    }

    pub fn partial(&self) -> bool {
        self.excluded_share > 0.0
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SubmitCode {
    Stored,
    Duplicate,
    Aborted,
    UnknownRuleVersion,
    InvalidScore,
    InvalidField,
    IdConflict,
    StoreDamaged,
    WriteFailed,
}

impl SubmitCode {
    pub fn name(self) -> &'static str {
        match self {
            Self::Stored => "STORED",
            Self::Duplicate => "DUPLICATE",
            Self::Aborted => "ABORTED",
            Self::UnknownRuleVersion => "UNKNOWN_RULE_VERSION",
            Self::InvalidScore => "INVALID_SCORE",
            Self::InvalidField => "INVALID_FIELD",
            Self::IdConflict => "ID_CONFLICT",
            Self::StoreDamaged => "STORE_DAMAGED",
            Self::WriteFailed => "WRITE_FAILED",
        }
    }

    pub fn ok(self) -> bool {
        matches!(self, Self::Stored | Self::Duplicate)
    }
}

pub struct Store {
    path: PathBuf,
    known_rules: Vec<String>,
    entries: Vec<Entry>,
    damaged: bool,
    /// Entries dropped on load for a missing or wrong seal (PFS-31).
    dropped: usize,
    /// The file holds the unsealed legacy schema.
    legacy: bool,
}

fn int_in(v: &Json, lo: f64, hi: f64) -> Option<f64> {
    match v {
        Json::Num(n, true) if *n >= lo && *n <= hi => Some(*n),
        _ => None,
    }
}

fn text<'a>(v: Option<&'a Json>) -> Option<&'a str> {
    match v {
        Some(Json::Str(s)) => Some(s),
        _ => None,
    }
}

/// Entry from a field object (H-1). `known` None: persisted data, rule versions not checked.
fn validate(raw: &Json, known: Option<&[String]>) -> Result<Entry, SubmitCode> {
    use SubmitCode::*;
    if !matches!(raw, Json::Obj(_)) {
        return Err(InvalidField);
    }
    let (Some(score), Some(rule)) = (raw.get("score"), raw.get("rule_version")) else {
        return Err(InvalidField);
    };
    if let Some(known) = known {
        match rule {
            Json::Str(r) if known.contains(r) => {}
            _ => return Err(UnknownRuleVersion),
        }
    }
    let score = int_in(score, 0.0, MAX_SCORE).ok_or(InvalidScore)? as u32;
    let get = |k: &str| raw.get(k).ok_or(InvalidField);
    let (pid, song, player) = (get("performance_id")?, get("song_hash")?, get("player")?);
    let (share, ts) = (get("excluded_share")?, get("timestamp")?);
    let pid = text(Some(pid)).filter(|s| !s.is_empty() && s.chars().count() <= 64).ok_or(InvalidField)?;
    let song = text(Some(song))
        .filter(|s| s.len() == 64 && s.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f')))
        .ok_or(InvalidField)?;
    let player = text(Some(player))
        .filter(|s| {
            let n = s.chars().count();
            n <= 32
                && !s.trim().is_empty()
                && *s == s.trim()
                && !s.chars().any(|c| c < ' ' || c == '\u{7f}')
        })
        .ok_or(InvalidField)?;
    let Some(Json::Str(rule)) = Some(rule).filter(|r| matches!(r, Json::Str(s) if !s.is_empty())) else {
        return Err(InvalidField);
    };
    let share = match share {
        Json::Num(n, _) if (0.0..=1.0).contains(n) => *n,
        _ => return Err(InvalidField),
    };
    let ts = int_in(ts, 0.0, MAX_EXACT).ok_or(InvalidField)? as u64;
    Ok(Entry {
        performance_id: pid.into(),
        song_hash: song.into(),
        player: player.into(),
        score,
        rule_version: rule.clone(),
        difficulty: match raw.get("difficulty") { None => None, Some(Json::Str(s)) if ["easy", "normal", "hard"].contains(&s.as_str()) => Some(s.clone()), _ => return Err(InvalidField) },
        excluded_share: share,
        timestamp: ts,
    })
}

/// Entries, number dropped for a bad seal, legacy flag. Err: damaged.
fn load(path: &Path) -> Result<(Vec<Entry>, usize, bool), ()> {
    if !path.exists() {
        return Ok((Vec::new(), 0, false));
    }
    let data = fs::read(path).map_err(|_| ())?;
    let text = String::from_utf8(data).map_err(|_| ())?;
    let doc = json::parse(&text).map_err(|_| ())?;
    let legacy = match text_of(&doc, "schema") {
        Some(SCHEMA) => false,
        Some(LEGACY_SCHEMA) => true,
        _ => return Err(()),
    };
    let Some(Json::Arr(raw)) = doc.get("entries") else { return Err(()) };
    let mut entries: Vec<Entry> = Vec::new();
    let mut dropped = 0;
    for r in raw {
        let e = validate(r, None).map_err(|_| ())?;
        if !legacy && text_of(r, "seal") != Some(e.seal().as_str()) {
            dropped += 1; // edited, forged or unsealed entry (PFS-31)
            continue;
        }
        if entries.iter().any(|x| x.performance_id == e.performance_id) {
            return Err(());
        }
        entries.push(e);
    }
    Ok((entries, dropped, legacy))
}

fn text_of<'a>(doc: &'a Json, key: &str) -> Option<&'a str> {
    text(doc.get(key))
}

fn serialize(entries: &[Entry]) -> String {
    let items: Vec<String> = entries
        .iter()
        .map(|e| {
            let difficulty = e.difficulty.as_ref().map(|d| format!("\"difficulty\": {}, ", json::quote(d))).unwrap_or_default();
            format!(
                "{{{difficulty}\"excluded_share\": {}, \"performance_id\": {}, \"player\": {}, \"rule_version\": {}, \"score\": {}, \"seal\": \"{}\", \"song_hash\": {}, \"timestamp\": {}}}",
                e.excluded_share,
                json::quote(&e.performance_id),
                json::quote(&e.player),
                json::quote(&e.rule_version),
                e.score,
                e.seal(),
                json::quote(&e.song_hash),
                e.timestamp
            )
        })
        .collect();
    format!("{{\"entries\": [{}], \"schema\": \"{SCHEMA}\"}}", items.join(", "))
}

/// Atomic commit (H-6): write `<path>.tmp`, fsync, rename over the store, fsync the directory.
fn commit(path: &Path, entries: &[Entry]) -> std::io::Result<()> {
    let mut tmp = path.as_os_str().to_owned();
    tmp.push(".tmp");
    let tmp = PathBuf::from(tmp);
    let result = (|| {
        let mut f = File::create(&tmp)?;
        f.write_all(serialize(entries).as_bytes())?;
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

impl Store {
    /// Opens the store file; an unreadable, malformed or invalid file marks it damaged (H-7).
    /// The file is never modified here.
    pub fn open(path: &Path, known_rules: &[String]) -> Store {
        let (entries, damaged, dropped, legacy) = match load(path) {
            Ok((e, dropped, legacy)) => (e, false, dropped, legacy),
            Err(()) => (Vec::new(), true, 0, false),
        };
        Store { path: path.into(), known_rules: known_rules.to_vec(), entries, damaged, dropped, legacy }
    }

    /// Entries dropped on load for a missing or wrong seal; reset by [`Store::seal_file`].
    pub fn dropped(&self) -> usize {
        self.dropped
    }

    /// Migration and clean-up (PFS-31): rewrites the file in the current schema when it holds the
    /// unsealed legacy schema or entries were dropped, so each is handled and counted once.
    /// Nothing is written for a missing or damaged file. Err: the write failed, nothing changed.
    pub fn seal_file(&mut self) -> std::io::Result<()> {
        if self.damaged || !(self.legacy || self.dropped > 0) {
            return Ok(());
        }
        commit(&self.path, &self.entries)?;
        self.legacy = false;
        self.dropped = 0;
        Ok(())
    }

    pub fn submit(&mut self, fields: &Json, aborted: bool) -> SubmitCode {
        use SubmitCode::*;
        if self.damaged {
            return StoreDamaged;
        }
        if aborted {
            return Aborted; // H-5
        }
        let e = match validate(fields, Some(&self.known_rules)) {
            Ok(e) => e,
            Err(c) => return c,
        };
        if let Some(old) = self.entries.iter().find(|x| x.performance_id == e.performance_id) {
            return if *old == e { Duplicate } else { IdConflict }; // H-4
        }
        let mut next = self.entries.clone();
        next.push(e);
        if commit(&self.path, &next).is_err() {
            return WriteFailed;
        }
        self.entries = next;
        Stored
    }

    /// Group in H-3 order: score descending, timestamp ascending, id ascending. None: damaged.
    pub fn ranking(&self, song_hash: &str, rule_version: &str) -> Option<Vec<&Entry>> {
        if self.damaged {
            return None;
        }
        let mut group: Vec<&Entry> = self
            .entries
            .iter()
            .filter(|e| e.song_hash == song_hash && e.rule_version == rule_version)
            .collect();
        group.sort_by(|a, b| {
            b.score
                .cmp(&a.score)
                .then(a.timestamp.cmp(&b.timestamp))
                .then(a.performance_id.cmp(&b.performance_id))
        });
        Some(group)
    }

    /// Newest timestamp (ms) of any entry of the songs `song_hashes` (every rule version, every player).
    pub fn last_sung(&self, song_hashes: &[String]) -> Option<u64> {
        if self.damaged {
            return None;
        }
        self.entries.iter().filter(|e| song_hashes.contains(&e.song_hash)).map(|e| e.timestamp).max()
    }

    /// Best entry of the songs `song_hashes` in one rule version (H-3 order: score, then earlier first).
    pub fn record(&self, song_hashes: &[String], rule_version: &str) -> Option<&Entry> {
        if self.damaged {
            return None;
        }
        self.entries
            .iter()
            .filter(|e| e.rule_version == rule_version && song_hashes.contains(&e.song_hash))
            .min_by(|a, b| b.score.cmp(&a.score).then(a.timestamp.cmp(&b.timestamp)).then(a.performance_id.cmp(&b.performance_id)))
    }

    /// Outer None: damaged; inner None: the player has no entry in the group.
    pub fn personal_best(&self, song_hash: &str, player: &str, rule_version: &str) -> Option<Option<&Entry>> {
        let group = self.ranking(song_hash, rule_version)?;
        Some(group.into_iter().find(|e| e.player == player))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn fields(extra: &str) -> Json {
        let base = format!(
            r#"{{"performance_id":"p1","song_hash":"{}","player":"Ann","score":5,"rule_version":"0","excluded_share":0,"timestamp":1{extra}}}"#,
            "a".repeat(64)
        );
        json::parse(&base).unwrap()
    }

    #[test]
    fn newest_and_best_entry_of_a_song_across_its_voice_keys() {
        let dir = std::env::temp_dir().join(format!("usn-hs-facts-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).unwrap();
        let mut s = Store::open(&dir.join("h.json"), &["1".to_string()]);
        let (a, b) = ("a".repeat(64), "b".repeat(64));
        let put = |s: &mut Store, id: &str, hash: &str, player: &str, score: u32, ts: u64| {
            let f = json::parse(&format!(
                r#"{{"performance_id":"{id}","song_hash":"{hash}","player":"{player}","score":{score},"rule_version":"1","excluded_share":0,"timestamp":{ts}}}"#
            ))
            .unwrap();
            assert!(s.submit(&f, false).ok());
        };
        put(&mut s, "p1", &a, "Ann", 5000, 100);
        put(&mut s, "p2", &b, "Bob", 7000, 300);
        put(&mut s, "p3", &a, "Cy", 7000, 200);
        let both = [a.clone(), b.clone()];
        assert_eq!(s.last_sung(&both), Some(300));
        assert_eq!(s.last_sung(&[a.clone()]), Some(200));
        assert_eq!(s.last_sung(&["c".repeat(64)]), None);
        let r = s.record(&both, "1").unwrap();
        assert_eq!((r.player.as_str(), r.score), ("Cy", 7000)); // equal score: the earlier entry
        assert!(s.record(&both, "0").is_none());
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn rejects_without_panic() {
        let rules = ["0".to_string()];
        for bad in ["null", "[]", "1", "{}", r#"{"score":"x","rule_version":"0"}"#] {
            assert!(validate(&json::parse(bad).unwrap(), Some(&rules)).is_err(), "{bad}");
        }
        assert_eq!(validate(&fields(""), Some(&rules)).map(|e| e.score), Ok(5));
    }

    fn scratch(tag: &str) -> PathBuf {
        let d = std::env::temp_dir().join(format!("usn-hs-seal-{tag}-{}", std::process::id()));
        let _ = fs::remove_dir_all(&d);
        fs::create_dir_all(&d).unwrap();
        d
    }

    fn submit(s: &mut Store, id: &str, score: u32) {
        let f = format!(
            r#"{{"performance_id":"{id}","song_hash":"{}","player":"Ann","score":{score},"rule_version":"0","excluded_share":0,"timestamp":1}}"#,
            "a".repeat(64)
        );
        assert_eq!(s.submit(&json::parse(&f).unwrap(), false), SubmitCode::Stored);
    }

    #[test]
    fn round_trip_keeps_sealed_entries() {
        let p = scratch("rt").join("s.json");
        let mut s = Store::open(&p, &["0".into()]);
        submit(&mut s, "a", 10);
        submit(&mut s, "b", 20);
        let text = fs::read_to_string(&p).unwrap();
        assert!(text.contains(SCHEMA) && text.matches("\"seal\"").count() == 2);
        let s = Store::open(&p, &["0".into()]);
        assert_eq!(s.dropped(), 0);
        let ids: Vec<_> = s.ranking(&"a".repeat(64), "0").unwrap().iter().map(|e| e.performance_id.clone()).collect();
        assert_eq!(ids, ["b", "a"]);
    }

    #[test]
    fn edited_entry_is_dropped_others_kept() {
        let p = scratch("edit").join("s.json");
        let mut s = Store::open(&p, &["0".into()]);
        submit(&mut s, "a", 10);
        submit(&mut s, "b", 20);
        submit(&mut s, "c", 30);
        let text = fs::read_to_string(&p).unwrap();
        fs::write(&p, text.replace("\"score\": 20", "\"score\": 9999")).unwrap();
        let mut s = Store::open(&p, &["0".into()]);
        assert_eq!(s.dropped(), 1);
        let scores: Vec<_> = s.ranking(&"a".repeat(64), "0").unwrap().iter().map(|e| e.score).collect();
        assert_eq!(scores, [30, 10]);
        s.seal_file().unwrap(); // clean-up: counted once
        assert_eq!((Store::open(&p, &["0".into()]).dropped(), s.dropped()), (0, 0));
    }

    #[test]
    fn missing_or_wrong_seal_drops_the_entry() {
        let p = scratch("miss").join("s.json");
        let mut s = Store::open(&p, &["0".into()]);
        submit(&mut s, "a", 10);
        submit(&mut s, "b", 20);
        let text = fs::read_to_string(&p).unwrap();
        let i = text.find("\"seal\": \"").unwrap() + 9;
        let wrong = format!("{}{}{}", &text[..i], if &text[i..i + 1] == "0" { "1" } else { "0" }, &text[i + 1..]);
        fs::write(&p, &wrong).unwrap();
        assert_eq!(Store::open(&p, &["0".into()]).dropped(), 1);
        let first = wrong.find(", \"seal\": \"").unwrap();
        let end = wrong[first + 11..].find('"').unwrap() + first + 12;
        fs::write(&p, format!("{}{}", &wrong[..first], &wrong[end..])).unwrap();
        let s = Store::open(&p, &["0".into()]);
        assert_eq!(s.dropped(), 1);
        assert_eq!(s.ranking(&"a".repeat(64), "0").unwrap().len(), 1);
    }

    #[test]
    fn legacy_file_is_read_then_sealed_once() {
        let p = scratch("mig").join("s.json");
        let legacy = format!(
            r#"{{"schema":"usn.highscores/0","entries":[{{"performance_id":"o","song_hash":"{}","player":"Ann","score":7,"rule_version":"0","excluded_share":0,"timestamp":1}}]}}"#,
            "a".repeat(64)
        );
        fs::write(&p, &legacy).unwrap();
        let mut s = Store::open(&p, &["0".into()]);
        assert_eq!((s.dropped(), s.ranking(&"a".repeat(64), "0").unwrap().len()), (0, 1));
        assert_eq!(fs::read_to_string(&p).unwrap(), legacy, "open does not write");
        s.seal_file().unwrap();
        let sealed = fs::read_to_string(&p).unwrap();
        assert!(sealed.contains(SCHEMA) && sealed.contains("\"seal\""));
        s.seal_file().unwrap();
        assert_eq!(fs::read_to_string(&p).unwrap(), sealed, "sealed once");
        let s = Store::open(&p, &["0".into()]);
        assert_eq!((s.dropped(), s.ranking(&"a".repeat(64), "0").unwrap()[0].score), (0, 7));
        // an unsealed entry in the current schema is not migrated but dropped
        fs::write(&p, legacy.replace("/0", "/1")).unwrap();
        assert_eq!(Store::open(&p, &["0".into()]).dropped(), 1);
    }

    #[test]
    fn damaged_files_are_not_modified() {
        let dir = std::env::temp_dir().join(format!("usn-hs-unit-{}", std::process::id()));
        fs::create_dir_all(&dir).unwrap();
        let p = dir.join("store.json");
        for bytes in [&b""[..], b"{\"schema\":", b"\xff\xfe", b"[]", b"{\"schema\":\"x\",\"entries\":[]}"] {
            fs::write(&p, bytes).unwrap();
            let mut s = Store::open(&p, &["0".into()]);
            assert_eq!(s.submit(&fields(""), false), SubmitCode::StoreDamaged);
            assert!(s.ranking("x", "0").is_none());
            assert_eq!(fs::read(&p).unwrap(), bytes);
        }
        fs::remove_dir_all(&dir).unwrap();
    }
}
