// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! The song's video on the play screen (issue #821, PFS-42, UID-V1).
//!
//! The video never drives timing (UID-F4): every frame the owner passes the song clock, the
//! video time is `#VIDEOGAP` + song time (VID-05) and the [`Player`] shows the newest frame due.
//! Pause holds the song clock and so the picture; a restart is a new `Stage`; a video shorter
//! than the song holds its last frame; one that cannot be opened or decoded never shows, the
//! play screen keeps its own background.

use crate::background::{luma, video_time};
use crate::player::{live_decoders, Frame, Player, Stats};
use serde_json::{json, Value};
use std::path::PathBuf;

/// Fade-in of the first frame.
pub const FADE_IN_S: f64 = 0.4;
/// Frames are scaled down to fit this (decoded at output size or lower, never above).
pub const MAX_W: u32 = 1280;
pub const MAX_H: u32 = 720;

/// One song's video on the play screen.
pub struct Stage {
    player: Player,
    gap: f64,
    video_s: f64,
    alpha: f64,
}

impl Stage {
    /// Open `path` on its worker thread; `gap_s` is `#VIDEOGAP`.
    pub fn open(path: PathBuf, gap_s: f64) -> Stage {
        Stage { player: Player::open_laddered(path, MAX_W, MAX_H), gap: gap_s, video_s: f64::NAN, alpha: 0.0 }
    }

    /// Per frame: `dt_s` since the last call and the song time `song_s` of the audio clock.
    pub fn update(&mut self, dt_s: f64, song_s: f64) {
        self.video_s = video_time(self.gap, song_s);
        self.player.set_time(self.video_s);
        // a frame that was shown stays (the last one is held); nothing due yet or a failure: none
        let shown = self.player.current().is_some();
        let dt = dt_s.clamp(0.0, 0.25);
        self.alpha = if shown { (self.alpha + dt / FADE_IN_S).min(1.0) } else { 0.0 };
    }

    /// Opacity of the video, 0..=1; 0 while no frame is due (negative gap) or when it failed.
    pub fn alpha(&self) -> f64 {
        self.alpha
    }

    /// A frame that became due since the last call (upload it), once.
    pub fn take_new(&mut self) -> Option<&Frame> {
        self.player.take_new()
    }

    /// The frame on show.
    pub fn current(&self) -> Option<&Frame> {
        self.player.current()
    }

    pub fn stats(&self) -> Stats {
        self.player.stats()
    }

    /// State for the control interface.
    pub fn to_json(&self) -> Value {
        let f = self.player.current();
        let st = self.player.stats();
        let (decode, steps) = self.player.decode(MAX_W, MAX_H);
        json!({
            "decode": decode,
            "decode_steps": steps,
            "state": self.player.state().id(),
            "gap_ms": (self.gap * 1000.0).round() as i64,
            "video_ms": self.video_s.is_finite().then(|| (self.video_s * 1000.0).round() as i64),
            "frame_ms": f.map(|f| (f.pts * 1000.0).round() as i64),
            "frame_luma": f.map(luma),
            "width": f.map(|f| f.width),
            "height": f.map(|f| f.height),
            "decoded": st.decoded,
            "dropped": st.dropped,
            "shown": st.shown,
            "seeks": st.seeks,
            "error": self.player.error(),
            "alpha": (self.alpha * 1000.0).round() / 1000.0,
            "decoders": live_decoders(),
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_missing_video_never_shows_and_reports_the_error() {
        let mut s = Stage::open(PathBuf::from("/nonexistent/clip.mp4"), 1.5);
        for _ in 0..200 {
            s.update(0.016, 3.0);
            std::thread::sleep(std::time::Duration::from_millis(2));
            if s.player.finished() {
                break;
            }
        }
        let j = s.to_json();
        assert_eq!(j["state"], "failed", "{j}");
        assert!(j["error"].as_str().is_some_and(|e| e.starts_with("video-open")), "{j}");
        assert_eq!(j["video_ms"], 4500, "gap 1.5 s + song 3 s");
        assert_eq!(s.alpha(), 0.0);
        assert!(s.take_new().is_none());
    }
}
