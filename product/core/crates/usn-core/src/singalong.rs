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
use std::io::Read;
use std::path::Path;
use std::process::{Command, Stdio};
use std::time::{Duration, Instant};

/// How long the online lookup may take after the audio is decoded; then the song starts without text.
pub const LOOKUP_TIMEOUT: Duration = Duration::from_secs(4);

/// The sing-along song of the audio file at `audio` with its audio decoded at `rate`, and the event
/// id naming why the audio could not be used as is. `Err` carries a catalogued code.
///
/// `lookup` is the worker command (launcher or `USN_PREP_CMD`) when online lyrics are allowed: a song
/// without local line times then gets LRCLIB `syncedLyrics` through the light `lyrics-lookup` call
/// (no separation), bounded by [`LOOKUP_TIMEOUT`]; on timeout or failure it starts without text (#829).
pub fn load(audio: &Path, title: &str, artist: &str, rate: u32, lookup: Option<&[String]>) -> Result<(Song, Mix, Option<&'static str>), String> {
    let mut synced = usn_library::lyrics::read(audio);
    let (mix, fallback) = decode::load_song(audio, [None, None], rate).map_err(String::from)?;
    let duration_s = mix.base.frames() as f64 / f64::from(rate);
    if synced.is_none() {
        synced = lookup.and_then(|cmd| online(cmd, title, artist, duration_s, LOOKUP_TIMEOUT));
    }
    let name = audio.file_name().map_or_else(|| "audio".into(), |n| n.to_string_lossy());
    let song = Song::sing_along(title, artist, &name, synced.as_ref(), duration_s)?;
    Ok((song, mix, fallback))
}

/// Line-synced lyrics of the song from the worker's `lyrics-lookup`; `None` on any failure or
/// when `timeout` passes (the worker is killed then).
pub fn online(cmd: &[String], title: &str, artist: &str, duration_s: f64, timeout: Duration) -> Option<usn_library::lyrics::Synced> {
    let mut child = Command::new(cmd.first()?)
        .args(&cmd[1..])
        .args(["lyrics-lookup", "--artist", artist, "--title", title, "--duration", &format!("{duration_s:.3}"), "--timeout", &format!("{:.1}", timeout.as_secs_f64())])
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()
        .ok()?;
    let mut pipe = child.stdout.take()?;
    let reader = std::thread::spawn(move || {
        let mut out = String::new();
        let _ = pipe.by_ref().take(4 << 20).read_to_string(&mut out);
        out
    });
    let deadline = Instant::now() + timeout;
    loop {
        match child.try_wait() {
            Ok(Some(status)) if status.success() => break,
            Ok(Some(_)) | Err(_) => return None,
            Ok(None) if Instant::now() >= deadline => {
                let _ = child.kill();
                let _ = child.wait();
                return None;
            }
            Ok(None) => std::thread::sleep(Duration::from_millis(20)),
        }
    }
    parse_lookup(&reader.join().ok()?)
}

fn parse_lookup(out: &str) -> Option<usn_library::lyrics::Synced> {
    let v: serde_json::Value = serde_json::from_str(out.lines().last()?).ok()?;
    let lines: Vec<usn_library::lyrics::Line> = v["lines"]
        .as_array()?
        .iter()
        .filter_map(|l| Some(usn_library::lyrics::Line { start_ms: l["start_ms"].as_u64()?, text: l["text"].as_str()?.to_string() }))
        .collect();
    (!lines.is_empty()).then_some(usn_library::lyrics::Synced { source: usn_library::lyrics::Source::Online, lines })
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
        let (song, mix, _) = load(&dir.join("tune.wav"), "tune", "", 48_000, None).unwrap();
        assert_eq!(song.sing_along.map(|s| s.lines), Some(0));
        assert!((mix.base.frames() as f64 / 48_000.0 - 3.0).abs() < 0.01);
        std::fs::write(dir.join("tune.lrc"), "[00:00.50]one\n[00:01.50]two\n").unwrap();
        let (song, _, _) = load(&dir.join("tune.wav"), "tune", "", 48_000, None).unwrap();
        assert_eq!(song.sing_along.map(|s| (s.lines, s.source.map(|s| s.id()))), Some((2, Some("lrc"))));
        std::fs::write(dir.join("broken.wav"), b"not audio").unwrap();
        assert!(load(&dir.join("broken.wav"), "b", "", 48_000, None).is_err());
        std::fs::remove_dir_all(&dir).unwrap();
    }

    fn fake(dir: &Path, body: &str) -> Vec<String> {
        let sh = dir.join("fake.sh");
        std::fs::write(&sh, format!("#!/bin/sh\n{body}\n")).unwrap();
        vec!["sh".into(), sh.to_string_lossy().into_owned()]
    }

    #[test]
    fn an_unprepared_song_gets_online_lines_unless_it_has_its_own_or_the_lookup_is_late() {
        let dir = std::env::temp_dir().join(format!("usn-singalong-online-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).unwrap();
        let samples: Vec<i16> = (0..44_100 * 3).map(|i| ((f64::from(i) * 0.06).sin() * 8000.0) as i16).collect();
        std::fs::write(dir.join("tune.wav"), crate::wav::encode(44_100, 1, &samples)).unwrap();
        let args = dir.join("args.txt");
        let ok = fake(&dir, &format!("echo \"$@\" > {}\necho '{{\"lines\":[{{\"start_ms\":500,\"text\":\"one\"}},{{\"start_ms\":1500,\"text\":\"two\"}}],\"stamp\":{{}}}}'", args.display()));
        let lines = |song: Song| song.sing_along.map(|s| (s.lines, s.source.map(|s| s.id())));
        let (song, _, _) = load(&dir.join("tune.wav"), "Tune", "Band", 48_000, Some(&ok)).unwrap();
        assert_eq!(lines(song), Some((2, Some("online"))));
        let asked = std::fs::read_to_string(&args).unwrap();
        assert!(asked.contains("lyrics-lookup --artist Band --title Tune --duration 3.000"), "{asked}");
        // offline (no command): no text, and the worker is never started
        let (song, _, _) = load(&dir.join("tune.wav"), "Tune", "Band", 48_000, None).unwrap();
        assert_eq!(lines(song), Some((0, None)));
        // local line times win over the lookup
        std::fs::write(dir.join("tune.lrc"), "[00:00.50]own\n").unwrap();
        let (song, _, _) = load(&dir.join("tune.wav"), "Tune", "Band", 48_000, Some(&ok)).unwrap();
        assert_eq!(lines(song), Some((1, Some("lrc"))));
        std::fs::remove_file(dir.join("tune.lrc")).unwrap();
        // a late worker is killed at the timeout, an empty answer and a crash give no text
        let slow = fake(&dir, "sleep 30");
        let t = Instant::now();
        assert!(online(&slow, "Tune", "Band", 3.0, Duration::from_millis(300)).is_none());
        assert!(t.elapsed() < Duration::from_secs(5));
        assert!(online(&fake(&dir, "echo '{\"lines\":[],\"stamp\":{}}'"), "T", "B", 3.0, LOOKUP_TIMEOUT).is_none());
        assert!(online(&fake(&dir, "exit 1"), "T", "B", 3.0, LOOKUP_TIMEOUT).is_none());
        std::fs::remove_dir_all(&dir).unwrap();
    }
}
