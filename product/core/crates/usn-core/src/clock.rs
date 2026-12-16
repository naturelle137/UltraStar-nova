// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Audio clock: the master timeline (DR-AP03). The audio callback only does wait-free atomic
//! stores; readers (the render thread) never block it. Time is counted in frames handed to the
//! output, so the clock itself runs ahead of the audible song by the device output latency. The
//! driver reports that latency ([`AudioClock::set_output_latency_ns`], [`output_latency_ns`]); the
//! display time subtracts it ([`AudioClock::output_latency_s`], #762). Scoring stays on the clock.

use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};

/// One consistent clock sample.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Reading {
    /// Frames delivered to the output by completed callbacks.
    pub frames: u64,
    /// `frames` plus the time since the last callback, capped at the size of that callback.
    pub interpolated_frames: u64,
}

impl Reading {
    pub fn ms(frames: u64, rate: u32) -> u64 {
        frames * 1000 / u64::from(rate.max(1))
    }
}

/// Time of the audio graph cycle a device callback belongs to (`stamp_ns`, the backend's callback
/// instant; PipeWire: `CLOCK_MONOTONIC`), else the wake-up time `now_ns`. Both streams anchor on
/// it: the wake-up is late by the scheduling delay, up to a whole buffer under load, and one late
/// first callback shifts every captured sample on the song clock (#625). A stamp that is not on
/// the monotonic clock (outside the second before `now_ns`) is not used.
pub fn cycle_ns(stamp_ns: u128, now_ns: u64) -> u64 {
    u64::try_from(stamp_ns).ok().filter(|&t| t <= now_ns && now_ns - t < 1_000_000_000).unwrap_or(now_ns)
}

/// Output latency (ns) of a device callback: the time between the callback instant and the instant
/// the first frame it delivers is audible (`playback` and `callback` stream instants in ns). Zero
/// when the backend reports none, `playback` before `callback`, or a value of one second or more.
pub fn output_latency_ns(callback_ns: u128, playback_ns: u128) -> u64 {
    u64::try_from(playback_ns.saturating_sub(callback_ns)).ok().filter(|&l| l < 1_000_000_000).unwrap_or(0)
}

/// Single-writer (audio thread), multi-reader clock. Seqlock: the writer is wait-free.
#[derive(Debug)]
pub struct AudioClock {
    rate: u32,
    seq: AtomicU64,
    frames: AtomicU64,
    stamp_ns: AtomicU64,
    last_chunk: AtomicU64,
    origin_ns: AtomicU64,
    first_ns: AtomicU64,
    xruns: AtomicU64,
    /// Pause requested (written by the control side, read by the audio thread).
    paused: AtomicBool,
    /// The audio thread skipped at least one buffer since it last advanced.
    held: AtomicBool,
    paused_ns: AtomicU64,
    output_latency_ns: AtomicU64,
}

impl AudioClock {
    pub fn new(rate: u32) -> Self {
        Self {
            rate: rate.max(1),
            seq: AtomicU64::new(0),
            frames: AtomicU64::new(0),
            stamp_ns: AtomicU64::new(0),
            last_chunk: AtomicU64::new(0),
            origin_ns: AtomicU64::new(0),
            first_ns: AtomicU64::new(0),
            xruns: AtomicU64::new(0),
            paused: AtomicBool::new(false),
            held: AtomicBool::new(false),
            paused_ns: AtomicU64::new(0),
            output_latency_ns: AtomicU64::new(0),
        }
    }

    pub fn rate(&self) -> u32 {
        self.rate
    }

    /// Hold or continue the song: while paused the driver delivers silence and calls
    /// [`AudioClock::hold`] instead of [`AudioClock::advance`], so song time stands still.
    pub fn set_paused(&self, paused: bool) {
        self.paused.store(paused, Ordering::Release);
    }

    pub fn paused(&self) -> bool {
        self.paused.load(Ordering::Acquire)
    }

    /// Audio thread: latest device output latency (callback instant to audible), wait-free.
    pub fn set_output_latency_ns(&self, ns: u64) {
        self.output_latency_ns.store(ns, Ordering::Relaxed);
    }

    /// Device output latency in seconds; zero when the backend reports none.
    pub fn output_latency_s(&self) -> f64 {
        self.output_latency_ns.load(Ordering::Relaxed) as f64 / 1e9
    }

    /// Audio thread: a buffer was skipped because of the pause.
    pub fn hold(&self) {
        self.held.store(true, Ordering::Release);
    }

    /// The song does not run: paused, or resumed with no buffer delivered since.
    pub fn stalled(&self) -> bool {
        self.paused() || self.held.load(Ordering::Acquire)
    }

    /// Monotonic time (ns) the song stood still in finished pauses: subtracting it from a
    /// monotonic time gives the time of an uninterrupted run. Final once not [`AudioClock::stalled`].
    pub fn paused_ns(&self) -> u64 {
        self.paused_ns.load(Ordering::Acquire)
    }

    /// Audio thread: `chunk` frames were handed to the output at monotonic time `now_ns`.
    pub fn advance(&self, chunk: u64, now_ns: u64) {
        let s = self.seq.load(Ordering::Relaxed);
        self.seq.store(s + 1, Ordering::Release); // odd: write in progress
        if s == 0 {
            self.first_ns.store(now_ns.max(1), Ordering::Release);
            // song time 0 is when the first buffer started to be consumed
            self.origin_ns.store(now_ns.saturating_sub(chunk * 1_000_000_000 / u64::from(self.rate)).max(1), Ordering::Relaxed);
        }
        let held = self.held.load(Ordering::Relaxed);
        if held && s != 0 {
            // the pause is the gap beyond the one buffer that separates two callbacks anyway
            let due = self.stamp_ns.load(Ordering::Relaxed) + self.last_chunk.load(Ordering::Relaxed) * 1_000_000_000 / u64::from(self.rate);
            self.paused_ns.fetch_add(now_ns.saturating_sub(due), Ordering::Release);
        }
        self.frames.fetch_add(chunk, Ordering::Relaxed);
        self.stamp_ns.store(now_ns, Ordering::Relaxed);
        self.last_chunk.store(chunk, Ordering::Relaxed);
        self.seq.store(s + 2, Ordering::Release);
        if held {
            self.held.store(false, Ordering::Release);
        }
    }

    /// Monotonic time (ns) at which song time 0 started, estimated from the first callback
    /// (device output latency not included); `None` before the first callback.
    pub fn origin_ns(&self) -> Option<u64> {
        let _ = self.seq.load(Ordering::Acquire);
        Some(self.origin_ns.load(Ordering::Relaxed)).filter(|o| *o != 0)
    }

    /// Monotonic time (ns) at which the first buffer was handed to the output, `None` before it:
    /// the backend timestamp of the event `t_play`, independent of when a reader looks.
    pub fn first_buffer_ns(&self) -> Option<u64> {
        Some(self.first_ns.load(Ordering::Acquire)).filter(|t| *t != 0)
    }

    /// Audio thread: an underrun/stall was observed.
    pub fn report_xrun(&self) {
        self.xruns.fetch_add(1, Ordering::Relaxed);
    }

    pub fn xruns(&self) -> u64 {
        self.xruns.load(Ordering::Relaxed)
    }

    /// Reader: consistent sample at monotonic time `now_ns`.
    pub fn read(&self, now_ns: u64) -> Reading {
        loop {
            let s1 = self.seq.load(Ordering::Acquire);
            if s1 & 1 == 1 {
                std::hint::spin_loop();
                continue;
            }
            let frames = self.frames.load(Ordering::Relaxed);
            let stamp = self.stamp_ns.load(Ordering::Relaxed);
            let chunk = self.last_chunk.load(Ordering::Relaxed);
            if self.seq.load(Ordering::Acquire) != s1 {
                continue;
            }
            let ahead = if frames == 0 {
                0
            } else {
                ((u128::from(now_ns.saturating_sub(stamp)) * u128::from(self.rate) / 1_000_000_000).min(u128::from(chunk))) as u64
            };
            return Reading { frames, interpolated_frames: frames + ahead };
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn starts_at_zero_and_does_not_interpolate_before_first_callback() {
        let c = AudioClock::new(48_000);
        assert_eq!(c.read(5_000_000_000), Reading { frames: 0, interpolated_frames: 0 });
    }

    #[test]
    fn counts_frames_and_interpolates_within_one_chunk() {
        let c = AudioClock::new(48_000);
        c.advance(480, 10_000_000);
        c.advance(480, 20_000_000);
        // 5 ms after the last callback = 240 frames
        assert_eq!(c.read(25_000_000), Reading { frames: 960, interpolated_frames: 1200 });
        // a stalled callback cannot run the clock ahead by more than one chunk
        assert_eq!(c.read(900_000_000).interpolated_frames, 960 + 480);
        assert_eq!(Reading::ms(960, 48_000), 20);
    }

    #[test]
    fn reading_is_monotonic_for_monotonic_time() {
        let c = AudioClock::new(44_100);
        let mut last = 0;
        for i in 1..200u64 {
            c.advance(441, i * 10_000_000);
            for k in 0..10 {
                let r = c.read(i * 10_000_000 + k * 1_000_000).interpolated_frames;
                assert!(r >= last, "clock went backwards");
                last = r;
            }
        }
    }

    #[test]
    fn concurrent_reader_never_sees_torn_state() {
        use std::sync::Arc;
        let c = Arc::new(AudioClock::new(48_000));
        let w = Arc::clone(&c);
        let t = std::thread::spawn(move || {
            for i in 1..=20_000u64 {
                w.advance(64, i * 1_000);
            }
        });
        let mut last = 0;
        while !t.is_finished() {
            let r = c.read(u64::MAX / 4);
            assert_eq!(r.frames % 64, 0, "torn frames");
            assert!(r.frames >= last);
            last = r.frames;
        }
        t.join().unwrap();
        assert_eq!(c.read(0).frames, 64 * 20_000);
    }

    #[test]
    fn origin_is_first_callback_minus_one_chunk() {
        let c = AudioClock::new(48_000);
        assert_eq!(c.origin_ns(), None);
        c.advance(480, 110_000_000);
        c.advance(480, 120_000_000);
        assert_eq!(c.origin_ns(), Some(100_000_000));
    }

    #[test]
    fn first_buffer_time_is_that_of_the_first_callback_only() {
        let c = AudioClock::new(48_000);
        assert_eq!(c.first_buffer_ns(), None);
        c.advance(480, 110_000_000);
        c.advance(480, 120_000_000);
        assert_eq!(c.first_buffer_ns(), Some(110_000_000));
    }

    #[test]
    fn pause_freezes_song_time_and_resume_continues_without_a_jump() {
        let c = AudioClock::new(48_000);
        c.advance(480, 110_000_000);
        c.advance(480, 120_000_000);
        c.set_paused(true);
        c.hold();
        let frozen = c.read(900_000_000).interpolated_frames;
        assert_eq!(c.read(5_000_000_000).interpolated_frames, frozen);
        c.set_paused(false);
        assert!(c.stalled(), "no buffer yet");
        c.advance(480, 2_130_000_000); // 2 s later than due (130 ms)
        assert!(!c.stalled());
        assert_eq!(c.paused_ns(), 2_000_000_000);
        assert_eq!(c.read(2_130_000_000).interpolated_frames, frozen);
        assert_eq!(c.origin_ns(), Some(100_000_000));
        c.advance(480, 2_140_000_000);
        assert_eq!(c.paused_ns(), 2_000_000_000, "only pauses count");
    }

    #[test]
    fn late_wake_ups_do_not_move_the_capture_on_the_song_clock() {
        // output starts in the cycle at 100 ms, capture one 480-frame cycle later; the two first
        // callbacks wake 18 ms and 1 ms late
        let (c, s) = (AudioClock::new(48_000), crate::capture::Shared::new(48_000));
        c.advance(480, cycle_ns(100_000_000, 118_000_000));
        s.deliver(&[0.0; 480], cycle_ns(110_000_000, 111_000_000));
        assert_eq!((c.origin_ns(), s.origin_ns()), (Some(90_000_000), Some(100_000_000)));
    }

    #[test]
    fn a_stamp_off_the_monotonic_clock_falls_back_to_the_wake_up_time() {
        let now = 5_000_000_000;
        assert_eq!(cycle_ns(4_990_000_000, now), 4_990_000_000);
        for stamp in [0, 3_000_000_000, 5_000_000_001, u128::MAX] {
            assert_eq!(cycle_ns(stamp, now), now, "{stamp}");
        }
    }

    #[test]
    fn output_latency_is_playback_minus_callback_and_sane() {
        assert_eq!(output_latency_ns(1_000_000_000, 1_030_000_000), 30_000_000);
        assert_eq!(output_latency_ns(1_000_000_000, 1_000_000_000), 0);
        assert_eq!(output_latency_ns(1_030_000_000, 1_000_000_000), 0, "playback before callback");
        assert_eq!(output_latency_ns(0, 2_000_000_000), 0, "implausible");
        let c = AudioClock::new(48_000);
        assert_eq!(c.output_latency_s(), 0.0);
        c.set_output_latency_ns(45_000_000);
        assert!((c.output_latency_s() - 0.045).abs() < 1e-12);
    }

    #[test]
    fn xruns_are_counted() {
        let c = AudioClock::new(48_000);
        c.report_xrun();
        c.report_xrun();
        assert_eq!(c.xruns(), 2);
    }
}
