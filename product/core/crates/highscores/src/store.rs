// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! The store: validation, idempotency, order, atomic persistence, damaged-store handling.
//! Mirrors the prototype assumptions H-1..H-7 of tools/src/usn/highscores.py.

use crate::json::{self, Json};
use std::fs::{self, File};
use std::io::Write;
use std::path::{Path, PathBuf};

pub const SCHEMA: &str = "usn.highscores/0";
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
    pub excluded_share: f64,
    pub timestamp: u64,
}

impl Entry {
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
        excluded_share: share,
        timestamp: ts,
    })
}

fn load(path: &Path) -> Result<Vec<Entry>, ()> {
    if !path.exists() {
        return Ok(Vec::new());
    }
    let data = fs::read(path).map_err(|_| ())?;
    let text = String::from_utf8(data).map_err(|_| ())?;
    let doc = json::parse(&text).map_err(|_| ())?;
    if text_of(&doc, "schema") != Some(SCHEMA) {
        return Err(());
    }
    let Some(Json::Arr(raw)) = doc.get("entries") else { return Err(()) };
    let mut entries: Vec<Entry> = Vec::new();
    for r in raw {
        let e = validate(r, None).map_err(|_| ())?;
        if entries.iter().any(|x| x.performance_id == e.performance_id) {
            return Err(());
        }
        entries.push(e);
    }
    Ok(entries)
}

fn text_of<'a>(doc: &'a Json, key: &str) -> Option<&'a str> {
    text(doc.get(key))
}

fn serialize(entries: &[Entry]) -> String {
    let items: Vec<String> = entries
        .iter()
        .map(|e| {
            format!(
                "{{\"excluded_share\": {}, \"performance_id\": {}, \"player\": {}, \"rule_version\": {}, \"score\": {}, \"song_hash\": {}, \"timestamp\": {}}}",
                e.excluded_share,
                json::quote(&e.performance_id),
                json::quote(&e.player),
                json::quote(&e.rule_version),
                e.score,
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
        let (entries, damaged) = match load(path) {
            Ok(e) => (e, false),
            Err(()) => (Vec::new(), true),
        };
        Store { path: path.into(), known_rules: known_rules.to_vec(), entries, damaged }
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
    fn rejects_without_panic() {
        let rules = ["0".to_string()];
        for bad in ["null", "[]", "1", "{}", r#"{"score":"x","rule_version":"0"}"#] {
            assert!(validate(&json::parse(bad).unwrap(), Some(&rules)).is_err(), "{bad}");
        }
        assert_eq!(validate(&fields(""), Some(&rules)).map(|e| e.score), Ok(5));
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
