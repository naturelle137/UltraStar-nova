// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Header and body checks of a classic `.txt` for the library verdict. Yields the same `RC-TXT-*`
//! reason codes as the codec (tests/conformance/codec/reason-codes.yaml) without building a
//! model; deliberately independent of the codec crate (no workspace yet). Mirrors
//! product/core/crates/codec/src/parse.rs.

use crate::legacy;

/// Reason codes with severity `fatal`; every other code is a warning.
const WARNINGS: [&str; 8] = [
    "RC-TXT-HDR-TITLE-MISSING", "RC-TXT-HDR-GAP-INVALID", "RC-TXT-HDR-DUPLICATE",
    "RC-TXT-HDR-VALUE-INVALID", "RC-TXT-BODY-END-MISSING", "RC-TXT-NOTE-KIND-UNKNOWN",
    "RC-TXT-NOTE-OVERLAP", "RC-TXT-NOTE-ZERO-DURATION",
];

pub fn is_fatal(code: &str) -> bool {
    !WARNINGS.contains(&code)
}

/// Library metadata of one `.txt`: what the filters of the song list work on.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Meta {
    pub genre: Vec<String>,
    pub edition: String,
    pub tags: Vec<String>,
    pub language: Vec<String>,
    pub year: Option<i32>,
    /// The chart has two voices (`P1`/`P2`).
    pub duet: bool,
    /// Length of the sung part in whole seconds (GAP plus the end of the last note); `None` when the
    /// header gives no usable BPM or the chart no notes. Read from the chart, never from the audio.
    pub length_s: Option<u32>,
    /// Moods of the song ([`crate::mood`], #865). Not in the file and not in the index: the product
    /// sets them.
    pub mood: Vec<String>,
}

/// `a, b ,,c` -> `[a, b, c]`.
fn items(s: &str) -> Vec<String> {
    s.split(',').map(strip).filter(|t| !t.is_empty()).map(str::to_string).collect()
}

fn meta_of<'a>(tag: impl Fn(&str) -> &'a str) -> Meta {
    Meta {
        genre: items(tag("GENRE")),
        edition: strip(tag("EDITION")).to_string(),
        tags: items(tag("TAGS")),
        language: items(tag("LANGUAGE")),
        year: int(tag("YEAR")).and_then(|y| i32::try_from(y).ok()),
        duet: false,
        length_s: None,
        mood: Vec::new(),
    }
}

/// Verdict inputs read from one `.txt`.
#[derive(Debug, Default)]
pub struct Info {
    pub reasons: Vec<&'static str>,
    /// Decoded header values; empty when the text could not be decoded.
    pub audio: String,
    pub title: String,
    pub artist: String,
    /// `#COVER` as written; empty when absent.
    pub cover: String,
    /// Library metadata of the header (UltraStar 1.1.0): comma lists split and trimmed.
    pub meta: Meta,
    /// Referenced optional files (`#VIDEO`, `#COVER`, `#INSTRUMENTAL`, `#VOCALS`) and `#BACKGROUND`.
    pub optional_refs: Vec<String>,
    pub other_refs: Vec<String>,
}

fn is_py_space(c: char) -> bool {
    c.is_whitespace() || ('\u{1c}'..='\u{1f}').contains(&c)
}

fn strip(s: &str) -> &str {
    s.trim_matches(is_py_space)
}

fn number(s: &str) -> Option<f64> {
    let t = strip(s).replace(',', ".");
    let ok = !t.is_empty()
        && t.bytes().all(|b| b.is_ascii_digit() || matches!(b, b'+' | b'-' | b'.' | b'e' | b'E'));
    let v: f64 = if ok { t.parse().ok()? } else { return None };
    v.is_finite().then_some(v)
}

fn int(s: &str) -> Option<i64> {
    strip(s).parse().ok()
}

#[derive(Clone, Copy)]
enum Enc {
    Utf8,
    Latin1,
    Table(&'static [u16; 128]),
}

fn encoding_by_tag(tag: &str) -> Option<Enc> {
    Some(match tag.to_uppercase().as_str() {
        "UTF8" | "UTF-8" => Enc::Utf8,
        "CP1252" => Enc::Table(&legacy::CP1252),
        "CP1250" => Enc::Table(&legacy::CP1250),
        "CP1251" => Enc::Table(&legacy::CP1251),
        "LATIN1" | "ISO-8859-1" => Enc::Latin1,
        "ISO-8859-2" => Enc::Table(&legacy::ISO_8859_2),
        "ISO-8859-15" => Enc::Table(&legacy::ISO_8859_15),
        _ => return None,
    })
}

fn decode_with(data: &[u8], enc: Enc) -> Option<String> {
    match enc {
        Enc::Utf8 => std::str::from_utf8(data).ok().map(str::to_string),
        Enc::Latin1 => Some(data.iter().map(|&b| b as char).collect()),
        Enc::Table(t) => {
            let mut s = String::with_capacity(data.len());
            for &b in data {
                if b < 0x80 {
                    s.push(b as char);
                } else {
                    match t[usize::from(b) - 0x80] {
                        0xFFFF => return None,
                        u => s.push(char::from_u32(u32::from(u))?),
                    }
                }
            }
            Some(s)
        }
    }
}

/// Lines as Python `str.splitlines()` would see them in a latin-1 view.
fn latin1_lines(data: &[u8]) -> Vec<String> {
    let mut lines = Vec::new();
    let mut cur = String::new();
    let mut i = 0;
    while i < data.len() {
        match data[i] {
            b'\n' | 0x0b | 0x0c | 0x1c | 0x1d | 0x1e | 0x85 => lines.push(std::mem::take(&mut cur)),
            b'\r' => {
                if data.get(i + 1) == Some(&b'\n') {
                    i += 1;
                }
                lines.push(std::mem::take(&mut cur));
            }
            b => cur.push(b as char),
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

fn decode(data: &[u8], reasons: &mut Vec<&'static str>) -> Option<String> {
    let (data, bom) = match data.strip_prefix(b"\xef\xbb\xbf") {
        Some(rest) => (rest, true),
        None => (data, false),
    };
    let mut tags: Vec<(String, String)> = Vec::new();
    for ln in latin1_lines(data) {
        let Some(rest) = ln.strip_prefix('#') else { break };
        let (k, v) = rest.split_once(':').unwrap_or((rest, ""));
        let k = strip(k).to_uppercase();
        if !tags.iter().any(|(ek, _)| *ek == k) {
            tags.push((k, strip(v).to_string()));
        }
    }
    let tag = |k: &str| tags.iter().find(|(ek, _)| ek == k).map(|(_, v)| v.as_str());
    let modern = tag("VERSION").and_then(major_of).is_some_and(|m| m >= 1);
    let (enc, utf8) = if bom || modern {
        (Enc::Utf8, true)
    } else if let Some(t) = tag("ENCODING") {
        match encoding_by_tag(t) {
            Some(e) => (e, matches!(e, Enc::Utf8)),
            None => {
                reasons.push("RC-TXT-ENC-UNSUPPORTED");
                return None;
            }
        }
    } else {
        match decode_with(data, Enc::Utf8) {
            Some(s) => return Some(s),
            None => (Enc::Table(&legacy::CP1252), false), // strict, only after UTF-8 failed
        }
    };
    let text = decode_with(data, enc);
    if text.is_none() {
        reasons.push(if utf8 { "RC-TXT-ENC-INVALID-UTF8" } else { "RC-TXT-ENC-UNSUPPORTED" });
    }
    text
}

struct Note {
    start: i64,
    duration: i64,
}

fn is_note_kind(head: &str) -> bool {
    matches!(head, ":" | "*" | "F" | "R" | "G")
}

fn is_voice(head: &str) -> bool {
    head.strip_prefix('P').is_some_and(|d| !d.is_empty() && d.bytes().all(|b| b.is_ascii_digit()))
}

/// Body rows -> per-voice notes, `E` seen.
fn parse_body(rows: &[&str], relative: bool, reasons: &mut Vec<&'static str>) -> (Vec<Vec<Note>>, bool) {
    let mut voices: Vec<Vec<Note>> = vec![Vec::new()];
    let mut ids: Vec<String> = vec!["P1".into()];
    let (mut offset, mut end_seen) = (0i64, false);
    for raw in rows {
        let line = raw.trim_matches('\r');
        let tok: Vec<&str> = line.split(' ').collect();
        let head = tok[0];
        if head == "E" {
            end_seen = true;
            break;
        }
        if is_voice(head) && tok.len() == 1 {
            // a repeated header continues that voice (as the codec)
            let digits = head[1..].trim_start_matches('0');
            let id = format!("P{}", if digits.is_empty() { "0" } else { digits });
            let known = ids.iter().position(|i| *i == id).map(|i| (ids.remove(i), voices.remove(i)));
            let (id, v) = known.unwrap_or((id, Vec::new()));
            ids.push(id);
            voices.push(v);
            offset = 0;
            if voices.len() == 2 && voices[0].is_empty() {
                voices.remove(0); // implicit P1 never used
                ids.remove(0);
            }
        } else if head == "-" {
            let nums: Vec<Option<i64>> = tok[1..].iter().filter(|t| !t.is_empty()).map(|t| int(t)).collect();
            if nums.is_empty() || nums.iter().any(Option::is_none) || nums.len() > 2 || (relative && nums.len() != 2) {
                reasons.push("RC-TXT-NOTE-MALFORMED");
            } else if relative {
                offset = offset.saturating_add(nums[1].unwrap_or(0));
            }
        } else if head == "B" {
            reasons.push("RC-TXT-BPM-CHANGE-UNSUPPORTED");
        } else {
            let parts: Vec<&str> = line.splitn(5, ' ').collect();
            let nums: Vec<Option<i64>> = parts.iter().skip(1).take(3).map(|p| int(p)).collect();
            if parts.len() < 4 || nums.iter().any(Option::is_none) || head.is_empty() {
                reasons.push("RC-TXT-NOTE-MALFORMED");
                continue;
            }
            if !is_note_kind(head) {
                reasons.push("RC-TXT-NOTE-KIND-UNKNOWN");
                continue;
            }
            let (start, duration) = (nums[0].unwrap_or(0), nums[1].unwrap_or(0));
            if duration < 0 {
                reasons.push("RC-TXT-NOTE-MALFORMED");
                continue;
            }
            let start = if relative { start.saturating_add(offset) } else { start };
            if let Some(v) = voices.last_mut() {
                v.push(Note { start, duration });
            }
        }
    }
    (voices, end_seen)
}

/// Count usable notes; report zero duration, order breaks and overlaps.
fn repair_voice(notes: Vec<Note>, reasons: &mut Vec<&'static str>) -> usize {
    let mut out: Vec<Note> = Vec::new();
    for n in notes {
        if n.duration == 0 {
            reasons.push("RC-TXT-NOTE-ZERO-DURATION");
            continue;
        }
        if let Some(prev) = out.last_mut() {
            if n.start < prev.start {
                reasons.push("RC-TXT-NOTE-ORDER");
            } else if n.start < prev.start.saturating_add(prev.duration) {
                reasons.push("RC-TXT-NOTE-OVERLAP");
                prev.duration = n.start - prev.start;
                if prev.duration == 0 {
                    out.pop();
                }
            }
        }
        out.push(n);
    }
    out.len()
}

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

/// Header references of a text that does not decode: raw bytes read as lossy UTF-8, stopping at
/// the first non-header line (mirrors the reference scanner's raw header).
fn lenient_header(data: &[u8], info: &mut Info) {
    let text = String::from_utf8_lossy(data);
    let text = text.strip_prefix('\u{feff}').unwrap_or(&text).replace('\r', "\n");
    let mut tags: Vec<(String, String)> = Vec::new();
    for line in text.split('\n').filter(|l| !strip(l).is_empty()) {
        let Some(body) = line.strip_prefix('#') else { break };
        if let Some((k, v)) = body.split_once(':') {
            let key = strip(k).to_uppercase();
            tags.retain(|(ek, _)| *ek != key);
            tags.push((key, strip(v).to_string()));
        }
    }
    let tag = |k: &str| tags.iter().find(|(ek, _)| ek == k).map_or("", |(_, v)| v.as_str());
    info.audio = if tag("AUDIO").is_empty() { tag("MP3") } else { tag("AUDIO") }.to_string();
    info.meta = meta_of(tag);
    refs_of(tag, info);
}

fn refs_of<'a>(tag: impl Fn(&str) -> &'a str, info: &mut Info) {
    info.cover = tag("COVER").to_string();
    for k in ["VIDEO", "COVER", "INSTRUMENTAL", "VOCALS"] {
        if !tag(k).is_empty() {
            info.optional_refs.push(tag(k).to_string());
        }
    }
    if !tag("BACKGROUND").is_empty() {
        info.other_refs.push(tag("BACKGROUND").to_string());
    }
}

/// Seconds of the sung part: a file beat lasts 15/BPM s (as in the codec), the sung part starts at GAP ms.
fn length_of(bpm: Option<f64>, gap_ms: Option<f64>, last_beat: Option<i64>) -> Option<u32> {
    let (bpm, last) = (bpm.filter(|b| *b > 0.0)?, last_beat.filter(|b| *b > 0)?);
    let s = gap_ms.unwrap_or(0.0).max(0.0) / 1000.0 + last as f64 * 15.0 / bpm;
    (s.is_finite() && s < f64::from(u32::MAX)).then(|| s.round() as u32)
}

/// Check one `.txt`; never panics on arbitrary bytes.
pub fn check(data: &[u8]) -> Info {
    let mut info = Info::default();
    let mut reasons = Vec::new();
    inspect(data, &mut reasons, &mut info);
    info.reasons = reasons;
    info
}

fn inspect(data: &[u8], reasons: &mut Vec<&'static str>, info: &mut Info) {
    if data.iter().all(|b| matches!(b, b' ' | b'\t' | b'\n' | b'\r' | 0x0b | 0x0c)) {
        reasons.push("RC-TXT-FILE-EMPTY");
        return;
    }
    let Some(text) = decode(data, reasons) else {
        lenient_header(data, info); // undecodable: the references still name the folder's files
        return;
    };
    let text = text.strip_prefix('\u{feff}').unwrap_or(&text);
    let raw_lines: Vec<&str> = if text.contains('\n') || !text.contains('\r') {
        text.split('\n').collect()
    } else {
        text.split('\r').collect()
    };
    let rows: Vec<&str> = raw_lines.into_iter().filter(|l| !l.trim_matches('\r').is_empty()).collect();
    let split = rows.iter().position(|l| !l.starts_with('#')).unwrap_or(rows.len());
    let mut tags: Vec<(String, String)> = Vec::new();
    for ln in &rows[..split] {
        let body = ln.strip_prefix('#').unwrap_or(ln).trim_matches('\r');
        let Some((k, v)) = body.split_once(':') else { continue };
        let key = strip(k).to_uppercase();
        let val = strip(v).to_string();
        if let Some(e) = tags.iter_mut().find(|(ek, _)| *ek == key) {
            reasons.push("RC-TXT-HDR-DUPLICATE");
            e.1 = val;
        } else {
            tags.push((key, val));
        }
    }
    let tag = |k: &str| tags.iter().find(|(ek, _)| ek == k).map(|(_, v)| v.as_str());

    if let Some(v) = tag("VERSION") {
        if version_major(v) != Some(1) {
            reasons.push("RC-TXT-VERSION-UNSUPPORTED");
        }
    }
    match tag("BPM") {
        None => reasons.push("RC-TXT-HDR-BPM-MISSING"),
        Some(raw) => {
            if !number(raw).is_some_and(|b| b > 0.0) {
                reasons.push("RC-TXT-HDR-BPM-INVALID");
            }
        }
    }
    let audio = tag("AUDIO").or_else(|| tag("MP3")).unwrap_or("");
    if audio.is_empty() {
        reasons.push("RC-TXT-HDR-AUDIO-MISSING");
    }
    let title = tag("TITLE").unwrap_or("");
    if title.is_empty() {
        reasons.push("RC-TXT-HDR-TITLE-MISSING");
    }
    if tag("GAP").is_some_and(|raw| number(raw).is_none()) {
        reasons.push("RC-TXT-HDR-GAP-INVALID");
    }
    let relative = tag("RELATIVE").is_some_and(|v| matches!(v.to_uppercase().as_str(), "YES" | "TRUE" | "1"));
    for k in ["START", "END", "VIDEOGAP", "PREVIEWSTART", "MEDLEYSTARTBEAT", "MEDLEYENDBEAT"] {
        if tag(k).is_some_and(|raw| number(raw).is_none()) {
            reasons.push("RC-TXT-HDR-VALUE-INVALID");
        }
    }
    if tag("YEAR").is_some_and(|raw| int(raw).is_none()) {
        reasons.push("RC-TXT-HDR-VALUE-INVALID");
    }

    let (voices, end_seen) = parse_body(&rows[split..], relative, reasons);
    let duet = voices.len() > 1;
    let last_beat = voices.iter().flatten().map(|n| n.start.saturating_add(n.duration)).max();
    let usable: usize = voices.into_iter().map(|n| repair_voice(n, reasons)).sum();
    if usable == 0 {
        reasons.push("RC-TXT-BODY-NO-NOTES");
    } else if !end_seen {
        reasons.push("RC-TXT-BODY-END-MISSING");
    }

    info.audio = audio.to_string();
    info.title = title.to_string();
    info.artist = tag("ARTIST").unwrap_or("").to_string();
    info.meta = meta_of(|k| tag(k).unwrap_or(""));
    info.meta.duet = duet;
    info.meta.length_s = length_of(tag("BPM").and_then(number), tag("GAP").and_then(number), last_beat);
    refs_of(|k| tag(k).unwrap_or(""), info);
}
