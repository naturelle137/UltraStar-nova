// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! The decode fallback of the play screen's video (issue #822): where the machine cannot decode
//! and convert the video in time, the video gets cheaper before anything else does. The decoder
//! runs on its own thread at the lowest cost it needs; audio, notes and lyrics are not touched.
//!
//! Order of the steps (`RUNGS`): decode size 100 % -> 75 % -> 50 % of the stage size, then frame
//! rate 1/2 -> 1/3 of the video's at 50 % size. A step is taken when [`WINDOW`] frames were due
//! and at least [`LATE_PER_WINDOW`] of them were late (the next frame was already due when the
//! decoder delivered it). No step goes back up within a video: a machine that missed the clock once
//! would oscillate. Every step is logged on stderr and listed in the control state.

/// One rung: the share of the stage size the frames are decoded at (percent) and the frame
/// interval (every `stride`-th frame is converted and shown).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Rung {
    pub scale_pct: u32,
    pub stride: u32,
}

pub const RUNGS: [Rung; 5] = [
    Rung { scale_pct: 100, stride: 1 },
    Rung { scale_pct: 75, stride: 1 },
    Rung { scale_pct: 50, stride: 1 },
    Rung { scale_pct: 50, stride: 2 },
    Rung { scale_pct: 50, stride: 3 },
];

/// Frames judged per decision.
pub const WINDOW: u32 = 30;
/// Late frames in a window that make a step.
pub const LATE_PER_WINDOW: u32 = 6;

impl Rung {
    /// The decode box of this rung inside the stage box `max_w` x `max_h` (even, at least 64).
    pub fn size(self, max_w: u32, max_h: u32) -> (u32, u32) {
        let f = |v: u32| ((v * self.scale_pct / 100).max(64)) & !1;
        (f(max_w), f(max_h))
    }

    /// `1280x720@1/1`: the stage box and the share of the frames shown.
    pub fn label(self, max_w: u32, max_h: u32) -> String {
        let (w, h) = self.size(max_w, max_h);
        format!("{w}x{h}@1/{}", self.stride)
    }
}

/// Counts due frames and decides the steps.
#[derive(Debug, Default)]
pub struct Ladder {
    rung: usize,
    due: u32,
    late: u32,
}

/// What the worker does after a frame.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Verdict {
    Keep,
    /// Step to this rung (its index in [`RUNGS`]); the counters are reset.
    StepTo(usize),
}

impl Ladder {
    pub fn rung(&self) -> usize {
        self.rung
    }

    pub fn current(&self) -> Rung {
        RUNGS[self.rung]
    }

    /// A frame that was due: `late` when its successor was already due. Not called while the
    /// decoder catches up with the clock after the start or a seek.
    pub fn frame(&mut self, late: bool) -> Verdict {
        self.due += 1;
        self.late += u32::from(late);
        if self.due < WINDOW {
            return Verdict::Keep;
        }
        let step = self.late >= LATE_PER_WINDOW && self.rung + 1 < RUNGS.len();
        self.due = 0;
        self.late = 0;
        if step {
            self.rung += 1;
            Verdict::StepTo(self.rung)
        } else {
            Verdict::Keep
        }
    }

    /// Counters back to zero (a seek or a reopened decoder starts a new window).
    pub fn restart(&mut self) {
        self.due = 0;
        self.late = 0;
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_steps_go_size_first_then_frame_rate_and_stop_at_the_last_rung() {
        let sizes: Vec<_> = RUNGS.iter().map(|r| (r.size(1280, 720), r.stride)).collect();
        assert_eq!(sizes, [((1280, 720), 1), ((960, 540), 1), ((640, 360), 1), ((640, 360), 2), ((640, 360), 3)]);
        let mut l = Ladder::default();
        let mut taken = Vec::new();
        for _ in 0..10 * WINDOW {
            if let Verdict::StepTo(r) = l.frame(true) {
                taken.push(r);
            }
        }
        assert_eq!(taken, [1, 2, 3, 4], "one step per window, none past the last rung");
    }

    #[test]
    fn a_few_late_frames_or_a_steady_decoder_take_no_step() {
        let mut l = Ladder::default();
        for i in 0..20 * WINDOW {
            assert_eq!(l.frame(i % WINDOW < LATE_PER_WINDOW - 1), Verdict::Keep);
        }
        assert_eq!(l.rung(), 0);
    }

    #[test]
    fn labels_name_size_and_rate() {
        assert_eq!(RUNGS[3].label(1280, 720), "640x360@1/2");
        assert_eq!(RUNGS[0].size(70, 70), (70, 70));
        assert_eq!(RUNGS[2].size(100, 100), (64, 64), "never below 64");
    }
}
