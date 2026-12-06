// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Invariants INV-* (schema-v0.json x-usn-invariants). Each check is `Some(holds)` or `None` when
//! the model is too incomplete for it (field missing or of the wrong type): then it is omitted.
//! Evaluation order inside a check follows the reference, so a violation found before the
//! incomplete part still counts.

use usn_codec::json::Json;
use usn_codec::nfc::is_nfc;

const TOLERANCE_S: f64 = 1e-6;
/// Start, duration and next start are each rounded to 1 us by the codec: up to 1.5 us apparent overlap.
const OVERLAP_TOLERANCE_S: f64 = 2e-6;

fn field<'a>(v: &'a Json, k: &str) -> Option<&'a Json> {
    match v {
        Json::Obj(m) => m.iter().rev().find(|(n, _)| n == k).map(|(_, v)| v),
        _ => None,
    }
}

fn items<'a>(v: &'a Json, k: &str) -> Option<&'a [Json]> {
    match field(v, k)? {
        Json::Arr(a) => Some(a),
        _ => None,
    }
}

fn number(v: &Json, k: &str) -> Option<f64> {
    match field(v, k)? {
        Json::Num(n, _) => Some(*n),
        _ => None,
    }
}

/// Visits every note as (voice index, note) in document order; stops when `f` returns `Some`.
fn each_note<T>(model: &Json, mut f: impl FnMut(usize, &Json) -> Option<Option<T>>) -> Option<Option<T>> {
    for (vi, voice) in items(model, "voices")?.iter().enumerate() {
        for line in items(voice, "lines")? {
            for n in items(line, "notes")? {
                if let Some(r) = f(vi, n)? {
                    return Some(Some(r));
                }
            }
        }
    }
    Some(None)
}

/// `Some(true)` when no note makes `bad` return `Some(true)`; `bad` returning `None` = incomplete.
fn all_notes(model: &Json, mut bad: impl FnMut(usize, &Json) -> Option<bool>) -> Option<bool> {
    each_note(model, |vi, n| bad(vi, n).map(|b| b.then_some(()))).map(|r| r.is_none())
}

fn ordered(model: &Json, end_of_prev: bool) -> Option<bool> {
    let mut last: Vec<(usize, f64)> = Vec::new();
    all_notes(model, |vi, n| {
        let start = number(n, "start_s")?;
        let prev = last.iter().find(|(i, _)| *i == vi).map_or(f64::NEG_INFINITY, |p| p.1);
        let bad = start < prev - if end_of_prev { OVERLAP_TOLERANCE_S } else { TOLERANCE_S };
        let mark = if end_of_prev { start + number(n, "duration_s")? } else { start };
        last.retain(|(i, _)| *i != vi);
        last.push((vi, mark));
        Some(bad)
    })
}

fn duration(model: &Json) -> Option<bool> {
    all_notes(model, |_, n| Some(!(number(n, "duration_s")? > 0.0)))
}

fn classic_grid(model: &Json) -> Option<bool> {
    if !matches!(field(field(model, "provenance")?, "origin")?, Json::Str(s) if s == "classic") {
        return Some(true);
    }
    let t = field(model, "timing")?;
    all_notes(model, |_, n| {
        let (sb, db, conf) = (field(n, "start_beat")?, field(n, "duration_beat")?, field(n, "confidence")?);
        if matches!(sb, Json::Null) || matches!(db, Json::Null) || !matches!(conf, Json::Null) {
            return Some(true);
        }
        let beat_s = match field(t, "beat_s")? {
            Json::Null => return Some(true),
            Json::Num(b, _) => *b,
            _ => return None,
        };
        let Json::Num(sb, _) = sb else { return None };
        let off = number(t, "gap_s")? + sb * beat_s - number(n, "start_s")?;
        Some(off.abs() > TOLERANCE_S)
    })
}

/// NFC of metadata and media strings, voice ids and note texts, in reference order.
fn nfc(model: &Json) -> Option<bool> {
    for k in ["metadata", "media"] {
        let Json::Obj(m) = field(model, k)? else { return None };
        for (_, v) in m {
            if matches!(v, Json::Str(s) if !is_nfc(s)) {
                return Some(false);
            }
        }
    }
    for voice in items(model, "voices")? {
        match field(voice, "id")? {
            Json::Str(s) if !is_nfc(s) => return Some(false),
            Json::Str(_) => {}
            _ => return None,
        }
    }
    all_notes(model, |_, n| match field(n, "text")? {
        Json::Str(s) => Some(!is_nfc(s)),
        _ => None,
    })
}

fn voice_ids(model: &Json) -> Option<bool> {
    let mut seen: Vec<&Json> = Vec::new();
    for voice in items(model, "voices")? {
        let id = field(voice, "id")?;
        if matches!(id, Json::Arr(_) | Json::Obj(_)) {
            return None; // unhashable in the reference
        }
        if seen.contains(&id) {
            return Some(false);
        }
        seen.push(id);
    }
    Some(true)
}

/// Ids of violated invariants (reference order).
pub fn violated(model: &Json) -> Vec<&'static str> {
    let checks: [(&'static str, Option<bool>); 6] = [
        ("INV-ORDER", ordered(model, false)),
        ("INV-NO-OVERLAP", ordered(model, true)),
        ("INV-DURATION", duration(model)),
        ("INV-NFC", nfc(model)),
        ("INV-CLASSIC-GRID", classic_grid(model)),
        ("INV-VOICE-IDS", voice_ids(model)),
    ];
    checks.into_iter().filter(|(_, ok)| *ok == Some(false)).map(|(id, _)| id).collect()
}
