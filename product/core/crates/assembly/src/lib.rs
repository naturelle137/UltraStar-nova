// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Strand outputs (`usn.strands/0`, SP-G4.1/SP-G4.2) -> song model v0 -> classic `.txt`
//! (ML-C15, DR-M05 part, DR-IF01, DR-IF02). Behaviour follows the prototype assumptions A-1..A-5
//! of the reference `usn.assemble`; they are referenced, not decided (OQ-14). Assembly never
//! invents a note or syllable; inconsistent input gives fatal reason codes and no model.
//! Pure Rust, std only plus the codec and songmodel crates, no Godot dependency (ADR-0028).

use std::collections::BTreeSet;
use usn_codec::json::{self, Json};
use usn_codec::nfc::nfc;

const SCHEMA: &str = "usn.strands/0";
const STAMP: &str = "usn.assemble/0-prototype";
const LINE_GAP_BEATS: i64 = 3;
const OVERLAP_EPS_S: f64 = 1e-9;
const TOLERANCE_S: f64 = 1e-6;
const KINDS: [&str; 5] = ["normal", "golden", "freestyle", "rap", "rap-golden"];
const META_KEYS: [&str; 5] = ["title", "artist", "language", "year", "genre"];
const TOP_KEYS: [&str; 6] = ["schema", "metadata", "audio", "beat_grid", "notes", "syllables"];

#[derive(Debug, PartialEq)]
pub struct Outcome {
    pub model: Option<String>,
    pub txt: Option<Vec<u8>>,
    /// Sorted unique reason codes.
    pub reasons: Vec<&'static str>,
}

impl Outcome {
    pub fn to_json(&self) -> String {
        let model = self.model.clone().unwrap_or_else(|| "null".into());
        let txt = match &self.txt {
            Some(t) => json::quote(&String::from_utf8_lossy(t)),
            None => "null".into(),
        };
        let reasons: Vec<String> = self.reasons.iter().map(|r| format!("\"{r}\"")).collect();
        format!("{{\"model\":{model},\"txt\":{txt},\"reasons\":[{}]}}", reasons.join(","))
    }
}

pub fn invalid_input() -> Outcome {
    Outcome { model: None, txt: None, reasons: vec!["RC-ASM-INPUT-INVALID"] }
}

pub fn assemble_text(text: &str) -> Outcome {
    match json::parse(text) {
        Ok(data) => assemble(&data),
        Err(_) => invalid_input(),
    }
}

/// Last occurrence wins, like a Python dict built from JSON.
fn get<'a>(o: &'a Json, key: &str) -> Option<&'a Json> {
    match o {
        Json::Obj(v) => v.iter().rev().find(|(k, _)| k == key).map(|(_, v)| v),
        _ => None,
    }
}

fn keys(o: &Json) -> Vec<&str> {
    match o {
        Json::Obj(v) => v.iter().map(|(k, _)| k.as_str()).collect(),
        _ => vec![],
    }
}

fn num(v: Option<&Json>) -> Option<f64> {
    match v {
        Some(Json::Num(x, _)) if x.is_finite() => Some(*x),
        _ => None,
    }
}

/// Python truthiness of a JSON value.
fn falsy(v: &Json) -> bool {
    match v {
        Json::Null => true,
        Json::Bool(b) => !b,
        Json::Num(x, _) => *x == 0.0,
        Json::Str(s) => s.is_empty(),
        Json::Arr(a) => a.is_empty(),
        Json::Obj(o) => o.is_empty(),
    }
}

struct Note {
    i: usize,
    voice: String,
    start: f64,
    end: f64,
    dur: f64,
    json_start: Json,
    json_dur: Json,
    pitch: Json,
    kind: String,
    conf: Option<Json>,
    syl: Option<usize>,
    beat: i64,
    len: i64,
}

struct Syl {
    voice: String,
    start: f64,
    end: f64,
    text: String,
    conf: Option<Json>,
}

type Reasons = BTreeSet<&'static str>;

fn items<'a>(data: &'a Json, key: &str, empty: &'static str, r: &mut Reasons) -> Vec<&'a Json> {
    match get(data, key) {
        None | Some(Json::Null) => {
            r.insert(empty);
            vec![]
        }
        Some(Json::Arr(a)) if a.is_empty() => {
            r.insert(empty);
            vec![]
        }
        Some(Json::Arr(a)) if a.iter().all(|i| matches!(i, Json::Obj(_))) => a.iter().collect(),
        Some(_) => {
            r.insert("RC-ASM-INPUT-INVALID");
            vec![]
        }
    }
}

fn voice(item: &Json) -> Option<String> {
    match get(item, "voice") {
        None => Some("P1".into()),
        Some(Json::Str(s)) if !s.is_empty() => Some(s.clone()),
        _ => None,
    }
}

/// Optional confidence: absent or null is fine, otherwise a number in 0..=1.
fn confidence(item: &Json, r: &mut Reasons) -> Option<Json> {
    match get(item, "confidence") {
        None | Some(Json::Null) => None,
        Some(c) => {
            if !matches!(num(Some(c)), Some(x) if (0.0..=1.0).contains(&x)) {
                r.insert("RC-ASM-CONFIDENCE-INVALID");
            }
            Some(c.clone())
        }
    }
}

fn read_notes(list: &[&Json], r: &mut Reasons) -> Vec<Note> {
    let mut out = Vec::new();
    for (i, n) in list.iter().enumerate() {
        let (start, dur, pitch) =
            (num(get(n, "start_s")), num(get(n, "duration_s")), num(get(n, "pitch")));
        let kind = match get(n, "kind") {
            None => Some("normal"),
            Some(Json::Str(s)) => KINDS.iter().find(|k| **k == s).copied(),
            _ => None,
        };
        let (Some(start), Some(dur), Some(_), Some(voice), Some(kind)) =
            (start, dur, pitch, voice(n), kind)
        else {
            r.insert("RC-ASM-NOTE-INVALID");
            continue;
        };
        if dur <= 0.0 {
            r.insert("RC-ASM-NOTE-INVALID");
            continue;
        }
        let conf = confidence(n, r);
        out.push(Note {
            i,
            voice,
            start,
            end: start + dur,
            dur,
            json_start: get(n, "start_s").cloned().unwrap_or(Json::Null),
            json_dur: get(n, "duration_s").cloned().unwrap_or(Json::Null),
            pitch: get(n, "pitch").cloned().unwrap_or(Json::Null),
            kind: kind.into(),
            conf,
            syl: None,
            beat: 0,
            len: 0,
        });
    }
    out
}

fn read_syllables(list: &[&Json], r: &mut Reasons) -> Vec<Syl> {
    let mut out = Vec::new();
    for s in list {
        let (start, end) = (num(get(s, "start_s")), num(get(s, "end_s")));
        let text = match get(s, "text") {
            Some(Json::Str(t)) => Some(t),
            _ => None,
        };
        let (Some(start), Some(end), Some(text), Some(voice)) = (start, end, text, voice(s)) else {
            r.insert("RC-ASM-SYLLABLE-INVALID");
            continue;
        };
        if end <= start {
            r.insert("RC-ASM-SYLLABLE-INVALID");
            continue;
        }
        let conf = confidence(s, r);
        out.push(Syl { voice, start, end, text: nfc(text), conf });
    }
    out
}

fn overlap(n: &Note, s: &Syl) -> f64 {
    n.end.min(s.end) - n.start.max(s.start)
}

/// A-1: a note belongs to the syllable with the largest overlap (ties: earlier start, then
/// first in input order); every syllable needs exactly one note.
fn align(notes: &mut [Note], syls: &[Syl], r: &mut Reasons) {
    let mut hits = vec![0usize; syls.len()];
    for n in notes.iter_mut() {
        let mut best: Option<(usize, f64, f64)> = None;
        for (j, s) in syls.iter().enumerate() {
            let o = overlap(n, s);
            if s.voice != n.voice || o <= OVERLAP_EPS_S {
                continue;
            }
            let key = (o, -s.start);
            if best.is_none_or(|(_, bo, bs)| key.0 > bo || (key.0 == bo && key.1 > bs)) {
                best = Some((j, key.0, key.1));
            }
        }
        n.syl = best.map(|b| b.0);
        match n.syl {
            None => {
                r.insert("RC-ASM-NOTE-NO-SYLLABLE");
            }
            Some(j) => hits[j] += 1,
        }
    }
    for h in hits {
        match h {
            0 => {
                r.insert("RC-ASM-SYLLABLE-NO-NOTE");
            }
            1 => {}
            _ => {
                r.insert("RC-ASM-SYLLABLE-MULTI-NOTE");
            }
        }
    }
}

/// A-2/A-4: order, overlap checks (seconds and quantised beats), line split at >= 3 beats.
fn voice_lines(mut notes: Vec<Note>, beat_s: f64, gap_s: f64, r: &mut Reasons) -> Vec<Vec<Note>> {
    notes.sort_by(|a, b| a.start.total_cmp(&b.start).then(a.dur.total_cmp(&b.dur)));
    let mut lines: Vec<Vec<Note>> = Vec::new();
    let mut prev: Option<(f64, i64, i64)> = None; // (end, beat, len)
    for mut n in notes {
        n.beat = ((n.start - gap_s) / beat_s).round_ties_even() as i64;
        n.len = ((n.dur / beat_s).round_ties_even() as i64).max(1);
        match prev {
            Some((pend, pbeat, plen)) => {
                if n.start < pend - TOLERANCE_S || n.beat < pbeat.saturating_add(plen) {
                    r.insert("RC-ASM-NOTE-OVERLAP");
                }
                if n.beat.saturating_sub(pbeat.saturating_add(plen)) >= LINE_GAP_BEATS {
                    lines.push(Vec::new());
                }
            }
            None => lines.push(Vec::new()),
        }
        prev = Some((n.end, n.beat, n.len));
        lines.last_mut().expect("line pushed above").push(n);
    }
    lines
}

/// A-3: the minimum of note and syllable confidence.
fn combined(n: &Note, syls: &[Syl]) -> Json {
    let syl = n.syl.and_then(|j| syls[j].conf.as_ref());
    let val = |j: &&Json| num(Some(*j)).unwrap_or(f64::NAN);
    [n.conf.as_ref(), syl]
        .into_iter()
        .flatten()
        .min_by(|a, b| val(a).total_cmp(&val(b)))
        .cloned()
        .unwrap_or(Json::Null)
}

pub fn assemble(data: &Json) -> Outcome {
    let mut r = Reasons::new();
    match run(data, &mut r) {
        Some((model, txt)) if r.is_empty() => Outcome { model: Some(model), txt: Some(txt), reasons: vec![] },
        _ => Outcome { model: None, txt: None, reasons: r.into_iter().collect() },
    }
}

fn run(data: &Json, r: &mut Reasons) -> Option<(String, Vec<u8>)> {
    if !matches!(data, Json::Obj(_)) || get(data, "schema") != Some(&Json::Str(SCHEMA.into())) {
        r.insert("RC-ASM-INPUT-INVALID");
        return None;
    }
    let meta = match get(data, "metadata") {
        Some(m) if !falsy(m) => m.clone(),
        _ => Json::Obj(vec![]),
    };
    let meta_ok = matches!(meta, Json::Obj(_)) && keys(&meta).iter().all(|k| META_KEYS.contains(k));
    if !keys(data).iter().all(|k| TOP_KEYS.contains(k)) || !meta_ok {
        r.insert("RC-ASM-INPUT-INVALID");
    }
    let audio = match get(data, "audio") {
        Some(Json::Str(a)) if !a.is_empty() => Some(nfc(a)),
        _ => {
            r.insert("RC-ASM-AUDIO-MISSING");
            None
        }
    };
    let grid = get(data, "beat_grid");
    let bpm = grid.and_then(|g| num(get(g, "bpm"))).filter(|b| *b > 0.0);
    let gap_s = grid.and_then(|g| num(get(g, "gap_s")));
    let (Some(bpm), Some(gap_s)) = (bpm, gap_s) else {
        r.insert("RC-ASM-GRID-MISSING");
        read_all(data, r);
        return None;
    };
    let (mut notes, syls) = read_all(data, r);
    if !r.is_empty() {
        return None;
    }
    align(&mut notes, &syls, r);
    let beat_s = 15.0 / bpm;
    let mut ids: Vec<String> = notes.iter().map(|n| n.voice.clone()).collect();
    ids.sort();
    ids.dedup();
    let mut voices = Vec::new();
    for id in ids {
        let mine: Vec<Note> =
            notes.iter().filter(|n| n.voice == id).map(|n| clone_note(n)).collect();
        voices.push((id, voice_lines(mine, beat_s, gap_s, r)));
    }
    if !r.is_empty() {
        return None;
    }
    let grid = get(data, "beat_grid")?;
    let model = build(&meta, &audio?, get(grid, "bpm")?, beat_s, get(grid, "gap_s")?, &voices, &syls);
    let text = write(&model);
    let valid = json::parse(&text).map(|m| usn_songmodel::check(&m).valid).unwrap_or(false);
    match usn_codec::write(&text) {
        Ok(txt) if valid => Some((text, txt)),
        _ => {
            r.insert("RC-ASM-MODEL-INVALID");
            None
        }
    }
}

fn read_all(data: &Json, r: &mut Reasons) -> (Vec<Note>, Vec<Syl>) {
    let n = items(data, "notes", "RC-ASM-NO-NOTES", r);
    let notes = read_notes(&n, r);
    let s = items(data, "syllables", "RC-ASM-NO-SYLLABLES", r);
    (notes, read_syllables(&s, r))
}

fn clone_note(n: &Note) -> Note {
    Note {
        i: n.i,
        voice: n.voice.clone(),
        start: n.start,
        end: n.end,
        dur: n.dur,
        json_start: n.json_start.clone(),
        json_dur: n.json_dur.clone(),
        pitch: n.pitch.clone(),
        kind: n.kind.clone(),
        conf: n.conf.clone(),
        syl: n.syl,
        beat: 0,
        len: 0,
    }
}

fn s(k: &str, v: Json) -> (String, Json) {
    (k.to_string(), v)
}

fn text(v: &str) -> Json {
    Json::Str(v.to_string())
}

fn build(
    meta: &Json,
    audio: &str,
    bpm: &Json,
    beat_s: f64,
    gap_s: &Json,
    voices: &[(String, Vec<Vec<Note>>)],
    syls: &[Syl],
) -> Json {
    let metadata = META_KEYS
        .iter()
        .map(|k| {
            let v = match get(meta, k) {
                Some(Json::Str(t)) => Json::Str(nfc(t)),
                Some(v) => v.clone(),
                None => Json::Null,
            };
            s(k, v)
        })
        .collect();
    let voice_json = voices
        .iter()
        .map(|(id, lines)| {
            let lines = lines
                .iter()
                .map(|line| {
                    let notes = line
                        .iter()
                        .map(|n| {
                            let syl = n.syl.map(|j| syls[j].text.as_str()).unwrap_or("");
                            Json::Obj(vec![
                                s("start_s", n.json_start.clone()),
                                s("duration_s", n.json_dur.clone()),
                                s("start_beat", Json::Null),
                                s("duration_beat", Json::Null),
                                s("pitch", n.pitch.clone()),
                                s("kind", text(&n.kind)),
                                s("text", text(syl)),
                                s("confidence", combined(n, syls)),
                            ])
                        })
                        .collect();
                    Json::Obj(vec![s("notes", Json::Arr(notes))])
                })
                .collect();
            Json::Obj(vec![s("id", text(id)), s("lines", Json::Arr(lines))])
        })
        .collect();
    let null = || Json::Null;
    Json::Obj(vec![
        s("schema", text("usn.song-model/0")),
        s("metadata", Json::Obj(metadata)),
        s(
            "media",
            Json::Obj(vec![
                s("audio", text(audio)),
                s("accompaniment", null()),
                s("video", null()),
                s("cover", null()),
            ]),
        ),
        s(
            "timing",
            Json::Obj(vec![
                s("bpm", bpm.clone()),
                s("beat_s", Json::Num(beat_s, false)),
                s("gap_s", gap_s.clone()),
                s("start_s", null()),
                s("end_s", null()),
                s("video_gap_s", null()),
                s("preview_start_s", null()),
                s("medley", null()),
            ]),
        ),
        s("voices", Json::Arr(voice_json)),
        s("segments", Json::Arr(vec![])),
        s(
            "provenance",
            Json::Obj(vec![s("origin", text("auto")), s("stamp", text(STAMP)), s("source", null())]),
        ),
    ])
}

/// Compact JSON text of a value (ASCII-only strings, integer-ness kept).
pub fn write(v: &Json) -> String {
    match v {
        Json::Null => "null".into(),
        Json::Bool(b) => b.to_string(),
        Json::Num(x, true) => format!("{x}"),
        Json::Num(x, false) => json::float(*x),
        Json::Str(t) => json::quote(t),
        Json::Arr(a) => format!("[{}]", a.iter().map(write).collect::<Vec<_>>().join(",")),
        Json::Obj(o) => {
            let f: Vec<String> = o.iter().map(|(k, v)| format!("{}:{}", json::quote(k), write(v))).collect();
            format!("{{{}}}", f.join(","))
        }
    }
}
