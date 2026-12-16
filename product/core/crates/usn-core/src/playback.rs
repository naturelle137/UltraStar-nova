// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Song playback state on the render thread. Song time is the audio clock only (DR-AP03): this
//! module has no clock of its own; every method takes the song time read from the audio clock.
//! No disk and no allocation-heavy work waits on the audio callback: it only reads the clock.
//!
//! Two steps per rendered frame: [`Playback::frame`] (timeline for the scene, before the draw)
//! and [`Playback::presented`] (after the draw: event-log presentation events and the
//! presentation timing trace v0, DR-IF09, whose TL-K7 offset and drift are computed from it).
//!
//! Song time of a frame is the audio clock at the read plus the typical read-to-present delay
//! (median over the last frames): the frame shows what is audible when it appears, not what was
//! audible when its drawing began (TL-K7 display offset, #648), minus the device output latency
//! ([`Playback::set_output_latency_s`]): the clock counts frames handed to the output, which sound
//! that much later (#762).
//!
//! Present time: the post-draw monotonic time of the frame, snapped to the display's nominal
//! refresh grid. It carries no vblank provenance (the trace README states what a trace cannot
//! prove); the uncertainty is one frame.

use crate::eventlog::Event;
use crate::song::Song;
use std::collections::HashSet;
use usn_codec::json::{self, float, Json};

/// Look-ahead of the note highway in seconds of song time.
pub const WINDOW_S: f64 = 4.0;
pub const DEFAULT_PERIOD_MS: f64 = 1000.0 / 60.0;
/// Frames of read-to-present delays the look-ahead is the median of.
const DELAY_FRAMES: usize = 31;

#[derive(Debug)]
pub struct Playback {
    pub song: Song,
    period_ms: f64,
    origin_ms: Option<f64>,
    song_origin_ms: f64,
    output_latency_s: f64,
    last_ms: f64,
    pending_t: Option<f64>,
    pending: Vec<Event>,
    shown_lines: usize,
    shown_notes: HashSet<(u64, u64)>,
    next_note: usize,
    next_line: usize,
    flat: Vec<(f64, usize)>, // (start_s, line) per note in order
    events: Vec<String>,
    ended: bool,
    ended_ms: Option<f64>,
    pitch_t: Option<f64>,
    pitch_pending: bool,
    read_ms: Option<f64>,
    delays_ms: Vec<f64>,
    delay_at: usize,
}

fn idx(v: Option<&Json>) -> Option<u64> {
    match v.and_then(|x| x.get("index")) {
        Some(Json::Num(n, _)) => Some(*n as u64),
        _ => None,
    }
}

impl Playback {
    pub fn new(song: Song) -> Self {
        let flat = song.lines.iter().enumerate().flat_map(|(l, n)| n.iter().map(move |s| (*s, l))).collect();
        Self {
            song,
            period_ms: DEFAULT_PERIOD_MS,
            origin_ms: None,
            song_origin_ms: 0.0,
            output_latency_s: 0.0,
            last_ms: 0.0,
            pending_t: None,
            pending: Vec::new(),
            shown_lines: 0,
            shown_notes: HashSet::new(),
            next_note: 0,
            next_line: 0,
            flat,
            events: Vec::new(),
            ended: false,
            ended_ms: None,
            pitch_t: None,
            pitch_pending: false,
            read_ms: None,
            delays_ms: Vec::new(),
            delay_at: 0,
        }
    }

    /// Seconds between the audio clock read of a frame and its presentation: the median of the
    /// last frames, so a single hitch does not move it; zero before the first frame is shown.
    fn lookahead_s(&self) -> f64 {
        let mut d = self.delays_ms.clone();
        d.sort_by(f64::total_cmp);
        d.get(d.len() / 2).map_or(0.0, |m| m.min(2.0 * self.period_ms) / 1000.0)
    }

    /// Display refresh period; ignored once the first frame is presented.
    pub fn set_period_ms(&mut self, p: f64) {
        if self.origin_ms.is_none() && p.is_finite() && p > 1.0 {
            self.period_ms = p;
        }
    }

    /// Device output latency (s): frames handed to the output are audible this much later.
    pub fn set_output_latency_s(&mut self, l: f64) {
        self.output_latency_s = if l.is_finite() { l.clamp(0.0, 1.0) } else { 0.0 };
    }

    /// Monotonic time (ms) of song time 0, from the audio clock origin.
    pub fn set_song_origin_ms(&mut self, o: f64) {
        self.song_origin_ms = o;
    }

    pub fn ended(&self) -> bool {
        self.ended
    }

    /// The song ended at least `tail_ms` ago (monotonic `now_ms`). The singing of the last notes
    /// reaches the pitch detector after they were played: ending the song at once loses it.
    pub fn drained(&mut self, now_ms: f64, tail_ms: f64) -> bool {
        self.ended && now_ms - *self.ended_ms.get_or_insert(now_ms) >= tail_ms
    }

    /// Timeline JSON for the scene at the audio clock time `clock_s`, read at monotonic `now_ms`
    /// (the song time shown is that of the expected presentation); queues the presentation events.
    pub fn frame(&mut self, clock_s: f64, now_ms: f64) -> Result<String, String> {
        let t_s = clock_s + self.lookahead_s() - self.output_latency_s;
        self.read_ms = Some(now_ms);
        let f = self.song.frame(t_s, WINDOW_S)?;
        let v = json::parse(&f)?;
        let first_line = |l: &Json| match l.get("start_s") {
            Some(Json::Num(n, _)) => Some((n * 1000.0).round() as u64),
            _ => None,
        };
        for key in ["line", "next_line"] {
            if let (Some(i), Some(ms)) = (idx(v.get(key)), v.get(key).and_then(first_line)) {
                while self.shown_lines <= i as usize {
                    let line = self.shown_lines;
                    let first = self.song.lines[line].first().map_or(ms, |s| (s * 1000.0).round() as u64);
                    self.pending.push(Event::LineShown { line: line as u64 + 1, first_note_ms: first });
                    self.shown_lines += 1;
                }
            }
        }
        if let Some(Json::Arr(notes)) = v.get("notes") {
            for n in notes {
                if let (Some(Json::Num(l, _)), Some(Json::Num(k, _))) = (n.get("line"), n.get("index")) {
                    if self.shown_notes.insert((*l as u64, *k as u64)) {
                        self.pending.push(Event::NoteShown { line: *l as u64 + 1, note: *k as u64 + 1 });
                    }
                }
            }
        }
        self.ended = matches!(v.get("song_end"), Some(Json::Bool(true)));
        self.pending_t = Some(t_s);
        Ok(f)
    }

    /// The frame about to be presented shows the pitch indicator for the voiced pitch frame of
    /// time `t_s`. A new one becomes a `pitch_update` of the trace (KPI-01.FB).
    pub fn pitch_visible(&mut self, t_s: f64) {
        if self.pitch_t != Some(t_s) {
            self.pitch_t = Some(t_s);
            self.pitch_pending = true;
        }
    }

    /// The frame computed by the last [`Playback::frame`] is on screen at monotonic `now_ms`.
    /// Returns the event-log events of that frame.
    pub fn presented(&mut self, now_ms: f64) -> Vec<Event> {
        let Some(t) = self.pending_t.take() else { return Vec::new() };
        if let Some(r) = self.read_ms.take().filter(|r| now_ms >= *r) {
            if self.delays_ms.len() < DELAY_FRAMES {
                self.delays_ms.push(now_ms - r);
            } else {
                self.delays_ms[self.delay_at] = now_ms - r;
                self.delay_at = (self.delay_at + 1) % DELAY_FRAMES;
            }
        }
        let origin = *self.origin_ms.get_or_insert(now_ms);
        let k = ((now_ms - origin) / self.period_ms).round().max(0.0);
        let present = (origin + k * self.period_ms).max(self.last_ms);
        self.last_ms = present;
        while self.next_line < self.song.lines.len() && self.song.lines[self.next_line].first().is_some_and(|s| *s <= t) {
            let s = self.song.lines[self.next_line][0];
            self.events.push(format!("{{\"kind\":\"line_start\",\"line\":{},\"song_ms\":{},\"t_ms\":{}}}", self.next_line, float(s * 1000.0), float(present)));
            self.next_line += 1;
        }
        while self.next_note < self.flat.len() && self.flat[self.next_note].0 <= t {
            let s = self.flat[self.next_note].0;
            self.events.push(format!("{{\"kind\":\"note_start\",\"note\":{},\"song_ms\":{},\"t_ms\":{}}}", self.next_note, float(s * 1000.0), float(present)));
            self.next_note += 1;
        }
        if std::mem::take(&mut self.pitch_pending) {
            self.events.push(format!("{{\"kind\":\"pitch_update\",\"t_ms\":{}}}", float(present)));
        }
        std::mem::take(&mut self.pending)
    }

    /// The trace text (presentation timing trace v0), or `None` before any frame was presented.
    /// Notes and lines not yet presented make the trace invalid (PC-NOTE-MISSING), which is
    /// right: the song did not play to its end.
    pub fn trace(&self) -> Option<String> {
        let origin = self.origin_ms?;
        let mut out = format!(
            "{{\"clock\":\"monotonic_ms\",\"frame_origin_ms\":{},\"frame_period_ms\":{},\"kind\":\"header\",\"lines\":{},\"notes\":{},\"song_origin_ms\":{},\"version\":0}}\n",
            float(origin),
            float(self.period_ms),
            self.song.lines.len(),
            self.flat.len(),
            float(self.song_origin_ms)
        );
        for e in &self.events {
            out.push_str(e);
            out.push('\n');
        }
        out.push_str(&format!("{{\"kind\":\"end\",\"t_ms\":{}}}\n", float(self.last_ms)));
        Some(out)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const TXT: &str = "#VERSION:1.0.0\n#TITLE:T\n#ARTIST:A\n#AUDIO:x.wav\n#BPM:240\n#GAP:500\n: 0 4 0 ba\n: 8 4 2 ko\n- 16\n: 20 4 -2 mi\nE\n";

    fn play() -> Playback {
        Playback::new(Song::from_txt(TXT.as_bytes()).unwrap())
    }

    #[test]
    fn run_to_the_end_yields_a_valid_trace_and_ordered_events() {
        let mut p = play();
        p.set_song_origin_ms(1000.0);
        let (mut kinds, mut t) = (Vec::new(), 0.0);
        while !p.ended() {
            p.frame(t, 2000.0 + t * 1000.0).unwrap();
            kinds.extend(p.presented(2000.0 + t * 1000.0));
            t += 1.0 / 60.0;
        }
        // lines are shown once, 1-based; every note once
        let lines = kinds.iter().filter(|e| matches!(e, Event::LineShown { .. })).count();
        let notes = kinds.iter().filter(|e| matches!(e, Event::NoteShown { .. })).count();
        assert_eq!((lines, notes), (2, 3));
        assert_eq!(kinds[0], Event::LineShown { line: 1, first_note_ms: 500 });
        assert!(kinds.contains(&Event::NoteShown { line: 1, note: 1 })); // event log counts from 1
        let trace = p.trace().unwrap();
        assert_eq!(usn_presenttrace::validate(&trace, usn_presenttrace::FRAME_TOL_MS), vec![]);
        assert_eq!(trace.matches("\"note_start\"").count(), 3);
    }

    #[test]
    fn the_song_is_over_only_after_the_capture_tail() {
        let mut p = play();
        p.frame(0.6, 0.0).unwrap();
        assert!(!p.drained(0.0, 0.0), "the song still plays");
        p.frame(60.0, 0.0).unwrap();
        assert!(p.ended());
        assert!(!p.drained(1000.0, 140.0));
        assert!(!p.drained(1139.0, 140.0));
        assert!(p.drained(1140.0, 140.0));
        assert!(p.drained(1140.0, 0.0));
    }

    #[test]
    fn a_new_voiced_pitch_on_screen_is_one_pitch_update() {
        let mut p = play();
        for (i, pitch) in [None, Some(0.10), Some(0.10), Some(0.12)].into_iter().enumerate() {
            p.frame(i as f64 / 60.0, 1000.0 + i as f64 * DEFAULT_PERIOD_MS).unwrap();
            if let Some(t) = pitch {
                p.pitch_visible(t);
            }
            p.presented(1000.0 + i as f64 * DEFAULT_PERIOD_MS);
        }
        let tr = p.trace().unwrap();
        assert_eq!(tr.matches("\"pitch_update\"").count(), 2, "{tr}");
    }

    #[test]
    fn unfinished_song_gives_an_invalid_trace() {
        let mut p = play();
        p.frame(0.6, 10.0).unwrap();
        p.presented(10.0);
        let v = usn_presenttrace::validate(&p.trace().unwrap(), usn_presenttrace::FRAME_TOL_MS);
        assert!(v.iter().any(|(c, _)| *c == "PC-NOTE-MISSING"), "{v:?}");
        assert!(!p.ended());
    }

    #[test]
    fn present_time_never_decreases_and_follows_the_grid() {
        let mut p = play();
        p.frame(0.0, 100.0).unwrap();
        p.presented(100.0);
        p.frame(0.5, 100.0).unwrap();
        p.presented(100.0 + 3.0 * DEFAULT_PERIOD_MS + 1.0);
        let tr = p.trace().unwrap();
        assert!(tr.contains(&float(100.0 + 3.0 * DEFAULT_PERIOD_MS)), "{tr}");
    }

    #[test]
    fn a_note_is_shown_when_it_is_audible_not_when_it_is_handed_to_the_output() {
        // 45 ms output latency: the audible song lags the clock, so the note appears 45 ms later
        let first_note_ms = |latency: f64| {
            let mut p = play();
            p.set_song_origin_ms(1000.0);
            p.set_output_latency_s(latency);
            let mut t = 0.0;
            while !p.ended() {
                let appears = 1000.0 + t * 1000.0 + 12.0;
                p.frame(t, appears - 12.0).unwrap();
                p.presented(appears);
                t += 1.0 / 240.0;
            }
            let tr = p.trace().unwrap();
            let first = tr.lines().find(|l| l.contains("\"note_start\"")).unwrap().to_string();
            first.split("\"t_ms\":").nth(1).unwrap().trim_end_matches('}').parse::<f64>().unwrap()
        };
        let d = first_note_ms(0.045) - first_note_ms(0.0);
        assert!((d - 45.0).abs() <= 17.0, "{d}");
    }

    #[test]
    fn a_note_is_shown_in_the_frame_that_appears_when_it_sounds() {
        // every frame is read 12 ms before it appears; notes start at 0.5 s, 0.5 + 2/3 s ...
        let mut p = play();
        p.set_song_origin_ms(1000.0);
        let mut t = 0.0;
        while !p.ended() {
            let appears = 1000.0 + t * 1000.0 + 12.0;
            p.frame(t, appears - 12.0).unwrap();
            p.presented(appears);
            t += 1.0 / 60.0;
        }
        let tr = p.trace().unwrap();
        let first = tr.lines().find(|l| l.contains("\"note_start\"")).unwrap();
        let at: f64 = first.split("\"t_ms\":").nth(1).unwrap().trim_end_matches('}').parse().unwrap();
        // song time 0.5 s sounds at 1500 ms; without the look-ahead the frame would be 1512 or later
        assert!((at - 1500.0).abs() <= DEFAULT_PERIOD_MS, "{at}");
        let sorted_delay = p.lookahead_s() * 1000.0;
        assert!((sorted_delay - 12.0).abs() < 1.0, "{sorted_delay}");
    }
}
