// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Manual song corrections and re-import (ML-C15, SP-A4.3, SP-A4.4; ADR-0020): offset, gap and
//! tempo corrections, re-import of an edited classic export, exact undo. A correction is bound to
//! its song and prepared model (SHA-256 of both byte strings plus the preparation stamp) and is
//! always a manual intervention. Semantics and assumptions: tests/conformance/corrections/README.md
//! and the module docstring of tools/src/usn/corrconf.py. Pure Rust, no Godot dependency (ADR-0028).
//! Errors are the `RC-COR-*` codes without detail.

mod sha256;
pub mod ser;
pub mod session;

use usn_codec::json::{self, Json};
use usn_codec::{parse, Status};

pub type R<T> = Result<T, &'static str>;

const TOLERANCE_S: f64 = 1e-6;

#[derive(Debug, Clone, PartialEq)]
pub struct Identity {
    song: [u8; 32],
    model: [u8; 32],
    stamp: String,
}

/// Counts of an import: notes (pitch/kind), syllables (text), timing (start/duration).
#[derive(Debug, Clone, Copy, PartialEq, Default)]
pub struct Changes {
    pub notes: u32,
    pub syllables: u32,
    pub timing: u32,
}

#[derive(Debug, Clone)]
pub struct Correction {
    identity: Identity,
    pub manual_intervention: bool,
    pub model: Json,
    pub changes: Option<Changes>,
}

// ---- model access -----------------------------------------------------------------------

fn get_mut<'a>(v: &'a mut Json, key: &str) -> Option<&'a mut Json> {
    match v {
        Json::Obj(m) => m.iter_mut().find(|(k, _)| k == key).map(|(_, v)| v),
        _ => None,
    }
}

fn num(v: &Json, key: &str) -> Option<f64> {
    match v.get(key) {
        Some(Json::Num(n, _)) => Some(*n),
        _ => None,
    }
}

fn items<'a>(v: &'a Json, key: &str) -> &'a [Json] {
    match v.get(key) {
        Some(Json::Arr(a)) => a,
        _ => &[],
    }
}

/// Every note in file order as (voice id, note).
pub fn notes(model: &Json) -> Vec<(&str, &Json)> {
    let mut out = Vec::new();
    for voice in items(model, "voices") {
        let id = if let Some(Json::Str(s)) = voice.get("id") { s.as_str() } else { "" };
        for line in items(voice, "lines") {
            out.extend(items(line, "notes").iter().map(|n| (id, n)));
        }
    }
    out
}

fn each_mut(list: Option<&mut Json>, f: &mut dyn FnMut(&mut Json)) {
    if let Some(Json::Arr(a)) = list {
        a.iter_mut().for_each(f);
    }
}

fn set_num(v: &mut Json, key: &str, x: f64) {
    if let Some(slot) = get_mut(v, key) {
        *slot = Json::Num(x, false);
    }
}

// ---- validity ---------------------------------------------------------------------------

fn nonfinite(v: &Json) -> bool {
    match v {
        Json::Num(n, _) => !n.is_finite(),
        Json::Arr(a) => a.iter().any(nonfinite),
        Json::Obj(o) => o.iter().any(|(_, v)| nonfinite(v)),
        _ => false,
    }
}

/// Song-model validity plus the correction rules: finite numbers, no negative note time, no note
/// ending after `timing.end_s` when an end is present.
fn validate(model: &Json) -> R<()> {
    if nonfinite(model) {
        return Err("RC-COR-NONFINITE");
    }
    if !usn_songmodel::check(model).valid {
        return Err("RC-COR-MODEL");
    }
    let end = model.get("timing").and_then(|t| num(t, "end_s"));
    for (_, n) in notes(model) {
        let (start, dur) = (num(n, "start_s").unwrap_or(0.0), num(n, "duration_s").unwrap_or(0.0));
        if start < 0.0 {
            return Err("RC-COR-NEGATIVE-TIME");
        }
        if end.is_some_and(|e| start + dur > e + TOLERANCE_S) {
            return Err("RC-COR-PAST-END");
        }
    }
    Ok(())
}

fn identity(base: &[u8], song: &[u8]) -> R<(Json, Identity)> {
    let model = std::str::from_utf8(base).ok().and_then(|t| json::parse(t).ok()).ok_or("RC-COR-MODEL")?;
    validate(&model)?;
    let stamp = match model.get("provenance").and_then(|p| p.get("stamp")) {
        Some(Json::Str(s)) if !s.is_empty() => s.clone(),
        _ => return Err("RC-COR-STAMP"),
    };
    let id = Identity { song: sha256::sha256(song), model: sha256::sha256(base), stamp };
    Ok((model, id))
}

// ---- operations -------------------------------------------------------------------------

fn adjust(model: &Json, operation: &str, value: Option<&Json>) -> R<Json> {
    let Some(Json::Num(value, _)) = value.filter(|v| matches!(v, Json::Num(n, _) if n.is_finite())) else {
        return Err("RC-COR-VALUE");
    };
    let value = *value;
    let mut out = model.clone();
    let (gap, bpm, beat_s) = {
        let t = model.get("timing");
        (t.and_then(|t| num(t, "gap_s")).unwrap_or(0.0), t.and_then(|t| num(t, "bpm")), t.and_then(|t| num(t, "beat_s")))
    };
    let (delta, scale, new_gap) = match operation {
        "offset" | "gap" => {
            let delta = if operation == "offset" { value } else { value - gap };
            (delta, 1.0, gap + delta)
        }
        "tempo" => {
            let (Some(bpm), Some(beat_s)) = (bpm, beat_s) else { return Err("RC-COR-TEMPO") };
            if value <= 0.0 {
                return Err("RC-COR-TEMPO");
            }
            let scale = 1.0 / value;
            let t = get_mut(&mut out, "timing").ok_or("RC-COR-MODEL")?;
            set_num(t, "bpm", bpm * value);
            set_num(t, "beat_s", beat_s * scale);
            (0.0, scale, gap)
        }
        _ => return Err("RC-COR-OPERATION"),
    };
    let moved = |x: f64| new_gap + (x - new_gap + delta) * scale;
    if let Some(t) = get_mut(&mut out, "timing") {
        set_num(t, "gap_s", new_gap);
    }
    let mut shift = |n: &mut Json| {
        if let (Some(s), Some(d)) = (num(n, "start_s"), num(n, "duration_s")) {
            set_num(n, "start_s", moved(s));
            set_num(n, "duration_s", d * scale);
        }
    };
    each_mut(get_mut(&mut out, "voices"), &mut |voice| {
        each_mut(get_mut(voice, "lines"), &mut |line| each_mut(get_mut(line, "notes"), &mut shift));
    });
    each_mut(get_mut(&mut out, "segments"), &mut |seg| {
        if let (Some(a), Some(b)) = (num(seg, "start_s"), num(seg, "end_s")) {
            set_num(seg, "start_s", moved(a));
            set_num(seg, "end_s", moved(b));
        }
    });
    validate(&out)?;
    Ok(out)
}

/// Classic text of a model; `RC-COR-GRID` without a beat grid, `RC-COR-EXPORT` when the writer fails.
fn export_model(model: &Json) -> R<Vec<u8>> {
    validate(model)?;
    let timing = model.get("timing");
    let (Some(_), Some(beat_s)) = (timing.and_then(|t| num(t, "bpm")), timing.and_then(|t| num(t, "beat_s"))) else {
        return Err("RC-COR-GRID");
    };
    let gap = timing.and_then(|t| num(t, "gap_s")).unwrap_or(0.0);
    let representable = |x: f64| x.is_finite() && x.abs() < 9e15;
    for (_, n) in notes(model) {
        let (s, d) = (num(n, "start_s").unwrap_or(0.0), num(n, "duration_s").unwrap_or(0.0));
        if !representable((s - gap) / beat_s) || !representable(d / beat_s) {
            return Err("RC-COR-EXPORT");
        }
    }
    usn_codec::write(&ser::to_text(model)).map_err(|_| "RC-COR-EXPORT")
}

/// Parse classic text; warnings are rejected rather than silently accepting repairs.
fn imported(data: &[u8]) -> R<Json> {
    let report = parse(data);
    if report.status() != Status::Ok {
        return Err("RC-COR-CODEC");
    }
    let model = report.model_json.as_deref().and_then(|t| json::parse(t).ok()).ok_or("RC-COR-CODEC")?;
    validate(&model)?;
    Ok(model)
}

fn voice_notes(model: &Json) -> Vec<(&str, Vec<&Json>)> {
    let mut out: Vec<(&str, Vec<&Json>)> = Vec::new();
    for (id, n) in notes(model) {
        match out.iter_mut().find(|(v, _)| *v == id) {
            Some((_, list)) => list.push(n),
            None => out.push((id, vec![n])),
        }
    }
    out
}

/// Notes pair by voice and ordinal position; an added or deleted note counts in all categories.
fn changes(before: &Json, after: &Json) -> Changes {
    let (old, new) = (voice_notes(before), voice_notes(after));
    let mut ids: Vec<&str> = old.iter().chain(&new).map(|(id, _)| *id).collect();
    ids.dedup();
    let mut c = Changes::default();
    let find = |side: &Vec<(&str, Vec<&Json>)>, id: &str| -> Vec<Json> {
        side.iter().find(|(v, _)| *v == id).map(|(_, l)| l.iter().map(|n| (*n).clone()).collect()).unwrap_or_default()
    };
    let mut seen: Vec<&str> = Vec::new();
    for id in ids {
        if seen.contains(&id) {
            continue;
        }
        seen.push(id);
        let (a, b) = (find(&old, id), find(&new, id));
        for i in 0..a.len().max(b.len()) {
            match (a.get(i), b.get(i)) {
                (Some(x), Some(y)) => {
                    c.notes += u32::from((x.get("pitch"), x.get("kind")) != (y.get("pitch"), y.get("kind")));
                    c.syllables += u32::from(x.get("text") != y.get("text"));
                    c.timing += u32::from(
                        (num(x, "start_s"), num(x, "duration_s")) != (num(y, "start_s"), num(y, "duration_s")),
                    );
                }
                _ => {
                    c.notes += 1;
                    c.syllables += 1;
                    c.timing += 1;
                }
            }
        }
    }
    c
}

/// Make a correction of the prepared model `base` of `song`. `operation`: `offset` (value =
/// seconds to add), `gap` (value = new gap in seconds), `tempo` (value = BPM factor, times scale
/// around the gap, classic beat positions stay fixed) or `import` (`edited` = edited classic
/// text; voices, BPM and gap are taken from it, everything else is kept).
pub fn create(base: &[u8], song: &[u8], operation: &str, value: Option<&Json>, edited: Option<&[u8]>) -> R<Correction> {
    let (model, identity) = identity(base, song)?;
    let (out, changes) = if operation == "import" {
        let baseline = imported(&export_model(&model)?)?;
        let changed = imported(edited.unwrap_or_default())?;
        let report = changes(&baseline, &changed);
        let mut out = model.clone();
        if let Some(v) = changed.get("voices").cloned().zip(get_mut(&mut out, "voices")) {
            *v.1 = v.0;
        }
        if let Some(t) = get_mut(&mut out, "timing") {
            for key in ["bpm", "beat_s", "gap_s"] {
                if let (Some(new), Some(slot)) = (changed.get("timing").and_then(|c| c.get(key)), get_mut(t, key)) {
                    *slot = new.clone();
                }
            }
        }
        validate(&out)?;
        (out, Some(report))
    } else {
        (adjust(&model, operation, value)?, None)
    };
    Ok(Correction { identity, manual_intervention: true, model: out, changes })
}

/// The corrected model; `RC-COR-IDENTITY` unless the correction belongs to exactly this song, these
/// model bytes and this stamp and is still marked as a manual intervention.
pub fn apply(base: &[u8], song: &[u8], correction: &Correction) -> R<Json> {
    let (_, key) = identity(base, song)?;
    if correction.identity != key || !correction.manual_intervention {
        return Err("RC-COR-IDENTITY");
    }
    validate(&correction.model)?;
    Ok(correction.model.clone())
}

/// Undo: validates like `apply` and returns the original model bytes exactly.
pub fn undo(base: &[u8], song: &[u8], correction: &Correction) -> R<Vec<u8>> {
    apply(base, song, correction).map(|_| base.to_vec())
}

/// Classic text of the base model (the baseline an import compares against).
pub fn export(base: &[u8], song: &[u8]) -> R<Vec<u8>> {
    export_model(&identity(base, song)?.0)
}

/// The identity of `song` and its prepared model `base` as one hex string: SHA-256 over both
/// digests and the preparation stamp. An exported file carries it, so a re-import can tell its own
/// export (a correction of this prepared model) from any other classic file (ADR-0020).
pub fn identity_tag(base: &[u8], song: &[u8]) -> R<String> {
    let (_, id) = identity(base, song)?;
    let mut bytes = id.song.to_vec();
    bytes.extend_from_slice(&id.model);
    bytes.extend_from_slice(id.stamp.as_bytes());
    Ok(sha256::sha256(&bytes).iter().map(|b| format!("{b:02x}")).collect())
}
