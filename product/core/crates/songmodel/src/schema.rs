// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Hand-coded checks mirroring tests/conformance/song-model/schema-v0.json (keyword subset it uses).

use usn_codec::json::Json;

type Errs<'a> = &'a mut Vec<String>;


fn num(v: Option<&Json>, w: &str, nullable: bool, e: Errs) -> Option<f64> {
    match v {
        Some(Json::Num(n, _)) => Some(*n),
        Some(Json::Null) if nullable => None,
        Some(_) => {
            e.push(format!("{w}: expected number{}", if nullable { "|null" } else { "" }));
            None
        }
        None => None,
    }
}

fn int(v: Option<&Json>, w: &str, min: Option<f64>, e: Errs) {
    match v {
        Some(Json::Null) | None => {}
        Some(Json::Num(n, true)) => {
            if min.is_some_and(|m| *n < m) {
                e.push(format!("{w}: below minimum"));
            }
        }
        Some(_) => e.push(format!("{w}: expected integer|null")),
    }
}

fn string(v: Option<&Json>, w: &str, nullable: bool, min_len: usize, e: Errs) {
    match v {
        Some(Json::Str(s)) => {
            if s.chars().count() < min_len {
                e.push(format!("{w}: shorter than minLength"));
            }
        }
        Some(Json::Null) if nullable => {}
        Some(_) => e.push(format!("{w}: expected string{}", if nullable { "|null" } else { "" })),
        None => {}
    }
}

fn en(v: Option<&Json>, w: &str, allowed: &[&str], e: Errs) {
    match v {
        Some(Json::Str(s)) if allowed.contains(&s.as_str()) => {}
        Some(_) => e.push(format!("{w}: not in {allowed:?}")),
        None => {}
    }
}

/// Checks object-ness, required and unexpected keys; returns the entries when it is an object.
fn obj<'a>(v: Option<&'a Json>, w: &str, keys: &[&str], e: Errs) -> Option<&'a [(String, Json)]> {
    obj_opt(v, w, keys, &[], e)
}

/// `obj` with optional keys: allowed, not required.
fn obj_opt<'a>(v: Option<&'a Json>, w: &str, keys: &[&str], optional: &[&str], e: Errs) -> Option<&'a [(String, Json)]> {
    match v? {
        Json::Obj(m) => {
            for k in keys {
                if !m.iter().any(|(n, _)| n == k) {
                    e.push(format!("{w}: missing required {k:?}"));
                }
            }
            for (n, _) in m {
                if !keys.contains(&n.as_str()) && !optional.contains(&n.as_str()) {
                    e.push(format!("{w}: unexpected property {n:?}"));
                }
            }
            Some(m)
        }
        _ => {
            e.push(format!("{w}: expected object"));
            None
        }
    }
}

fn get<'a>(m: Option<&'a [(String, Json)]>, k: &str) -> Option<&'a Json> {
    m?.iter().rev().find(|(n, _)| n == k).map(|(_, v)| v)
}

/// Array with minItems; `None` when absent or not an array (error recorded unless absent).
fn arr<'a>(v: Option<&'a Json>, w: &str, min: usize, e: Errs) -> &'a [Json] {
    match v {
        Some(Json::Arr(a)) => {
            if a.len() < min {
                e.push(format!("{w}: fewer than minItems {min}"));
            }
            a
        }
        Some(_) => {
            e.push(format!("{w}: expected array"));
            &[]
        }
        None => &[],
    }
}

fn note(n: &Json, w: &str, e: Errs) {
    let keys = ["start_s", "duration_s", "start_beat", "duration_beat", "pitch", "kind", "text", "confidence"];
    let m = obj(Some(n), w, &keys, e);
    num(get(m, "start_s"), &format!("{w}.start_s"), false, e);
    if let Some(d) = num(get(m, "duration_s"), &format!("{w}.duration_s"), false, e) {
        if d <= 0.0 {
            e.push(format!("{w}.duration_s: <= exclusiveMinimum 0"));
        }
    }
    int(get(m, "start_beat"), &format!("{w}.start_beat"), None, e);
    int(get(m, "duration_beat"), &format!("{w}.duration_beat"), Some(1.0), e);
    num(get(m, "pitch"), &format!("{w}.pitch"), false, e);
    en(get(m, "kind"), &format!("{w}.kind"), &["normal", "golden", "freestyle", "rap", "rap-golden"], e);
    string(get(m, "text"), &format!("{w}.text"), false, 0, e);
    if let Some(c) = num(get(m, "confidence"), &format!("{w}.confidence"), true, e) {
        if !(0.0..=1.0).contains(&c) {
            e.push(format!("{w}.confidence: outside 0..1"));
        }
    }
}

fn voices(v: Option<&Json>, e: Errs) {
    for (i, voice) in arr(v, "$.voices", 1, e).iter().enumerate() {
        let w = format!("$.voices[{i}]");
        let m = obj(Some(voice), &w, &["id", "lines"], e);
        string(get(m, "id"), &format!("{w}.id"), false, 1, e);
        for (j, line) in arr(get(m, "lines"), &format!("{w}.lines"), 0, e).iter().enumerate() {
            let lw = format!("{w}.lines[{j}]");
            let lm = obj(Some(line), &lw, &["notes"], e);
            for (k, n) in arr(get(lm, "notes"), &format!("{lw}.notes"), 1, e).iter().enumerate() {
                note(n, &format!("{lw}.notes[{k}]"), e);
            }
        }
    }
}

fn timing(v: Option<&Json>, e: Errs) {
    let keys = ["bpm", "beat_s", "gap_s", "start_s", "end_s", "video_gap_s", "preview_start_s", "medley"];
    let m = obj(v, "$.timing", &keys, e);
    for k in ["bpm", "beat_s"] {
        let w = format!("$.timing.{k}");
        if let Some(x) = num(get(m, k), &w, true, e) {
            if x <= 0.0 {
                e.push(format!("{w}: <= exclusiveMinimum 0"));
            }
        }
    }
    num(get(m, "gap_s"), "$.timing.gap_s", false, e);
    for k in ["start_s", "end_s", "video_gap_s", "preview_start_s"] {
        num(get(m, k), &format!("$.timing.{k}"), true, e);
    }
    if let Some(md) = get(m, "medley") {
        if !matches!(md, Json::Null) {
            let mm = obj(Some(md), "$.timing.medley", &["start_s", "end_s"], e);
            for k in ["start_s", "end_s"] {
                num(get(mm, k), &format!("$.timing.medley.{k}"), false, e);
            }
        }
    }
}

fn provenance(v: Option<&Json>, e: Errs) {
    let m = obj(v, "$.provenance", &["origin", "stamp", "source"], e);
    en(get(m, "origin"), "$.provenance.origin", &["classic", "auto"], e);
    string(get(m, "stamp"), "$.provenance.stamp", true, 0, e);
    if let Some(s) = get(m, "source") {
        if !matches!(s, Json::Null) {
            let sm = obj(Some(s), "$.provenance.source", &["format", "format_version", "encoding"], e);
            en(get(sm, "format"), "$.provenance.source.format", &["ultrastar-txt"], e);
            string(get(sm, "format_version"), "$.provenance.source.format_version", true, 0, e);
            string(get(sm, "encoding"), "$.provenance.source.encoding", false, 0, e);
        }
    }
}

/// Schema violations (empty = valid).
pub fn validate(model: &Json) -> Vec<String> {
    let mut errs = Vec::new();
    let e = &mut errs;
    let keys = ["schema", "metadata", "media", "timing", "voices", "segments", "provenance"];
    let m = obj(Some(model), "$", &keys, e);
    en(get(m, "schema"), "$.schema", &["usn.song-model/0"], e);
    let required = ["title", "artist", "language", "year", "genre"];
    let optional = ["edition", "tags", "creator", "provided_by"];
    let meta = obj_opt(get(m, "metadata"), "$.metadata", &required, &optional, e);
    for k in ["title", "artist", "language", "genre", "edition", "creator", "provided_by"] {
        string(get(meta, k), &format!("$.metadata.{k}"), true, 0, e);
    }
    for (i, t) in arr(get(meta, "tags"), "$.metadata.tags", 0, e).iter().enumerate() {
        string(Some(t), &format!("$.metadata.tags[{i}]"), false, 1, e);
    }
    int(get(meta, "year"), "$.metadata.year", None, e);
    let media = obj_opt(get(m, "media"), "$.media", &["audio", "accompaniment", "video", "cover"], &["vocals"], e);
    string(get(media, "audio"), "$.media.audio", false, 1, e);
    for k in ["accompaniment", "vocals", "video", "cover"] {
        string(get(media, k), &format!("$.media.{k}"), true, 0, e);
    }
    timing(get(m, "timing"), e);
    voices(get(m, "voices"), e);
    for (i, s) in arr(get(m, "segments"), "$.segments", 0, e).iter().enumerate() {
        let w = format!("$.segments[{i}]");
        let sm = obj(Some(s), &w, &["start_s", "end_s", "reduction"], e);
        num(get(sm, "start_s"), &format!("{w}.start_s"), false, e);
        num(get(sm, "end_s"), &format!("{w}.end_s"), false, e);
        en(get(sm, "reduction"), &format!("{w}.reduction"), &["no-notes", "contour-only", "no-lyrics"], e);
    }
    provenance(get(m, "provenance"), e);
    errs
}
