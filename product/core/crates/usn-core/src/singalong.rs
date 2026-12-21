// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Singing a plain audio file that is not prepared yet: its own audio and, when line times exist
//! (embedded `SYLT` or a sidecar `.lrc`, [`usn_library::lyrics`]), its lyrics line by line; no notes,
//! no score. The result is the lyrics-only [`Song`] model, so the play screen and the timeline need
//! nothing special. The preparation of the song is queued after it (`App::sing_along_ended`).
//! Reads files: call it off the frame loop.

use crate::decode;
use crate::wav::Mix;
use crate::song::Song;
use std::path::Path;

/// The sing-along song of the audio file at `audio` with its audio decoded at `rate`, and the event
/// id naming why the audio could not be used as is. `Err` carries a catalogued code.
pub fn load(audio: &Path, title: &str, artist: &str, rate: u32) -> Result<(Song, Mix, Option<&'static str>), String> {
    let synced = usn_library::lyrics::read(audio);
    let (mix, fallback) = decode::load_song(audio, [None, None], rate).map_err(String::from)?;
    let duration_s = mix.base.frames() as f64 / f64::from(rate);
    let name = audio.file_name().map_or_else(|| "audio".into(), |n| n.to_string_lossy());
    let song = Song::sing_along(title, artist, &name, synced.as_ref(), duration_s)?;
    Ok((song, mix, fallback))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn loads_the_audio_with_its_sidecar_lines_and_without_them() {
        let dir = std::env::temp_dir().join(format!("usn-singalong-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).unwrap();
        let samples: Vec<i16> = (0..44_100 * 3).map(|i| ((f64::from(i) * 0.06).sin() * 8000.0) as i16).collect();
        std::fs::write(dir.join("tune.wav"), crate::wav::encode(44_100, 1, &samples)).unwrap();
        let (song, mix, _) = load(&dir.join("tune.wav"), "tune", "", 48_000).unwrap();
        assert_eq!(song.sing_along.map(|s| s.lines), Some(0));
        assert!((mix.base.frames() as f64 / 48_000.0 - 3.0).abs() < 0.01);
        std::fs::write(dir.join("tune.lrc"), "[00:00.50]one\n[00:01.50]two\n").unwrap();
        let (song, _, _) = load(&dir.join("tune.wav"), "tune", "", 48_000).unwrap();
        assert_eq!(song.sing_along.map(|s| (s.lines, s.source.map(|s| s.id()))), Some((2, Some("lrc"))));
        std::fs::write(dir.join("broken.wav"), b"not audio").unwrap();
        assert!(load(&dir.join("broken.wav"), "b", "", 48_000).is_err());
        std::fs::remove_dir_all(&dir).unwrap();
    }
}
