// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! A video played against an external clock (the preview audio here, the song clock in the play
//! screen later, PFS-42).
//!
//! - The worker thread owns the decoder. It decodes ahead of the clock into a bounded channel
//!   ([`AHEAD`] frames), converts only frames that are still due, and skips late ones without
//!   converting them. It seeks only when the clock leaves the decoded span ([`SEEK_BACK_S`],
//!   [`SEEK_AHEAD_S`]), never per frame.
//! - The render thread ([`Player::set_time`]) never waits: it takes the newest frame that is due
//!   and hands used buffers back to the worker.
//! - Dropping the player stops its worker within one frame; the decoder closes on that thread.

use crate::ffi::{Decoder, Next};
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, AtomicU64, AtomicU8, AtomicUsize, Ordering};
use std::sync::mpsc::{sync_channel, Receiver, SyncSender, TryRecvError, TrySendError};
use std::sync::Arc;
use std::time::Duration;

/// Decoded frames waiting for the clock at most (the bounded buffer).
pub const AHEAD: usize = 3;
/// The clock went back by more than this behind the decoded frame: seek.
pub const SEEK_BACK_S: f64 = 0.5;
/// The clock ran ahead of the decoded frame by more than this: seek instead of decoding through.
pub const SEEK_AHEAD_S: f64 = 2.0;
/// Decoder threads per video (frame and slice threads of FFmpeg/dav1d).
pub const THREADS: u32 = 2;
/// The worker's sleep while there is nothing to do.
const IDLE: Duration = Duration::from_millis(4);

/// Decoders open in this process (tests prove that none leaks).
static LIVE: AtomicUsize = AtomicUsize::new(0);

/// Decoders currently open.
pub fn live_decoders() -> usize {
    LIVE.load(Ordering::Relaxed)
}

/// One decoded picture, RGB24 rows without padding.
#[derive(Debug, Clone, PartialEq)]
pub struct Frame {
    /// Video time (s from the first frame).
    pub pts: f64,
    pub width: u32,
    pub height: u32,
    pub rgb: Vec<u8>,
}

/// Where a player is.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum State {
    Opening,
    Playing,
    /// The stream ended (the last frame was handed over).
    Ended,
    /// Missing, unsupported or broken file.
    Failed,
}

impl State {
    pub fn id(self) -> &'static str {
        match self {
            State::Opening => "opening",
            State::Playing => "playing",
            State::Ended => "ended",
            State::Failed => "failed",
        }
    }

    fn from_u8(v: u8) -> State {
        match v {
            1 => State::Playing,
            2 => State::Ended,
            3 => State::Failed,
            _ => State::Opening,
        }
    }
}

/// Counters a player keeps (control interface and measurements).
#[derive(Debug, Clone, Copy, Default, PartialEq)]
pub struct Stats {
    /// Frames converted and handed to the render thread.
    pub decoded: u64,
    /// Frames that were late: skipped by the worker or replaced before they were shown.
    pub dropped: u64,
    /// Frames shown ([`Player::take_new`]).
    pub shown: u64,
    pub seeks: u64,
}

#[derive(Debug)]
struct Shared {
    /// Wanted video time as f64 bits; NaN until the first `set_time`.
    target: AtomicU64,
    stop: AtomicBool,
    state: AtomicU8,
    decoded: AtomicU64,
    dropped: AtomicU64,
    seeks: AtomicU64,
    error: std::sync::OnceLock<String>,
}

impl Shared {
    fn target(&self) -> f64 {
        f64::from_bits(self.target.load(Ordering::Relaxed))
    }
    fn set_state(&self, s: State) {
        self.state.store(s as u8, Ordering::Relaxed);
    }
}

/// A video file playing against a clock that the owner sets every frame.
pub struct Player {
    shared: Arc<Shared>,
    rx: Receiver<Frame>,
    recycle: SyncSender<Vec<u8>>,
    next: Option<Frame>,
    current: Option<Frame>,
    fresh: bool,
    /// Frames taken from the channel (the worker counts the sent ones in `decoded`).
    received: u64,
    dropped: u64,
    shown: u64,
}

impl Player {
    /// Open `path` on a worker thread; frames are scaled to fit `max_w` x `max_h`.
    pub fn open(path: PathBuf, max_w: u32, max_h: u32) -> Player {
        let (player, tx, recycled) = Player::parts();
        let shared = Arc::clone(&player.shared);
        let spawned = std::thread::Builder::new().name("usn-video".into()).spawn(move || {
            let r = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| work(&path, max_w, max_h, &shared, &tx, &recycled)));
            if let Err(e) = r.unwrap_or_else(|_| Err("video-panic".into())) {
                let _ = shared.error.set(e);
                shared.set_state(State::Failed);
            }
        });
        if spawned.is_err() {
            player.shared.set_state(State::Failed);
        }
        player
    }

    fn parts() -> (Player, SyncSender<Frame>, Receiver<Vec<u8>>) {
        let shared = Arc::new(Shared {
            target: AtomicU64::new(f64::NAN.to_bits()),
            stop: AtomicBool::new(false),
            state: AtomicU8::new(State::Opening as u8),
            decoded: AtomicU64::new(0),
            dropped: AtomicU64::new(0),
            seeks: AtomicU64::new(0),
            error: std::sync::OnceLock::new(),
        });
        let (tx, rx) = sync_channel(AHEAD);
        let (recycle, recycled) = sync_channel(AHEAD + 2);
        let p = Player { shared, rx, recycle, next: None, current: None, fresh: false, received: 0, dropped: 0, shown: 0 };
        (p, tx, recycled)
    }

    /// The clock: video time `t` (s) is due now. Takes the newest frame with `pts <= t`.
    pub fn set_time(&mut self, t: f64) {
        self.shared.target.store(t.to_bits(), Ordering::Relaxed);
        loop {
            if self.next.is_none() {
                match self.rx.try_recv() {
                    Ok(f) => {
                        self.received += 1;
                        self.next = Some(f);
                    }
                    Err(TryRecvError::Empty | TryRecvError::Disconnected) => break,
                }
            }
            match self.next.take() {
                Some(f) if f.pts <= t => {
                    if let Some(old) = self.current.replace(f) {
                        if self.fresh {
                            self.dropped += 1; // replaced before it was shown
                        }
                        let _ = self.recycle.try_send(old.rgb);
                    }
                    self.fresh = true;
                }
                other => {
                    self.next = other;
                    break;
                }
            }
        }
    }

    /// The frame due since the last call, once.
    pub fn take_new(&mut self) -> Option<&Frame> {
        if !std::mem::take(&mut self.fresh) {
            return None;
        }
        self.shown += 1;
        self.current.as_ref()
    }

    /// The frame on show (the newest due one).
    pub fn current(&self) -> Option<&Frame> {
        self.current.as_ref()
    }

    pub fn state(&self) -> State {
        State::from_u8(self.shared.state.load(Ordering::Relaxed))
    }

    /// Nothing more will come: the stream ended and its frames were taken, or it failed.
    pub fn finished(&self) -> bool {
        match self.state() {
            State::Failed => true,
            // the worker counts a frame after sending it and sets Ended after its last count
            State::Ended => self.next.is_none() && self.received >= self.shared.decoded.load(Ordering::Relaxed),
            _ => false,
        }
    }

    pub fn error(&self) -> Option<&str> {
        self.shared.error.get().map(String::as_str)
    }

    pub fn stats(&self) -> Stats {
        Stats {
            decoded: self.shared.decoded.load(Ordering::Relaxed),
            dropped: self.shared.dropped.load(Ordering::Relaxed) + self.dropped,
            shown: self.shown,
            seeks: self.shared.seeks.load(Ordering::Relaxed),
        }
    }
}

impl Drop for Player {
    fn drop(&mut self) {
        self.shared.stop.store(true, Ordering::Relaxed);
    }
}

/// Counts an open decoder for [`live_decoders`] while it lives.
struct Live(Decoder);

impl Live {
    fn new(d: Decoder) -> Live {
        LIVE.fetch_add(1, Ordering::Relaxed);
        Live(d)
    }
}

impl Drop for Live {
    fn drop(&mut self) {
        LIVE.fetch_sub(1, Ordering::Relaxed);
    }
}

fn work(path: &std::path::Path, max_w: u32, max_h: u32, shared: &Shared, tx: &SyncSender<Frame>, recycled: &Receiver<Vec<u8>>) -> Result<(), String> {
    if shared.stop.load(Ordering::Relaxed) {
        return Ok(());
    }
    let mut dec = Live::new(Decoder::open(path, max_w, max_h, THREADS)?);
    shared.set_state(State::Playing);
    let step = 1.0 / dec.0.fps;
    // the stream time of the last decoded frame; None right after a seek and at the start
    let mut last: Option<f64> = None;
    let mut ended = false;
    let mut started = false;
    // decoding up to the clock after the start or a seek: skipped frames are not late ones
    let mut catching_up = true;
    loop {
        if shared.stop.load(Ordering::Relaxed) {
            return Ok(());
        }
        let t = shared.target();
        if t.is_nan() {
            std::thread::sleep(IDLE);
            continue;
        }
        // before the video starts (negative time) it is prepared from its beginning
        let want = t.max(0.0);
        // Forward only from a frame that was due (not while decoding up to the clock after a seek:
        // a target past the end lands on the last keyframe), and not after the end: a clock past
        // the end waits. A clock that went back always seeks.
        let jump = match last {
            None => !started && want > SEEK_BACK_S,
            Some(l) => want < l - SEEK_BACK_S || (!ended && !catching_up && want > l + SEEK_AHEAD_S),
        };
        if jump {
            dec.0.seek(want)?;
            shared.seeks.fetch_add(1, Ordering::Relaxed);
            last = None;
            ended = false;
            catching_up = true;
            shared.set_state(State::Playing);
        }
        started = true;
        if ended {
            std::thread::sleep(IDLE);
            continue;
        }
        let pts = match dec.0.next()? {
            Next::End => {
                ended = true;
                shared.set_state(State::Ended);
                continue;
            }
            Next::Frame(p) => p.unwrap_or_else(|| last.map_or(0.0, |l| l + step)),
        };
        last = Some(pts);
        // late: its successor is already due. Skipped without converting it.
        if pts + step <= t {
            if !catching_up {
                shared.dropped.fetch_add(1, Ordering::Relaxed);
            }
            continue;
        }
        catching_up = false;
        let mut rgb = recycled.try_recv().unwrap_or_default();
        dec.0.convert(&mut rgb)?;
        let mut frame = Frame { pts, width: dec.0.width, height: dec.0.height, rgb };
        loop {
            match tx.try_send(frame) {
                Ok(()) => break,
                Err(TrySendError::Full(f)) => {
                    if shared.stop.load(Ordering::Relaxed) {
                        return Ok(());
                    }
                    frame = f;
                    std::thread::sleep(IDLE);
                }
                Err(TrySendError::Disconnected(_)) => return Ok(()),
            }
        }
        shared.decoded.fetch_add(1, Ordering::Relaxed);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn frame(pts: f64) -> Frame {
        Frame { pts, width: 2, height: 2, rgb: vec![0; 12] }
    }

    #[test]
    fn the_render_thread_takes_the_newest_due_frame_and_counts_the_replaced_ones() {
        let (mut p, tx, recycled) = Player::parts();
        for pts in [0.0, 0.04, 0.08] {
            tx.send(frame(pts)).unwrap();
        }
        p.set_time(-0.5); // before the video starts: nothing is shown
        assert!(p.take_new().is_none() && p.current().is_none());
        p.set_time(0.05);
        assert_eq!(p.take_new().map(|f| f.pts), Some(0.04));
        assert_eq!(p.stats().dropped, 1, "0.0 was replaced before it was shown");
        assert!(p.take_new().is_none(), "a frame is new once");
        p.set_time(0.07); // 0.08 is not due yet
        assert!(p.take_new().is_none());
        assert_eq!(p.current().map(|f| f.pts), Some(0.04));
        p.set_time(0.08);
        assert_eq!(p.take_new().map(|f| f.pts), Some(0.08));
        assert_eq!(p.stats().shown, 2);
        // used buffers go back to the worker
        assert_eq!(recycled.try_iter().count(), 2);
        // the worker publishes the target
        assert_eq!(p.shared.target(), 0.08);
    }

    #[test]
    fn ended_is_finished_only_once_every_frame_was_taken() {
        let (mut p, tx, _r) = Player::parts();
        tx.send(frame(0.0)).unwrap();
        p.shared.decoded.store(1, Ordering::Relaxed);
        p.shared.set_state(State::Ended);
        assert!(!p.finished());
        assert!(!p.finished(), "asking does not take the frame");
        p.set_time(0.0);
        assert!(p.finished());
        let (p, _tx, _r) = Player::parts();
        p.shared.set_state(State::Failed);
        assert!(p.finished());
    }

    #[test]
    fn a_missing_file_fails_without_a_decoder_left_open() {
        let mut p = Player::open(PathBuf::from("/nonexistent/usn-video.mp4"), 64, 64);
        p.set_time(0.0);
        let deadline = std::time::Instant::now() + Duration::from_secs(5);
        while p.state() != State::Failed {
            assert!(std::time::Instant::now() < deadline);
            std::thread::sleep(Duration::from_millis(5));
        }
        assert!(p.finished());
        assert!(p.error().is_some_and(|e| e.starts_with("video-open")), "{:?}", p.error());
    }

    #[test]
    fn a_corrupt_file_fails_and_closes_its_decoder() {
        let path = std::env::temp_dir().join(format!("usn-video-corrupt-{}.mp4", std::process::id()));
        let mut bytes = b"\0\0\0\x18ftypmp42".to_vec();
        bytes.extend(std::iter::repeat_n(0xff, 4000));
        std::fs::write(&path, bytes).unwrap();
        let mut p = Player::open(path.clone(), 64, 64);
        let deadline = std::time::Instant::now() + Duration::from_secs(5);
        while !p.finished() {
            p.set_time(0.0);
            assert!(std::time::Instant::now() < deadline, "{:?} {:?}", p.state(), p.error());
            std::thread::sleep(Duration::from_millis(5));
        }
        assert_eq!(p.state(), State::Failed, "{:?}", p.error());
        let _ = std::fs::remove_file(path);
    }
}
