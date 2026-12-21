// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Line-synced lyrics of a plain audio file that needs no preparation (PFS-53 sources, first
//! two): the synchronised lyrics frame `SYLT` embedded in an MP3's ID3v2 tag, else a sidecar
//! `<audio stem>.lrc` with `[mm:ss.xx]` stamps. The result is only line start times and text: the
//! game sings along with them and never scores them (no notes, no pitch). Pure std; reads at most
//! the tag of the file and one small text file, so it belongs on a worker thread, not the frame loop.

use std::fs;
use std::io::Read;
use std::path::Path;

/// Longest ID3v2 tag read (covers with the tag are skipped over, never decoded).
const TAG_MAX: usize = 32 << 20;
/// Longest `.lrc` read.
const LRC_MAX: u64 = 1 << 20;
/// Lines kept at most and characters per line.
const LINES_MAX: usize = 4000;
const LINE_CHARS: usize = 240;

/// Where the line times come from.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Source {
    /// Embedded `SYLT` frame.
    Tag,
    /// Sidecar `.lrc`.
    Lrc,
    /// LRCLIB `syncedLyrics`, fetched by the worker for the song's identity (#829).
    Online,
}

impl Source {
    pub fn id(self) -> &'static str {
        match self {
            Source::Tag => "tag",
            Source::Lrc => "lrc",
            Source::Online => "online",
        }
    }
}

/// One lyric line and the time it starts.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Line {
    pub start_ms: u64,
    pub text: String,
}

/// Lyric lines with start times, in time order.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Synced {
    pub source: Source,
    pub lines: Vec<Line>,
}

/// The line-synced lyrics of the audio file at `audio`: embedded `SYLT` first, then the sidecar
/// `.lrc`; `None` when neither has line times.
pub fn read(audio: &Path) -> Option<Synced> {
    if let Some(lines) = fs::File::open(audio).ok().and_then(sylt_of) {
        return Some(Synced { source: Source::Tag, lines });
    }
    for ext in ["lrc", "LRC"] {
        let Ok(f) = fs::File::open(audio.with_extension(ext)) else { continue };
        let mut bytes = Vec::new();
        if f.take(LRC_MAX).read_to_end(&mut bytes).is_err() {
            continue;
        }
        let text = String::from_utf8_lossy(bytes.strip_prefix(b"\xEF\xBB\xBF").unwrap_or(&bytes));
        let lines = parse_lrc(&text);
        if !lines.is_empty() {
            return Some(Synced { source: Source::Lrc, lines });
        }
    }
    None
}

fn clean(text: &str) -> String {
    let t: String = text.chars().map(|c| if c.is_control() { ' ' } else { c }).collect();
    let t = t.split_whitespace().collect::<Vec<_>>().join(" ");
    t.chars().take(LINE_CHARS).collect()
}

/// LRC text -> lines with start times in time order. Metadata tags are dropped except `[offset:ms]`
/// (positive: the text comes earlier); several stamps on one line repeat it; word stamps `<..>` are
/// removed; lines without text or without stamps are dropped.
pub fn parse_lrc(text: &str) -> Vec<Line> {
    let mut offset_ms = 0i64;
    let mut out: Vec<Line> = Vec::new();
    for raw in text.lines() {
        let mut rest = raw.trim();
        let mut stamps = Vec::new();
        while let Some(r) = rest.strip_prefix('[') {
            let Some(end) = r.find(']') else { break };
            let tag = &r[..end];
            if let Some(ms) = stamp(tag) {
                stamps.push(ms);
            } else if let Some(v) = tag.strip_prefix("offset:") {
                offset_ms = v.trim().parse().unwrap_or(0);
            } else if !tag.contains(':') {
                break;
            }
            rest = r[end + 1..].trim_start();
        }
        if stamps.is_empty() {
            continue;
        }
        let mut body = String::new();
        let mut in_word_stamp = false;
        for c in rest.chars() {
            match c {
                '<' => in_word_stamp = true,
                '>' if in_word_stamp => in_word_stamp = false,
                _ if !in_word_stamp => body.push(c),
                _ => {}
            }
        }
        let body = clean(&body);
        if body.is_empty() {
            continue;
        }
        for ms in stamps {
            out.push(Line { start_ms: u64::try_from((ms as i64).saturating_sub(offset_ms).max(0)).unwrap_or(0), text: body.clone() });
        }
    }
    out.sort_by_key(|l| l.start_ms);
    out.truncate(LINES_MAX);
    out
}

/// `mm:ss`, `mm:ss.x`, `mm:ss.xx`, `mm:ss.xxx` (or `:` before the fraction) -> milliseconds.
fn stamp(tag: &str) -> Option<u64> {
    let (m, s) = tag.split_once(':')?;
    if m.is_empty() || m.len() > 3 || !m.bytes().all(|b| b.is_ascii_digit()) {
        return None;
    }
    let (sec, frac) = match s.split_once(['.', ':']) {
        Some((a, b)) => (a, b),
        None => (s, ""),
    };
    if sec.is_empty() || sec.len() > 2 || !sec.bytes().all(|b| b.is_ascii_digit()) || frac.len() > 3 || !frac.bytes().all(|b| b.is_ascii_digit()) {
        return None;
    }
    let frac_ms = if frac.is_empty() { 0 } else { frac.parse::<u64>().ok()? * 10u64.pow(3 - frac.len() as u32) };
    Some(m.parse::<u64>().ok()? * 60_000 + sec.parse::<u64>().ok()? * 1000 + frac_ms)
}

fn unsync(b: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity(b.len());
    let mut i = 0;
    while i < b.len() {
        out.push(b[i]);
        i += if b[i] == 0xFF && b.get(i + 1) == Some(&0) { 2 } else { 1 };
    }
    out
}

fn syncsafe(b: &[u8]) -> Option<usize> {
    (b.len() == 4 && b.iter().all(|v| v & 0x80 == 0)).then(|| b.iter().fold(0usize, |a, v| a << 7 | usize::from(*v)))
}

/// Lines of the first usable `SYLT` frame of the ID3v2.3/2.4 tag at the start of `f`.
fn sylt_of(mut f: impl Read) -> Option<Vec<Line>> {
    let mut head = [0u8; 10];
    f.read_exact(&mut head).ok()?;
    if &head[..3] != b"ID3" || !(3..=4).contains(&head[3]) {
        return None;
    }
    let (version, flags) = (head[3], head[5]);
    let size = syncsafe(&head[6..10])?;
    if size > TAG_MAX {
        return None;
    }
    let mut tag = Vec::new();
    f.take(size as u64).read_to_end(&mut tag).ok()?;
    if tag.len() < size {
        return None;
    }
    if flags & 0x80 != 0 && version == 3 {
        tag = unsync(&tag);
    }
    let mut at = 0;
    if flags & 0x40 != 0 {
        // extended header: v2.3 size excludes itself, v2.4 (syncsafe) includes it
        let n = tag.get(..4)?;
        at = if version == 4 { syncsafe(n)? } else { u32::from_be_bytes(n.try_into().ok()?) as usize + 4 };
    }
    while at + 10 <= tag.len() {
        let id = &tag[at..at + 4];
        if id[0] == 0 {
            break; // padding
        }
        let len = if version == 4 { syncsafe(&tag[at + 4..at + 8])? } else { u32::from_be_bytes(tag[at + 4..at + 8].try_into().ok()?) as usize };
        let fl = [tag[at + 8], tag[at + 9]];
        let body = tag.get(at + 10..at + 10 + len)?;
        at += 10 + len;
        if id != b"SYLT" {
            continue;
        }
        // v2.3: compression 0x80 / encryption 0x40 / grouping 0x20 of the second flag byte; v2.4: 0x08, 0x04, 0x40
        let (unusable, grouped, indicator, unsynced) = if version == 4 { (fl[1] & 0x0C != 0, fl[1] & 0x40 != 0, fl[1] & 0x01 != 0, fl[1] & 0x02 != 0) } else { (fl[1] & 0xC0 != 0, fl[1] & 0x20 != 0, false, false) };
        if unusable {
            continue;
        }
        let mut body = body;
        if grouped {
            body = body.get(1..)?;
        }
        if indicator {
            body = body.get(4..)?;
        }
        let owned;
        if unsynced {
            owned = unsync(body);
            body = &owned;
        }
        if let Some(lines) = sylt_lines(body) {
            if !lines.is_empty() {
                return Some(lines);
            }
        }
    }
    None
}

/// Bytes of the text up to its terminator for `enc`, and what follows the terminator.
fn terminated(b: &[u8], enc: u8) -> Option<(&[u8], &[u8])> {
    if enc == 1 || enc == 2 {
        let mut i = 0;
        while i + 1 < b.len() {
            if b[i] == 0 && b[i + 1] == 0 {
                return Some((&b[..i], &b[i + 2..]));
            }
            i += 2;
        }
        None
    } else {
        let i = b.iter().position(|v| *v == 0)?;
        Some((&b[..i], &b[i + 1..]))
    }
}

fn decode(b: &[u8], enc: u8) -> String {
    match enc {
        0 => b.iter().map(|v| char::from(*v)).collect(),
        1 | 2 => {
            let (big, b) = match b {
                [0xFE, 0xFF, r @ ..] => (true, r),
                [0xFF, 0xFE, r @ ..] => (false, r),
                _ => (enc == 2, b),
            };
            let units: Vec<u16> = b.chunks_exact(2).map(|c| if big { u16::from_be_bytes([c[0], c[1]]) } else { u16::from_le_bytes([c[0], c[1]]) }).collect();
            String::from_utf16_lossy(&units)
        }
        _ => String::from_utf8_lossy(b).into_owned(),
    }
}

/// The lines of one `SYLT` frame body with times in milliseconds (timestamp format 2). An entry
/// is a line, or a syllable when the entries carry line breaks: then a line starts after a break.
fn sylt_lines(body: &[u8]) -> Option<Vec<Line>> {
    let (&enc, rest) = body.split_first()?;
    if enc > 3 || rest.len() < 5 {
        return None;
    }
    let (format, content) = (rest[3], rest[4]);
    if format != 2 || content > 1 {
        return None; // MPEG-frame stamps cannot be placed without decoding; other content is no lyrics
    }
    let (_descriptor, mut rest) = terminated(&rest[5..], enc)?;
    let mut entries: Vec<(u64, String)> = Vec::new();
    while !rest.is_empty() {
        let (text, after) = terminated(rest, enc)?;
        let stamp = after.get(..4)?;
        entries.push((u64::from(u32::from_be_bytes(stamp.try_into().ok()?)), decode(text, enc)));
        rest = &after[4..];
    }
    let syllables = entries.iter().any(|(_, t)| t.contains('\n'));
    let mut lines: Vec<Line> = Vec::new();
    if syllables {
        let (mut start, mut text, mut fresh) = (0u64, String::new(), true);
        for (t, s) in entries {
            for (i, part) in s.split('\n').enumerate() {
                if i > 0 {
                    push(&mut lines, start, &text);
                    text.clear();
                    fresh = true;
                }
                if !part.is_empty() {
                    if fresh {
                        start = t;
                        fresh = false;
                    }
                    text.push_str(part);
                }
            }
        }
        push(&mut lines, start, &text);
    } else {
        for (t, s) in entries {
            push(&mut lines, t, &s);
        }
    }
    lines.sort_by_key(|l| l.start_ms);
    lines.truncate(LINES_MAX);
    Some(lines)
}

fn push(lines: &mut Vec<Line>, start_ms: u64, text: &str) {
    let text = clean(text);
    if !text.is_empty() {
        lines.push(Line { start_ms, text });
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn frame(id: &[u8; 4], body: &[u8], v4: bool) -> Vec<u8> {
        let len = body.len();
        let size = if v4 { vec![(len >> 21) as u8 & 0x7F, (len >> 14) as u8 & 0x7F, (len >> 7) as u8 & 0x7F, len as u8 & 0x7F] } else { (len as u32).to_be_bytes().to_vec() };
        [&id[..], &size, &[0, 0], body].concat()
    }

    fn tag(version: u8, frames: &[Vec<u8>]) -> Vec<u8> {
        let body: Vec<u8> = frames.concat();
        let len = body.len() + 20; // padding
        let size = [(len >> 21) as u8 & 0x7F, (len >> 14) as u8 & 0x7F, (len >> 7) as u8 & 0x7F, len as u8 & 0x7F];
        [&b"ID3"[..], &[version, 0, 0], &size, &body, &[0u8; 20], b"\xFF\xFB\x90\x00"].concat()
    }

    fn sylt(enc: u8, entries: &[(&str, u32)]) -> Vec<u8> {
        let mut b = vec![enc];
        b.extend_from_slice(b"eng");
        b.extend_from_slice(&[2, 1]);
        let nul: &[u8] = if enc == 1 || enc == 2 { &[0, 0] } else { &[0] };
        b.extend_from_slice(nul); // empty descriptor
        for (t, ms) in entries {
            match enc {
                1 => {
                    b.extend_from_slice(&[0xFF, 0xFE]);
                    t.encode_utf16().for_each(|u| b.extend_from_slice(&u.to_le_bytes()));
                }
                2 => t.encode_utf16().for_each(|u| b.extend_from_slice(&u.to_be_bytes())),
                _ => b.extend_from_slice(t.as_bytes()),
            }
            b.extend_from_slice(nul);
            b.extend_from_slice(&ms.to_be_bytes());
        }
        b
    }

    #[test]
    fn lrc_stamps_offset_and_word_tags() {
        let lines = parse_lrc("\u{feff}[ar:A]\n[offset:+500]\n[00:12.50]Hello <00:12.80>world\n[01:02.5][00:30]Chorus\n[00:40.00]\nplain\n[bad]x\n");
        assert_eq!(
            lines,
            vec![
                Line { start_ms: 12_000, text: "Hello world".into() },
                Line { start_ms: 29_500, text: "Chorus".into() },
                Line { start_ms: 62_000, text: "Chorus".into() },
            ]
        );
        assert_eq!(parse_lrc("[offset:-1000]\n[00:02]b")[0].start_ms, 3000, "a negative offset delays the text");
        assert!(parse_lrc("just text\nno stamps").is_empty());
        assert_eq!(stamp("00:01:50"), Some(1500));
        assert_eq!(stamp("1:2.345"), Some(62_345));
        assert_eq!(stamp("ti:Song"), None);
    }

    #[test]
    fn sylt_lines_in_all_encodings_and_both_versions() {
        let entries = [("First line", 1000u32), ("Second", 4500), ("Dritte Zeile ä", 9000)];
        for (version, enc) in [(3u8, 0u8), (3, 1), (4, 2), (4, 3)] {
            let t = tag(version, &[frame(b"TIT2", b"\0x", version == 4), frame(b"SYLT", &sylt(enc, &entries), version == 4)]);
            let lines = sylt_of(&t[..]).unwrap_or_else(|| panic!("v2.{version} enc {enc}"));
            assert_eq!(lines.len(), 3, "v2.{version} enc {enc}");
            assert_eq!((lines[1].start_ms, lines[1].text.as_str()), (4500, "Second"));
            if enc != 0 {
                assert_eq!(lines[2].text, "Dritte Zeile ä");
            }
        }
    }

    #[test]
    fn sylt_syllables_with_line_breaks_join_to_lines() {
        let t = tag(3, &[frame(b"SYLT", &sylt(3, &[("Hel", 1000), ("lo ", 1300), ("\nwor", 2000), ("ld", 2200), ("\n", 3000), ("Again", 5000)]), false)]);
        let lines = sylt_of(&t[..]).unwrap();
        assert_eq!(lines, vec![Line { start_ms: 1000, text: "Hello".into() }, Line { start_ms: 2000, text: "world".into() }, Line { start_ms: 5000, text: "Again".into() }]);
    }

    #[test]
    fn unusable_sylt_is_none() {
        // MPEG-frame stamps, not lyrics content, no tag, truncated
        let mut mpeg = sylt(3, &[("a", 1)]);
        mpeg[4] = 1;
        assert!(sylt_of(&tag(3, &[frame(b"SYLT", &mpeg, false)])[..]).is_none());
        let mut other = sylt(3, &[("a", 1)]);
        other[5] = 4;
        assert!(sylt_of(&tag(3, &[frame(b"SYLT", &other, false)])[..]).is_none());
        assert!(sylt_of(&b"RIFF0000WAVE"[..]).is_none());
        let full = tag(3, &[frame(b"SYLT", &sylt(3, &[("a", 1)]), false)]);
        assert!(sylt_of(&full[..15]).is_none());
        assert!(sylt_of(&tag(3, &[frame(b"TIT2", b"\0x", false)])[..]).is_none());
    }

    #[test]
    fn read_prefers_the_tag_then_the_sidecar_and_is_none_without_times() {
        let dir = std::env::temp_dir().join(format!("usn-lyrics-{}", std::process::id()));
        fs::create_dir_all(&dir).unwrap();
        let audio = dir.join("song.mp3");
        fs::write(&audio, b"\xFF\xFB\x90\x00").unwrap();
        assert_eq!(read(&audio), None);
        fs::write(dir.join("song.lrc"), "[00:01.00]from lrc\n").unwrap();
        let s = read(&audio).unwrap();
        assert_eq!((s.source, s.lines.len()), (Source::Lrc, 1));
        fs::write(&audio, tag(3, &[frame(b"SYLT", &sylt(3, &[("from tag", 2000)]), false)])).unwrap();
        let s = read(&audio).unwrap();
        assert_eq!((s.source, s.lines[0].text.as_str()), (Source::Tag, "from tag"));
        fs::remove_dir_all(&dir).unwrap();
    }
}
