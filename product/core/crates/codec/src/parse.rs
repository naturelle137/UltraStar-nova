// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Classic `.txt` -> song model v0 verdict. Every unsupported or defective construct yields a
//! catalogued reason code (tests/conformance/codec/reason-codes.yaml); nothing is misparsed
//! silently. Behaviour mirrors the tooling reference (tools/src/usn/codec.py).

use crate::json::{float, quote};
use crate::nfc::nfc;
use crate::tables;

const SUPPORTED_MAJOR: u64 = 1;
const MIDI_C4: i64 = 60;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Status {
    Ok,
    Warning,
    Fatal,
}

impl Status {
    pub fn as_str(self) -> &'static str {
        match self {
            Status::Ok => "ok",
            Status::Warning => "warning",
            Status::Fatal => "fatal",
        }
    }
}

fn severity(code: &str) -> Status {
    match code {
        "RC-TXT-HDR-TITLE-MISSING" | "RC-TXT-HDR-GAP-INVALID" | "RC-TXT-HDR-DUPLICATE"
        | "RC-TXT-HDR-VALUE-INVALID" | "RC-TXT-BODY-END-MISSING" | "RC-TXT-NOTE-KIND-UNKNOWN"
        | "RC-TXT-NOTE-OVERLAP" | "RC-TXT-NOTE-ZERO-DURATION" => Status::Warning,
        _ => Status::Fatal,
    }
}

#[derive(Debug, Clone)]
pub struct Reason {
    pub code: &'static str,
    pub line: Option<usize>,
    pub message: String,
}

/// Parse verdict; `model_json` is the song model v0 as JSON, `None` iff status is fatal.
#[derive(Debug)]
pub struct Report {
    pub reasons: Vec<Reason>,
    pub model_json: Option<String>,
}

impl Report {
    pub fn status(&self) -> Status {
        let mut s = Status::Ok;
        for r in &self.reasons {
            match severity(r.code) {
                Status::Fatal => return Status::Fatal,
                _ => s = Status::Warning,
            }
        }
        s
    }

    /// The one-line JSON object printed by `usn-codec parse`.
    pub fn to_json(&self) -> String {
        let reasons: Vec<String> = self
            .reasons
            .iter()
            .map(|r| {
                format!(
                    "{{\"code\":{},\"severity\":{},\"line\":{},\"message\":{}}}",
                    quote(r.code),
                    quote(severity(r.code).as_str()),
                    r.line.map_or("null".to_string(), |l| l.to_string()),
                    quote(&r.message)
                )
            })
            .collect();
        let model = match (&self.model_json, self.status()) {
            (Some(m), s) if s != Status::Fatal => m.as_str(),
            _ => "null",
        };
        format!(
            "{{\"status\":{},\"reasons\":[{}],\"model\":{}}}",
            quote(self.status().as_str()),
            reasons.join(","),
            model
        )
    }
}

struct Res(Vec<Reason>);

impl Res {
    fn add(&mut self, code: &'static str, line: Option<usize>, message: impl Into<String>) {
        self.0.push(Reason { code, line, message: message.into() });
    }
    fn fatal(&self) -> bool {
        self.0.iter().any(|r| severity(r.code) == Status::Fatal)
    }
}

// --- text helpers (Python str semantics) ------------------------------------------------

fn is_py_space(c: char) -> bool {
    c.is_whitespace() || ('\u{1c}'..='\u{1f}').contains(&c)
}

fn py_strip(s: &str) -> &str {
    s.trim_matches(is_py_space)
}

fn number(s: &str) -> Option<f64> {
    let t = py_strip(s).replace(',', ".");
    let ok = !t.is_empty()
        && t.bytes().all(|b| b.is_ascii_digit() || matches!(b, b'+' | b'-' | b'.' | b'e' | b'E'));
    let v: f64 = if ok { t.parse().ok()? } else { return None };
    v.is_finite().then_some(v)
}

fn int(s: &str) -> Option<i64> {
    py_strip(s).parse().ok()
}

// --- decoding ---------------------------------------------------------------------------

#[derive(Clone, Copy)]
enum Enc {
    Utf8,
    Table(&'static [u16; 128]),
    Latin1,
}

fn encoding_by_tag(tag: &str) -> Option<(Enc, &'static str)> {
    Some(match tag.to_uppercase().as_str() {
        "UTF8" | "UTF-8" => (Enc::Utf8, "utf-8"),
        "CP1252" => (Enc::Table(&tables::CP1252), "cp1252"),
        "CP1250" => (Enc::Table(&tables::CP1250), "cp1250"),
        "CP1251" => (Enc::Table(&tables::CP1251), "cp1251"),
        "LATIN1" | "ISO-8859-1" => (Enc::Latin1, "latin-1"),
        "ISO-8859-2" => (Enc::Table(&tables::ISO_8859_2), "iso-8859-2"),
        "ISO-8859-15" => (Enc::Table(&tables::ISO_8859_15), "iso-8859-15"),
        _ => return None,
    })
}

fn decode_with(data: &[u8], enc: Enc) -> Result<String, usize> {
    match enc {
        Enc::Utf8 => std::str::from_utf8(data).map(str::to_string).map_err(|e| e.valid_up_to()),
        Enc::Latin1 => Ok(data.iter().map(|&b| b as char).collect()),
        Enc::Table(t) => {
            let mut s = String::with_capacity(data.len());
            for (i, &b) in data.iter().enumerate() {
                if b < 0x80 {
                    s.push(b as char);
                } else {
                    match t[usize::from(b) - 0x80] {
                        0xFFFF => return Err(i),
                        u => s.push(char::from_u32(u32::from(u)).ok_or(i)?),
                    }
                }
            }
            Ok(s)
        }
    }
}

/// Python `str.splitlines()` line terminators that occur in a latin-1 view.
fn latin1_lines(data: &[u8]) -> Vec<String> {
    let mut lines = Vec::new();
    let mut cur = String::new();
    let mut i = 0;
    while i < data.len() {
        let b = data[i];
        match b {
            b'\n' | 0x0b | 0x0c | 0x1c | 0x1d | 0x1e | 0x85 => lines.push(std::mem::take(&mut cur)),
            b'\r' => {
                if data.get(i + 1) == Some(&b'\n') {
                    i += 1;
                }
                lines.push(std::mem::take(&mut cur));
            }
            _ => cur.push(b as char),
        }
        i += 1;
    }
    if !cur.is_empty() {
        lines.push(cur);
    }
    lines
}

fn major_of(version: &str) -> Option<u64> {
    let digits: String = version.chars().take_while(char::is_ascii_digit).collect();
    if digits.is_empty() || !version[digits.len()..].starts_with('.') {
        return None;
    }
    Some(digits.parse().unwrap_or(u64::MAX))
}

fn decode(data: &[u8], res: &mut Res) -> Option<(String, &'static str)> {
    let (data, bom) = match data.strip_prefix(b"\xef\xbb\xbf") {
        Some(rest) => (rest, true),
        None => (data, false),
    };
    let mut tags: Vec<(String, String)> = Vec::new();
    for ln in latin1_lines(data) {
        let Some(rest) = ln.strip_prefix('#') else { break };
        let (k, v) = rest.split_once(':').unwrap_or((rest, ""));
        let k = py_strip(k).to_uppercase();
        if !tags.iter().any(|(ek, _)| *ek == k) {
            tags.push((k, py_strip(v).to_string()));
        }
    }
    let tag = |k: &str| tags.iter().find(|(ek, _)| ek == k).map(|(_, v)| v.as_str());
    let modern = tag("VERSION").and_then(major_of).is_some_and(|m| m >= 1);
    let (enc, label) = if bom || modern {
        (Enc::Utf8, "utf-8")
    } else if let Some(t) = tag("ENCODING") {
        match encoding_by_tag(t) {
            Some(e) => e,
            None => {
                res.add("RC-TXT-ENC-UNSUPPORTED", None, format!("#ENCODING:{t}"));
                return None;
            }
        }
    } else {
        match decode_with(data, Enc::Utf8) {
            Ok(s) => return Some((s, "utf-8")),
            Err(_) => (Enc::Table(&tables::CP1252), "cp1252"), // strict, only after UTF-8 failed
        }
    };
    match decode_with(data, enc) {
        Ok(s) => Some((s, label)),
        Err(at) => {
            let code = if label == "utf-8" { "RC-TXT-ENC-INVALID-UTF8" } else { "RC-TXT-ENC-UNSUPPORTED" };
            res.add(code, None, format!("bytes not decodable as {label} at offset {at}"));
            None
        }
    }
}

// --- body -------------------------------------------------------------------------------

struct Note {
    line_no: usize,
    start: i64,
    duration: i64,
    pitch: i64,
    kind: &'static str,
    text: String,
    row: usize,
}

fn note_kind(head: &str) -> Option<&'static str> {
    Some(match head {
        ":" => "normal",
        "*" => "golden",
        "F" => "freestyle",
        "R" => "rap",
        "G" => "rap-golden",
        _ => return None,
    })
}

/// `P<digits>` -> voice id with canonical number (leading zeros dropped).
fn voice_id(head: &str) -> Option<String> {
    let d = head.strip_prefix('P')?;
    if d.is_empty() || !d.bytes().all(|b| b.is_ascii_digit()) {
        return None;
    }
    let t = d.trim_start_matches('0');
    Some(format!("P{}", if t.is_empty() { "0" } else { t }))
}

type Voice = (String, Vec<Note>);

fn parse_body(rows: &[(usize, &str)], relative: bool, res: &mut Res) -> (Vec<Voice>, bool) {
    let mut voices: Vec<Voice> = vec![("P1".into(), Vec::new())];
    let (mut offset, mut row, mut end_seen) = (0i64, 0usize, false);
    for &(no, raw) in rows {
        let line = raw.trim_matches('\r');
        let tok: Vec<&str> = line.split(' ').collect();
        let head = tok[0];
        if head == "E" {
            end_seen = true;
            break;
        }
        let bad = |res: &mut Res, msg: String| res.add("RC-TXT-NOTE-MALFORMED", Some(no), msg);
        if let (Some(id), 1) = (voice_id(head), tok.len()) {
            // a repeated header continues that voice (one entry per id)
            let known = voices.iter().position(|(v, _)| *v == id).map(|i| voices.remove(i));
            voices.push(known.unwrap_or((id, Vec::new())));
            offset = 0;
            row = 0;
            if voices.len() == 2 && voices[0].1.is_empty() {
                voices.remove(0); // implicit P1 never used
            }
        } else if head == "-" {
            let nums: Vec<Option<i64>> = tok[1..].iter().filter(|t| !t.is_empty()).map(|t| int(t)).collect();
            if nums.is_empty() || nums.iter().any(Option::is_none) || nums.len() > 2 || (relative && nums.len() != 2) {
                bad(res, "line break needs 1 beat (2 in relative mode)".into());
            } else {
                if relative {
                    offset = offset.saturating_add(nums[1].unwrap_or(0));
                }
                row += 1;
            }
        } else if head == "B" {
            res.add("RC-TXT-BPM-CHANGE-UNSUPPORTED", Some(no), "variable BPM");
        } else {
            let parts: Vec<&str> = line.splitn(5, ' ').collect();
            let nums: Vec<Option<i64>> = parts.iter().skip(1).take(3).map(|p| int(p)).collect();
            if parts.len() < 4 || nums.iter().any(Option::is_none) || head.is_empty() {
                let shown: String = line.chars().take(40).collect();
                bad(res, format!("expected '<kind> <start> <duration> <pitch> <text>': {shown:?}"));
                continue;
            }
            let (start, duration, pitch) = (nums[0].unwrap_or(0), nums[1].unwrap_or(0), nums[2].unwrap_or(0));
            let Some(kind) = note_kind(head) else {
                res.add("RC-TXT-NOTE-KIND-UNKNOWN", Some(no), format!("kind {head:?} skipped"));
                continue;
            };
            if duration < 0 {
                bad(res, "negative duration".into());
                continue;
            }
            let text = parts.get(4).copied().unwrap_or("").to_string();
            let start = if relative { start.saturating_add(offset) } else { start };
            if let Some(v) = voices.last_mut() {
                v.1.push(Note { line_no: no, start, duration, pitch, kind, text, row });
            }
        }
    }
    (voices, end_seen)
}

/// Drop zero-duration notes, flag order breaks, truncate overlaps.
fn repair_voice(notes: Vec<Note>, res: &mut Res) -> Vec<Note> {
    let mut out: Vec<Note> = Vec::new();
    for n in notes {
        if n.duration == 0 {
            res.add("RC-TXT-NOTE-ZERO-DURATION", Some(n.line_no), "note dropped");
            continue;
        }
        if let Some(prev) = out.last_mut() {
            if n.start < prev.start {
                res.add("RC-TXT-NOTE-ORDER", Some(n.line_no), "start before previous note");
            } else if n.start < prev.start.saturating_add(prev.duration) {
                res.add("RC-TXT-NOTE-OVERLAP", Some(n.line_no), "previous note truncated");
                prev.duration = n.start - prev.start;
                if prev.duration == 0 {
                    out.pop();
                }
            }
        }
        out.push(n);
    }
    out
}

type Tags = Vec<(String, (usize, String))>;

fn tag<'a>(tags: &'a Tags, key: &str) -> Option<&'a (usize, String)> {
    tags.iter().find(|(k, _)| k == key).map(|(_, v)| v)
}

fn tag_num(tags: &Tags, key: &str, res: &mut Res) -> Option<f64> {
    let (no, raw) = tag(tags, key)?;
    let v = number(raw);
    if v.is_none() {
        res.add("RC-TXT-HDR-VALUE-INVALID", Some(*no), format!("#{key}:{raw}"));
    }
    v
}

fn round_us(v: f64) -> f64 {
    format!("{v:.6}").parse().unwrap_or(v)
}

fn opt_num(v: Option<f64>) -> String {
    v.map_or("null".into(), float)
}

fn opt_str(s: Option<String>) -> String {
    s.map_or("null".into(), |s| quote(&s))
}

pub fn parse(data: &[u8]) -> Report {
    let mut res = Res(Vec::new());
    let model = parse_inner(data, &mut res);
    Report { reasons: res.0, model_json: model }
}

fn parse_inner(data: &[u8], res: &mut Res) -> Option<String> {
    if data.iter().all(|b| matches!(b, b' ' | b'\t' | b'\n' | b'\r' | 0x0b | 0x0c)) {
        res.add("RC-TXT-FILE-EMPTY", None, "no content");
        return None;
    }
    let (text, encoding) = decode(data, res)?;
    let text = text.strip_prefix('\u{feff}').unwrap_or(&text);
    let raw_lines: Vec<&str> = if text.contains('\n') || !text.contains('\r') {
        text.split('\n').collect()
    } else {
        text.split('\r').collect()
    };
    let rows: Vec<(usize, &str)> = raw_lines
        .iter()
        .enumerate()
        .filter(|(_, l)| !l.trim_matches('\r').is_empty())
        .map(|(i, l)| (i + 1, *l))
        .collect();
    let split = rows.iter().position(|(_, l)| !l.starts_with('#')).unwrap_or(rows.len());
    let mut tags: Tags = Vec::new();
    for &(no, ln) in &rows[..split] {
        let body = ln.strip_prefix('#').unwrap_or(ln).trim_matches('\r');
        let Some((k, v)) = body.split_once(':') else { continue };
        let key = py_strip(k).to_uppercase();
        let val = (no, py_strip(v).to_string());
        if let Some(e) = tags.iter_mut().find(|(ek, _)| *ek == key) {
            res.add("RC-TXT-HDR-DUPLICATE", Some(no), format!("#{key} repeated; last wins"));
            e.1 = val;
        } else {
            tags.push((key, val));
        }
    }

    let version = tag(&tags, "VERSION").map(|(_, v)| v.clone());
    if let Some((no, v)) = tag(&tags, "VERSION") {
        if version_major(v) != Some(SUPPORTED_MAJOR) {
            res.add("RC-TXT-VERSION-UNSUPPORTED", Some(*no), v.clone());
        }
    }
    let mut bpm = None;
    match tag(&tags, "BPM") {
        None => res.add("RC-TXT-HDR-BPM-MISSING", None, "#BPM absent"),
        Some((no, raw)) => match number(raw) {
            Some(b) if b > 0.0 => bpm = Some(b),
            _ => res.add("RC-TXT-HDR-BPM-INVALID", Some(*no), raw.clone()),
        },
    }
    let audio = tag(&tags, "AUDIO").or_else(|| tag(&tags, "MP3")).map_or("", |(_, v)| v.as_str());
    if audio.is_empty() {
        res.add("RC-TXT-HDR-AUDIO-MISSING", None, "#AUDIO/#MP3 absent");
    }
    let title = tag(&tags, "TITLE").map_or("", |(_, v)| v.as_str());
    if title.is_empty() {
        res.add("RC-TXT-HDR-TITLE-MISSING", None, "#TITLE absent or empty");
    }
    let mut gap_ms = 0.0;
    if let Some((no, raw)) = tag(&tags, "GAP") {
        match number(raw) {
            Some(g) => gap_ms = g,
            None => res.add("RC-TXT-HDR-GAP-INVALID", Some(*no), raw.clone()),
        }
    }
    let relative = tag(&tags, "RELATIVE")
        .is_some_and(|(_, v)| matches!(v.to_uppercase().as_str(), "YES" | "TRUE" | "1"));
    let start = tag_num(&tags, "START", res);
    let end_ms = tag_num(&tags, "END", res);
    let video_gap = tag_num(&tags, "VIDEOGAP", res);
    let preview = tag_num(&tags, "PREVIEWSTART", res);
    let medley_start = tag_num(&tags, "MEDLEYSTARTBEAT", res);
    let medley_end = tag_num(&tags, "MEDLEYENDBEAT", res);
    let mut year = None;
    if let Some((no, raw)) = tag(&tags, "YEAR") {
        year = int(raw);
        if year.is_none() {
            res.add("RC-TXT-HDR-VALUE-INVALID", Some(*no), "#YEAR");
        }
    }

    let (voices, end_seen) = parse_body(&rows[split..], relative, res);
    let voices: Vec<Voice> = voices.into_iter().map(|(id, n)| (id, repair_voice(n, res))).collect();
    if voices.iter().all(|(_, n)| n.is_empty()) {
        res.add("RC-TXT-BODY-NO-NOTES", None, "no usable notes");
    } else if !end_seen {
        res.add("RC-TXT-BODY-END-MISSING", None, "no 'E' marker");
    }
    let bpm = bpm?;
    if res.fatal() {
        return None;
    }

    let (beat_s, gap_s) = (15.0 / bpm, gap_ms / 1000.0);
    let at = |beat: f64| round_us(gap_s + beat * beat_s);
    let opt = |k: &str| tag(&tags, k).filter(|(_, v)| !v.is_empty()).map(|(_, v)| nfc(v));

    let mut vjson = Vec::new();
    for (vid, notes) in &voices {
        let mut lines: Vec<(usize, Vec<String>)> = Vec::new();
        for n in notes {
            if lines.last().map(|l| l.0) != Some(n.row) {
                lines.push((n.row, Vec::new()));
            }
            let js = format!(
                "{{\"start_s\":{},\"duration_s\":{},\"start_beat\":{},\"duration_beat\":{},\"pitch\":{},\"kind\":{},\"text\":{},\"confidence\":null}}",
                float(at(n.start as f64)),
                float(round_us(n.duration as f64 * beat_s)),
                n.start,
                n.duration,
                MIDI_C4.saturating_add(n.pitch),
                quote(n.kind),
                quote(&nfc(&n.text))
            );
            if let Some(l) = lines.last_mut() {
                l.1.push(js);
            }
        }
        let ljs: Vec<String> = lines.iter().map(|l| format!("{{\"notes\":[{}]}}", l.1.join(","))).collect();
        vjson.push(format!("{{\"id\":{},\"lines\":[{}]}}", quote(vid), ljs.join(",")));
    }
    // 1.1.0 library tags; keys are omitted when absent so older models stay byte-identical
    let tag_list: Vec<String> = tag(&tags, "TAGS")
        .map(|(_, v)| v.split(',').map(|t| nfc(py_strip(t))).filter(|t| !t.is_empty()).collect())
        .unwrap_or_default();
    let meta_extra: String = [("edition", "EDITION"), ("creator", "CREATOR"), ("provided_by", "PROVIDEDBY")]
        .iter()
        .filter_map(|(k, t)| opt(t).map(|v| format!(",\"{k}\":{}", quote(&v))))
        .chain((!tag_list.is_empty()).then(|| {
            format!(",\"tags\":[{}]", tag_list.iter().map(|t| quote(t)).collect::<Vec<_>>().join(","))
        }))
        .collect();
    let vocals = opt("VOCALS").map_or(String::new(), |v| format!(",\"vocals\":{}", quote(&v)));
    let medley = match (medley_start, medley_end) {
        (Some(a), Some(b)) => format!("{{\"start_s\":{},\"end_s\":{}}}", float(at(a)), float(at(b))),
        _ => "null".into(),
    };
    let title_n = nfc(title);
    Some(format!(
        "{{\"schema\":\"usn.song-model/0\",\"metadata\":{{\"title\":{},\"artist\":{},\"language\":{},\"year\":{},\"genre\":{}{}}},\
\"media\":{{\"audio\":{},\"accompaniment\":{}{},\"video\":{},\"cover\":{}}},\
\"timing\":{{\"bpm\":{},\"beat_s\":{},\"gap_s\":{},\"start_s\":{},\"end_s\":{},\"video_gap_s\":{},\"preview_start_s\":{},\"medley\":{}}},\
\"voices\":[{}],\"segments\":[],\
\"provenance\":{{\"origin\":\"classic\",\"stamp\":null,\"source\":{{\"format\":\"ultrastar-txt\",\"format_version\":{},\"encoding\":{}}}}}}}",
        opt_str((!title_n.is_empty()).then_some(title_n)),
        opt_str(opt("ARTIST")),
        opt_str(opt("LANGUAGE")),
        year.map_or("null".into(), |y| y.to_string()),
        opt_str(opt("GENRE")),
        meta_extra,
        quote(&nfc(audio)),
        opt_str(opt("INSTRUMENTAL")),
        vocals,
        opt_str(opt("VIDEO")),
        opt_str(opt("COVER")),
        float(bpm),
        float(beat_s),
        float(gap_s),
        opt_num(start),
        opt_num(end_ms.map(|e| round_us(e / 1000.0))),
        opt_num(video_gap),
        opt_num(preview),
        medley,
        vjson.join(","),
        opt_str(version),
        quote(encoding)
    ))
}

/// Major of `^(\d+)\.\d+(\.\d+)?$`.
fn version_major(v: &str) -> Option<u64> {
    let mut it = v.split('.');
    let digits = |s: &str| !s.is_empty() && s.bytes().all(|b| b.is_ascii_digit());
    let major = it.next().filter(|s| digits(s))?;
    it.next().filter(|s| digits(s))?;
    if let Some(p) = it.next() {
        if !digits(p) {
            return None;
        }
    }
    if it.next().is_some() {
        return None;
    }
    Some(major.parse().unwrap_or(u64::MAX))
}
