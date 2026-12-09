// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Song model v0 (DR-IF01) validation: the JSON schema
//! (tests/conformance/song-model/schema-v0.json) hand-coded, plus its invariants.

use crate::json::Json;
use crate::nfc::is_nfc;

const TOLERANCE_S: f64 = 1e-6;
/// Start, duration and next start are each rounded to 1 us by the parser: up to 1.5 us apparent overlap.
const OVERLAP_TOLERANCE_S: f64 = 2e-6;

pub struct Note {
    pub start_s: f64,
    pub duration_s: f64,
    pub start_beat: Option<i64>,
    pub duration_beat: Option<i64>,
    pub pitch: f64,
    pub pitch_int: bool,
    pub kind: String,
    pub text: String,
    pub has_confidence: bool,
}

pub struct Voice {
    pub id: String,
    pub lines: Vec<Vec<Note>>,
}

pub struct Timing {
    pub bpm: Option<f64>,
    pub beat_s: Option<f64>,
    pub gap_s: f64,
    pub start_s: Option<f64>,
    pub end_s: Option<f64>,
    pub video_gap_s: Option<f64>,
    pub preview_start_s: Option<f64>,
    pub medley: Option<(f64, f64)>,
}

pub struct Model {
    pub title: Option<String>,
    pub artist: Option<String>,
    pub language: Option<String>,
    pub year: Option<i64>,
    pub genre: Option<String>,
    pub edition: Option<String>,
    pub tags: Vec<String>,
    pub creator: Option<String>,
    pub provided_by: Option<String>,
    pub audio: String,
    pub accompaniment: Option<String>,
    pub vocals: Option<String>,
    pub video: Option<String>,
    pub cover: Option<String>,
    pub timing: Timing,
    pub voices: Vec<Voice>,
    pub classic: bool,
}

type R<T> = Result<T, String>;

fn obj<'a>(v: &'a Json, keys: &[&str], at: &str) -> R<&'a Json> {
    obj_opt(v, keys, &[], at)
}

/// `obj` with optional keys: allowed, not required.
fn obj_opt<'a>(v: &'a Json, keys: &[&str], optional: &[&str], at: &str) -> R<&'a Json> {
    let Json::Obj(m) = v else { return Err(format!("{at}: expected object")) };
    if let Some((k, _)) = m.iter().find(|(k, _)| !keys.contains(&k.as_str()) && !optional.contains(&k.as_str())) {
        return Err(format!("{at}: unexpected property {k:?}"));
    }
    if let Some(k) = keys.iter().find(|k| v.get(k).is_none()) {
        return Err(format!("{at}: missing required {k:?}"));
    }
    Ok(v)
}

fn field<'a>(v: &'a Json, k: &str) -> &'a Json {
    v.get(k).unwrap_or(&Json::Null)
}

fn num(v: &Json, at: &str) -> R<f64> {
    match v {
        Json::Num(n, _) => Ok(*n),
        _ => Err(format!("{at}: expected number")),
    }
}

fn opt_num(v: &Json, at: &str) -> R<Option<f64>> {
    if *v == Json::Null { Ok(None) } else { num(v, at).map(Some) }
}

fn opt_int(v: &Json, at: &str) -> R<Option<i64>> {
    match v {
        Json::Null => Ok(None),
        Json::Num(n, true) if n.abs() < 9e15 => Ok(Some(*n as i64)),
        _ => Err(format!("{at}: expected integer or null")),
    }
}

fn opt_str(v: &Json, at: &str) -> R<Option<String>> {
    match v {
        Json::Null => Ok(None),
        Json::Str(s) => Ok(Some(s.clone())),
        _ => Err(format!("{at}: expected string or null")),
    }
}

fn string(v: &Json, at: &str) -> R<String> {
    match v {
        Json::Str(s) => Ok(s.clone()),
        _ => Err(format!("{at}: expected string")),
    }
}

fn arr<'a>(v: &'a Json, at: &str) -> R<&'a [Json]> {
    match v {
        Json::Arr(a) => Ok(a),
        _ => Err(format!("{at}: expected array")),
    }
}

fn note(v: &Json, at: &str) -> R<Note> {
    obj(
        v,
        &["start_s", "duration_s", "start_beat", "duration_beat", "pitch", "kind", "text", "confidence"],
        at,
    )?;
    let duration_s = num(field(v, "duration_s"), at)?;
    let duration_beat = opt_int(field(v, "duration_beat"), at)?;
    let kind = match field(v, "kind") {
        Json::Str(k) if ["normal", "golden", "freestyle", "rap", "rap-golden"].contains(&k.as_str()) => k.clone(),
        _ => return Err(format!("{at}.kind: not an allowed value")),
    };
    let has_confidence = match field(v, "confidence") {
        Json::Null => false,
        Json::Num(c, _) if (0.0..=1.0).contains(c) => true,
        _ => return Err(format!("{at}.confidence: expected null or number in 0..1")),
    };
    if duration_s <= 0.0 || duration_beat.is_some_and(|d| d < 1) {
        return Err(format!("{at}: duration must be positive"));
    }
    let (pitch, pitch_int) = match field(v, "pitch") {
        Json::Num(p, i) => (*p, *i),
        _ => return Err(format!("{at}.pitch: expected number")),
    };
    Ok(Note {
        start_s: num(field(v, "start_s"), at)?,
        duration_s,
        start_beat: opt_int(field(v, "start_beat"), at)?,
        duration_beat,
        pitch,
        pitch_int,
        kind,
        text: string(field(v, "text"), at)?,
        has_confidence,
    })
}

/// Validate `v` against schema v0 and the invariants; Err carries the first violation.
pub fn verify(v: &Json) -> R<Model> {
    obj(v, &["schema", "metadata", "media", "timing", "voices", "segments", "provenance"], "$")?;
    if *field(v, "schema") != Json::Str("usn.song-model/0".into()) {
        return Err("$.schema: must equal usn.song-model/0".into());
    }
    let md = obj_opt(
        field(v, "metadata"),
        &["title", "artist", "language", "year", "genre"],
        &["edition", "tags", "creator", "provided_by"],
        "$.metadata",
    )?;
    let me = obj_opt(field(v, "media"), &["audio", "accompaniment", "video", "cover"], &["vocals"], "$.media")?;
    let tags = match md.get("tags") {
        None => Vec::new(),
        Some(a) => arr(a, "$.metadata.tags")?
            .iter()
            .map(|t| match string(t, "$.metadata.tags[]")? {
                t if t.is_empty() => Err("$.metadata.tags[]: shorter than minLength 1".to_string()),
                t => Ok(t),
            })
            .collect::<R<Vec<_>>>()?,
    };
    let t = obj(
        field(v, "timing"),
        &["bpm", "beat_s", "gap_s", "start_s", "end_s", "video_gap_s", "preview_start_s", "medley"],
        "$.timing",
    )?;
    let positive = |k: &str| -> R<Option<f64>> {
        match opt_num(field(t, k), k)? {
            Some(x) if x <= 0.0 => Err(format!("$.timing.{k}: must be > 0")),
            o => Ok(o),
        }
    };
    let medley = match field(t, "medley") {
        Json::Null => None,
        m => {
            obj(m, &["start_s", "end_s"], "$.timing.medley")?;
            Some((num(field(m, "start_s"), "medley.start_s")?, num(field(m, "end_s"), "medley.end_s")?))
        }
    };
    let timing = Timing {
        bpm: positive("bpm")?,
        beat_s: positive("beat_s")?,
        gap_s: num(field(t, "gap_s"), "$.timing.gap_s")?,
        start_s: opt_num(field(t, "start_s"), "start_s")?,
        end_s: opt_num(field(t, "end_s"), "end_s")?,
        video_gap_s: opt_num(field(t, "video_gap_s"), "video_gap_s")?,
        preview_start_s: opt_num(field(t, "preview_start_s"), "preview_start_s")?,
        medley,
    };
    let audio = string(field(me, "audio"), "$.media.audio")?;
    if audio.is_empty() {
        return Err("$.media.audio: shorter than minLength 1".into());
    }
    let mut voices = Vec::new();
    let vs = arr(field(v, "voices"), "$.voices")?;
    if vs.is_empty() {
        return Err("$.voices: fewer than minItems 1".into());
    }
    for (vi, vv) in vs.iter().enumerate() {
        let at = format!("$.voices[{vi}]");
        obj(vv, &["id", "lines"], &at)?;
        let id = string(field(vv, "id"), &at)?;
        if id.is_empty() {
            return Err(format!("{at}.id: shorter than minLength 1"));
        }
        let mut lines = Vec::new();
        for (li, lv) in arr(field(vv, "lines"), &at)?.iter().enumerate() {
            let lat = format!("{at}.lines[{li}]");
            obj(lv, &["notes"], &lat)?;
            let ns = arr(field(lv, "notes"), &lat)?;
            if ns.is_empty() {
                return Err(format!("{lat}.notes: fewer than minItems 1"));
            }
            lines.push(
                ns.iter().enumerate().map(|(ni, n)| note(n, &format!("{lat}.notes[{ni}]"))).collect::<R<Vec<_>>>()?,
            );
        }
        voices.push(Voice { id, lines });
    }
    for (si, s) in arr(field(v, "segments"), "$.segments")?.iter().enumerate() {
        let at = format!("$.segments[{si}]");
        obj(s, &["start_s", "end_s", "reduction"], &at)?;
        num(field(s, "start_s"), &at)?;
        num(field(s, "end_s"), &at)?;
        if !matches!(field(s, "reduction"), Json::Str(r) if ["no-notes", "contour-only", "no-lyrics"].contains(&r.as_str())) {
            return Err(format!("{at}.reduction: not an allowed value"));
        }
    }
    let p = obj(field(v, "provenance"), &["origin", "stamp", "source"], "$.provenance")?;
    let classic = match field(p, "origin") {
        Json::Str(o) if o == "classic" => true,
        Json::Str(o) if o == "auto" => false,
        _ => return Err("$.provenance.origin: not an allowed value".into()),
    };
    opt_str(field(p, "stamp"), "$.provenance.stamp")?;
    if let src @ Json::Obj(_) = field(p, "source") {
        obj(src, &["format", "format_version", "encoding"], "$.provenance.source")?;
        if *field(src, "format") != Json::Str("ultrastar-txt".into()) {
            return Err("$.provenance.source.format: must equal ultrastar-txt".into());
        }
        opt_str(field(src, "format_version"), "format_version")?;
        string(field(src, "encoding"), "encoding")?;
    } else if *field(p, "source") != Json::Null {
        return Err("$.provenance.source: expected object or null".into());
    }
    let m = Model {
        title: opt_str(field(md, "title"), "title")?,
        artist: opt_str(field(md, "artist"), "artist")?,
        language: opt_str(field(md, "language"), "language")?,
        year: opt_int(field(md, "year"), "year")?,
        genre: opt_str(field(md, "genre"), "genre")?,
        edition: opt_str(field(md, "edition"), "edition")?,
        tags,
        creator: opt_str(field(md, "creator"), "creator")?,
        provided_by: opt_str(field(md, "provided_by"), "provided_by")?,
        audio,
        accompaniment: opt_str(field(me, "accompaniment"), "accompaniment")?,
        vocals: opt_str(field(me, "vocals"), "vocals")?,
        video: opt_str(field(me, "video"), "video")?,
        cover: opt_str(field(me, "cover"), "cover")?,
        timing,
        voices,
        classic,
    };
    invariants(&m)?;
    Ok(m)
}

fn invariants(m: &Model) -> R<()> {
    let mut ids: Vec<&str> = Vec::new();
    for voice in &m.voices {
        if ids.contains(&voice.id.as_str()) {
            return Err("INV-VOICE-IDS".into());
        }
        ids.push(&voice.id);
        let (mut last_start, mut last_end) = (f64::NEG_INFINITY, f64::NEG_INFINITY);
        for n in voice.lines.iter().flatten() {
            if n.start_s < last_start - TOLERANCE_S {
                return Err("INV-ORDER".into());
            }
            if n.start_s < last_end - OVERLAP_TOLERANCE_S {
                return Err("INV-NO-OVERLAP".into());
            }
            last_start = n.start_s;
            last_end = n.start_s + n.duration_s;
            if m.classic {
                let (Some(sb), Some(_), Some(beat_s)) = (n.start_beat, n.duration_beat, m.timing.beat_s) else {
                    return Err("INV-CLASSIC-GRID".into());
                };
                if n.has_confidence || (m.timing.gap_s + sb as f64 * beat_s - n.start_s).abs() > TOLERANCE_S {
                    return Err("INV-CLASSIC-GRID".into());
                }
            }
            if !is_nfc(&n.text) {
                return Err("INV-NFC".into());
            }
        }
        if !is_nfc(&voice.id) {
            return Err("INV-NFC".into());
        }
    }
    let strings = [&m.title, &m.artist, &m.language, &m.genre, &m.accompaniment, &m.video, &m.cover];
    if strings.iter().any(|s| s.as_deref().is_some_and(|s| !is_nfc(s))) || !is_nfc(&m.audio) {
        return Err("INV-NFC".into());
    }
    Ok(())
}
