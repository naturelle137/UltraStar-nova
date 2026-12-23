// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! The round types of a party evening beyond the Duell (issue #832, part of #816).
//!
//! * Staffel and Blind cut a song into parts at line breaks ([`split_parts`]). In a Staffel the
//!   parts belong to the two sides in turn: a side scores only what it sings in its own parts
//!   ([`mask`] leaves the frames of the other side's parts unvoiced), so the points of its parts
//!   sum up to its score. In a Blind round the lyrics fade out after the first line of each part.
//! * A Medley is one synthetic song of the 30..45 s excerpts of up to four songs, back to back
//!   ([`build_medley`]): notes shifted onto one timeline, the audio cut and joined. The normal
//!   play path, timeline and scoring run on it unchanged.
//!
//! No user-facing text (DR-IF15).

use crate::preview_start::{ExcerptNote, ExcerptRule, Header};
use crate::song::Song;
use crate::wav::{Mix, Pcm};
use std::sync::Arc;
use usn_pitch::Frame;

/// A part is closed at the first line break once it is this long (s) and has [`PART_MIN_LINES`].
pub const PART_TARGET_S: f64 = 15.0;
pub const PART_MIN_LINES: usize = 2;
/// Songs of a Medley.
pub const MEDLEY_SONGS: usize = 4;
/// Audio before the first line and after the last line of an excerpt (s).
const LEAD_S: f64 = 1.0;
const TAIL_S: f64 = 0.5;
/// Fade at the cut edges of an excerpt (s): no click where two songs meet.
const FADE_S: f64 = 0.02;
/// The beat of a medley song is 10 ms (`#BPM` 1500), as the sing-along model's.
const BPM: u32 = 1500;
const BEAT_S: f64 = 15.0 / BPM as f64;
/// The end of the last part: later than any song.
const FOREVER: f64 = 1.0e6;

/// One part of a song, from the line break before `first_line` to the next part's.
#[derive(Debug, Clone, PartialEq)]
pub struct Part {
    pub first_line: usize,
    pub start_s: f64,
    pub end_s: f64,
}

/// Cut the song at line breaks into parts of at least [`PART_MIN_LINES`] lines and [`PART_TARGET_S`]
/// seconds (a short rest joins the part before it); a song of two lines or more has at least two parts.
/// `lines` are the note start times per line, `ends` the end of each line (see [`Song`]).
pub fn split_parts(lines: &[Vec<f64>], ends: &[f64]) -> Vec<Part> {
    let sung: Vec<usize> = (0..lines.len()).filter(|i| !lines[*i].is_empty() && *i < ends.len()).collect();
    if sung.is_empty() {
        return Vec::new();
    }
    let start = |k: usize| lines[sung[k]][0];
    let end = |k: usize| ends[sung[k]];
    // positions in `sung` where a part starts
    let mut at = vec![0usize];
    for k in 1..sung.len() {
        let from = *at.last().unwrap_or(&0);
        if k - from >= PART_MIN_LINES && end(k - 1) - start(from) >= PART_TARGET_S {
            at.push(k);
        }
    }
    if at.len() > 1 {
        let from = at[at.len() - 1];
        let rest = sung.len() - from;
        if rest < PART_MIN_LINES || end(sung.len() - 1) - start(from) < PART_TARGET_S / 2.0 {
            at.pop();
        }
    }
    if at.len() == 1 && sung.len() >= 2 {
        at.push(sung.len() / 2);
    }
    at.iter()
        .enumerate()
        .map(|(p, k)| {
            let start_s = if p == 0 { 0.0 } else { (end(k - 1) + start(*k)) / 2.0 };
            let end_s = at.get(p + 1).map_or(FOREVER, |n| (end(n - 1) + start(*n)) / 2.0);
            Part { first_line: sung[*k], start_s, end_s }
        })
        .collect()
}

/// Index of the part that song time `t_s` lies in.
pub fn part_at(parts: &[Part], t_s: f64) -> usize {
    parts.iter().rposition(|p| t_s >= p.start_s).unwrap_or(0)
}

/// The side (0 or 1) that sings part `p` of a Staffel: the two sides take turns.
pub fn owner(p: usize) -> usize {
    p % 2
}

/// `frames` as `side` of a Staffel sang them: what lies in the other side's parts is silence.
pub fn mask(frames: &[Frame], parts: &[Part], side: usize) -> Vec<Frame> {
    frames
        .iter()
        .map(|f| if owner(part_at(parts, f.t_s)) == side { *f } else { Frame { voiced: false, f0_hz: None, onset: false, ..*f } })
        .collect()
}

/// A medley made of excerpts.
pub struct Medley {
    pub song: Song,
    pub audio: Mix,
    /// Time span (s) of each excerpt on the medley's timeline.
    pub segments: Vec<(f64, f64)>,
    pub rules: Vec<ExcerptRule>,
}

fn stereo(p: &Pcm, from: usize, to: usize) -> Vec<f32> {
    let ch = p.channels.max(1);
    let frames = p.samples.len() / ch;
    let mut out = Vec::with_capacity((to.saturating_sub(from)) * 2);
    for f in from..to {
        if f >= frames {
            out.extend([0.0, 0.0]);
            continue;
        }
        let l = p.samples[f * ch];
        out.extend([l, if ch > 1 { p.samples[f * ch + 1] } else { l }]);
    }
    out
}

fn fade_edges(pcm: &mut [f32], rate: u32) {
    let n = ((FADE_S * f64::from(rate)) as usize).min(pcm.len() / 4);
    let frames = pcm.len() / 2;
    for i in 0..n {
        let g = i as f32 / n as f32;
        for c in 0..2 {
            pcm[i * 2 + c] *= g;
            pcm[(frames - 1 - i) * 2 + c] *= g;
        }
    }
}

/// Builds a [`Medley`] one song at a time, so only one decoded song is held at once.
#[derive(Default)]
pub struct MedleyBuilder {
    base: Vec<f32>,
    vocals: Vec<f32>,
    has_vocals: bool,
    rate: u32,
    body: String,
    segments: Vec<(f64, f64)>,
    rules: Vec<ExcerptRule>,
    prev_end: i64,
}

impl MedleyBuilder {
    /// Songs added so far.
    pub fn len(&self) -> usize {
        self.segments.len()
    }

    pub fn is_empty(&self) -> bool {
        self.segments.is_empty()
    }

    /// Add the excerpt of a song (`.txt` bytes and decoded audio); false when the song has no usable
    /// excerpt or another sample rate than the first one: it is left out.
    pub fn add(&mut self, bytes: &[u8], mix: &Mix) -> bool {
        let header = Header::parse(bytes);
        let Some(ex) = header.medley_excerpt() else { return false };
        let (first_s, last_s, lines) = header.excerpt_notes(&ex);
        let rate = if self.rate == 0 { mix.base.rate } else { self.rate };
        if mix.base.rate != rate || rate == 0 {
            return false;
        }
        let r = f64::from(rate);
        let len_s = mix.base.samples.len() as f64 / mix.base.channels.max(1) as f64 / r;
        let w0 = (first_s - LEAD_S).max(0.0);
        let w1 = (last_s + TAIL_S).min(len_s);
        if w1 - w0 < 1.0 {
            return false;
        }
        self.rate = rate;
        let (f0, f1) = ((w0 * r).round() as usize, (w1 * r).round() as usize);
        let offset_frames = self.base.len() / 2;
        let mut slice = stereo(&mix.base, f0, f1);
        fade_edges(&mut slice, rate);
        self.base.extend(slice);
        let mut v = match mix.vocals.as_ref().filter(|v| v.rate == rate) {
            Some(v) => {
                self.has_vocals = true;
                stereo(v, f0, f1)
            }
            None => vec![0.0; (f1 - f0) * 2],
        };
        fade_edges(&mut v, rate);
        self.vocals.extend(v);
        let shift = offset_frames as f64 / r - w0;
        for line in &lines {
            let mut notes: Vec<&ExcerptNote> = line.iter().collect();
            notes.sort_by(|a, b| a.start_s.total_cmp(&b.start_s));
            let Some(head) = notes.first() else { continue };
            let head_beat = (((head.start_s + shift) / BEAT_S).round() as i64).max(self.prev_end);
            if !self.body.is_empty() {
                // the line break lies in the gap before the first note of the line
                let b = (head_beat - 1).clamp(self.prev_end, head_beat);
                self.body.push_str(&format!("- {b}\n"));
            }
            for n in notes {
                let start = (((n.start_s + shift) / BEAT_S).round() as i64).max(self.prev_end);
                let dur = ((n.duration_s / BEAT_S).round() as i64).max(1);
                let text = n.text.replace(['\n', '\r'], " ");
                self.body.push_str(&format!("{} {start} {dur} {} {text}\n", n.kind, n.pitch));
                self.prev_end = start + dur;
            }
        }
        let at = offset_frames as f64 / r;
        self.segments.push((at, at + (f1 - f0) as f64 / r));
        self.rules.push(ex.rule);
        true
    }

    /// The medley of the songs added; `Err` when none was.
    pub fn finish(self) -> Result<Medley, String> {
        if self.segments.is_empty() {
            return Err("nothing-to-sing".into());
        }
        let rate = self.rate;
        let total_ms = (self.base.len() as f64 / 2.0 / f64::from(rate) * 1000.0).floor() as i64;
        let txt = format!("#VERSION:1.0.0\n#TITLE:Medley\n#ARTIST:Medley\n#AUDIO:medley\n#BPM:{BPM}\n#GAP:0\n#END:{total_ms}\n{}E\n", self.body);
        let song = Song::from_txt(txt.as_bytes())?;
        let pcm = |samples| Arc::new(Pcm { rate, channels: 2, samples });
        let audio = Mix { base: pcm(self.base), vocals: self.has_vocals.then(|| pcm(self.vocals)), vocals_gain: 0.0 };
        Ok(Medley { song, audio, segments: self.segments, rules: self.rules })
    }
}

/// The medley of the excerpts of `songs` (`.txt` bytes and decoded audio, in order); see [`MedleyBuilder`].
pub fn build_medley(songs: Vec<(Vec<u8>, Mix)>) -> Result<Medley, String> {
    let mut b = MedleyBuilder::default();
    for (bytes, mix) in &songs {
        b.add(bytes, mix);
    }
    b.finish()
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Lines of 3 s: notes at `i * 4`, 2 s long.
    fn lines(n: usize) -> (Vec<Vec<f64>>, Vec<f64>) {
        ((0..n).map(|i| vec![i as f64 * 4.0]).collect(), (0..n).map(|i| i as f64 * 4.0 + 2.0).collect())
    }

    #[test]
    fn parts_close_at_a_line_break_after_enough_lines_and_time() {
        let (l, e) = lines(15); // 15 lines, 4 s apart: 15 s are reached after 4 lines and 2 s
        let parts = split_parts(&l, &e);
        assert_eq!(parts.iter().map(|p| p.first_line).collect::<Vec<_>>(), vec![0, 5, 10]);
        assert_eq!((parts[0].start_s, parts[2].end_s), (0.0, FOREVER));
        assert_eq!(parts[1].start_s, (e[4] + l[5][0]) / 2.0, "the break lies between the lines");
        assert_eq!(parts[0].end_s, parts[1].start_s);
        // a short rest joins the part before it
        let (l, e) = lines(11);
        assert_eq!(split_parts(&l, &e).iter().map(|p| p.first_line).collect::<Vec<_>>(), vec![0, 5]);
    }

    #[test]
    fn a_short_song_still_has_two_parts_and_one_line_has_one() {
        let (l, e) = lines(4);
        assert_eq!(split_parts(&l, &e).iter().map(|p| p.first_line).collect::<Vec<_>>(), vec![0, 2]);
        let (l, e) = lines(2);
        assert_eq!(split_parts(&l, &e).iter().map(|p| p.first_line).collect::<Vec<_>>(), vec![0, 1]);
        let (l, e) = lines(1);
        assert_eq!(split_parts(&l, &e).len(), 1);
        assert!(split_parts(&[], &[]).is_empty());
        // an empty line is no line
        let parts = split_parts(&[vec![], vec![1.0], vec![5.0], vec![9.0], vec![13.0]], &[0.0, 2.0, 6.0, 10.0, 14.0]);
        assert_eq!(parts.iter().map(|p| p.first_line).collect::<Vec<_>>(), vec![1, 3]);
    }

    #[test]
    fn a_side_keeps_only_its_own_parts() {
        let (l, e) = lines(15);
        let parts = split_parts(&l, &e);
        let frame = |t: f64| Frame { t_s: t, voiced: true, f0_hz: Some(220.0), confidence: 1.0, onset: true };
        let frames: Vec<Frame> = [1.0, 25.0, 45.0].map(frame).to_vec();
        let voiced = |side| mask(&frames, &parts, side).iter().map(|f| f.voiced).collect::<Vec<_>>();
        assert_eq!(voiced(0), [true, false, true]);
        assert_eq!(voiced(1), [false, true, false]);
        assert!(mask(&frames, &parts, 1)[0].f0_hz.is_none());
    }

    /// A song of `n` lines with a 4-line chorus repeated; `extra` is a header tag.
    fn txt(extra: &str, words: &[&str]) -> Vec<u8> {
        // BPM 240 (quadrupled 960): a beat is 62.5 ms; a line of 4 s = 64 beats
        let mut s = format!("#TITLE:T\n#ARTIST:A\n#AUDIO:a.wav\n#BPM:240\n#GAP:0\n{extra}");
        for (i, w) in words.iter().enumerate() {
            if i > 0 {
                s += &format!("- {}\n", i * 64 - 1);
            }
            for k in 0..4 {
                s += &format!(": {} 12 {} {w}{k}\n", i * 64 + k * 16, 10 + k as i64);
            }
        }
        s += "E\n";
        s.into_bytes()
    }

    fn mix(seconds: f64, level: f32) -> Mix {
        let rate = 8000;
        let n = (seconds * f64::from(rate)) as usize;
        Mix { base: Arc::new(Pcm { rate, channels: 1, samples: vec![level; n] }), vocals: None, vocals_gain: 0.0 }
    }

    fn verse(n: usize) -> Vec<String> {
        (0..n).map(|i| format!("v{i}")).collect()
    }

    fn chorus_song() -> Vec<u8> {
        let mut words: Vec<String> = verse(2);
        let chorus = ["c1", "c2", "c3", "c4", "c5", "c6", "c7", "c8", "c9"];
        words.extend(chorus.iter().map(|s| s.to_string()));
        words.extend(verse(2).into_iter().map(|w| format!("x{w}")));
        words.extend(chorus.iter().map(|s| s.to_string()));
        txt("", &words.iter().map(String::as_str).collect::<Vec<_>>())
    }

    #[test]
    fn the_excerpt_comes_from_tags_then_the_chorus_then_the_first_repeat() {
        let chorus = Header::parse(&chorus_song()).medley_excerpt().unwrap();
        assert_eq!((chorus.rule, chorus.first), (ExcerptRule::Chorus, 2));
        // 9 chorus lines of 4 s each = 36 s of the chorus (line 2 to 10), within 30..45
        assert_eq!(chorus.last, 10);
        // tags win: lines 0.. up to 45 s (beat 100 = 6.25 s, beat 800 = 50 s)
        let words = verse(20);
        let w: Vec<&str> = words.iter().map(String::as_str).collect();
        let tagged = Header::parse(&txt("#MEDLEYSTARTBEAT:100\n#MEDLEYENDBEAT:800\n", &w)).medley_excerpt().unwrap();
        assert_eq!(tagged.rule, ExcerptRule::Tags);
        assert_eq!(tagged.first, 1);
        let alias = Header::parse(&txt("#MEDLEYSTART:100\n#MEDLEYEND:800\n", &w)).medley_excerpt().unwrap();
        assert_eq!((alias.rule, alias.first, alias.last), (ExcerptRule::Tags, tagged.first, tagged.last));
        // a chorus is not found: a block of 2 repeated lines, then 40 s from there
        let mut words: Vec<String> = verse(3);
        words.extend(["r1", "r2"].map(String::from));
        words.extend(verse(2).into_iter().map(|w| format!("y{w}")));
        words.extend(["r1", "r2"].map(String::from));
        words.extend((0..12).map(|i| format!("z{i}")));
        let w: Vec<&str> = words.iter().map(String::as_str).collect();
        let repeat = Header::parse(&txt("", &w)).medley_excerpt().unwrap();
        assert_eq!((repeat.rule, repeat.first), (ExcerptRule::Repeat, 3));
        // 40 s of 4 s lines (3.75 s sung): 11 lines
        assert_eq!(repeat.last - repeat.first + 1, 11);
        // nothing repeats: a quarter in
        let words = (0..24).map(|i| format!("u{i}")).collect::<Vec<_>>();
        let w: Vec<&str> = words.iter().map(String::as_str).collect();
        let quarter = Header::parse(&txt("", &w)).medley_excerpt().unwrap();
        assert_eq!((quarter.rule, quarter.first), (ExcerptRule::Quarter, 6));
    }

    #[test]
    fn a_duet_or_a_song_that_opts_out_has_no_excerpt() {
        assert!(Header::parse(&txt("#CALCMEDLEY:OFF\n", &["a", "b", "a", "b", "a", "b"])).medley_excerpt().is_none());
        assert!(Header::parse(&txt("#RELATIVE:YES\n", &["a", "b"])).medley_excerpt().is_none());
    }

    #[test]
    fn a_medley_joins_the_excerpts_on_one_timeline() {
        let a = chorus_song();
        let m = build_medley(vec![(a.clone(), mix(180.0, 0.25)), (a.clone(), mix(180.0, 0.5)), (b"#TITLE:x\n".to_vec(), mix(10.0, 0.1)), (a, mix(180.0, 0.75))]).unwrap();
        assert_eq!(m.segments.len(), 3, "a song without an excerpt is left out");
        assert_eq!(m.segments[0].0, 0.0);
        assert_eq!(m.segments[1].0, m.segments[0].1);
        let secs = m.audio.base.samples.len() as f64 / 2.0 / 8000.0;
        assert!((secs - m.segments[2].1).abs() < 1e-6);
        // each excerpt: lead 1 s + 36 s of the chorus (lines 2..=10) + tail
        assert!((m.segments[0].1 - m.segments[0].0 - (1.0 + 35.75 + 0.5)).abs() < 0.05, "{:?}", m.segments);
        // the notes sit on the medley timeline: the first line starts after the lead
        assert!((m.song.lines[0][0] - 1.0).abs() < 0.02, "{:?}", m.song.lines[0]);
        let second = m.song.lines.iter().find(|l| l[0] >= m.segments[1].0).unwrap()[0];
        assert!(second > m.segments[1].0 && second < m.segments[1].0 + 1.5, "{second}");
        // the audio of the second excerpt is the second song's
        let at = |t: f64| m.audio.base.samples[((t * 8000.0) as usize) * 2];
        assert_eq!((at(5.0), at(m.segments[1].0 + 5.0), at(m.segments[2].0 + 5.0)), (0.25, 0.5, 0.75));
        assert!(m.audio.base.samples[0].abs() < 0.01, "faded in");
        assert!(m.audio.vocals.is_none());
        assert_eq!(m.song.lines.len(), 27);
    }

    #[test]
    fn no_excerpt_at_all_is_an_error() {
        assert!(matches!(build_medley(vec![(b"#TITLE:x\n".to_vec(), mix(10.0, 0.1))]), Err(e) if e == "nothing-to-sing"));
    }
}
