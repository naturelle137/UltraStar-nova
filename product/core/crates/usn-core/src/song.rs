// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! A song in the product: classic `.txt` -> song model v0 (usn-codec), validated (usn-songmodel),
//! then read only through the model. The timeline (usn-timeline) and the presentation trace
//! derive everything from the model JSON, never from the `.txt` (DR-IF01, DR-IF02).

use usn_codec::json::{self, float, Json};
use crate::score;
use usn_codec::Status;

/// A validated song model v0 and what the presentation layer needs from the selected voice.
#[derive(Debug, Clone)]
pub struct Song {
    model: String,
    pub voice: usize,
    pub voice_count: usize,
    pub player: String,
    /// Which of the selectable duet voices `P1` and `P2` the song has.
    pub choices: [bool; 2],
    /// Latest note end (s) of all voices: without `#END` the song ends here, whichever voice is sung.
    pub(crate) end_s: f64,
    pub(crate) note_spans: Vec<(f64, f64)>,
    source: Vec<u8>,
    /// Highscore key of this file and the sung voice (`usn_loop::highscore_key`).
    pub key: String,
    /// `media.audio` of the model (path relative to the `.txt`).
    pub audio: String,
    /// `[#INSTRUMENTAL, #VOCALS]` (paths relative to the `.txt`).
    pub stems: [Option<String>; 2],
    /// `media.video` (`#VIDEO`, path relative to the `.txt`) and `timing.video_gap_s` (`#VIDEOGAP`,
    /// 0 without): the video plays at `video_gap_s` + song time (UltraStar Deluxe semantics, VID-05).
    pub video: Option<String>,
    pub video_gap_s: f64,
    /// Per line of the voice: start time (s) of each note, document order.
    pub lines: Vec<Vec<f64>>,
    /// Per line of the voice: end time (s) of its last note (the start of its first note when empty).
    pub line_ends: Vec<f64>,
    /// Reference contour of a song prepared from plain audio: scored in contour mode (ADR-0034).
    contour: Option<score::Contour>,
    /// A song sung without preparation: lyric lines only, no notes, never scored ([`Song::sing_along`]).
    pub sing_along: Option<SingAlong>,
    /// Key change in semitones (#862): the notes of the model and the contour are moved by it.
    semitones: i8,
}

/// What a sing-along song has to show.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct SingAlong {
    /// Lines with start times; 0: only a placeholder runs across the song (Open Mic).
    pub lines: usize,
    /// Where the times come from.
    pub source: Option<usn_library::lyrics::Source>,
}

/// Time of one beat of a sing-along song's model: 10 ms (`#BPM` 1500), the resolution of an `.lrc`.
const SING_ALONG_BPM: u32 = 1500;
const SING_ALONG_BEAT_S: f64 = 15.0 / SING_ALONG_BPM as f64;
/// A line stays on show at most this long after its start; a longer gap to the next line is an
/// instrumental part.
const SING_ALONG_LINE_MAX_S: f64 = 8.0;

fn arr(v: Option<&Json>) -> &[Json] {
    match v {
        Some(Json::Arr(a)) => a,
        _ => &[],
    }
}

impl Song {
    /// `Err` carries a catalogued code (codec reason code, `model-invalid`).
    pub fn from_txt(bytes: &[u8]) -> Result<Song, String> {
        Self::from_txt_voice(bytes, 0)
    }

    /// The lyrics-only model of a plain audio file of `duration_s` seconds: each synced line is one
    /// freestyle note that spans the line (the sweep across it), so the play screen and the timeline
    /// work as for any song; there is no pitch, so nothing can be scored. Without line times a single
    /// placeholder note runs across the whole song (Open Mic). Lines that start after the audio ends
    /// are dropped. `Err` carries a catalogued code.
    pub fn sing_along(title: &str, artist: &str, audio: &str, synced: Option<&usn_library::lyrics::Synced>, duration_s: f64) -> Result<Song, String> {
        if !(duration_s.is_finite() && duration_s > 0.0) {
            return Err("audio-unreadable".into());
        }
        let header = |v: &str| v.chars().map(|c| if c.is_control() { ' ' } else { c }).collect::<String>().trim().to_string();
        let end_beat = (duration_s / SING_ALONG_BEAT_S).floor() as i64;
        let mut starts: Vec<(i64, &str)> = Vec::new();
        for l in synced.map_or(&[][..], |s| &s.lines) {
            let b = (l.start_ms as f64 / 1000.0 / SING_ALONG_BEAT_S).round() as i64;
            // two lines never start on the same beat; a line past the end of the audio is another release's
            let b = starts.last().map_or(b, |(p, _)| b.max(p + 2));
            if b + 2 <= end_beat {
                starts.push((b, l.text.as_str()));
            }
        }
        let mut body = String::new();
        let max_beats = (SING_ALONG_LINE_MAX_S / SING_ALONG_BEAT_S) as i64;
        if starts.is_empty() {
            body.push_str(&format!("F 0 {} 0 ♪\n", (end_beat - 1).max(1)));
        }
        for (i, (b, text)) in starts.iter().enumerate() {
            let next = starts.get(i + 1).map_or(end_beat, |(n, _)| *n);
            let len = (next - 1 - b).min(max_beats).max(1);
            if i > 0 {
                body.push_str(&format!("- {}\n", b - 1));
            }
            body.push_str(&format!("F {b} {len} 0 {text}\n"));
        }
        let txt = format!(
            "#VERSION:1.0.0\n#TITLE:{}\n#ARTIST:{}\n#AUDIO:{}\n#BPM:{SING_ALONG_BPM}\n#GAP:0\n#END:{}\n{body}E\n",
            header(title),
            header(artist),
            header(audio),
            (duration_s * 1000.0).floor() as i64
        );
        let mut song = Self::from_txt(txt.as_bytes())?;
        song.sing_along = Some(SingAlong { lines: starts.len(), source: synced.filter(|_| !starts.is_empty()).map(|s| s.source) });
        Ok(song)
    }

    /// Select a voice without changing the song identity or its source bytes.
    pub fn select_voice(&mut self, voice: usize) -> Result<(), String> {
        let parsed = json::parse(&self.model).map_err(|_| "model-invalid".to_string())?;
        let id = match voice { 0 => "P1", 1 => "P2", _ => return Err("model-invalid".into()) };
        let index = arr(parsed.get("voices")).iter().position(|v| matches!(v.get("id"), Some(Json::Str(s)) if s == id)).ok_or("model-invalid")?;
        let contour = self.contour.take();
        let semitones = self.semitones;
        *self = Self::from_txt_voice(&self.source, index)?;
        self.contour = contour;
        self.semitones = 0;
        self.transpose(semitones)
    }

    /// Key change in semitones the song is in (0: the original).
    pub fn semitones(&self) -> i8 {
        self.semitones
    }

    /// Put the song in the key `semitones` (-6..=6) away from the original: every note pitch of
    /// the model and the reference contour of a prepared song move by it, so the highway shows the
    /// notes and the score judges the singing against the same shifted targets (#862). Absolute,
    /// not cumulative; 0 leaves the original model text untouched.
    pub fn transpose(&mut self, semitones: i8) -> Result<(), String> {
        if semitones.unsigned_abs() > crate::shift::MAX_KEY as u8 {
            return Err("key-out-of-range".into());
        }
        let delta = semitones - self.semitones;
        if delta == 0 {
            return Ok(());
        }
        let mut model: serde_json::Value = serde_json::from_str(&self.model).map_err(|_| "model-invalid".to_string())?;
        for voice in model.get_mut("voices").and_then(|v| v.as_array_mut()).into_iter().flatten() {
            for line in voice.get_mut("lines").and_then(|l| l.as_array_mut()).into_iter().flatten() {
                for note in line.get_mut("notes").and_then(|n| n.as_array_mut()).into_iter().flatten() {
                    if let Some(p) = note.get("pitch").and_then(serde_json::Value::as_f64) {
                        note["pitch"] = serde_json::json!(p + f64::from(delta));
                    }
                }
            }
        }
        self.model = serde_json::to_string(&model).map_err(|_| "model-invalid".to_string())?;
        if let Some(c) = self.contour.take() {
            self.contour = Some(score::Contour::new(c.shifted(f64::from(delta))));
        }
        self.semitones = semitones;
        Ok(())
    }

    /// Score this song in contour mode against the reference contour `text` (`usn.contour-ref/0`).
    pub fn set_contour(&mut self, text: &str) -> Result<(), String> {
        let track = usn_scoring::load_contour(text)?;
        self.contour = Some(score::Contour::new(if self.semitones == 0 { track } else { track.shifted(f64::from(self.semitones)) }));
        Ok(())
    }

    /// Prototype (player voice, #760): `(start_s, end_s, midi)` of the sung notes of the selected
    /// voice, in time order; freestyle and rap notes have no pitch to correct to and are left out.
    pub fn note_targets(&self) -> Vec<(f64, f64, f64)> {
        let Ok(parsed) = json::parse(&self.model) else { return Vec::new() };
        let voices = arr(parsed.get("voices"));
        let Some(voice) = voices.get(self.voice) else { return Vec::new() };
        let num = |n: &Json, k: &str| match n.get(k) {
            Some(Json::Num(v, _)) if v.is_finite() => Some(*v),
            _ => None,
        };
        let mut out: Vec<(f64, f64, f64)> = arr(voice.get("lines"))
            .iter()
            .flat_map(|l| arr(l.get("notes")))
            .filter(|n| !matches!(n.get("kind"), Some(Json::Str(k)) if k == "freestyle" || k.starts_with("rap")))
            .filter_map(|n| {
                let s = num(n, "start_s")?;
                Some((s, s + num(n, "duration_s")?, num(n, "pitch")?))
            })
            .collect();
        out.sort_by(|a, b| a.0.total_cmp(&b.0));
        out
    }

    /// The song is scored in contour mode (selected by its origin, never by a setting).
    pub fn is_contour(&self) -> bool {
        self.contour.is_some()
    }

    fn from_txt_voice(bytes: &[u8], voice_index: usize) -> Result<Song, String> {
        let report = usn_codec::parse(bytes);
        let (status, model) = (report.status(), report.model_json);
        let model = match (status, model) {
            (Status::Fatal, _) | (_, None) => {
                return Err(report.reasons.first().map_or("model-invalid", |r| r.code).to_string())
            }
            (_, Some(m)) => m,
        };
        match usn_songmodel::check_text(&model) {
            Ok(r) if r.valid => {}
            _ => return Err("model-invalid".into()),
        }
        let parsed = json::parse(&model).map_err(|_| "model-invalid".to_string())?;
        let audio = match parsed.get("media").and_then(|m| m.get("audio")) {
            Some(Json::Str(s)) => s.clone(),
            _ => return Err("model-invalid".into()),
        };
        let stems = ["accompaniment", "vocals"].map(|k| match parsed.get("media").and_then(|m| m.get(k)) {
            Some(Json::Str(s)) => Some(s.clone()),
            _ => None,
        });
        let video = match parsed.get("media").and_then(|m| m.get("video")) {
            Some(Json::Str(s)) if !s.is_empty() => Some(s.clone()),
            // a song prepared from a bare video before `#VIDEO` was written: the file is its own picture
            _ if usn_library::is_video(&audio) => Some(audio.clone()),
            _ => None,
        };
        let video_gap_s = match parsed.get("timing").and_then(|t| t.get("video_gap_s")) {
            Some(Json::Num(v, _)) if v.is_finite() => *v,
            _ => 0.0,
        };
        let voices = arr(parsed.get("voices"));
        let voice = voices.get(voice_index).ok_or("model-invalid")?;
        let player = match voice.get("id") { Some(Json::Str(id)) => id.clone(), _ => return Err("model-invalid".into()) };
        let duet_voice = match voice.get("id") {
            Some(Json::Str(id)) if voices.len() > 1 => Some(id.as_str()),
            _ => None,
        };
        let key = usn_loop::highscore_key(bytes, duet_voice);
        let has = |id: &str| voices.iter().any(|v| matches!(v.get("id"), Some(Json::Str(s)) if s == id));
        let choices = [has("P1"), has("P2")];
        let lines: Vec<Vec<f64>> = arr(voice.get("lines"))
            .iter()
            .map(|l| {
                arr(l.get("notes"))
                    .iter()
                    .filter_map(|n| if let Some(Json::Num(s, _)) = n.get("start_s") { Some(*s) } else { None })
                    .collect()
            })
            .collect();
        let line_ends: Vec<f64> = arr(voice.get("lines"))
            .iter()
            .zip(&lines)
            .map(|(l, starts): (&Json, &Vec<f64>)| {
                let end = arr(l.get("notes")).iter().filter_map(|n| match (n.get("start_s"), n.get("duration_s")) {
                    (Some(Json::Num(s, _)), Some(Json::Num(d, _))) => Some(s + d),
                    _ => None,
                });
                end.fold(starts.first().copied().unwrap_or(0.0), f64::max)
            })
            .collect();
        let num = |n: &Json, k: &str| match n.get(k) {
            Some(Json::Num(v, _)) => Some(*v),
            _ => None,
        };
        let note_spans: Vec<(f64, f64)> = voices
            .iter()
            .flat_map(|v| arr(v.get("lines")))
            .flat_map(|l| arr(l.get("notes")))
            .filter_map(|n| { let start = num(n, "start_s")?; Some((start, start + num(n, "duration_s")?)) })
            .collect();
        let end_s = note_spans.iter().map(|(_, end)| *end).fold(0.0, f64::max);
        Ok(Song { sing_along: None, model, voice: voice_index, voice_count: voices.len(), player, choices, end_s, note_spans, source: bytes.to_vec(), key, audio, stems, video, video_gap_s, lines, line_ends, contour: None, semitones: 0 })
    }

    /// Rules v1 score of the selected voice for the sung `frames` (song time, DR-IF07); in contour
    /// mode for a song prepared from plain audio.
    pub fn score(&self, frames: &[usn_pitch::Frame]) -> Result<score::Score, String> {
        score::score(&self.model, &self.player, frames, self.contour.as_ref())
    }

    pub fn score_difficulty(&self, frames: &[usn_pitch::Frame], difficulty: &'static str) -> Result<score::Score, String> {
        score::score_difficulty(&self.model, &self.player, frames, self.contour.as_ref(), difficulty)
    }

    /// [`Song::score`] as a run of the live score, off the calling thread.
    pub fn score_live(&self, live: &mut score::LiveScore, frames: &[usn_pitch::Frame]) {
        self.score_live_difficulty(live, frames, "normal");
    }

    pub fn score_live_difficulty(&self, live: &mut score::LiveScore, frames: &[usn_pitch::Frame], difficulty: &'static str) {
        live.start(&self.model, &self.player, frames, self.contour.as_ref(), difficulty);
    }

    /// Where a performance without points lost them (#565): the frames reaching the scorer, their
    /// voiced share and the time span against the song's, for the Godot log of a real microphone run.
    pub fn frame_report(&self, frames: &[usn_pitch::Frame]) -> String {
        let voiced: Vec<_> = frames.iter().filter(|f| f.voiced).collect();
        let t = |f: Option<&&usn_pitch::Frame>| f.map_or("-".into(), |f| format!("{:.2}", f.t_s));
        format!(
            "{} frames, {} voiced (first {} s, last {} s), frames {}..{} s, song ends {:.2} s, voice {}",
            frames.len(),
            voiced.len(),
            t(voiced.first()),
            t(voiced.last()),
            frames.first().map_or("-".into(), |f| format!("{:.2}", f.t_s)),
            frames.last().map_or("-".into(), |f| format!("{:.2}", f.t_s)),
            self.end_s,
            self.player
        )
    }

    pub fn note_count(&self) -> usize {
        self.lines.iter().map(Vec::len).sum()
    }

    /// Timeline frame at song time `t_s` (the audio clock) as JSON text, see usn-timeline.
    pub fn frame(&self, t_s: f64, window_s: f64) -> Result<String, String> {
        let req = format!(
            "{{\"model\":{},\"voice\":{},\"time_s\":{},\"window_s\":{},\"fallback_end_s\":{}}}",
            self.model,
            self.voice,
            float(t_s),
            float(window_s),
            float(self.end_s)
        );
        usn_timeline::respond(&req)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const TXT: &str = "#VERSION:1.0.0\n#TITLE:T\n#ARTIST:A\n#AUDIO:x.wav\n#BPM:240\n#GAP:500\n: 0 4 0 ba\n: 8 4 2 ko\n- 16\n: 20 4 -2 mi\nE\n";

    #[test]
    fn a_song_of_a_bare_video_without_the_tag_shows_that_video_and_a_tag_wins() {
        let bare = TXT.replace("x.wav", "x.mp4");
        let s = Song::from_txt(bare.as_bytes()).unwrap();
        assert_eq!((s.video.as_deref(), s.video_gap_s), (Some("x.mp4"), 0.0));
        let tagged = bare.replace("#BPM", "#VIDEO:clip.mp4\n#VIDEOGAP:2\n#BPM");
        let t = Song::from_txt(tagged.as_bytes()).unwrap();
        assert_eq!((t.video.as_deref(), t.video_gap_s), (Some("clip.mp4"), 2.0));
        assert_eq!(Song::from_txt(TXT.as_bytes()).unwrap().video, None);
    }

    #[test]
    fn reads_notes_through_the_model_and_frames_from_it() {
        let s = Song::from_txt(TXT.as_bytes()).unwrap();
        assert_eq!(s.audio, "x.wav");
        assert_eq!(s.key, usn_loop::sha256::hex(TXT.as_bytes()));
        let duet = TXT.replace(": 0 4 0 ba", "P1\n: 0 4 0 ba").replace("E\n", "P2\n: 0 4 0 du\nE\n");
        let mut d = Song::from_txt(duet.as_bytes()).unwrap();
        assert!(d.key.len() == 64 && d.key != usn_loop::sha256::hex(duet.as_bytes()), "per voice");
        let first_key = d.key.clone();
        assert_eq!(d.voice_count, 2);
        d.select_voice(1).unwrap();
        assert_ne!(d.key, first_key);
        assert!(d.frame(0.6, 4.0).unwrap().contains("\"text\":\"du\""));
        assert!(d.select_voice(2).is_err());
        assert_eq!(d.voice, 1);
        let reverse = TXT.replace(": 0 4 0 ba", "P2\n: 0 4 0 ba").replace("E\n", "P1\n: 0 4 0 du\nE\n");
        let mut r = Song::from_txt(reverse.as_bytes()).unwrap();
        r.select_voice(1).unwrap();
        assert_eq!(r.player, "P2");
        assert_eq!(r.voice, 0);
        r.select_voice(0).unwrap();
        assert_eq!(r.player, "P1");
        assert_eq!(r.voice, 1);
        assert_eq!((s.lines.len(), s.note_count()), (2, 3));
        assert!((s.lines[0][1] - 0.5 - 0.5).abs() < 1e-9, "{:?}", s.lines); // gap 0.5 s + beat 8 * 62.5 ms
        let f = s.frame(0.6, 4.0).unwrap();
        assert!(f.contains("\"active\":true") && f.contains("\"text\":\"ba\""), "{f}");
    }

    #[test]
    fn a_duet_without_end_tag_ends_with_its_later_voice_for_either_choice() {
        let duet = "#VERSION:1.0.0\n#TITLE:T\n#ARTIST:A\n#AUDIO:x.wav\n#BPM:240\n#GAP:0\nP1\n: 0 4 0 ba\nP2\n: 0 64 0 du\nE\n";
        let mut s = Song::from_txt(duet.as_bytes()).unwrap();
        assert_eq!(s.choices, [true, true]);
        for voice in [0, 1] {
            s.select_voice(voice).unwrap();
            assert!(s.frame(3.9, 4.0).unwrap().contains("\"song_end\":false"), "voice {voice}");
            assert!(s.frame(4.0, 4.0).unwrap().contains("\"song_end\":true"), "voice {voice}");
        }
        assert_eq!(Song::from_txt(duet.replace("P2", "P3").as_bytes()).unwrap().choices, [true, false]);
    }

    #[test]
    fn difficulties_apply_to_the_same_performance() {
        let txt = "#VERSION:1.0.0\n#TITLE:T\n#ARTIST:A\n#AUDIO:x.wav\n#BPM:240\n#GAP:0\n: 0 16 0 ba\nE\n";
        let s = Song::from_txt(txt.as_bytes()).unwrap();
        let frames: Vec<_> = (0..100).map(|i| usn_pitch::Frame {
            t_s: f64::from(i) * 0.01, voiced: true,
            f0_hz: Some(261.625565 * 2f64.powf(1.5 / 12.0)), confidence: 1.0, onset: false,
        }).collect();
        let easy = s.score_difficulty(&frames, "easy").unwrap();
        let normal = s.score_difficulty(&frames, "normal").unwrap();
        let hard = s.score_difficulty(&frames, "hard").unwrap();
        assert_eq!((easy.points, normal.points, hard.points), (10_000, 0, 0));
        assert_eq!((easy.difficulty, easy.rule()), ("easy", "1"));
    }

    #[test]
    fn scores_the_selected_voice_with_rules_v0() {
        // P1 holds C4, P2 holds G4, both for beats 0..16 (1 s); G4 is sung
        let duet = "#VERSION:1.0.0\n#TITLE:T\n#ARTIST:A\n#AUDIO:x.wav\n#BPM:240\n#GAP:0\nP1\n: 0 16 0 ba\nP2\n: 0 16 7 du\nF 16 4 0 la\nE\n";
        let g4: Vec<_> = (0..60)
            .map(|i| usn_pitch::Frame { t_s: f64::from(i) * 0.02, voiced: true, f0_hz: Some(391.995), confidence: 1.0, onset: false })
            .collect();
        let mut s = Song::from_txt(duet.as_bytes()).unwrap();
        let p1 = s.score(&g4).unwrap();
        assert_eq!((p1.points, p1.pitch_percent, p1.notes), (0, 0, 1));
        s.select_voice(1).unwrap();
        let p2 = s.score(&g4).unwrap();
        assert_eq!((p2.points, p2.note_points, p2.line_bonus, p2.pitch_percent, p2.notes), (10_000, 9000, 1000, 100, 1));
        assert_eq!(s.score(&[]).unwrap().points, 0);
    }

    #[test]
    fn a_song_with_a_contour_is_scored_against_it_not_the_note_pitches() {
        // the note says C4 (261.6 Hz) for 1 s; the contour says G4 there, and G4 is sung
        let txt = "#VERSION:1.0.0\n#TITLE:T\n#ARTIST:A\n#AUDIO:x.wav\n#BPM:240\n#GAP:0\n: 0 16 0 ba\nE\n";
        let frames = |hz: f64| -> Vec<usn_pitch::Frame> {
            (0..60).map(|i| usn_pitch::Frame { t_s: f64::from(i) * 0.02, voiced: true, f0_hz: Some(hz), confidence: 1.0, onset: false }).collect()
        };
        let contour = r#"{"schema":"usn.contour-ref/0","frames":[[0.0,391.995,null],[1.2,null,null]]}"#;
        let mut s = Song::from_txt(txt.as_bytes()).unwrap();
        assert!(!s.is_contour());
        let notes = s.score(&frames(261.626)).unwrap();
        assert_eq!((notes.points, notes.contour, notes.mode(), notes.rule()), (10_000, false, "notes", "1"));
        s.set_contour(contour).unwrap();
        assert!(s.is_contour());
        let c = s.score(&frames(391.995)).unwrap();
        assert_eq!((c.points, c.contour, c.mode(), c.rule()), (10_000, true, "contour", "1-contour"));
        assert_eq!(s.score(&frames(261.626)).unwrap().points, 0, "the note pitch is not read");
        // the contour survives the choice of a voice; a pitch track is not a contour
        s.select_voice(0).unwrap();
        assert!(s.is_contour());
        assert!(s.set_contour(r#"{"schema":"usn.pitch-track/0","frames":[]}"#).is_err());
        // no voiced reference: nothing to score, never a score by note pitch
        s.set_contour(r#"{"schema":"usn.contour-ref/0","frames":[]}"#).unwrap();
        assert_eq!(s.score(&frames(261.626)).unwrap().points, 0);
    }

    #[test]
    fn frame_report_names_the_stage_that_lost_the_points() {
        let s = Song::from_txt(TXT.as_bytes()).unwrap();
        let fr = |t_s, voiced| usn_pitch::Frame { t_s, voiced, f0_hz: voiced.then_some(220.0), confidence: 1.0, onset: false };
        let report = s.frame_report(&[fr(0.5, false), fr(9.0, true), fr(9.5, true)]);
        assert!(report.starts_with("3 frames, 2 voiced (first 9.00 s, last 9.50 s), frames 0.50..9.50 s, song ends "), "{report}");
        assert!(s.frame_report(&[]).starts_with("0 frames, 0 voiced (first - s, last - s), frames -..- s"));
    }

    #[test]
    fn a_sing_along_song_has_one_sweeping_line_per_synced_line_and_no_notes_to_score() {
        use usn_library::lyrics::{Line, Source, Synced};
        let l = |ms, t: &str| Line { start_ms: ms, text: t.into() };
        let synced = Synced { source: Source::Lrc, lines: vec![l(1000, "First line"), l(4000, "Second line"), l(4000, "Same time"), l(40_000, "Past the end"), l(20_000, "Late")] };
        let mut synced2 = synced.clone();
        synced2.lines.sort_by_key(|x| x.start_ms);
        let song = Song::sing_along("T", "A\nB", "a song.mp3", Some(&synced2), 30.0).unwrap();
        assert_eq!(song.sing_along, Some(SingAlong { lines: 4, source: Some(Source::Lrc) }));
        assert!(song.note_targets().is_empty(), "no pitch to sing or score");
        let f: usn_codec::json::Json = usn_codec::json::parse(&song.frame(2.0, 4.0).unwrap()).unwrap();
        let text = |k: &str| match f.get(k).and_then(|l| l.get("text")) { Some(Json::Str(s)) => s.clone(), _ => String::new() };
        assert_eq!((text("line").as_str(), text("next_line").as_str()), ("First line", "Second line"));
        let frac = |t: f64| match usn_codec::json::parse(&song.frame(t, 4.0).unwrap()).unwrap().get("sung_fraction") { Some(Json::Num(v, _)) => *v, _ => -1.0 };
        assert!((frac(2.4) - 1.4 / 2.99).abs() < 0.02, "sweeps across the line up to the next one: {}", frac(2.4));
        // the line ends before the next one, at most 8 s after its start; the song runs to the end of the audio
        let g: usn_codec::json::Json = usn_codec::json::parse(&song.frame(13.0, 4.0).unwrap()).unwrap();
        assert!(matches!(g.get("line"), Some(Json::Null)), "an instrumental gap shows no line");
        let end = |t: f64| matches!(usn_codec::json::parse(&song.frame(t, 4.0).unwrap()).unwrap().get("song_end"), Some(Json::Bool(true)));
        assert!(!end(29.9) && end(30.0));
        assert_eq!(song.score(&[]).map(|s| s.points).unwrap_or(0), 0);
    }

    #[test]
    fn a_sing_along_song_without_line_times_runs_a_placeholder_across_the_audio() {
        let song = Song::sing_along("T", "A", "x.flac", None, 61.5).unwrap();
        assert_eq!(song.sing_along, Some(SingAlong { lines: 0, source: None }));
        assert_eq!(song.note_count(), 1);
        let f = usn_codec::json::parse(&song.frame(30.0, 4.0).unwrap()).unwrap();
        assert!(matches!(f.get("song_duration_s"), Some(Json::Num(d, _)) if (*d - 61.5).abs() < 0.01));
        assert!(Song::sing_along("T", "A", "x.flac", None, 0.0).is_err());
    }

    #[test]
    fn defect_input_is_rejected_with_a_reason_code() {
        assert_eq!(Song::from_txt(b"").unwrap_err(), "RC-TXT-FILE-EMPTY");
        assert!(Song::from_txt(b"#BPM:240\n").unwrap_err().starts_with("RC-"));
    }

    #[test]
    fn a_key_change_moves_the_notes_the_targets_and_the_contour_together() {
        let txt = "#VERSION:1.0.0\n#TITLE:T\n#ARTIST:A\n#AUDIO:x.wav\n#BPM:240\n#GAP:0\n: 0 16 0 ba\nE\n";
        let sung = |hz: f64| -> Vec<usn_pitch::Frame> {
            (0..60).map(|i| usn_pitch::Frame { t_s: f64::from(i) * 0.02, voiced: true, f0_hz: Some(hz), confidence: 1.0, onset: false }).collect()
        };
        let c4 = 261.626;
        let up = |st: f64| c4 * (st / 12.0).exp2();
        let mut s = Song::from_txt(txt.as_bytes()).unwrap();
        let original = s.score(&sung(c4)).unwrap().points;
        assert_eq!(original, 10_000);
        assert!(s.transpose(7).is_err() && s.transpose(-7).is_err());
        s.transpose(3).unwrap();
        assert_eq!(s.semitones(), 3);
        // the song is now sung 3 semitones up; the original pitch no longer scores
        assert_eq!(s.score(&sung(up(3.0))).unwrap().points, 10_000);
        assert_eq!(s.score(&sung(c4)).unwrap().points, 0);
        // the highway shows the shifted pitch
        assert!(s.frame(0.1, 4.0).unwrap().contains("\"pitch\":63"), "{}", s.frame(0.1, 4.0).unwrap());
        // absolute, not cumulative; a voice choice and a later contour keep the key
        s.transpose(-2).unwrap();
        s.select_voice(0).unwrap();
        assert_eq!((s.semitones(), s.score(&sung(up(-2.0))).unwrap().points), (-2, 10_000));
        s.set_contour(r#"{"schema":"usn.contour-ref/0","frames":[[0.0,391.995,null],[1.2,null,null]]}"#).unwrap();
        assert_eq!(s.score(&sung(391.995 * (-2.0f64 / 12.0).exp2())).unwrap().points, 10_000);
        s.transpose(2).unwrap();
        assert_eq!(s.score(&sung(391.995 * (2.0f64 / 12.0).exp2())).unwrap().points, 10_000);
        // back to 0: the original model
        let mut o = Song::from_txt(txt.as_bytes()).unwrap();
        o.transpose(4).unwrap();
        o.transpose(0).unwrap();
        assert_eq!(o.score(&sung(c4)).unwrap().points, 10_000);
    }
}
