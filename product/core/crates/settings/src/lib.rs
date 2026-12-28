// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Settings store (DR-SUB09, DR-IF10) with the behaviour of the reference `usn.settings.SettingsStore`:
//! schema version 1; device, calibration, language, difficulty; reason codes on load, save codes
//! `OK` / `INVALID_VALUE` / `SOURCE_PRESERVED` / `WRITE_FAILED`. A damaged, incompatible or partly
//! invalid source file is never overwritten; writes are atomic (tmp file, fsync, rename, dir fsync).
//! Unknown keys survive valid round trips; the key `library.write_song_files` (default true) `audio.song_vocals` (default 100), `audio.preview_volume` (default 30), `audio.mic_left` and `audio.mic_right` (default 1) may be absent. Single writer; std only. No panics on malformed input.

pub mod json;

use std::fs::{self, File};
use std::io::Write;
use std::path::{Path, PathBuf};

use json::Json;

pub const VERSION: &str = "1";
/// Setting of the preparation (PFS-45): write the prepared `.txt` into the song folder. Optional:
/// a file without it keeps its other settings writable.
pub const WRITE_SONG_FILES: &str = "library.write_song_files";
/// Level of the vocals stem when a song plays from its stems (PFS-44), integer 0..=100. Optional.
pub const SONG_VOCALS: &str = "audio.song_vocals";
/// Volume of the song preview in the song selection (issue #613), integer 0..=100, 0 = off. Optional.
pub const PREVIEW_VOLUME: &str = "audio.preview_volume";
/// Answer to the one-time question (PFS-53): the worker looks lyrics up at LRCLIB. `null` (default) = not asked yet, never on. Optional.
/// Player of the left / right microphone channel (UltraStar Deluxe style channel split), integer
/// 0..=2, 0 = unused. Default 1 (both channels: player 1, no split). Optional.
pub const MIC_LEFT: &str = "audio.mic_left";
pub const MIC_RIGHT: &str = "audio.mic_right";
/// Microphone sensitivity 1..=10 (level gate of the scoring path), 0 = automatic. Default 0. Optional.
pub const MIC_SENSITIVITY: &str = "audio.mic_sensitivity";
pub const ONLINE_LYRICS: &str = "library.online_lyrics";
/// Consent for the genre lookup at musicbrainz.org (PFS-59), asked with the same question. `null`
/// (default) = not asked, never on: a yes to the lyrics question of an older file does not cover
/// it. Optional.
pub const ONLINE_GENRE: &str = "library.online_genre";
/// Byte budget of the prepared songs in the store (DR-HW08, ADR-0042): `null` (default) = no
/// budget, nothing is evicted; else an integer >= 0. Optional.
pub const STORAGE_BUDGET: &str = "library.storage_budget";
/// Player voice (#767) slider step at the start of a song, integer 0..=10, 0 = own voice off. Optional.
pub const VOICE_LEVEL: &str = "audio.voice_level";
/// Player voice (#767) effect preset index, integer 0..=7. Optional.
pub const VOICE_PRESET: &str = "audio.voice_preset";
/// Manual output offset in ms (#767): added to the output latency the backend reports (Bluetooth
/// codec delay), integer 0..=500. Optional.
pub const OUTPUT_OFFSET: &str = "audio.output_offset_ms";
/// Song wishes from phones over the LAN (issue #833): the game starts the helper `usn-wishd`.
/// Boolean, default false: off means no open port. Optional.
pub const SONG_WISHES: &str = "general.song_wishes";

const OPTIONAL: [&str; 13] = [ONLINE_GENRE, SONG_WISHES, WRITE_SONG_FILES, SONG_VOCALS, PREVIEW_VOLUME, ONLINE_LYRICS, STORAGE_BUDGET, MIC_LEFT, MIC_RIGHT, MIC_SENSITIVITY, VOICE_LEVEL, VOICE_PRESET, OUTPUT_OFFSET];
const KEYS: [&str; 17] = ["device", "calibration", "language", "difficulty", SONG_WISHES, WRITE_SONG_FILES, SONG_VOCALS, PREVIEW_VOLUME, ONLINE_LYRICS, ONLINE_GENRE, STORAGE_BUDGET, MIC_LEFT, MIC_RIGHT, MIC_SENSITIVITY, VOICE_LEVEL, VOICE_PRESET, OUTPUT_OFFSET];

/// Largest budget: 2^53 - 1 bytes, so that every reader of the file holds it exactly.
pub const MAX_BUDGET: u64 = (1 << 53) - 1;

fn default(key: &str) -> Json {
    match key {
        "language" => Json::Str("de".into()),
        "difficulty" => Json::Str("normal".into()),
        WRITE_SONG_FILES => Json::Bool(true),
        SONG_WISHES => Json::Bool(false),
                SONG_VOCALS => Json::Int("100".into()),
        PREVIEW_VOLUME => Json::Int("30".into()),
        MIC_LEFT | MIC_RIGHT => Json::Int("1".into()),
        MIC_SENSITIVITY => Json::Int("0".into()),
        VOICE_LEVEL | VOICE_PRESET | OUTPUT_OFFSET => Json::Int("0".into()),
        _ => Json::Null,
    }
}

fn is_device(v: Option<&Json>) -> bool {
    match v {
        Some(Json::Str(s)) => {
            let n = s.chars().count();
            0 < n && n <= 256 && !s.chars().any(|c| (c as u32) < 32 || c as u32 == 127)
        }
        _ => false,
    }
}

fn valid(key: &str, v: &Json) -> bool {
    match key {
        "device" => matches!(v, Json::Null) || is_device(Some(v)),
        "calibration" => match v {
            Json::Null => true,
            Json::Obj(_) => {
                is_device(v.get("device"))
                    && v.get("offset_ms")
                        .and_then(Json::as_f64)
                        .is_some_and(|o| o.is_finite() && (-1000.0..=1000.0).contains(&o))
            }
            _ => false,
        },
        "language" => matches!(v, Json::Str(s) if s == "de" || s == "en"),
        WRITE_SONG_FILES | SONG_WISHES => matches!(v, Json::Bool(_)),
        ONLINE_LYRICS | ONLINE_GENRE => matches!(v, Json::Null | Json::Bool(_)),
        SONG_VOCALS | PREVIEW_VOLUME => matches!(v, Json::Int(i) if i.parse::<u8>().is_ok_and(|i| i <= 100)),
        MIC_LEFT | MIC_RIGHT => matches!(v, Json::Int(i) if i.parse::<u8>().is_ok_and(|i| i <= 2)),
        MIC_SENSITIVITY => matches!(v, Json::Int(i) if i.parse::<u8>().is_ok_and(|i| i <= 10)),
        VOICE_LEVEL => matches!(v, Json::Int(i) if i.parse::<u8>().is_ok_and(|i| i <= 10)),
        VOICE_PRESET => matches!(v, Json::Int(i) if i.parse::<u8>().is_ok_and(|i| i <= 7)),
        OUTPUT_OFFSET => matches!(v, Json::Int(i) if i.parse::<u16>().is_ok_and(|i| i <= 500)),
        STORAGE_BUDGET => matches!(v, Json::Null) || matches!(v, Json::Int(i) if i.parse::<u64>().is_ok_and(|i| i <= MAX_BUDGET)),
        _ => matches!(v, Json::Str(s) if ["easy", "normal", "hard"].contains(&s.as_str())),
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SaveCode {
    Ok,
    InvalidValue,
    SourcePreserved,
    WriteFailed,
}

impl SaveCode {
    pub fn as_str(self) -> &'static str {
        match self {
            SaveCode::Ok => "OK",
            SaveCode::InvalidValue => "INVALID_VALUE",
            SaveCode::SourcePreserved => "SOURCE_PRESERVED",
            SaveCode::WriteFailed => "WRITE_FAILED",
        }
    }
}

pub struct SettingsStore {
    path: PathBuf,
    /// Exposed values (device, calibration, language, difficulty), in that order.
    pub values: Vec<(String, Json)>,
    /// Reason codes by key (`file`, `version` or a setting).
    pub reasons: Vec<(String, String)>,
    record: Vec<(String, Json)>,
}

impl SettingsStore {
    pub fn load(path: &Path) -> SettingsStore {
        let mut s = SettingsStore {
            path: path.to_path_buf(),
            values: KEYS.iter().map(|k| (k.to_string(), default(k))).collect(),
            reasons: Vec::new(),
            record: Vec::new(),
        };
        s.record = s.values.clone();
        s.record.insert(0, ("version".into(), Json::Int(VERSION.into())));
        let bytes = match fs::read(path) {
            Ok(b) => b,
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => return s,
            Err(_) => return s.reason("file", "UNREADABLE"),
        };
        let record = match String::from_utf8(bytes).ok().and_then(|t| json::parse(&t).ok()) {
            Some(Json::Obj(o)) => o,
            _ => return s.reason("file", "DAMAGED"),
        };
        s.record = record;
        let rec = Json::Obj(s.record.clone());
        if !matches!(rec.get("version"), Some(Json::Int(v)) if v == VERSION) {
            s = s.reason("version", "UNSUPPORTED_VERSION");
        }
        for (i, key) in KEYS.iter().enumerate() {
            match rec.get(key) {
                None if OPTIONAL.contains(key) => {}
                None => s = s.reason(key, "MISSING"),
                Some(v) if !valid(key, v) => s = s.reason(key, "INVALID_VALUE"),
                Some(v) => s.values[i].1 = v.clone(),
            }
        }
        s.bind();
        s
    }

    fn reason(mut self, key: &str, code: &str) -> Self {
        self.reasons.retain(|(k, _)| k != key);
        self.reasons.push((key.into(), code.into()));
        self
    }

    fn value(&self, key: &str) -> &Json {
        &self.values.iter().find(|(k, _)| k == key).map(|(_, v)| v).unwrap_or(&Json::Null)
    }

    fn bind(&mut self) {
        let cal = self.value("calibration");
        if !matches!(cal, Json::Null) && cal.get("device") != Some(self.value("device")) {
            self.values[1].1 = Json::Null;
            let rest = std::mem::take(self);
            *self = rest.reason("calibration", "DEVICE_MISMATCH");
        }
    }

    /// `changes` is the parsed request value; anything but an object with valid known keys is
    /// `INVALID_VALUE` and never writes.
    pub fn save(&mut self, changes: &Json) -> SaveCode {
        let Json::Obj(ch) = changes else { return SaveCode::InvalidValue };
        if ch.iter().any(|(k, v)| !KEYS.contains(&k.as_str()) || !valid(k, v)) {
            return SaveCode::InvalidValue;
        }
        if self.reasons.iter().any(|(_, r)| r != "DEVICE_MISMATCH") {
            return SaveCode::SourcePreserved;
        }
        let mut record = self.record.clone();
        for (k, v) in ch {
            record.retain(|(rk, _)| rk != k);
            record.push((k.clone(), v.clone()));
        }
        if commit(&self.path, &json::dump(&Json::Obj(record.clone()))).is_err() {
            return SaveCode::WriteFailed;
        }
        let path = std::mem::take(&mut self.path);
        *self = SettingsStore {
            path,
            values: KEYS
                .iter()
                .map(|k| {
                    let v = record.iter().find(|(rk, _)| rk == k).map_or_else(|| default(k), |(_, v)| v.clone());
                    (k.to_string(), v)
                })
                .collect(),
            reasons: Vec::new(),
            record,
        };
        self.bind();
        SaveCode::Ok
    }

    pub fn values_json(&self) -> Json {
        Json::Obj(self.values.clone())
    }

    pub fn reasons_json(&self) -> Json {
        Json::Obj(self.reasons.iter().map(|(k, v)| (k.clone(), Json::Str(v.clone()))).collect())
    }
}

impl Default for SettingsStore {
    fn default() -> Self {
        SettingsStore { path: PathBuf::new(), values: Vec::new(), reasons: Vec::new(), record: Vec::new() }
    }
}

/// Atomic commit: write `<path>.tmp`, fsync, rename over the target, fsync the directory.
pub fn commit(path: &Path, text: &str) -> std::io::Result<()> {
    if let Some(dir) = path.parent().filter(|d| !d.as_os_str().is_empty()) {
        fs::create_dir_all(dir)?;
    }
    let mut tmp = path.as_os_str().to_owned();
    tmp.push(".tmp");
    let tmp = PathBuf::from(tmp);
    let result = (|| {
        let mut f = File::create(&tmp)?;
        f.write_all(text.as_bytes())?;
        f.flush()?;
        f.sync_all()?;
        drop(f);
        fs::rename(&tmp, path)
    })();
    if result.is_err() {
        let _ = fs::remove_file(&tmp);
        return result;
    }
    let dir = path.parent().filter(|d| !d.as_os_str().is_empty()).unwrap_or(Path::new("."));
    if let Ok(d) = File::open(dir) {
        let _ = d.sync_all();
    }
    Ok(())
}

fn state(store: &SettingsStore, code: Option<SaveCode>) -> String {
    let mut o = Vec::new();
    if let Some(c) = code {
        o.push(("code".to_string(), Json::Str(c.as_str().into())));
    }
    o.push(("values".into(), store.values_json()));
    o.push(("reasons".into(), store.reasons_json()));
    json::dump(&Json::Obj(o))
}

/// One request, one response. `{"op":"load","path":P}` -> `{"values","reasons"}`;
/// `{"op":"save","path":P,"changes":{...}}` -> `{"code","values","reasons"}` (state after the
/// attempt). `Err` is a malformed request.
pub fn run_request(request: &str) -> Result<String, String> {
    let req = json::parse(request).map_err(|e| format!("bad request: {e}"))?;
    let Some(Json::Str(path)) = req.get("path") else {
        return Err("bad request: path must be a string".into());
    };
    let mut store = SettingsStore::load(Path::new(path));
    match req.get("op") {
        Some(Json::Str(op)) if op == "load" => Ok(state(&store, None)),
        Some(Json::Str(op)) if op == "save" => {
            let code = store.save(req.get("changes").unwrap_or(&Json::Null));
            Ok(state(&store, Some(code)))
        }
        _ => Err("bad request: op must be \"load\" or \"save\"".into()),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn scratch(tag: &str) -> PathBuf {
        let d = std::env::temp_dir().join(format!("usn-settings-{tag}-{}", std::process::id()));
        let _ = fs::remove_dir_all(&d);
        fs::create_dir_all(&d).unwrap();
        d
    }

    fn req(op: &str, path: &Path, changes: &str) -> String {
        let p = json::quote(path.to_str().unwrap());
        run_request(&format!(r#"{{"op":"{op}","path":{p},"changes":{changes}}}"#)).unwrap()
    }

    #[test]
    fn defaults_save_roundtrip_and_unknown_keys() {
        let d = scratch("rt");
        let p = d.join("sub").join("settings.json");
        assert_eq!(
            req("load", &p, "null"),
            r#"{"reasons": {}, "values": {"audio.mic_left": 1, "audio.mic_right": 1, "audio.mic_sensitivity": 0, "audio.output_offset_ms": 0, "audio.preview_volume": 30, "audio.song_vocals": 100, "audio.voice_level": 0, "audio.voice_preset": 0, "calibration": null, "device": null, "difficulty": "normal", "general.song_wishes": false, "language": "de", "library.online_genre": null, "library.online_lyrics": null, "library.storage_budget": null, "library.write_song_files": true}}"#
        );
        assert!(req("save", &p, r#"{"language":"en","device":"mic","calibration":{"device":"mic","offset_ms":23}}"#)
            .starts_with(r#"{"code": "OK""#));
        let text = fs::read_to_string(&p).unwrap();
        fs::write(&p, text.replace("\"calibration\"", "\"future\": {\"v\": 3}, \"calibration\"")).unwrap();
        assert!(req("save", &p, r#"{"language":"de"}"#).contains(r#""code": "OK""#));
        assert!(fs::read_to_string(&p).unwrap().contains(r#""future": {"v": 3}"#));
        assert!(req("save", &p, r#"{"device":"other"}"#).contains("DEVICE_MISMATCH"));
    }

    #[test]
    fn damaged_and_newer_files_stay_byte_identical() {
        let d = scratch("dmg");
        let p = d.join("s.json");
        for blob in [&b""[..], b"{", b"\xff", b"[]", br#"{"version": NaN}"#, br#"{"version":2,"device":"m","language":"en","difficulty":7}"#] {
            fs::write(&p, blob).unwrap();
            assert!(req("save", &p, "{}").contains("SOURCE_PRESERVED"));
            assert_eq!(fs::read(&p).unwrap(), blob);
        }
    }

    #[test]
    fn invalid_changes_never_write_and_failed_write_keeps_old_file() {
        let d = scratch("inv");
        let p = d.join("s.json");
        assert!(req("save", &p, "{}").contains(r#""OK""#));
        let before = fs::read(&p).unwrap();
        for bad in [r#"{"device":""}"#, r#"{"language":"fr"}"#, r#"{"calibration":{"device":"m","offset_ms":true}}"#,
                    r#"{"calibration":{"device":"m","offset_ms":1001}}"#, r#"{"other":1}"#, "[]", "null"] {
            assert!(req("save", &p, bad).contains("INVALID_VALUE"), "{bad}");
        }
        assert_eq!(fs::read(&p).unwrap(), before);
        fs::create_dir(d.join("s.json.tmp")).unwrap();
        assert!(req("save", &p, r#"{"language":"en"}"#).contains("WRITE_FAILED"));
        assert_eq!(fs::read(&p).unwrap(), before);
    }

    #[test]
    fn malformed_requests_do_not_panic() {
        for bad in ["", "{", "[]", r#"{"op":"load"}"#, r#"{"op":"x","path":"a"}"#, r#"{"op":3,"path":"a"}"#] {
            assert!(run_request(bad).is_err());
        }
    }
}
