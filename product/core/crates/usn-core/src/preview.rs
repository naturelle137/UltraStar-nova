// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Audio preview of the focused song in the song selection (issue #613).
//!
//! - [`Preview`] (render thread): starts the preview of the focused song once the focus rested
//!   [`DEBOUNCE_MS`], fades the old one out when the focus moves, stops on request. It never waits:
//!   a worker thread per preview reads the song, finds the start ([`crate::preview_start`]),
//!   seeks there and streams decoded, resampled chunks through a bounded channel.
//! - [`Mixer`] (audio callback): plays the voices with the fade-in, the fade-out and the volume.
//!   It takes chunks with `try_recv` only; when the worker is late it plays silence and the song
//!   position does not move. A finished voice and its last chunk are freed in the callback.
//!
//! The preview has its own output and touches neither the audio clock of the game, the capture,
//! scoring nor the event log.

use crate::audio::RATE;
use crate::decode::Resampler;
use crate::platform::monotonic_ns;
use crate::preview_start::{self, Header, Range};
use serde_json::{json, Value};
use std::fs::File;
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, AtomicU32, AtomicU64, Ordering};
use std::sync::mpsc::{channel, sync_channel, Receiver, Sender, SyncSender, TryRecvError};
use std::sync::{Arc, OnceLock};
use symphonia::core::codecs::audio::AudioDecoderOptions;
use symphonia::core::formats::probe::Hint;
use symphonia::core::formats::{FormatOptions, SeekMode, SeekTo, TrackType};
use symphonia::core::io::MediaSourceStream;
use symphonia::core::meta::MetadataOptions;
use symphonia::core::units::Time;

/// The focus has to rest this long before its preview starts (upstream `PREVIEW_DEBOUNCE_MS`).
pub const DEBOUNCE_MS: u64 = 150;
/// Fade-in of a starting preview (upstream default `PreviewFading` 3 s).
pub const FADE_IN_S: f64 = 3.0;
/// Fade-out of a preview the focus left, and before the preview end.
pub const FADE_OUT_S: f64 = 0.3;
/// Volume steps of the setting in % (upstream `IPreviewVolumeVals`); 0 is Off.
pub const VOLUMES: [u8; 13] = [0, 3, 5, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100];
/// Default volume (upstream default `PreviewVolume`).
pub const DEFAULT_VOLUME: u8 = 30;
/// Decoded chunks a worker may be ahead of the output (one chunk: one packet of the file).
const CHUNKS: usize = 48;
/// Voices the mixer holds at most (the newest, plus ones still fading out).
const MAX_VOICES: usize = 4;

const FADE_IN: f32 = (FADE_IN_S * RATE as f64) as f32;
const FADE_OUT: f32 = (FADE_OUT_S * RATE as f64) as f32;

/// The volume step after `v`; after 100 % comes Off.
pub fn next_volume(v: u8) -> u8 {
    VOLUMES.iter().copied().find(|s| *s > v).unwrap_or(0)
}

/// The volume step before `v`; before Off comes 100 %.
pub fn prev_volume(v: u8) -> u8 {
    VOLUMES.iter().copied().rev().find(|s| *s < v).unwrap_or(*VOLUMES.last().unwrap_or(&100))
}

/// Where the focused song's audio comes from.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Media {
    /// A song folder: its `.txt` names the audio file.
    Folder(PathBuf),
    /// A plain audio or video file, with the `.txt` of its preparation if it has one.
    File { audio: PathBuf, txt: Option<PathBuf> },
}

/// State shared by the render thread, the worker and the mixer for one preview.
#[derive(Debug, Default)]
pub struct VoiceCtl {
    /// The focus left: fade out and end.
    stop: AtomicBool,
    /// Frames of the song played (fade-in and the shown position).
    played: AtomicU64,
    /// Frames from the start to the preview end; `u64::MAX` until known.
    total: AtomicU64,
    /// Monotonic ns of the first sample played; 0 before.
    first_ns: AtomicU64,
    /// The mixer let it go.
    done: AtomicBool,
    /// The song could not be read: silent, nothing else happens.
    failed: AtomicBool,
    range: OnceLock<Range>,
    /// The video of the song and its `#VIDEOGAP` (issue #614); `None` when it has none.
    video: OnceLock<Option<(PathBuf, f64)>>,
}

impl VoiceCtl {
    fn new() -> Arc<Self> {
        let c = Self::default();
        c.total.store(u64::MAX, Ordering::Relaxed);
        Arc::new(c)
    }
}

/// One preview as the mixer plays it: interleaved stereo at [`RATE`].
pub struct Voice {
    rx: Receiver<Vec<f32>>,
    chunk: Vec<f32>,
    at: usize,
    played: u64,
    /// Output frames into the fade-out and its starting gain.
    fade: Option<(u64, f32)>,
    ctl: Arc<VoiceCtl>,
}

impl Voice {
    fn gain(&self) -> f32 {
        let total = self.ctl.total.load(Ordering::Relaxed);
        let fade_in = (self.played as f32 / FADE_IN).min(1.0);
        let before_end = if total == u64::MAX { 1.0 } else { (total.saturating_sub(self.played) as f32 / FADE_OUT).min(1.0) };
        fade_in * before_end
    }

    /// Next stereo frame; `None` when there is none yet. `Err` when the voice is over.
    fn next(&mut self) -> Result<Option<[f32; 2]>, ()> {
        if self.at + 1 >= self.chunk.len() {
            match self.rx.try_recv() {
                Ok(c) => {
                    self.chunk = c;
                    self.at = 0;
                }
                Err(TryRecvError::Empty) => return Ok(None),
                Err(TryRecvError::Disconnected) => return Err(()),
            }
            if self.chunk.len() < 2 {
                return Ok(None);
            }
        }
        let f = [self.chunk[self.at], self.chunk[self.at + 1]];
        self.at += 2;
        Ok(Some(f))
    }
}

/// The preview mixer; [`Mixer::fill`] runs in the audio callback.
pub struct Mixer {
    voices: Vec<Voice>,
    incoming: Receiver<Voice>,
    volume: Arc<AtomicU32>,
}

impl Mixer {
    /// Fill interleaved `channels`-channel output.
    pub fn fill(&mut self, out: &mut [f32], channels: usize) {
        let channels = channels.max(1);
        out.fill(0.0);
        while let Ok(v) = self.incoming.try_recv() {
            if self.voices.len() >= MAX_VOICES {
                let old = self.voices.remove(0);
                old.ctl.done.store(true, Ordering::Relaxed);
            }
            self.voices.push(v);
        }
        let volume = self.volume.load(Ordering::Relaxed) as f32 / 100.0;
        for v in &mut self.voices {
            if v.ctl.stop.load(Ordering::Relaxed) && v.fade.is_none() {
                v.fade = Some((0, v.gain()));
            }
            for frame in out.chunks_mut(channels) {
                let total = v.ctl.total.load(Ordering::Relaxed);
                // a fading voice keeps the gain it had and falls from there
                let env = match &mut v.fade {
                    Some((n, g0)) => {
                        *n += 1;
                        *g0 * (1.0 - *n as f32 / FADE_OUT)
                    }
                    None => v.gain(),
                };
                if (v.fade.is_some() && env <= 0.0) || v.played >= total {
                    v.ctl.done.store(true, Ordering::Relaxed);
                    break;
                }
                let s = match v.next() {
                    Ok(Some(s)) => s,
                    Ok(None) => continue,
                    Err(()) => {
                        v.ctl.done.store(true, Ordering::Relaxed);
                        break;
                    }
                };
                if v.played == 0 {
                    v.ctl.first_ns.store(monotonic_ns().max(1), Ordering::Relaxed);
                }
                v.played += 1;
                let g = volume * env;
                if channels == 1 {
                    frame[0] += (s[0] + s[1]) * 0.5 * g;
                } else {
                    frame[0] += s[0] * g;
                    frame[1] += s[1] * g;
                }
            }
            v.ctl.played.store(v.played, Ordering::Relaxed);
        }
        self.voices.retain(|v| !v.ctl.done.load(Ordering::Relaxed));
    }
}

/// The preview of one song as the render thread follows it.
struct Playing {
    key: String,
    ctl: Arc<VoiceCtl>,
    requested_ns: u64,
    reported: bool,
}

/// Where the playing preview is, for the video background (issue #614).
#[derive(Debug, Clone, PartialEq)]
pub struct Clock {
    pub key: String,
    /// Song time of the preview audio (s): the clock of the video.
    pub pos_s: f64,
    /// Since the first sample was handed to the output (ms).
    pub audible_ms: u64,
    /// The video file and its `#VIDEOGAP` (s); `None` when the song has none.
    pub video: Option<(PathBuf, f64)>,
}

/// What [`Preview::poll_started`] reports once per preview that became audible.
#[derive(Debug, Clone, PartialEq)]
pub struct Started {
    pub key: String,
    pub range: Range,
    /// From the start request (end of the rest) to the first sample handed to the output.
    pub latency_ms: f64,
}

/// Starts, fades and stops previews on the render thread.
pub struct Preview {
    tx: Sender<Voice>,
    volume: Arc<AtomicU32>,
    focus: Option<String>,
    since_ms: u64,
    current: Option<Playing>,
    /// Voices the focus left, until the mixer let them go.
    leaving: Vec<Arc<VoiceCtl>>,
    /// Previews started since this one was made.
    pub started: u64,
}

impl Preview {
    /// A preview and the mixer that plays it (hand it to an output).
    pub fn new() -> (Preview, Mixer) {
        let (tx, incoming) = channel();
        let volume = Arc::new(AtomicU32::new(u32::from(DEFAULT_VOLUME)));
        let mixer = Mixer { voices: Vec::with_capacity(MAX_VOICES + 1), incoming, volume: Arc::clone(&volume) };
        (Preview { tx, volume, focus: None, since_ms: 0, current: None, leaving: Vec::new(), started: 0 }, mixer)
    }

    /// Per frame: `want` is the focused song (none: nothing to play, e.g. the screen is left),
    /// `volume` the setting in %. Starts the preview of a focus that rested [`DEBOUNCE_MS`].
    pub fn update(&mut self, now_ms: u64, want: Option<(String, Media)>, volume: u8) {
        self.volume.store(u32::from(volume.min(100)), Ordering::Relaxed);
        let key = want.as_ref().map(|w| w.0.clone());
        if key != self.focus {
            self.focus = key.clone();
            self.since_ms = now_ms;
        }
        if volume == 0 || self.current.as_ref().is_some_and(|c| Some(&c.key) != key.as_ref()) {
            self.stop();
        }
        let Some((key, media)) = want else { return };
        if self.current.is_none() && volume > 0 && now_ms.saturating_sub(self.since_ms) >= DEBOUNCE_MS {
            self.start(key, media);
        }
        self.leaving.retain(|c| !c.done.load(Ordering::Relaxed));
    }

    /// Fade the playing preview out.
    pub fn stop(&mut self) {
        if let Some(c) = self.current.take() {
            c.ctl.stop.store(true, Ordering::Relaxed);
            self.leaving.push(c.ctl);
        }
    }

    /// Nothing is audible or about to be.
    pub fn idle(&self) -> bool {
        self.current.is_none() && self.leaving.iter().all(|c| c.done.load(Ordering::Relaxed))
    }

    fn start(&mut self, key: String, media: Media) {
        let ctl = VoiceCtl::new();
        let (tx, rx) = sync_channel(CHUNKS);
        let worker = Arc::clone(&ctl);
        let spawned = std::thread::Builder::new().name("usn-preview".into()).spawn(move || {
            // a decoder panic on a damaged file ends this preview only
            let ok = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| stream(&media, &tx, &worker))).unwrap_or(Err("panic"));
            if ok.is_err() {
                worker.failed.store(true, Ordering::Relaxed);
            }
        });
        if spawned.is_err() {
            ctl.failed.store(true, Ordering::Relaxed);
        }
        let voice = Voice { rx, chunk: Vec::new(), at: 0, played: 0, fade: None, ctl: Arc::clone(&ctl) };
        let _ = self.tx.send(voice);
        self.started += 1;
        self.current = Some(Playing { key, ctl, requested_ns: monotonic_ns(), reported: false });
    }

    /// The playing preview became audible: once per preview.
    pub fn poll_started(&mut self) -> Option<Started> {
        let c = self.current.as_mut().filter(|c| !c.reported)?;
        let first = c.ctl.first_ns.load(Ordering::Relaxed);
        let range = *c.ctl.range.get()?;
        if first == 0 {
            return None;
        }
        c.reported = true;
        Some(Started { key: c.key.clone(), range, latency_ms: first.saturating_sub(c.requested_ns) as f64 / 1e6 })
    }

    /// The playing preview once it is audible and its song was read; `None` otherwise (also while
    /// it fades out after the focus moved).
    pub fn clock(&self) -> Option<Clock> {
        let c = self.current.as_ref()?;
        let first = c.ctl.first_ns.load(Ordering::Relaxed);
        let range = c.ctl.range.get()?;
        if first == 0 || c.ctl.done.load(Ordering::Relaxed) {
            return None;
        }
        let played = c.ctl.played.load(Ordering::Relaxed);
        Some(Clock {
            key: c.key.clone(),
            pos_s: range.start_s + played as f64 / f64::from(RATE),
            audible_ms: monotonic_ns().saturating_sub(first) / 1_000_000,
            video: c.ctl.video.get().cloned().flatten(),
        })
    }

    /// State for the control interface.
    pub fn to_json(&self) -> Value {
        let current = self.current.as_ref().map(|c| {
            let range = c.ctl.range.get();
            let played = c.ctl.played.load(Ordering::Relaxed);
            let first = c.ctl.first_ns.load(Ordering::Relaxed);
            json!({
                "song": c.key,
                "rule": range.map(|r| r.rule.id()),
                "start_ms": range.map(|r| (r.start_s * 1000.0).round() as i64),
                "end_ms": range.map(|r| (r.end_s * 1000.0).round() as i64),
                "pos_ms": range.map(|r| (r.start_s * 1000.0 + played as f64 * 1000.0 / f64::from(RATE)).round() as i64),
                "audible": first != 0 && !c.ctl.done.load(Ordering::Relaxed),
                "failed": c.ctl.failed.load(Ordering::Relaxed),
                "latency_ms": (first != 0).then(|| first.saturating_sub(c.requested_ns) as f64 / 1e6),
            })
        });
        json!({
            "volume": self.volume.load(Ordering::Relaxed),
            "started": self.started,
            "current": current,
            "fading": self.leaving.iter().filter(|c| !c.done.load(Ordering::Relaxed)).count(),
        })
    }
}

/// The video of a song (issue #614), with `#VIDEOGAP` (0 without): `#VIDEO` beside the `.txt`;
/// else the audio file itself when it is a video container (PFS-30); else a video beside the
/// audio file: the one with its stem, or the folder's only video next to its only audio file.
pub fn video_of(dir: Option<&std::path::Path>, song: Option<&crate::song::Song>, audio: &std::path::Path) -> Option<(PathBuf, f64)> {
    let gap = song.map_or(0.0, |s| s.video_gap_s);
    if let (Some(dir), Some(v)) = (dir, song.and_then(|s| s.video.as_ref())) {
        return Some((dir.join(v), gap));
    }
    let name = audio.file_name()?.to_str()?;
    if usn_library::is_video(name) {
        return Some((audio.to_path_buf(), gap));
    }
    let folder = audio.parent()?;
    let media: Vec<String> = std::fs::read_dir(folder).ok()?.flatten().filter_map(|f| f.file_name().into_string().ok()).filter(|n| usn_library::is_media(n)).collect();
    let videos: Vec<&String> = media.iter().filter(|n| usn_library::is_video(n)).collect();
    let stem = audio.file_stem()?.to_str()?;
    let same = videos.iter().find(|v| std::path::Path::new(v.as_str()).file_stem().and_then(|s| s.to_str()) == Some(stem));
    let only = (videos.len() == 1 && media.len() == 2).then(|| videos[0]);
    same.copied().or(only).map(|v| (folder.join(v), gap))
}

/// The `.txt` (if any), the audio file and the video (if any) of `media`.
#[allow(clippy::type_complexity)]
fn resolve(media: &Media) -> Result<(Option<Vec<u8>>, PathBuf, Option<(PathBuf, f64)>), &'static str> {
    match media {
        Media::Folder(dir) => {
            let txt = crate::songlist::txt_in(dir).ok_or("song-unreadable")?;
            let bytes = std::fs::read(&txt).map_err(|_| "song-unreadable")?;
            let song = crate::song::Song::from_txt(&bytes).map_err(|_| "song-unreadable")?;
            let audio = dir.join(&song.audio);
            let video = video_of(Some(dir), Some(&song), &audio);
            Ok((Some(bytes), audio, video))
        }
        Media::File { audio, txt } => {
            let bytes = txt.as_ref().and_then(|t| std::fs::read(t).ok());
            let song = bytes.as_deref().and_then(|b| crate::song::Song::from_txt(b).ok());
            let dir = txt.as_ref().and_then(|t| t.parent());
            let video = video_of(dir, song.as_ref(), audio);
            Ok((bytes, audio.clone(), video))
        }
    }
}

/// Worker: read the song, find the range, seek, then decode and send chunks until the end or
/// until the voice is gone (the send fails).
fn stream(media: &Media, tx: &SyncSender<Vec<f32>>, ctl: &VoiceCtl) -> Result<(), &'static str> {
    let (txt, audio, video) = resolve(media)?;
    let _ = ctl.video.set(video);
    let header = txt.as_deref().map(Header::parse);
    let file = File::open(&audio).map_err(|_| "audio-unreadable")?;
    let mut hint = Hint::new();
    if let Some(ext) = audio.extension().and_then(|e| e.to_str()) {
        hint.with_extension(ext);
    }
    let mss = MediaSourceStream::new(Box::new(file), Default::default());
    let mut format = symphonia::default::get_probe()
        .probe(&hint, mss, FormatOptions::default(), MetadataOptions::default())
        .map_err(|_| "audio-unreadable")?;
    let track = format.default_track(TrackType::Audio).ok_or("audio-unreadable")?;
    let (id, frames, tb) = (track.id, track.num_frames, track.time_base);
    let params = track.codec_params.as_ref().and_then(|p| p.audio()).ok_or("audio-unreadable")?.clone();
    let src = params.sample_rate.filter(|r| (8_000..=192_000).contains(r)).ok_or("audio-unreadable")?;
    let len_s = frames.map_or(0.0, |f| f as f64 / f64::from(src));
    let range = preview_start::range(header.as_ref(), len_s);
    let _ = ctl.range.set(range);
    if range.end_s > range.start_s {
        ctl.total.store(((range.end_s - range.start_s) * f64::from(RATE)) as u64, Ordering::Relaxed);
    }
    let mut decoder = symphonia::default::get_codecs()
        .make_audio_decoder(&params, &AudioDecoderOptions::default())
        .map_err(|_| "audio-unreadable")?;
    // source frames still to drop before the start (after the seek: up to the required time)
    let mut skip = (range.start_s * f64::from(src)) as u64;
    let mut required = None;
    if range.start_s > 0.0 {
        let to = SeekTo::Time { time: Time::try_from_secs_f64(range.start_s).ok_or("audio-unreadable")?, track_id: Some(id) };
        if let Ok(s) = format.seek(SeekMode::Accurate, to) {
            decoder.reset();
            required = Some(s.required_ts.get());
            skip = 0;
        }
    }
    let ts_frames = |ts: i64| -> i64 {
        match tb.and_then(|tb| tb.calc_time(symphonia::core::units::Timestamp::new(ts))) {
            Some(t) => (t.as_nanos() * i128::from(src) / 1_000_000_000) as i64,
            None => ts,
        }
    };
    let mut resampler: Option<(Resampler, usize)> = None;
    let mut chunk = Vec::new();
    loop {
        let packet = match format.next_packet() {
            Ok(Some(p)) => p,
            Ok(None) | Err(_) => break,
        };
        if packet.track_id != id {
            continue;
        }
        let Ok(buf) = decoder.decode(&packet) else { continue };
        let ch = buf.spec().channels().count();
        if !(1..=2).contains(&ch) || buf.spec().rate() != src {
            return Err("audio-unreadable");
        }
        chunk.resize(buf.samples_interleaved(), 0.0);
        buf.copy_to_slice_interleaved(&mut chunk);
        let n = (chunk.len() / ch) as u64;
        let mut from = skip.min(n);
        skip -= from;
        if let Some(req) = required {
            let behind = ts_frames(req) - ts_frames(packet.pts.get());
            from = from.max(behind.clamp(0, n as i64) as u64);
            if behind < n as i64 {
                required = None;
            }
        }
        let (r, rch) = resampler.get_or_insert_with(|| (Resampler::new(src, RATE, ch), ch));
        if *rch != ch {
            return Err("audio-unreadable");
        }
        r.push(&chunk[from as usize * ch..]);
        let out = r.take();
        if out.is_empty() {
            continue;
        }
        let stereo = if ch == 1 { out.iter().flat_map(|s| [*s, *s]).collect() } else { out };
        if tx.send(stereo).is_err() {
            return Ok(()); // the voice is gone: latest request wins
        }
    }
    if let Some((r, ch)) = resampler {
        let out = r.finish();
        let stereo = if ch == 1 { out.iter().flat_map(|s| [*s, *s]).collect() } else { out };
        let _ = tx.send(stereo);
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::Duration;

    fn tmp(name: &str) -> PathBuf {
        let d = std::env::temp_dir().join(format!("usn-preview-{}-{name}", std::process::id()));
        let _ = std::fs::remove_dir_all(&d);
        std::fs::create_dir_all(&d).unwrap();
        d
    }

    fn missing(key: &str) -> Option<(String, Media)> {
        Some((key.into(), Media::File { audio: PathBuf::from("/nonexistent/usn-preview.wav"), txt: None }))
    }

    #[test]
    fn video_is_the_videotag_beside_the_txt_else_a_video_audio_file_with_the_gap() {
        let d = tmp("video");
        let txt = |tags: &str, audio: &str| format!("#VERSION:1.1.0\n#TITLE:T\n#ARTIST:A\n#AUDIO:{audio}\n#BPM:300\n#GAP:0\n{tags}: 0 4 0 la\nE\n");
        let cases = [
            ("#VIDEO:clip.mp4\n#VIDEOGAP:-1.5\n", "song.ogg", Some(("clip.mp4", -1.5))),
            ("#VIDEO:clip.mp4\n", "song.ogg", Some(("clip.mp4", 0.0))),
            ("", "song.ogg", None),
            ("#VIDEOGAP:2\n", "song.mp4", Some(("song.mp4", 2.0))),
        ];
        for (tags, audio, want) in cases {
            std::fs::write(d.join("song.txt"), txt(tags, audio)).unwrap();
            let (_, a, video) = resolve(&Media::Folder(d.clone())).unwrap();
            assert_eq!(a, d.join(audio));
            assert_eq!(video, want.map(|(f, g)| (d.join(f), g)), "{tags} {audio}");
        }
        // a bare video file (PFS-30) is its own video; a bare audio file has none of its own
        let file = |name: &str| Media::File { audio: d.join(name), txt: None };
        assert_eq!(resolve(&file("x.MOV")).unwrap().2, Some((d.join("x.MOV"), 0.0)));
        assert_eq!(resolve(&file("x.mp3")).unwrap().2, None);
        // a video beside the audio: the folder's only one next to its only audio file, else the
        // one with the audio's stem
        let bare = tmp("video-bare");
        std::fs::write(bare.join("Song.flac"), b"").unwrap();
        std::fs::write(bare.join("Clip.mp4"), b"").unwrap();
        let flac = Media::File { audio: bare.join("Song.flac"), txt: None };
        assert_eq!(resolve(&flac).unwrap().2, Some((bare.join("Clip.mp4"), 0.0)));
        std::fs::write(bare.join("Other.mp3"), b"").unwrap();
        assert_eq!(resolve(&flac).unwrap().2, None, "two audio files: whose video is it?");
        std::fs::write(bare.join("Song.m4v"), b"").unwrap();
        assert_eq!(resolve(&flac).unwrap().2, Some((bare.join("Song.m4v"), 0.0)));
    }

    #[test]
    fn volume_steps_follow_upstream_and_wrap_to_off() {
        assert_eq!(next_volume(0), 3);
        assert_eq!(next_volume(30), 40);
        assert_eq!(next_volume(35), 40);
        assert_eq!(next_volume(100), 0);
        assert!(VOLUMES.contains(&DEFAULT_VOLUME));
    }

    #[test]
    fn only_a_focus_that_rested_starts_and_a_moved_focus_fades_out() {
        let (mut p, _m) = Preview::new();
        p.update(0, missing("a"), 30);
        p.update(100, missing("b"), 30); // scrolled on before the rest
        p.update(200, missing("c"), 30);
        p.update(340, missing("c"), 30);
        assert_eq!(p.started, 0);
        p.update(350, missing("c"), 30);
        assert_eq!(p.started, 1);
        assert_eq!(p.current.as_ref().map(|c| c.key.as_str()), Some("c"));
        // the same focus does not start again, also after the preview ended
        p.update(5000, missing("c"), 30);
        assert_eq!(p.started, 1);
        let ctl = Arc::clone(&p.current.as_ref().unwrap().ctl);
        p.update(5001, missing("d"), 30);
        assert!(ctl.stop.load(Ordering::Relaxed));
        assert!(p.current.is_none());
        p.update(5200, None, 30); // the screen is left before d rested
        assert_eq!(p.started, 1);
    }

    #[test]
    fn volume_off_plays_nothing_and_stops_the_playing_preview() {
        let (mut p, _m) = Preview::new();
        p.update(0, missing("a"), 0);
        p.update(1000, missing("a"), 0);
        assert_eq!(p.started, 0);
        p.update(2000, missing("a"), 30);
        assert_eq!(p.started, 1);
        p.update(2001, missing("a"), 0);
        assert!(p.current.is_none());
    }

    /// A voice fed with constant 1.0 samples.
    fn constant(ctl: &Arc<VoiceCtl>, frames: usize) -> Voice {
        let (tx, rx) = sync_channel(1);
        tx.send(vec![1.0; frames * 2]).unwrap();
        std::mem::forget(tx); // stays connected
        Voice { rx, chunk: Vec::new(), at: 0, played: 0, fade: None, ctl: Arc::clone(ctl) }
    }

    fn mixer(volume: u32) -> (Sender<Voice>, Mixer) {
        let (tx, incoming) = channel();
        (tx, Mixer { voices: Vec::new(), incoming, volume: Arc::new(AtomicU32::new(volume)) })
    }

    #[test]
    fn fade_in_takes_three_seconds_and_fade_out_a_third_of_a_second() {
        let (tx, mut m) = mixer(100);
        let ctl = VoiceCtl::new();
        tx.send(constant(&ctl, RATE as usize * 4)).unwrap();
        let mut out = vec![0.0f32; RATE as usize * 2]; // 1 s stereo
        m.fill(&mut out, 2);
        assert_eq!(out[0], 0.0);
        assert!((out[out.len() - 1] - 1.0 / 3.0).abs() < 1e-3, "{}", out[out.len() - 1]);
        assert!(out.windows(2).all(|w| w[1] >= w[0] - 1e-6), "rises monotonically");
        ctl.stop.store(true, Ordering::Relaxed);
        let mut out = vec![0.0f32; RATE as usize * 2];
        m.fill(&mut out, 2);
        let cut = (FADE_OUT_S * RATE as f64) as usize * 2;
        assert!(out[0] <= 1.0 / 3.0 + 1e-3 && out[0] > 0.3);
        assert!(out[cut..].iter().all(|s| *s == 0.0), "silent after the fade-out");
        assert!(out.windows(2).all(|w| w[1] <= w[0] + 1e-6), "no click: falls monotonically");
        assert!(ctl.done.load(Ordering::Relaxed));
        assert!(m.voices.is_empty());
    }

    #[test]
    fn the_end_fades_out_volume_scales_and_off_is_silent() {
        let (tx, mut m) = mixer(30);
        let ctl = VoiceCtl::new();
        let total = RATE as u64 * 4;
        ctl.total.store(total, Ordering::Relaxed);
        tx.send(constant(&ctl, total as usize)).unwrap();
        let mut out = vec![0.0f32; RATE as usize * 2 * 5];
        m.fill(&mut out, 2);
        let peak = out.iter().copied().fold(0.0f32, f32::max);
        assert!(peak <= 0.3 + 1e-4 && peak > 0.25, "{peak}");
        let fade = FADE_OUT as usize;
        assert!((out[(total as usize - fade) * 2] - 0.3).abs() < 1e-3);
        assert!(out[(total as usize - 1) * 2] < 1e-3);
        assert!(out[(total as usize - fade) * 2..total as usize * 2].windows(2).all(|w| w[1] <= w[0] + 1e-6));
        assert!(out[total as usize * 2..].iter().all(|s| *s == 0.0), "no loop");
        assert_eq!(ctl.played.load(Ordering::Relaxed), total);
        let (tx, mut m) = mixer(0);
        tx.send(constant(&VoiceCtl::new(), 1000)).unwrap();
        let mut out = vec![0.0f32; 4000];
        m.fill(&mut out, 2);
        assert!(out.iter().all(|s| *s == 0.0));
    }

    #[test]
    fn a_late_worker_is_silence_without_moving_the_song() {
        let (tx, mut m) = mixer(100);
        let ctl = VoiceCtl::new();
        let (ctx, rx) = sync_channel(4);
        tx.send(Voice { rx, chunk: Vec::new(), at: 0, played: 0, fade: None, ctl: Arc::clone(&ctl) }).unwrap();
        let mut out = vec![0.0f32; 960];
        m.fill(&mut out, 2);
        assert_eq!(ctl.played.load(Ordering::Relaxed), 0);
        assert_eq!(ctl.first_ns.load(Ordering::Relaxed), 0);
        ctx.send(vec![0.5; 200]).unwrap();
        m.fill(&mut out, 2);
        assert_eq!(ctl.played.load(Ordering::Relaxed), 100);
        drop(ctx); // the worker ended: the voice is over once its data is played
        m.fill(&mut out, 2);
        assert!(ctl.done.load(Ordering::Relaxed));
    }

    /// 16-bit WAV whose left channel counts seconds: sample value = second / 100.
    fn seconds_wav(path: &std::path::Path, rate: u32, secs: u32) {
        let samples: Vec<i16> =
            (0..rate * secs).flat_map(|i| [((i / rate) as f32 / 100.0 * 32767.0) as i16, 0]).collect();
        std::fs::write(path, crate::wav::encode(rate, 2, &samples)).unwrap();
    }

    fn first_samples(media: Media) -> (Vec<f32>, Range) {
        let ctl = VoiceCtl::new();
        let (tx, rx) = sync_channel(CHUNKS);
        let worker = Arc::clone(&ctl);
        let t = std::thread::spawn(move || stream(&media, &tx, &worker));
        let mut c = Vec::new();
        while c.len() < 4000 {
            c.extend(rx.recv_timeout(Duration::from_secs(10)).expect("a chunk"));
        }
        drop(rx);
        t.join().unwrap().unwrap();
        (c, *ctl.range.get().unwrap())
    }

    #[test]
    fn the_worker_seeks_to_the_start_point_of_the_txt() {
        let d = tmp("seek");
        seconds_wav(&d.join("a.wav"), 44_100, 20);
        std::fs::write(d.join("s.txt"), "#TITLE:T\n#ARTIST:A\n#AUDIO:a.wav\n#BPM:300\n#GAP:0\n#PREVIEWSTART:7\n: 0 4 0 la\nE\n").unwrap();
        let (c, r) = first_samples(Media::Folder(d.clone()));
        assert_eq!((r.start_s, r.end_s, r.rule.id()), (7.0, 20.0, "previewstart"));
        // second 7 (resampled to 48 kHz; the first frames sit in the filter's run-in)
        assert!(c.len() > 400);
        let v = c[200];
        assert!((v - 0.07).abs() < 0.002, "{v}");
        // a plain file without .txt: a quarter in (5 s)
        let (c, r) = first_samples(Media::File { audio: d.join("a.wav"), txt: None });
        assert_eq!((r.start_s, r.rule.id()), (5.0, "quarter"));
        assert!((c[200] - 0.05).abs() < 0.002, "{}", c[200]);
        let _ = std::fs::remove_dir_all(&d);
    }

    #[test]
    fn unreadable_audio_fails_silently() {
        let d = tmp("bad");
        std::fs::write(d.join("a.mp3"), b"not audio at all").unwrap();
        let ctl = VoiceCtl::new();
        let (tx, _rx) = sync_channel(1);
        assert!(stream(&Media::File { audio: d.join("a.mp3"), txt: None }, &tx, &ctl).is_err());
        assert!(stream(&Media::Folder(d.join("none")), &tx, &ctl).is_err());
        let _ = std::fs::remove_dir_all(&d);
    }
}
