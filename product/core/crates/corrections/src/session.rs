// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! The suite's command contract (tests/conformance/corrections/README.md): one request
//! `{"model","song","ops"}` in, `{"results":[...]}` out. Correction records are kept by alias.

use std::collections::HashMap;
use usn_codec::json::{self, Json};

use crate::ser::to_text;
use crate::{apply, create, export, notes, undo, Correction};

fn obj(items: Vec<(&str, Json)>) -> Json {
    Json::Obj(items.into_iter().map(|(k, v)| (k.to_string(), v)).collect())
}

fn field(v: &Json, key: &str) -> Json {
    v.get(key).cloned().unwrap_or(Json::Null)
}

fn int(n: u32) -> Json {
    Json::Num(f64::from(n), true)
}

/// `{bpm, beat_s, gap_s, notes, beats, segments}` of a corrected model.
fn corrected(model: &Json) -> Json {
    let timing = model.get("timing").cloned().unwrap_or(Json::Null);
    let all = notes(model);
    let note_rows = all.iter().map(|(id, n)| {
        Json::Arr(vec![Json::Str((*id).into()), field(n, "start_s"), field(n, "duration_s"), field(n, "pitch"), field(n, "text")])
    });
    let beat_rows = all
        .iter()
        .map(|(id, n)| Json::Arr(vec![Json::Str((*id).into()), field(n, "start_beat"), field(n, "duration_beat")]));
    let segments = match model.get("segments") {
        Some(Json::Arr(a)) => a.iter().map(|s| Json::Arr(vec![field(s, "start_s"), field(s, "end_s")])).collect(),
        _ => Vec::new(),
    };
    obj(vec![
        ("bpm", field(&timing, "bpm")),
        ("beat_s", field(&timing, "beat_s")),
        ("gap_s", field(&timing, "gap_s")),
        ("notes", Json::Arr(note_rows.collect())),
        ("beats", Json::Arr(beat_rows.collect())),
        ("segments", Json::Arr(segments)),
    ])
}

fn text<'a>(op: &'a Json, key: &str, default: &'a str) -> &'a str {
    match op.get(key) {
        Some(Json::Str(s)) => s,
        _ => default,
    }
}

fn run_op(op: &Json, model: &str, song: &str, records: &mut HashMap<String, Correction>) -> Result<Json, &'static str> {
    let name = text(op, "op", "");
    match name {
        "create" => {
            let edited = op.get("edited").and_then(|e| if let Json::Str(s) = e { Some(s.as_bytes()) } else { None });
            let c = create(model.as_bytes(), song.as_bytes(), text(op, "operation", ""), op.get("value"), edited)?;
            let changes = c.changes.map_or(Json::Null, |c| {
                obj(vec![("notes", int(c.notes)), ("syllables", int(c.syllables)), ("timing", int(c.timing))])
            });
            let out = obj(vec![
                ("manual_intervention", Json::Bool(c.manual_intervention)),
                ("changes", changes),
                ("corrected", corrected(&c.model)),
            ]);
            if let Some(Json::Str(alias)) = op.get("as") {
                records.insert(alias.clone(), c);
            }
            Ok(out)
        }
        "apply" | "undo" => {
            let mut rec = match op.get("correction") {
                Some(Json::Str(alias)) => records.get(alias).cloned().ok_or("RC-COR-IDENTITY")?,
                _ => return Err("RC-COR-IDENTITY"),
            };
            if text(op, "tamper", "") == "manual_intervention" {
                rec.manual_intervention = false;
            }
            let (base, song) = (text(op, "model", model), text(op, "song", song));
            if name == "apply" {
                apply(base.as_bytes(), song.as_bytes(), &rec).map(|m| corrected(&m))
            } else {
                undo(base.as_bytes(), song.as_bytes(), &rec)
                    .map(|b| obj(vec![("model", Json::Str(String::from_utf8_lossy(&b).into_owned()))]))
            }
        }
        "export" => export(model.as_bytes(), song.as_bytes())
            .map(|b| obj(vec![("text", Json::Str(String::from_utf8_lossy(&b).into_owned()))])),
        "base" => Ok(obj(vec![("model", Json::Str(model.into())), ("song", Json::Str(song.into()))])),
        _ => Err("RC-COR-OPERATION"),
    }
}

/// Run a request; `Err` only when the request itself is malformed (no results can be given).
pub fn run(request: &str) -> Result<String, String> {
    let req = json::parse(request)?;
    let (Some(Json::Str(model)), Some(Json::Str(song)), Some(Json::Arr(ops))) =
        (req.get("model"), req.get("song"), req.get("ops"))
    else {
        return Err("request needs model, song (strings) and ops (array)".into());
    };
    let mut records = HashMap::new();
    let results: Vec<Json> = ops
        .iter()
        .map(|op| match run_op(op, model, song, &mut records) {
            Ok(v) => obj(vec![("ok", v)]),
            Err(code) => obj(vec![("error", Json::Str(code.into()))]),
        })
        .collect();
    Ok(to_text(&obj(vec![("results", Json::Arr(results))])))
}
