// SPDX-FileCopyrightText: UltraStar Deluxe developers (names in the COPYRIGHT file of UltraStar Deluxe)
// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: GPL-2.0-or-later
//! Where the audio preview of a song starts and ends (issue #613).
//!
//! Port of UltraStar Deluxe `src/base/USong.pas`: the medley tag checks at the end of
//! `TSong.ReadTXTHeader`, `TSong.FindRefrain` (start beat only) and `TSong.GetPreviewRange`.
//! Source: <https://github.com/UltraStar-Deluxe/USDX/blob/b669b138d8395e254221ab96800baca5c9e78f3f/src/base/USong.pas>
//! (commit b669b138d8395e254221ab96800baca5c9e78f3f, GPL-2.0-or-later).
//!
//! Ported from Pascal and modified, 2026-12, UltraStar nova contributors: reads only the tags and
//! notes these steps need from the `.txt` bytes; `FindRefrain` returns the refrain start beat and
//! leaves the medley end out (the preview does not use it); the chosen rule is returned with the
//! range; a song without `.txt` (a plain audio file) takes the last rule. Modified 2026-12 (#832,
//! UltraStar nova contributors): the series of equal lines `FindRefrain` finds is also used to cut the
//! 30..45 s medley excerpts of the party Medley round (`Header::medley_excerpt`).
//!
//! This program is free software; you can redistribute it and/or modify it under the terms of the
//! GNU General Public License as published by the Free Software Foundation; either version 2 of
//! the License, or (at your option) any later version. This program is distributed in the hope
//! that it will be useful, but WITHOUT ANY WARRANTY; without even the implied warranty of
//! MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public License for
//! more details (LICENSES/GPL-2.0-or-later.txt).

/// Minimum duration of a medley song in seconds (`MEDLEY_MIN_DURATION`).
const MEDLEY_MIN_DURATION: f64 = 40.0;
/// Minimum allowed BPM (of the quadrupled value) to avoid a division by zero (`MIN_BPM`).
const MIN_BPM: f64 = 1.0;

/// Which rule chose the start.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Rule {
    /// `#PREVIEWSTART`.
    PreviewStart,
    /// Time of `#MEDLEYSTARTBEAT`.
    MedleyStart,
    /// Calculated refrain start (`FindRefrain`).
    Refrain,
    /// A quarter into the song (60 s when that is more than 120 s).
    Quarter,
}

impl Rule {
    pub fn id(self) -> &'static str {
        match self {
            Rule::PreviewStart => "previewstart",
            Rule::MedleyStart => "medley",
            Rule::Refrain => "refrain",
            Rule::Quarter => "quarter",
        }
    }
}

/// Preview range in seconds of the audio file.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Range {
    pub start_s: f64,
    pub end_s: f64,
    pub rule: Rule,
}

struct Note {
    start: i64,
    duration: i64,
    text: String,
    freestyle: bool,
    /// Note type letter (`:` `*` `F` `R` `G`) and pitch, kept for the medley excerpts.
    kind: char,
    pitch: i64,
}

/// What the steps read from a `.txt`.
#[derive(Default)]
pub struct Header {
    preview_start: f64,
    has_preview: bool,
    medley_start: Option<i64>,
    medley_end: Option<i64>,
    relative: bool,
    calc_medley: bool,
    /// `#BPM` multiplied by 4, as upstream keeps it.
    bpm: f64,
    gap_ms: f64,
    /// `#START` in seconds.
    start: f64,
    /// `#END` in milliseconds; 0 when absent.
    finish: i64,
    duet: bool,
    /// Lines of the first track.
    lines: Vec<Vec<Note>>,
}

/// `StrToFloatI18n`: decimal point or comma.
fn float(v: &str) -> Option<f64> {
    v.trim().replace(',', ".").parse::<f64>().ok().filter(|f| f.is_finite())
}

fn int(v: &str) -> Option<i64> {
    v.trim().parse::<i64>().ok()
}

impl Header {
    /// Read the tags and the first track of a `.txt` (any encoding: the values used are ASCII).
    pub fn parse(txt: &[u8]) -> Header {
        let text = String::from_utf8_lossy(txt);
        let mut h = Header { calc_medley: true, lines: vec![Vec::new()], ..Header::default() };
        let mut body = false;
        let mut track = 0usize;
        for raw in text.lines() {
            let line = raw.trim_end_matches('\r');
            let line = line.strip_prefix('\u{feff}').unwrap_or(line);
            if !body {
                if let Some(tag) = line.strip_prefix('#') {
                    if let Some((k, v)) = tag.split_once(':') {
                        h.tag(&k.trim().to_uppercase(), v.trim());
                    }
                    continue;
                }
                if line.trim().is_empty() {
                    continue;
                }
                body = true;
            }
            let head = line.split(' ').next().unwrap_or("");
            match head {
                "E" => break,
                "-" => {
                    if track == 0 {
                        h.lines.push(Vec::new());
                    }
                }
                _ if head.len() > 1 && head.starts_with('P') && head[1..].bytes().all(|b| b.is_ascii_digit()) => {
                    h.duet |= head.trim_start_matches(['P', '0']) != "1";
                    track = usize::from(head.trim_start_matches(['P', '0']) != "1");
                }
                ":" | "*" | "F" | "R" | "G" if track == 0 => {
                    let parts: Vec<&str> = line.splitn(5, ' ').collect();
                    if let (Some(start), Some(duration)) = (parts.get(1).and_then(|v| int(v)), parts.get(2).and_then(|v| int(v))) {
                        let text = parts.get(4).copied().unwrap_or("").to_string();
                        if let Some(l) = h.lines.last_mut() {
                            l.push(Note { start, duration, text, freestyle: head == "F", kind: head.chars().next().unwrap_or(':'), pitch: parts.get(3).and_then(|v| int(v)).unwrap_or(0) });
                        }
                    }
                }
                _ => {}
            }
        }
        h.lines.retain(|l| !l.is_empty());
        h
    }

    fn tag(&mut self, key: &str, value: &str) {
        match key {
            "BPM" => self.bpm = float(value).map_or(0.0, |b| b * 4.0),
            "GAP" => self.gap_ms = float(value).unwrap_or(0.0),
            "START" => self.start = float(value).unwrap_or(0.0),
            "END" => self.finish = int(value).unwrap_or(0),
            "RELATIVE" => self.relative = value.eq_ignore_ascii_case("YES"),
            "PREVIEWSTART" => {
                self.preview_start = float(value).unwrap_or(0.0);
                self.has_preview = self.preview_start > 0.0;
            }
            "MEDLEYSTARTBEAT" | "MEDLEYSTART" => self.medley_start = int(value),
            "MEDLEYENDBEAT" | "MEDLEYEND" => self.medley_end = int(value),
            "CALCMEDLEY" => self.calc_medley &= !value.eq_ignore_ascii_case("OFF"),
            _ => {}
        }
    }

    /// `GetTimeFromBeat`.
    fn time(&self, beat: i64) -> f64 {
        if self.bpm >= MIN_BPM {
            self.gap_ms / 1000.0 + beat as f64 * 60.0 / self.bpm
        } else {
            0.0
        }
    }

    /// `(first, last, length)` in lines of every series of equal sentences that repeats later.
    fn series(&self) -> Vec<(i64, i64, i64)> {
        let lines = &self.lines;
        let n = lines.len() as i64;
        let sentences: Vec<String> =
            lines.iter().map(|l| l.iter().filter(|x| !x.freestyle).map(|x| x.text.as_str()).collect()).collect();
        let s = |i: i64| &sentences[i as usize];
        let mut series: Vec<(i64, i64, i64)> = Vec::new();
        for i in 0..n - 1 {
            for j in i + 1..n {
                if s(i) == s(j) {
                    let mut end = i;
                    let max = if j + j - i - 1 > n - 1 { n - 1 - j } else { j - i - 1 };
                    for k in 1..=max {
                        if s(i + k) == s(j + k) {
                            end = i + k;
                        } else {
                            break;
                        }
                    }
                    series.push((i, end, end - i + 1));
                }
            }
        }
        series
    }

    /// `FindRefrain`, start beat only: the start of the longest run of more than 3 identical
    /// lines that repeats later, if a medley of [`MEDLEY_MIN_DURATION`] can end after it.
    fn refrain(&self) -> Option<i64> {
        let lines = &self.lines;
        // the first of the longest
        let best = self.series().into_iter().fold(None::<(i64, i64, i64)>, |b, x| match b {
            Some(b) if x.2 <= b.2 => Some(b),
            _ => Some(x),
        })?;
        if best.2 <= 3 {
            return None;
        }
        let start_beat = lines[best.0 as usize][0].start;
        let last = lines[best.1 as usize].last()?;
        let mut found_end = self.time(start_beat) + MEDLEY_MIN_DURATION > self.time(last.start + last.duration);
        if !found_end {
            found_end = lines[best.0 as usize + 1..]
                .iter()
                .flatten()
                .any(|x| self.time(start_beat) + MEDLEY_MIN_DURATION > self.time(x.start + x.duration));
        }
        found_end.then_some(start_beat)
    }

    /// `PreviewStart` after reading the song: `#PREVIEWSTART`, else the medley start, else the
    /// refrain start; 0 when none applies.
    fn preview_start(&self) -> (f64, Rule) {
        let (mut start, mut end) = (self.medley_start.filter(|_| !self.relative), self.medley_end.filter(|_| !self.relative));
        if let (Some(a), Some(b)) = (start, end) {
            if a >= b {
                (start, end) = (None, None);
            }
        }
        let tag_pair = start.is_some() && end.is_some();
        let (mut at, mut rule) = if self.has_preview && self.preview_start > 0.0 {
            (self.preview_start, Rule::PreviewStart)
        } else if let Some(b) = start {
            (self.time(b), Rule::MedleyStart)
        } else {
            (0.0, Rule::Quarter)
        };
        // FindRefrain runs for solo songs only and leaves a medley given by tags alone
        if at == 0.0 && !self.duet && !tag_pair && self.calc_medley && !self.relative {
            if let Some(b) = self.refrain() {
                (at, rule) = (self.time(b), Rule::Refrain);
            }
        }
        (at, rule)
    }
}

/// Medley excerpt length in seconds: shortest, longest and the one taken without a better guide.
pub const EXCERPT_MIN_S: f64 = 30.0;
pub const EXCERPT_MAX_S: f64 = 45.0;
pub const EXCERPT_DEFAULT_S: f64 = 40.0;

/// Which rule chose a medley excerpt.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ExcerptRule {
    /// `#MEDLEYSTARTBEAT` and `#MEDLEYENDBEAT` (`#MEDLEYSTART`, `#MEDLEYEND`).
    Tags,
    /// The longest repeated block of lines (the chorus), its own length.
    Chorus,
    /// The first repeated block of lines, [`EXCERPT_DEFAULT_S`] from its start.
    Repeat,
    /// Nothing repeats: [`EXCERPT_DEFAULT_S`] from a quarter of the lines in.
    Quarter,
}

/// Whole lines (`first..=last`, indexes of the non-empty lines) of one song.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Excerpt {
    pub first: usize,
    pub last: usize,
    pub rule: ExcerptRule,
}

/// A note of an excerpt in audio-file time.
#[derive(Debug, Clone, PartialEq)]
pub struct ExcerptNote {
    pub start_s: f64,
    pub duration_s: f64,
    pub pitch: i64,
    /// `:` normal, `*` golden, `F` freestyle, `R` rap, `G` golden rap.
    pub kind: char,
    pub text: String,
}

impl Header {
    fn line_start(&self, i: usize) -> f64 {
        self.time(self.lines[i][0].start)
    }

    fn line_end(&self, i: usize) -> f64 {
        self.lines[i].last().map_or(0.0, |l| self.time(l.start + l.duration))
    }

    /// The last line from `first` on that makes the excerpt `target` seconds long, within the limits.
    fn fit_lines(&self, first: usize, target: f64) -> usize {
        let n = self.lines.len();
        let mut last = first;
        while last + 1 < n && self.line_end(last) - self.line_start(first) < target {
            last += 1;
        }
        if self.line_end(last) - self.line_start(first) > EXCERPT_MAX_S && last > first {
            last -= 1;
        }
        last
    }

    /// The 30..45 s of the song that stand for it in a medley, by whole lines: the medley tags, else
    /// the longest repeated block (the chorus), else [`EXCERPT_DEFAULT_S`] from the first repeated
    /// block, else from a quarter of the lines in. None for a song that has no usable notes
    /// (duets, relative timing), or for one whose `#CALCMEDLEY:OFF` leaves the choice to tags it lacks.
    pub fn medley_excerpt(&self) -> Option<Excerpt> {
        let n = self.lines.len();
        if self.duet || self.relative || self.bpm < MIN_BPM || n == 0 {
            return None;
        }
        let clamp = |s: f64| s.clamp(EXCERPT_MIN_S, EXCERPT_MAX_S);
        if let (Some(a), Some(b)) = match (self.medley_start, self.medley_end) { (Some(a), Some(b)) if a < b => (Some(a), Some(b)), _ => (None, None) } {
            let (ta, tb) = (self.time(a), self.time(b));
            let first = (0..n).find(|i| self.line_end(*i) > ta).unwrap_or(n - 1);
            let last = (first..n).rev().find(|i| self.line_start(*i) < tb).unwrap_or(first);
            let span = self.line_end(last) - self.line_start(first);
            let last = if (EXCERPT_MIN_S..=EXCERPT_MAX_S).contains(&span) { last } else { self.fit_lines(first, clamp(span)) };
            return Some(Excerpt { first, last, rule: ExcerptRule::Tags });
        }
        if !self.calc_medley {
            return None;
        }
        let series = self.series();
        let best = series.iter().fold(None::<&(i64, i64, i64)>, |b, x| match b {
            Some(b) if x.2 <= b.2 => Some(b),
            _ => Some(x),
        });
        if let Some(&(a, z, _)) = best.filter(|b| b.2 > 3) {
            let first = a as usize;
            let span = self.line_end(z as usize) - self.line_start(first);
            return Some(Excerpt { first, last: self.fit_lines(first, clamp(span)), rule: ExcerptRule::Chorus });
        }
        if let Some(&(a, _, _)) = series.first() {
            let first = a as usize;
            return Some(Excerpt { first, last: self.fit_lines(first, EXCERPT_DEFAULT_S), rule: ExcerptRule::Repeat });
        }
        let first = n / 4;
        Some(Excerpt { first, last: self.fit_lines(first, EXCERPT_DEFAULT_S), rule: ExcerptRule::Quarter })
    }

    /// Start and end (audio-file seconds) of the excerpt and its notes per line.
    pub fn excerpt_notes(&self, e: &Excerpt) -> (f64, f64, Vec<Vec<ExcerptNote>>) {
        let lines = (e.first..=e.last)
            .map(|i| {
                self.lines[i]
                    .iter()
                    .map(|n| ExcerptNote {
                        start_s: self.time(n.start),
                        duration_s: self.time(n.start + n.duration) - self.time(n.start),
                        pitch: n.pitch,
                        kind: n.kind,
                        text: n.text.clone(),
                    })
                    .collect()
            })
            .collect();
        (self.line_start(e.first), self.line_end(e.last), lines)
    }
}

/// `GetPreviewRange`: the preview range of a song of `audio_len_s` seconds; `header` is `None`
/// for a song without `.txt`.
pub fn range(header: Option<&Header>, audio_len_s: f64) -> Range {
    if audio_len_s <= 0.0 || !audio_len_s.is_finite() {
        return Range { start_s: 0.0, end_s: 0.0, rule: Rule::Quarter };
    }
    let none = Header::default();
    let h = header.unwrap_or(&none);
    let mut start = h.start.clamp(0.0, audio_len_s);
    let mut end = if h.finish > 0 { (h.finish as f64 / 1000.0).clamp(0.0, audio_len_s) } else { audio_len_s };
    if end <= start {
        (start, end) = (0.0, audio_len_s);
    }
    // PreviewStart is a position in the audio file that has to lie inside START and END
    let (at, rule) = if header.is_some() { h.preview_start() } else { (0.0, Rule::Quarter) };
    if at > 0.0 && at >= start && at < end {
        return Range { start_s: at, end_s: end, rule };
    }
    let mut offset = (end - start) / 4.0;
    if offset > 120.0 {
        offset = 60.0;
    }
    Range { start_s: start + offset, end_s: end, rule: Rule::Quarter }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// BPM 300 (quadrupled 1200): one beat is 50 ms; GAP 1000 ms.
    fn song(head: &str, body: &str) -> Header {
        Header::parse(format!("#TITLE:T\n#ARTIST:A\n#AUDIO:a.mp3\n#BPM:300\n#GAP:1000\n{head}{body}E\n").as_bytes())
    }

    /// `n` lines of 4 notes of 2 beats each, 10 beats apart; line `i` sings `words[i]`.
    fn body(words: &[&str]) -> String {
        let mut out = String::new();
        for (i, w) in words.iter().enumerate() {
            if i > 0 {
                out += &format!("- {}\n", i * 10 - 1);
            }
            for k in 0..4 {
                out += &format!(": {} 2 0 {w}{k}\n", i * 10 + k * 2);
            }
        }
        out
    }

    /// Verse, a 4-line chorus, verse, the chorus again: refrain at line 2 (beat 20, 2.0 s).
    fn chorus() -> String {
        body(&["v", "w", "c1", "c2", "c3", "c4", "x", "y", "c1", "c2", "c3", "c4"])
    }

    fn at(h: &Header, len: f64) -> (f64, Rule) {
        let r = range(Some(h), len);
        ((r.start_s * 1000.0).round() / 1000.0, r.rule)
    }

    #[test]
    fn preview_start_tag_wins_inside_start_and_end() {
        let h = song("#PREVIEWSTART:12,5\n#MEDLEYSTARTBEAT:100\n", &chorus());
        assert_eq!(at(&h, 200.0), (12.5, Rule::PreviewStart));
        // zero or negative is not set
        assert_eq!(at(&song("#PREVIEWSTART:0\n", &chorus()), 200.0), (2.0, Rule::Refrain));
    }

    #[test]
    fn a_start_outside_start_and_end_falls_to_the_quarter() {
        // #START 20 s, #END 60 s: 20 + 40 / 4
        let h = song("#PREVIEWSTART:12\n#START:20\n#END:60000\n", "");
        assert_eq!(at(&h, 200.0), (30.0, Rule::Quarter));
        assert_eq!(range(Some(&h), 200.0).end_s, 60.0);
        // the end itself is outside
        assert_eq!(at(&song("#PREVIEWSTART:60\n#END:60000\n", ""), 200.0), (15.0, Rule::Quarter));
        // past the audio end
        assert_eq!(at(&song("#PREVIEWSTART:250\n", ""), 200.0), (50.0, Rule::Quarter));
    }

    #[test]
    fn medley_start_alone_counts_and_is_ignored_for_relative_or_a_reversed_pair() {
        // beat 100 = 1 s gap + 5 s
        assert_eq!(at(&song("#MEDLEYSTARTBEAT:100\n", &chorus()), 200.0), (6.0, Rule::MedleyStart));
        assert_eq!(at(&song("#MEDLEYSTARTBEAT:100\n#MEDLEYENDBEAT:300\n", &chorus()), 200.0), (6.0, Rule::MedleyStart));
        // relative: no medley, no refrain
        assert_eq!(at(&song("#RELATIVE:yes\n#MEDLEYSTARTBEAT:100\n", &chorus()), 200.0), (50.0, Rule::Quarter));
        // start not before end: both tags are dropped, the refrain is searched
        assert_eq!(at(&song("#MEDLEYSTARTBEAT:300\n#MEDLEYENDBEAT:100\n", &chorus()), 200.0), (2.0, Rule::Refrain));
    }

    #[test]
    fn refrain_needs_more_than_three_repeated_lines_a_solo_song_and_calcmedley() {
        assert_eq!(at(&song("", &chorus()), 200.0), (2.0, Rule::Refrain));
        // three repeated lines are not enough
        let three = body(&["v", "c1", "c2", "c3", "x", "c1", "c2", "c3"]);
        assert_eq!(at(&song("", &three), 200.0), (50.0, Rule::Quarter));
        assert_eq!(at(&song("#CALCMEDLEY:off\n", &chorus()), 200.0), (50.0, Rule::Quarter));
        // a duet is not searched
        let duet = format!("P1\n{}P2\n{}", chorus(), chorus());
        assert_eq!(at(&song("", &duet), 200.0), (50.0, Rule::Quarter));
        // a complete medley tag pair outside the range leaves no refrain either
        assert_eq!(at(&song("#MEDLEYSTARTBEAT:9000\n#MEDLEYENDBEAT:9100\n", &chorus()), 200.0), (50.0, Rule::Quarter));
    }

    #[test]
    fn refrain_ignores_freestyle_text_and_takes_the_first_longest_run() {
        // a freestyle note does not change the line's sentence
        let mut b = chorus();
        b = b.replacen(": 86 2 0 c13\n", ": 86 2 0 c13\nF 88 1 0 la\n", 1);
        assert!(b.contains("F 88"));
        assert_eq!(at(&song("", &b), 200.0), (2.0, Rule::Refrain));
    }

    #[test]
    fn quarter_of_short_and_long_songs_and_without_txt() {
        assert_eq!(at(&song("", ""), 100.0), (25.0, Rule::Quarter));
        // a quarter of 600 s is more than 120 s: 60 s
        assert_eq!(at(&song("", ""), 600.0), (60.0, Rule::Quarter));
        assert_eq!(at(&song("", ""), 480.0), (120.0, Rule::Quarter));
        let r = range(None, 200.0);
        assert_eq!((r.start_s, r.end_s, r.rule), (50.0, 200.0, Rule::Quarter));
        // #END before #START: the whole audio
        assert_eq!(at(&song("#START:50\n#END:10000\n", ""), 100.0), (25.0, Rule::Quarter));
        assert_eq!(range(None, 0.0), Range { start_s: 0.0, end_s: 0.0, rule: Rule::Quarter });
    }
}
