// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Video of the focused song as the background of the song selection (issue #614, UID-S3).
//!
//! Behaviour after UltraStar Deluxe `TScreenSong` (`VIDEO_PREVIEW_DELAY_MS`, video position
//! `VideoGAP + AudioPlayback.Position`), own implementation: the video opens once the audio
//! preview has been audible for [`DELAY_MS`] and the focus is still there; it follows the preview
//! audio as its clock; it fades in over the blurred cover and fades out when the focus moves, the
//! preview stops, or the video ends or fails (the cover stays, the audio goes on).

use crate::player::{live_decoders, Frame, Player, Stats};
use serde_json::{json, Value};
use std::path::PathBuf;

/// The audio preview has to be audible this long before the video opens (upstream 1000 ms).
pub const DELAY_MS: u64 = 1000;
/// Fade-in of the video over the cover.
pub const FADE_IN_S: f64 = 0.5;
/// Fade-out when the focus moves or the video ends (as the audio preview's fade-out).
pub const FADE_OUT_S: f64 = 0.3;
/// The background is drawn dimmed behind a scrim: frames are scaled down to fit this.
pub const MAX_W: u32 = 960;
pub const MAX_H: u32 = 540;

/// Video time for an audio position: `#VIDEOGAP` + song time of the audio (UltraStar Deluxe
/// semantics, VID-05). A positive gap skips the start of the video; a negative one shows the
/// cover until the audio reaches `-gap`.
pub fn video_time(gap_s: f64, audio_s: f64) -> f64 {
    gap_s + audio_s
}

/// The audio preview as the background sees it.
#[derive(Debug, Clone, PartialEq)]
pub struct Clock {
    pub key: String,
    /// Song time of the preview audio (s).
    pub pos_s: f64,
    /// Since the preview became audible (ms).
    pub audible_ms: u64,
    /// The song's video and `#VIDEOGAP` (s); `None` when it has none.
    pub video: Option<(PathBuf, f64)>,
}

struct Slot {
    key: String,
    gap: f64,
    /// `None`: the song has no video (the cover stays).
    player: Option<Player>,
    /// How the closed player ended (`ended`/`failed`), its error and counters.
    closed: Option<(&'static str, Option<String>, Stats)>,
    alpha: f64,
    video_s: f64,
}

impl Slot {
    /// A frame is on show and more may come (or the last one is still due).
    fn visible(&self) -> bool {
        self.player.as_ref().is_some_and(|p| p.current().is_some() && !p.finished())
    }
}

/// The song selection's video background.
#[derive(Default)]
pub struct Background {
    current: Option<Slot>,
    /// The video the focus left, while it fades out (frozen on its last frame).
    leaving: Option<Slot>,
    /// Videos opened since this background was made.
    pub opened: u64,
}

impl Background {
    pub fn new() -> Background {
        Background::default()
    }

    /// Per frame: `dt_s` since the last call, `clock` the audible preview (none: no preview,
    /// e.g. the focus moves or the screen is left).
    pub fn update(&mut self, dt_s: f64, clock: Option<&Clock>) {
        let dt = dt_s.clamp(0.0, 0.25);
        if self.current.as_ref().is_some_and(|s| Some(&s.key) != clock.map(|c| &c.key)) {
            // an older video still fading is cut: at most two decoders per background
            self.leaving = self.current.take().filter(|s| s.alpha > 0.0);
        }
        if let Some(c) = clock.filter(|c| c.audible_ms >= DELAY_MS && self.current.is_none()) {
            let player = c.video.as_ref().map(|(path, _)| Player::open(path.clone(), MAX_W, MAX_H));
            self.opened += u64::from(player.is_some());
            let gap = c.video.as_ref().map_or(0.0, |v| v.1);
            self.current = Some(Slot { key: c.key.clone(), gap, player, closed: None, alpha: 0.0, video_s: f64::NAN });
        }
        if let Some(s) = self.current.as_mut() {
            if let (Some(c), Some(p)) = (clock, s.player.as_mut()) {
                s.video_s = video_time(s.gap, c.pos_s);
                p.set_time(s.video_s);
            }
            s.alpha = if s.visible() { (s.alpha + dt / FADE_IN_S).min(1.0) } else { (s.alpha - dt / FADE_OUT_S).max(0.0) };
            if s.alpha <= 0.0 && s.player.as_ref().is_some_and(Player::finished) {
                // ended or failed: its decoder closes, the slot keeps the song (no reopening)
                let p = s.player.take().expect("checked");
                s.closed = Some((p.state().id(), p.error().map(str::to_string), p.stats()));
            }
        }
        if let Some(s) = self.leaving.as_mut() {
            s.alpha -= dt / FADE_OUT_S;
            if s.alpha <= 0.0 {
                self.leaving = None;
            }
        }
    }

    /// Opacity of the video over the cover, 0..=1.
    pub fn alpha(&self) -> f64 {
        let a = |s: &Option<Slot>| s.as_ref().map_or(0.0, |s| s.alpha);
        a(&self.current).max(a(&self.leaving))
    }

    /// A frame that became due since the last call (upload it), once.
    pub fn take_new(&mut self) -> Option<&Frame> {
        self.current.as_mut()?.player.as_mut()?.take_new()
    }

    /// State for the control interface.
    pub fn to_json(&self) -> Value {
        let slot = self.current.as_ref().map(|s| {
            let p = s.player.as_ref();
            let f = p.and_then(Player::current);
            let st = p.map(Player::stats).or(s.closed.as_ref().map(|c| c.2)).unwrap_or_default();
            json!({
                "song": s.key,
                "state": p.map(|p| p.state().id()).or(s.closed.as_ref().map(|c| c.0)).unwrap_or("none"),
                "gap_ms": (s.gap * 1000.0).round() as i64,
                "video_ms": s.video_s.is_finite().then(|| (s.video_s * 1000.0).round() as i64),
                "frame_ms": f.map(|f| (f.pts * 1000.0).round() as i64),
                "frame_luma": f.map(luma),
                "width": f.map(|f| f.width),
                "height": f.map(|f| f.height),
                "decoded": st.decoded,
                "dropped": st.dropped,
                "shown": st.shown,
                "seeks": st.seeks,
                "error": p.and_then(Player::error).or(s.closed.as_ref().and_then(|c| c.1.as_deref())),
                "alpha": (s.alpha * 1000.0).round() / 1000.0,
            })
        });
        json!({
            "current": slot,
            "leaving": self.leaving.as_ref().map(|s| s.key.clone()),
            "alpha": (self.alpha() * 1000.0).round() / 1000.0,
            "opened": self.opened,
            "decoders": live_decoders(),
        })
    }
}

/// Mean brightness (0..=255) of the frame's centre pixel (tests read the picture's time code).
pub(crate) fn luma(f: &Frame) -> u32 {
    let at = ((f.height as usize / 2) * f.width as usize + f.width as usize / 2) * 3;
    f.rgb.get(at..at + 3).map_or(0, |p| p.iter().map(|v| u32::from(*v)).sum::<u32>() / 3)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn clock(key: &str, pos_s: f64, audible_ms: u64, video: Option<&str>) -> Clock {
        Clock { key: key.into(), pos_s, audible_ms, video: video.map(|v| (PathBuf::from(v), 1.5)) }
    }

    #[test]
    fn video_time_is_the_gap_plus_the_audio_position() {
        assert_eq!(video_time(0.0, 30.0), 30.0);
        assert_eq!(video_time(2.0, 30.0), 32.0); // positive: the video start is skipped
        assert_eq!(video_time(-2.0, 1.0), -1.0); // negative: the cover until the audio reaches 2 s
    }

    #[test]
    fn the_video_opens_a_second_after_the_audio_became_audible_and_only_for_the_focus() {
        let mut b = Background::new();
        b.update(0.016, Some(&clock("a", 10.0, 999, Some("/nonexistent/a.mp4"))));
        assert_eq!(b.opened, 0);
        b.update(0.016, Some(&clock("a", 10.0, 1000, Some("/nonexistent/a.mp4"))));
        assert_eq!(b.opened, 1);
        assert_eq!(b.to_json()["current"]["video_ms"], 11500, "gap 1.5 s + audio 10 s");
        // the same focus does not open again
        b.update(0.016, Some(&clock("a", 10.1, 1100, Some("/nonexistent/a.mp4"))));
        assert_eq!(b.opened, 1);
        // the focus moved: the new song waits for its own audible second
        b.update(0.016, Some(&clock("b", 0.0, 10, Some("/nonexistent/b.mp4"))));
        assert_eq!(b.opened, 1);
        assert!(b.current.is_none());
        // a song without a video opens nothing and shows the cover
        b.update(0.016, Some(&clock("c", 0.0, 2000, None)));
        assert_eq!(b.opened, 1);
        assert_eq!(b.alpha(), 0.0);
        assert_eq!(b.to_json()["current"]["state"], "none");
    }

    #[test]
    fn a_missing_video_keeps_the_cover() {
        let mut b = Background::new();
        let c = clock("a", 5.0, 1500, Some("/nonexistent/a.mp4"));
        for _ in 0..200 {
            b.update(0.016, Some(&c));
            std::thread::sleep(std::time::Duration::from_millis(2));
            if b.current.as_ref().is_some_and(|s| s.closed.is_some()) {
                break;
            }
        }
        let j = b.to_json();
        assert_eq!(j["current"]["state"], "failed", "{j}");
        assert!(j["current"]["error"].as_str().is_some_and(|e| e.starts_with("video-open")), "{j}");
        assert_eq!(b.alpha(), 0.0);
    }
}
