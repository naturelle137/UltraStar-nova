// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Headless classic select-sing-result loop over the product crates (ML-C4, DR-N27, KPI-15).
//! Scan the library, select a song by folder id, load it, detect pitch on a take WAV, score
//! it and submit to the highscore store; one lyric-free record. Reference behaviour and reason
//! codes: `usn.loopref` (tools/src/usn/loopref.py). Pure Rust, std only, no Godot dependency
//! (ADR-0028). No clock: the caller supplies the timestamp. Never panics on malformed input.
//!
//! Adapter notes (crate interfaces are joined here, none changed):
//! - pitch frames `{t_s, f0_hz, confidence}` become scoring frames `[t, f0, confidence]`;
//! - a duet is a model with more than one voice; the selected voice alone is scored and enters
//!   the highscore key (`usn.duetloop` A-2: SHA-256 of `["usn.duetloop/0", txt hash, voice]`),
//!   so rankings of two voices never mix; one voice per run (ADR-0015);
//! - the store's known rule versions are the version the scorer reports;
//! - `performance_id` = first 32 hex of SHA-256 over song hash, player, take WAV hash and rule
//!   version (newline-joined), so a repeated run is DUPLICATE.

pub mod sha256;

use std::path::{Path, PathBuf};
use usn_codec::json::{self, float, quote, Json};
use usn_highscores::Store;

pub const SCHEMA: &str = "usn.loopref/0";

/// One pass of the loop.
pub struct Request {
    pub library: PathBuf,
    pub song: String,
    pub take_wav: Option<PathBuf>,
    pub player: String,
    pub timestamp: u64,
    pub highscores: PathBuf,
    pub abort: bool,
    /// Voice to sing (`usn.duetloop`): required for a duet, optional (its only voice) for a solo.
    pub voice: Option<String>,
}

/// Lyric-free outcome: `code` is `OK` or a reason code; `fields` are extra JSON members
/// (key, already encoded value).
pub struct Record {
    pub code: String,
    pub detail: Option<String>,
    fields: Vec<(&'static str, String)>,
}

impl Record {
    pub fn ok(&self) -> bool {
        self.code == "OK"
    }

    /// One JSON object, keys sorted.
    pub fn to_json(&self) -> String {
        let mut m: Vec<(&str, String)> = vec![
            ("schema", quote(SCHEMA)),
            ("ok", self.ok().to_string()),
            ("code", quote(&self.code)),
            ("detail", self.detail.as_deref().map_or("null".into(), quote)),
        ];
        m.extend(self.fields.iter().map(|(k, v)| (*k, v.clone())));
        m.sort_by(|a, b| a.0.cmp(b.0));
        let body: Vec<String> = m.iter().map(|(k, v)| format!("{}:{v}", quote(k))).collect();
        format!("{{{}}}", body.join(","))
    }
}

fn fail(code: &str, detail: impl Into<Option<String>>, fields: &[(&'static str, String)]) -> Record {
    Record { code: code.into(), detail: detail.into(), fields: fields.to_vec() }
}

fn num_of(j: &Json, key: &str) -> Option<f64> {
    match j.get(key) {
        Some(Json::Num(n, _)) => Some(*n),
        _ => None,
    }
}

/// Song text of a folder: the first `.txt` by name (as the library scan picks it).
fn song_txt(dir: &Path) -> Option<PathBuf> {
    let mut names: Vec<String> = std::fs::read_dir(dir)
        .ok()?
        .filter_map(|e| e.ok()?.file_name().into_string().ok())
        .filter(|n| n.len() > 4 && n.get(n.len() - 4..).is_some_and(|e| e.eq_ignore_ascii_case(".txt")))
        .collect();
    names.sort();
    names.first().map(|n| dir.join(n))
}

/// Pitch frames as the scorer's `usn.pitch-track/0` document.
pub fn track_json(frames: &[usn_pitch::Frame]) -> String {
    let rows: Vec<String> = frames
        .iter()
        .map(|f| format!("[{},{},{}]", float(f.t_s), f.f0_hz.map_or("null".into(), float), float(f.confidence)))
        .collect();
    format!("{{\"schema\":\"usn.pitch-track/0\",\"frames\":[{}]}}", rows.join(","))
}

/// Highscore key of a song file: its SHA-256; for one voice of a duet (`usn.duetloop` A-2) the
/// hash of file hash and voice id, so the lists of two voices never mix.
pub fn highscore_key(txt: &[u8], duet_voice: Option<&str>) -> String {
    let hash = sha256::hex(txt);
    match duet_voice {
        Some(v) => sha256::hex(format!("[\"usn.duetloop/0\", \"{hash}\", {}]", quote(v)).as_bytes()),
        None => hash,
    }
}

/// Voice ids of the model and whether the voice has a pitched (normal/golden) note.
fn voices_of(model: &str) -> Vec<(String, bool)> {
    let Ok(j) = json::parse(model) else { return Vec::new() };
    let Some(Json::Arr(vs)) = j.get("voices") else { return Vec::new() };
    let kinds = |v: &Json| -> bool {
        let Some(Json::Arr(lines)) = v.get("lines") else { return false };
        lines.iter().any(|l| match l.get("notes") {
            Some(Json::Arr(ns)) => ns.iter().any(|n| matches!(n.get("kind"), Some(Json::Str(k)) if k == "normal" || k == "golden")),
            _ => false,
        })
    };
    vs.iter()
        .filter_map(|v| match v.get("id") {
            Some(Json::Str(id)) => Some((id.clone(), kinds(v))),
            _ => None,
        })
        .collect()
}

/// Run the loop once. Every code except `OK` leaves the highscore file untouched.
pub fn run(req: &Request) -> Record {
    let entries = match usn_library::scan(&req.library) {
        Ok(e) => e,
        Err(e) => return fail("UNKNOWN_SONG", e, &[]),
    };
    let song = req.song.as_str();
    let Some(entry) = entries.iter().find(|e| e.path == song) else {
        return fail("UNKNOWN_SONG", song.to_string(), &[]);
    };
    let sf = [("song", quote(song))];
    let dir = req.library.join(song);
    let Some(txt) = song_txt(&dir) else { return fail("INVALID_SONG", "NO-TXT".to_string(), &sf) };
    let Ok(bytes) = std::fs::read(&txt) else { return fail("INVALID_SONG", "LIB-FILE-UNREADABLE".to_string(), &sf) };
    let report = usn_codec::parse(&bytes);
    let model = match (&report.model_json, report.status()) {
        (Some(m), s) if s != usn_codec::Status::Fatal => m,
        _ => {
            let codes: Vec<&str> = report.reasons.iter().map(|r| r.code).collect();
            return fail("INVALID_SONG", codes.join(","), &sf);
        }
    };
    let voices = voices_of(model);
    let duet = voices.len() > 1;
    let ids: Vec<String> = voices.iter().map(|(id, _)| quote(id)).collect();
    let vf = |voice: &Option<String>| -> Vec<(&'static str, String)> {
        vec![
            ("song", quote(song)),
            ("duet", duet.to_string()),
            ("voices", format!("[{}]", ids.join(","))),
            ("voice", voice.as_deref().map_or("null".into(), quote)),
        ]
    };
    let chosen = match (&req.voice, voices.first()) {
        (None, _) if duet => return fail("NO_SELECTION", None, &vf(&None)),
        (None, Some((id, _))) => id.clone(),
        (Some(v), _) => v.clone(),
        (None, None) => return fail("INVALID_SONG", "NO-VOICE".to_string(), &sf),
    };
    let Some((_, singable)) = voices.iter().find(|(id, _)| *id == chosen) else {
        return fail("UNKNOWN_VOICE", None, &vf(&req.voice));
    };
    if !singable {
        return fail("VOICE_WITHOUT_NOTES", None, &vf(&Some(chosen)));
    }
    if !entry.valid {
        let audio = entry.reasons.iter().any(|r| r == "LIB-AUDIO-MISSING" || r == "LIB-AUDIO-EMPTY");
        return fail(if audio { "MISSING_AUDIO" } else { "INVALID_SONG" }, entry.reasons.join(","), &sf);
    }
    let song_hash = highscore_key(&bytes, duet.then_some(chosen.as_str()));
    let mut rec = vf(&Some(chosen.clone()));
    rec.extend([("song_hash", quote(&song_hash)), ("player", quote(&req.player))]);

    let mut store = Store::open(&req.highscores, &usn_highscores::KNOWN_RULES.map(String::from));
    if req.abort {
        let code = store.submit(&usn_highscores::json::Json::Null, true);
        return fail(code.name(), None, &rec);
    }
    let wav_bytes = match req.take_wav.as_deref().map(std::fs::read) {
        None => return fail("MISSING_AUDIO", "no take".to_string(), &rec),
        Some(Err(e)) if e.kind() == std::io::ErrorKind::NotFound => {
            return fail("MISSING_AUDIO", "take not found".to_string(), &rec)
        }
        Some(Err(e)) => return fail("INVALID_TAKE", e.to_string(), &rec),
        Some(Ok(b)) => b,
    };
    let frames = match usn_pitch::wav::parse(&wav_bytes).and_then(|w| usn_pitch::analyze(&w.samples, w.sample_rate)) {
        Ok(f) => f,
        Err(e) => return fail("INVALID_TAKE", e, &rec),
    };
    let scored = usn_scoring::load_track(&track_json(&frames))
        .and_then(|t| usn_scoring::score(model, &t, Some(&chosen)))
        .and_then(|s| json::parse(&s));
    let result = match scored {
        Ok(r) => r,
        Err(e) => return fail("SCORE_FAILED", e, &rec),
    };
    let take_sha = sha256::hex(&wav_bytes);
    let rule = match result.get("rules").and_then(|r| r.get("version")) {
        Some(Json::Str(v)) => v.clone(),
        _ => return fail("SCORE_FAILED", "no rule version".to_string(), &rec),
    };
    let int = |k: &str| num_of(&result, k).unwrap_or(0.0) as u64;
    let notes = match result.get("notes") {
        Some(Json::Arr(n)) => n.len(),
        _ => 0,
    };
    let excluded = result.get("excluded").and_then(|e| num_of(e, "notes")).unwrap_or(0.0);
    let share = if notes > 0 { excluded / notes as f64 } else { 0.0 };
    let pid = sha256::hex(format!("{song_hash}\n{}\n{take_sha}\n{rule}", req.player).as_bytes())[..32].to_string();

    rec.extend([
        ("take_wav_sha256", quote(&take_sha)),
        ("rule_version", quote(&rule)),
        (
            "score",
            format!(
                "{{\"total\":{},\"max_total\":{},\"note_points\":{},\"line_bonus\":{}}}",
                int("total"),
                int("max_total"),
                int("note_points"),
                int("line_bonus")
            ),
        ),
        ("scorable", (num_of(&result, "max_weight").unwrap_or(0.0) > 0.0).to_string()),
        ("performance_id", quote(&pid)),
    ]);
    let fields = format!(
        "{{\"performance_id\":{},\"song_hash\":{},\"player\":{},\"score\":{},\"rule_version\":{},\"excluded_share\":{},\"timestamp\":{}}}",
        quote(&pid),
        quote(&song_hash),
        quote(&req.player),
        int("total"),
        quote(&rule),
        float(share),
        req.timestamp
    );
    let sub = match usn_highscores::json::parse(&fields) {
        Ok(f) => store.submit(&f, false),
        Err(e) => return fail("INVALID_FIELD", e, &rec),
    };
    if !sub.ok() {
        return fail(sub.name(), None, &rec);
    }
    let (Some(ranking), Some(best)) = (store.ranking(&song_hash, &rule), store.personal_best(&song_hash, &req.player, &rule))
    else {
        return fail("STORE_DAMAGED", None, &rec);
    };
    let (Some(rank), Some(best)) = (ranking.iter().position(|e| e.performance_id == pid), best) else {
        return fail("STORE_DAMAGED", "entry not found after submit".to_string(), &rec);
    };
    rec.extend([
        ("submit", quote(sub.name())),
        ("rank", (rank + 1).to_string()),
        ("personal_best", best.score.to_string()),
    ]);
    Record { code: "OK".into(), detail: None, fields: rec }
}
