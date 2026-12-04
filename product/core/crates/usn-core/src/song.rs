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
    end_s: f64,
    source: Vec<u8>,
    /// Highscore key of this file and the sung voice (`usn_loop::highscore_key`).
    pub key: String,
    /// `media.audio` of the model (path relative to the `.txt`).
    pub audio: String,
    /// Per line of the voice: start time (s) of each note, document order.
    pub lines: Vec<Vec<f64>>,
    /// The notes of the voice for the score, document order.
    pub notes: Vec<score::Note>,
}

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

    /// Select a voice without changing the song identity or its source bytes.
    pub fn select_voice(&mut self, voice: usize) -> Result<(), String> {
        let parsed = json::parse(&self.model).map_err(|_| "model-invalid".to_string())?;
        let id = match voice { 0 => "P1", 1 => "P2", _ => return Err("model-invalid".into()) };
        let index = arr(parsed.get("voices")).iter().position(|v| matches!(v.get("id"), Some(Json::Str(s)) if s == id)).ok_or("model-invalid")?;
        *self = Self::from_txt_voice(&self.source, index)?;
        Ok(())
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
        let lines = arr(voice.get("lines"))
            .iter()
            .map(|l| {
                arr(l.get("notes"))
                    .iter()
                    .filter_map(|n| if let Some(Json::Num(s, _)) = n.get("start_s") { Some(*s) } else { None })
                    .collect()
            })
            .collect();
        let num = |n: &Json, k: &str| match n.get(k) {
            Some(Json::Num(v, _)) => Some(*v),
            _ => None,
        };
        let notes = arr(voice.get("lines"))
            .iter()
            .flat_map(|l| arr(l.get("notes")))
            .filter_map(|n| {
                let kind = match n.get("kind") {
                    Some(Json::Str(k)) => k.clone(),
                    _ => return None,
                };
                Some(score::Note { start_s: num(n, "start_s")?, duration_s: num(n, "duration_s")?, pitch: num(n, "pitch")?, kind })
            })
            .collect();
        let end_s = voices
            .iter()
            .flat_map(|v| arr(v.get("lines")))
            .flat_map(|l| arr(l.get("notes")))
            .filter_map(|n| Some(num(n, "start_s")? + num(n, "duration_s")?))
            .fold(0.0, f64::max);
        Ok(Song { model, voice: voice_index, voice_count: voices.len(), player, choices, end_s, source: bytes.to_vec(), key, audio, lines, notes })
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
        assert_eq!(s.notes.len(), 3);
        assert_eq!((s.notes[2].pitch, s.notes[2].kind.as_str()), (58.0, "normal"));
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
    fn defect_input_is_rejected_with_a_reason_code() {
        assert_eq!(Song::from_txt(b"").unwrap_err(), "RC-TXT-FILE-EMPTY");
        assert!(Song::from_txt(b"#BPM:240\n").unwrap_err().starts_with("RC-"));
    }
}
