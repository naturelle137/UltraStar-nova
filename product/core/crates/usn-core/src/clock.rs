// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Audio clock: the master timeline (DR-AP03). The audio callback only does wait-free atomic
//! stores; readers (the render thread) never block it. Time is counted in frames handed to the
//! output, so the clock does not include device output latency (not measured here).

use std::sync::atomic::{AtomicU64, Ordering};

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

/// Single-writer (audio thread), multi-reader clock. Seqlock: the writer is wait-free.
#[derive(Debug)]
pub struct AudioClock {
    rate: u32,
    seq: AtomicU64,
    frames: AtomicU64,
    stamp_ns: AtomicU64,
    last_chunk: AtomicU64,
    origin_ns: AtomicU64,
    xruns: AtomicU64,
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
            xruns: AtomicU64::new(0),
        }
    }

    pub fn rate(&self) -> u32 {
        self.rate
    }

    /// Audio thread: `chunk` frames were handed to the output at monotonic time `now_ns`.
    pub fn advance(&self, chunk: u64, now_ns: u64) {
        let s = self.seq.load(Ordering::Relaxed);
        self.seq.store(s + 1, Ordering::Release); // odd: write in progress
        if s == 0 {
            // song time 0 is when the first buffer started to be consumed
            self.origin_ns.store(now_ns.saturating_sub(chunk * 1_000_000_000 / u64::from(self.rate)).max(1), Ordering::Relaxed);
        }
        self.frames.fetch_add(chunk, Ordering::Relaxed);
        self.stamp_ns.store(now_ns, Ordering::Relaxed);
        self.last_chunk.store(chunk, Ordering::Relaxed);
        self.seq.store(s + 2, Ordering::Release);
    }

    /// Monotonic time (ns) at which song time 0 started, estimated from the first callback
    /// (device output latency not included); `None` before the first callback.
    pub fn origin_ns(&self) -> Option<u64> {
        let _ = self.seq.load(Ordering::Acquire);
        Some(self.origin_ns.load(Ordering::Relaxed)).filter(|o| *o != 0)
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
    fn xruns_are_counted() {
        let c = AudioClock::new(48_000);
        c.report_xrun();
        c.report_xrun();
        assert_eq!(c.xruns(), 2);
    }
}
