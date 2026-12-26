// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Microphone capture and live pitch (WP-M1-56, DR-IF07). Three parts:
//!
//! - [`Shared`]/[`Ring`]: what the capture callback touches. Wait-free: it stores samples into a
//!   fixed ring and counters; no lock, no allocation, no disk, no inference (DR-AP03). The render
//!   thread drains the ring; an overrun is counted as a capture xrun and becomes silence of the
//!   same length, so song time stays aligned.
//! - [`Live`]: the replaceable method seam. It restores the mono samples (`usn-restore` score front:
//!   declipper, DC blocker, 60 Hz high-pass; its 3 ms look-ahead delays the frames, not their
//!   time stamps), feeds them to
//!   the pitch detector (`usn-pitch`, MPM) and stamps the DR-IF07 frames in song time: detector
//!   time + the song time of capture sample 0 - the configured input latency. Frames depend only
//!   on the samples.
//! - [`Replay`]: a WAV as the microphone (AT-02 injection without a device, deterministic replay).
//!
//! The device input stream (feature `device`) is [`start_device`].

#[cfg(feature = "device")]
use crate::cbtrace::{Kind, Record, Trace};
use crate::bleed::Judge;
use crate::wav::Pcm;
use std::sync::atomic::{AtomicBool, AtomicU32, AtomicU64, Ordering};
#[cfg(feature = "device")]
use std::sync::Arc;
pub use usn_pitch::Frame;
use usn_pitch::mpm::Detector;

/// Ring capacity in samples (about 2.7 s at 48 kHz): the render thread drains every frame.
pub const RING_SAMPLES: usize = 1 << 17;
/// Longest gap filled with silence after an overrun (1 s at 48 kHz); a longer loss is clamped.
const MAX_GAP_S: f64 = 1.0;
/// Longest song time a replaced microphone can leave empty (1 h of frames).
const MAX_SWITCH_FRAMES: f64 = 180_000.0;

/// Single-producer single-consumer sample ring (f32 bits in atomics).
pub struct Ring {
    buf: Vec<AtomicU32>,
    written: AtomicU64,
}

impl Ring {
    pub fn new(capacity: usize) -> Self {
        Self { buf: (0..capacity.max(1)).map(|_| AtomicU32::new(0)).collect(), written: AtomicU64::new(0) }
    }

    /// Producer (audio callback): wait-free.
    pub fn push(&self, samples: &[f32]) {
        let w = self.written.load(Ordering::Relaxed);
        let cap = self.buf.len() as u64;
        for (i, s) in samples.iter().enumerate() {
            self.buf[((w + i as u64) % cap) as usize].store(s.to_bits(), Ordering::Relaxed);
        }
        self.written.store(w + samples.len() as u64, Ordering::Release);
    }

    /// Samples written so far (a new consumer starts its tail here).
    pub fn written(&self) -> u64 {
        self.written.load(Ordering::Acquire)
    }

    /// Consumer without allocation (output callback, #760 prototype): copy up to `out.len()`
    /// samples after `*tail` into `out`; returns how many. A lapped tail skips to the newest.
    pub fn read(&self, tail: &mut u64, out: &mut [f32]) -> usize {
        let cap = self.buf.len() as u64;
        let w = self.written.load(Ordering::Acquire);
        if w - *tail > cap / 2 {
            *tail = w.saturating_sub(out.len() as u64);
        }
        let n = ((w - *tail) as usize).min(out.len());
        for (i, o) in out[..n].iter_mut().enumerate() {
            *o = f32::from_bits(self.buf[((*tail + i as u64) % cap) as usize].load(Ordering::Relaxed));
        }
        *tail += n as u64;
        n
    }

    /// Consumer: append the samples after `*tail` to `out`; returns how many were lost to an
    /// overrun (the consumer was too slow), which `out` does not contain.
    pub fn drain(&self, tail: &mut u64, out: &mut Vec<f32>) -> u64 {
        let cap = self.buf.len() as u64;
        let w = self.written.load(Ordering::Acquire);
        let mut lost = 0;
        if w - *tail > cap {
            lost = w - cap - *tail;
            *tail = w - cap;
        }
        let start = out.len();
        out.extend((*tail..w).map(|i| f32::from_bits(self.buf[(i % cap) as usize].load(Ordering::Relaxed))));
        let w2 = self.written.load(Ordering::Acquire);
        if w2 - *tail > cap {
            // the producer lapped the copy: the oldest copied samples may be torn, drop them all
            out.truncate(start);
            lost += w2 - *tail;
            *tail = w2;
        } else {
            *tail = w;
        }
        lost
    }
}

/// Buffers whose timestamps the stamp ring holds (over 10 s at 256 samples per buffer): the
/// render thread drains it every frame.
pub const RING_STAMPS: usize = 1 << 12;

/// Capture buffer timestamp (TL-K5 source 3): when the buffer's first sample was captured
/// according to the backend (PipeWire: `CLOCK_MONOTONIC`), and its length.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Stamp {
    pub capture_ns: u64,
    pub frames: u64,
}

/// Single-producer single-consumer stamp ring; wait-free producer like [`Ring`].
pub struct Stamps {
    buf: Vec<(AtomicU64, AtomicU64)>,
    written: AtomicU64,
}

impl Stamps {
    pub fn new(capacity: usize) -> Self {
        Self { buf: (0..capacity.max(1)).map(|_| (AtomicU64::new(0), AtomicU64::new(0))).collect(), written: AtomicU64::new(0) }
    }

    pub fn push(&self, s: Stamp) {
        let w = self.written.load(Ordering::Relaxed);
        let slot = &self.buf[(w % self.buf.len() as u64) as usize];
        slot.0.store(s.capture_ns, Ordering::Relaxed);
        slot.1.store(s.frames, Ordering::Relaxed);
        self.written.store(w + 1, Ordering::Release);
    }

    /// Append the stamps after `*tail` to `out`; returns how many were lost to an overrun.
    pub fn drain(&self, tail: &mut u64, out: &mut Vec<Stamp>) -> u64 {
        let cap = self.buf.len() as u64;
        let w = self.written.load(Ordering::Acquire);
        // the oldest slot may be rewritten during the copy: keep one slot of distance
        let from = (*tail).max((w + 1).saturating_sub(cap));
        let lost = from - *tail;
        out.extend((from..w).map(|i| {
            let slot = &self.buf[(i % cap) as usize];
            Stamp { capture_ns: slot.0.load(Ordering::Relaxed), frames: slot.1.load(Ordering::Relaxed) }
        }));
        *tail = w;
        lost
    }
}

/// Capture timestamp log `usn.capture-log/0` (`--usn-capture-log`): a header line, then one line
/// per capture buffer; `lost` buffers whose stamps were overwritten are counted at the end.
pub fn capture_log(rate: u32, stamps: &[Stamp], lost: u64) -> String {
    let mut out = format!("{{\"schema\":\"usn.capture-log/0\",\"rate\":{rate},\"lost\":{lost}}}\n");
    for s in stamps {
        out.push_str(&format!("{{\"capture_ns\":{},\"frames\":{}}}\n", s.capture_ns, s.frames));
    }
    out
}

/// Capture callback state of [`Shared::deliver_stamped`]: clock anchor and samples on the timeline.
#[derive(Debug, Default)]
pub struct Resync {
    first_ns: u64,
    pushed: u64,
    anchor_pushed: u64,
    anchored: bool,
    prev_ns: u64,
    seen: u32,
    steady: u32,
}

/// Startup bound: buffers kept without correction while the capture clock is not yet steady.
const STARTUP_BUFFERS: u32 = 8;
/// Stream start for repeated stamps (about 170 ms at 256 samples per buffer): PipeWire can repeat
/// one stamp after the clock was already steady (observed up to buffer 11).
const REPEAT_BUFFERS: u32 = 32;

/// State shared between the capture callback and the render thread.
pub struct Shared {
    /// Samples of player 1 (the whole microphone when its channels are not split).
    pub ring: Ring,
    /// Samples of player 2: the channels assigned to player 2, else a copy of `ring`.
    pub ring2: Ring,
    /// `ring2` holds other channels than `ring` (set once when the capture opens).
    pub split: AtomicBool,
    pub stamps: Stamps,
    pub rate: u32,
    first_cb_ns: AtomicU64,
    first_frames: AtomicU64,
    xruns: AtomicU64,
    lost: AtomicBool,
    settled: AtomicBool,
}

/// Capture callbacks in a row, each in time, after which a new stream counts as settled.
pub const SETTLED_BUFFERS: u32 = 8;

impl Shared {
    pub fn new(rate: u32) -> Self {
        Self {
            ring: Ring::new(RING_SAMPLES),
            ring2: Ring::new(RING_SAMPLES),
            split: AtomicBool::new(false),
            stamps: Stamps::new(RING_STAMPS),
            rate,
            first_cb_ns: AtomicU64::new(0),
            first_frames: AtomicU64::new(0),
            xruns: AtomicU64::new(0),
            lost: AtomicBool::new(false),
            settled: AtomicBool::new(false),
        }
    }

    /// The ring of player `lane` (0 or 1).
    pub fn lane(&self, lane: usize) -> &Ring {
        if lane == 0 { &self.ring } else { &self.ring2 }
    }

    /// Capture callback: `mono` samples were delivered in the audio cycle at monotonic `now_ns`.
    pub fn deliver(&self, mono: &[f32], now_ns: u64) {
        self.deliver_lanes(mono, None, now_ns);
    }

    /// [`Shared::deliver`] with the samples of player 2 (same length); none copies `mono`.
    pub fn deliver_lanes(&self, mono: &[f32], second: Option<&[f32]>, now_ns: u64) {
        if self.first_cb_ns.load(Ordering::Relaxed) == 0 {
            self.first_frames.store(mono.len() as u64, Ordering::Relaxed);
            self.first_cb_ns.store(now_ns.max(1), Ordering::Release);
        }
        self.ring.push(mono);
        self.ring2.push(second.unwrap_or(mono));
    }

    /// [`Shared::deliver`] with the backend's capture timestamp of the buffer's first sample:
    /// the sample-count timeline is kept on the capture clock (TL-K7). A buffer the backend lost
    /// becomes silence of its length, a repeated one is dropped, so the timeline cannot step
    /// away from the audio clock by multiples of the buffer. Wait-free like `deliver`.
    /// Startup buffers (until the stamps advance steadily) are kept without correction, and a
    /// stamp repeated within the first [`REPEAT_BUFFERS`] buffers is a stalled stamp, not a
    /// repeated buffer.
    /// `capture_ns == 0` (no timestamp) delivers unchanged.
    pub fn deliver_stamped(&self, sync: &mut Resync, mono: &[f32], now_ns: u64, capture_ns: u64) {
        self.deliver_stamped_lanes(sync, mono, None, now_ns, capture_ns);
    }

    /// [`Shared::deliver_stamped`] with the samples of player 2 (same length as `mono`).
    pub fn deliver_stamped_lanes(&self, sync: &mut Resync, mono: &[f32], second: Option<&[f32]>, now_ns: u64, capture_ns: u64) {
        if capture_ns == 0 {
            return self.deliver_lanes(mono, second, now_ns);
        }
        let prev_ns = sync.prev_ns;
        sync.prev_ns = capture_ns;
        sync.seen = sync.seen.saturating_add(1);
        if !sync.anchored {
            // Startup: keep every sample, no xrun, until two consecutive stamp deltas match the
            // buffer duration; the clock is then anchored at this buffer. A stream that has not
            // steadied after STARTUP_BUFFERS buffers anchors at its first stamp.
            let buf_ns = mono.len() as u64 * 1_000_000_000 / u64::from(self.rate);
            let regular = prev_ns != 0 && capture_ns.abs_diff(prev_ns).abs_diff(buf_ns) <= buf_ns * 3 / 4;
            sync.steady = if regular { sync.steady + 1 } else { 0 };
            if sync.first_ns == 0 {
                sync.first_ns = capture_ns;
            }
            if sync.steady >= 2 {
                sync.first_ns = capture_ns;
                sync.anchor_pushed = sync.pushed;
            } else if sync.seen < STARTUP_BUFFERS {
                sync.pushed += mono.len() as u64;
                return self.deliver_lanes(mono, second, now_ns);
            }
            sync.anchored = true;
        }
        if capture_ns == prev_ns && sync.seen <= REPEAT_BUFFERS {
            // a stalled stamp, and the later ones stay behind: keep the buffer, re-anchor here
            (sync.first_ns, sync.anchor_pushed) = (capture_ns, sync.pushed);
        }
        let elapsed = capture_ns as i128 - i128::from(sync.first_ns);
        let due = (elapsed * i128::from(self.rate) + 500_000_000).div_euclid(1_000_000_000) as i64;
        let drift = due + sync.anchor_pushed as i64 - sync.pushed as i64;
        let tolerance = (mono.len() * 3 / 4).max(1) as i64;
        let (mut keep, mut keep2) = (mono, second);
        if sync.pushed > 0 && drift >= tolerance {
            let (mut left, zeros) = (drift.min(i64::from(self.rate)), [0.0; 512]);
            while left > 0 {
                let n = left.min(512);
                self.ring.push(&zeros[..n as usize]);
                self.ring2.push(&zeros[..n as usize]);
                left -= n;
            }
            sync.pushed += drift as u64;
            self.report_xrun();
        } else if sync.pushed > 0 && drift <= -tolerance {
            let cut = ((-drift) as usize).min(mono.len());
            keep = &mono[cut..];
            keep2 = second.map(|s| &s[cut.min(s.len())..]);
            self.report_xrun();
        }
        sync.pushed += keep.len() as u64;
        self.deliver_lanes(keep, keep2, now_ns);
    }

    /// The stream is past its opening: [`SETTLED_BUFFERS`] callbacks in a row came in time.
    pub fn settled(&self) -> bool {
        self.settled.load(Ordering::Acquire)
    }

    /// Capture callback: count the callbacks in a row that came `in_time` in `run`.
    pub fn note_callback(&self, run: &mut u32, in_time: bool) {
        *run = if in_time { run.saturating_add(1) } else { 0 };
        if *run >= SETTLED_BUFFERS {
            self.settled.store(true, Ordering::Release);
        }
    }

    pub fn report_xrun(&self) {
        self.xruns.fetch_add(1, Ordering::Relaxed);
    }

    pub fn xruns(&self) -> u64 {
        self.xruns.load(Ordering::Relaxed)
    }

    /// The device is gone (unplugged): no more samples will come from this capture.
    pub fn report_lost(&self) {
        self.lost.store(true, Ordering::Relaxed);
    }

    pub fn lost(&self) -> bool {
        self.lost.load(Ordering::Relaxed)
    }

    /// Monotonic time (ns) at which capture sample 0 was recorded (first cycle minus its
    /// buffer, device input latency not included); `None` before the first callback.
    pub fn origin_ns(&self) -> Option<u64> {
        let t = self.first_cb_ns.load(Ordering::Acquire);
        (t != 0).then(|| t.saturating_sub(self.first_frames.load(Ordering::Relaxed) * 1_000_000_000 / u64::from(self.rate)))
    }
}

/// Live pitch pipeline: samples in, DR-IF07 frames in song time out.
pub struct Live {
    det: Detector,
    front: usn_restore::ScoreFront,
    /// Front output samples still to drop (its look-ahead priming).
    lead: usize,
    scratch: Vec<f32>,
    rate: u32,
    shift_s: f64,
    frames: Vec<Frame>,
    /// Samples the detector has taken since `shift_s`.
    pushed: u64,
    /// Speaker bleed judgement against the song being played (ADR-0044); none without a song.
    bleed: Option<Judge>,
    /// Samples discarded during the running pause, and samples still to skip after it.
    discarded: u64,
    skip: u64,
}

impl Live {
    /// `origin_song_s`: song time of capture sample 0; `latency_s`: input latency to compensate.
    ///
    /// The detector's frame grid lies on song time, not on the capture's first sample: the samples
    /// before the first grid point are skipped. Where a capture starts against the output differs
    /// from song to song by whole audio cycles, and a grid that moved with it would score the same
    /// singing differently (#625).
    pub fn new(rate: u32, origin_song_s: f64, latency_s: f64) -> Result<Self, String> {
        let period = 1.0 / f64::from(usn_pitch::mpm::RATE_HZ);
        let det = Detector::new(rate)?;
        let front = usn_restore::ScoreFront::new(rate);
        let shift = origin_song_s - latency_s;
        // the tolerance keeps an origin that is on the grid from moving one frame on rounding
        let grid = (shift / period - 1e-6).ceil() * period;
        let skip = ((grid - shift) * f64::from(rate)).round().max(0.0) as u64;
        let lead = front.delay();
        Ok(Self { det, front, lead, scratch: Vec::new(), rate, shift_s: grid, frames: Vec::new(), pushed: 0, bleed: None, discarded: 0, skip })
    }

    /// Another capture takes over (the microphone was replaced during the song): its sample 0
    /// lies at song time `origin_song_s`. The frames stay one gapless stream on the same grid;
    /// the time without a microphone is unvoiced.
    pub fn switch(&mut self, rate: u32, origin_song_s: f64, latency_s: f64) -> Result<(), String> {
        let det = Detector::new(rate)?;
        let front = usn_restore::ScoreFront::new(rate);
        let period = 1.0 / f64::from(usn_pitch::mpm::RATE_HZ);
        let first = self.frames.first().map_or(self.shift_s + period - usn_pitch::mpm::DELAY_S, |f| f.t_s);
        let grid0 = first - (period - usn_pitch::mpm::DELAY_S);
        let shift = origin_song_s - latency_s;
        let ahead = ((shift - grid0) / period).floor().clamp(0.0, MAX_SWITCH_FRAMES) as usize;
        let index = ahead.max(self.frames.len());
        for i in self.frames.len()..index {
            self.frames.push(Frame { t_s: first + i as f64 * period, voiced: false, f0_hz: None, confidence: 0.0, onset: false });
        }
        let grid = grid0 + index as f64 * period;
        self.lead = front.delay();
        (self.det, self.front, self.rate, self.shift_s, self.discarded) = (det, front, rate, grid, 0);
        let off = ((shift - grid).clamp(-MAX_GAP_S, MAX_GAP_S) * f64::from(rate)).round();
        self.skip = (-off).max(0.0) as u64;
        self.det.push(&vec![0.0; off.max(0.0) as usize]);
        self.pushed = off.max(0.0) as u64;
        Ok(())
    }

    /// [`Live::switch`] to a capture that records in real time, also while the song stands still.
    /// `origin_s`: song time of its sample 0 counting finished pauses only; `stalled_at_s`: the
    /// position of a standing song. A capture that starts during the pause takes over at that
    /// position, and the pause before its sample 0 counts as discarded for [`Live::resume`].
    pub fn take_over(&mut self, rate: u32, origin_s: f64, latency_s: f64, stalled_at_s: Option<f64>) -> Result<(), String> {
        let at = stalled_at_s.map_or(origin_s, |s| origin_s.min(s));
        self.switch(rate, at, latency_s)?;
        self.discard(((origin_s - at) * f64::from(rate)).round() as u64);
        Ok(())
    }

    /// Judge speaker bleed against `reference`, the song as it is played.
    pub fn against(&mut self, reference: Option<Judge>) {
        self.bleed = reference;
    }

    /// The microphone samples before any gate, ahead of [`Live::push`] of the same samples.
    /// `vocals_gain`: the level the song's vocals are played with right now.
    pub fn hear(&mut self, samples: &[f32], vocals_gain: f32) {
        let t_s = self.shift_s + (self.pushed as f64 - self.skip as f64) / f64::from(self.rate);
        if let Some(b) = self.bleed.as_mut() {
            b.set_vocals_gain(vocals_gain);
            b.push(t_s, self.rate, samples);
        }
    }

    /// The frames that count: speaker sound, and what is not judged yet, is unvoiced.
    pub fn scored(&self) -> Vec<Frame> {
        let mut out = self.frames.clone();
        if let Some(b) = &self.bleed {
            for f in out.iter_mut().filter(|f| b.is_bleed(f.t_s) != Some(false)) {
                (f.voiced, f.f0_hz, f.onset) = (false, None, false);
            }
        }
        out
    }

    /// [`Live::scored`] after the song: everything heard is judged first.
    pub fn finish(&mut self) -> Vec<Frame> {
        if let Some(b) = self.bleed.as_mut() {
            b.finish();
        }
        self.scored()
    }

    /// This frame is known to be speaker sound.
    pub fn is_bleed(&self, f: &Frame) -> bool {
        self.bleed.as_ref().is_some_and(|b| b.is_bleed(f.t_s) == Some(true))
    }

    /// Delay of the song in the microphone, once found (diagnostics).
    pub fn bleed_delay_ms(&self) -> Option<f64> {
        self.bleed.as_ref().and_then(Judge::delay_ms)
    }

    /// Feed mono samples; returns the new frames (also kept for the log).
    pub fn push(&mut self, samples: &[f32]) -> &[Frame] {
        let from = self.frames.len();
        let n = self.skip.min(samples.len() as u64);
        self.skip -= n;
        self.pushed += samples.len() as u64 - n;
        self.scratch.clear();
        self.scratch.extend_from_slice(&samples[n as usize..]);
        self.front.process(&mut self.scratch);
        // the front's first `delay` output samples are its priming, not signal: dropping them
        // keeps detector sample k = capture sample k (the frames just arrive 3 ms later)
        let lead = self.lead.min(self.scratch.len());
        self.lead -= lead;
        self.det.push(&self.scratch[lead..]);
        while let Some(mut f) = self.det.pull() {
            f.t_s += self.shift_s;
            self.frames.push(f);
        }
        &self.frames[from..]
    }

    /// Silence for `samples` lost samples, clamped to one second.
    pub fn gap(&mut self, samples: u64) -> &[Frame] {
        let n = samples.min((MAX_GAP_S * f64::from(self.rate)) as u64) as usize;
        self.push(&vec![0.0; n])
    }

    pub fn frames(&self) -> &[Frame] {
        &self.frames
    }

    /// A device capture keeps delivering while the song is paused: `samples` are dropped.
    pub fn discard(&mut self, samples: u64) {
        self.discarded += samples;
    }

    /// The song stood still for `paused_s`: exactly that much of the capture must be missing so
    /// that frames stay in song time. What was discarded too much comes back as silence, what
    /// is still missing is skipped from the next samples.
    pub fn resume(&mut self, paused_s: f64) -> &[Frame] {
        let paused = (paused_s.max(0.0) * f64::from(self.rate)).round() as u64;
        let discarded = std::mem::take(&mut self.discarded);
        self.skip += paused.saturating_sub(discarded); // on top of what a switch still skips
        self.gap(discarded.saturating_sub(paused))
    }

    /// The frame log of the frames that count ([`Live::scored`]).
    pub fn scored_log_json(&self) -> String {
        usn_pitch::stream::with_timing(&self.scored(), usn_pitch::mpm::RATE_HZ, usn_pitch::mpm::DELAY_S)
    }

    /// The frame log: DR-IF07 stream JSON (`usn.pitch-frames/0`) of every frame so far. With song
    /// time origin 0 and no latency it is a valid stream (`usn.frames validate`).
    pub fn log_json(&self) -> String {
        usn_pitch::stream::with_timing(&self.frames, usn_pitch::mpm::RATE_HZ, usn_pitch::mpm::DELAY_S)
    }
}

/// Buffer of an emulated device (samples), as the product asks of real ones.
const EMULATED_BUFFER: usize = 256;

/// A WAV standing in for the microphone: samples become due as song time advances.
pub struct Replay {
    mono: Vec<f32>,
    pub rate: u32,
    pos: usize,
    /// An injected device with a clock of its own.
    drift: Option<Box<Drift>>,
}

/// The capture side of an emulated device whose sample clock runs `ppm` fast: the room sound (the
/// WAV, on the song clock) is sampled at the device's instants and delivered like a real capture,
/// buffer by buffer with its capture stamp, through [`Shared::deliver_stamped`].
struct Drift {
    ppm: f64,
    shared: Shared,
    sync: Resync,
    /// Samples the device has captured, and the drain position of the ring.
    captured: u64,
    tail: u64,
    out: Vec<f32>,
}

impl Replay {
    pub fn new(pcm: &Pcm) -> Self {
        Self::channels(pcm, u32::MAX)
    }

    /// Only the channels of `mask` (a mono WAV is its one channel; a mask outside is silence).
    pub fn channels(pcm: &Pcm, mask: u32) -> Self {
        let ch = pcm.channels.max(1);
        let mut mono = Vec::new();
        if mask != u32::MAX && (0..ch.min(32)).all(|c| mask & (1 << c) == 0) {
            mono = vec![0.0; pcm.samples.len() / ch];
        } else {
            downmix_mask(&pcm.samples, ch, mask, &mut mono);
        }
        Self { mono, rate: pcm.rate, pos: 0, drift: None }
    }

    /// An emulated device clock that runs `ppm` parts per million fast; 0 is a plain replay.
    pub fn drifting(mut self, ppm: f64) -> Self {
        self.drift = (ppm != 0.0).then(|| {
            Box::new(Drift { ppm, shared: Shared::new(self.rate), sync: Resync::default(), captured: 0, tail: 0, out: Vec::new() })
        });
        self
    }

    /// Samples whose capture time (from song time 0) is not after `song_s`.
    pub fn due(&mut self, song_s: f64) -> &[f32] {
        let Some(d) = self.drift.as_mut() else {
            let end = ((song_s.max(0.0) * f64::from(self.rate)) as usize).min(self.mono.len()).max(self.pos);
            let from = self.pos;
            self.pos = end;
            return &self.mono[from..end];
        };
        let rate = f64::from(self.rate);
        let device_rate = rate * (1.0 + d.ppm * 1e-6);
        let wav_end_s = self.mono.len() as f64 / rate;
        d.out.clear();
        let mut buf = [0.0f32; EMULATED_BUFFER];
        loop {
            let first_s = d.captured as f64 / device_rate;
            let done_s = (d.captured + EMULATED_BUFFER as u64) as f64 / device_rate;
            if done_s > song_s || first_s >= wav_end_s {
                break;
            }
            for (i, x) in buf.iter_mut().enumerate() {
                let at = (d.captured + i as u64) as f64 / device_rate * rate;
                let k = at as usize;
                let (a, b) = (self.mono.get(k).copied().unwrap_or(0.0), self.mono.get(k + 1).copied().unwrap_or(0.0));
                *x = a + (b - a) * (at - k as f64) as f32;
            }
            d.captured += EMULATED_BUFFER as u64;
            // the stamp of the first sample on the monotonic clock (any origin but 0)
            let stamp_ns = 1_000_000_000 + (first_s * 1e9).round() as u64;
            d.shared.deliver_stamped(&mut d.sync, &buf, stamp_ns, stamp_ns);
            d.shared.ring.drain(&mut d.tail, &mut d.out);
        }
        &d.out
    }

    /// Corrections of an emulated device's timeline so far (tests).
    pub fn corrections(&self) -> u64 {
        self.drift.as_ref().map_or(0, |d| d.shared.xruns())
    }
}

/// Average interleaved channels into mono.
pub fn downmix(data: &[f32], channels: usize, out: &mut Vec<f32>) {
    out.clear();
    let ch = channels.max(1);
    out.extend(data.chunks(ch).map(|f| f.iter().sum::<f32>() / ch as f32));
}

/// Which device channels each player hears (UltraStar Deluxe style): `map[c]` is the player
/// (1 or 2) of channel `c` (0 = left, 1 = right), 0 = the channel is not used. A player with no
/// channel hears all of them; the same channels for both players are not split.
pub type ChannelMap = [u8; 2];

/// The map that hears the whole microphone for both players (no split).
pub const UNSPLIT: ChannelMap = [1, 1];

/// Channel masks of the two players for a device with `channels` channels; none: no split.
pub fn lane_masks(map: ChannelMap, channels: usize) -> Option<[u32; 2]> {
    let all = if channels >= 32 { u32::MAX } else { (1u32 << channels.max(1)) - 1 };
    let mask = |player: u8| {
        let m = map.iter().enumerate().filter(|(c, p)| **p == player && *c < channels).fold(0u32, |m, (c, _)| m | 1 << c);
        if m == 0 { all } else { m }
    };
    let masks = [mask(1), mask(2)];
    (masks[0] != masks[1]).then_some(masks)
}

/// Average the channels of `mask` from interleaved `data` into `out`.
pub fn downmix_mask(data: &[f32], channels: usize, mask: u32, out: &mut Vec<f32>) {
    out.clear();
    let ch = channels.max(1);
    let n = (0..ch).filter(|c| *c < 32 && mask & (1 << c) != 0).count().max(1) as f32;
    out.extend(data.chunks(ch).map(|f| f.iter().enumerate().filter(|(c, _)| *c < 32 && mask & (1 << c) != 0).map(|(_, x)| x).sum::<f32>() / n));
}

/// Microphone sensitivity steps (settings, live keys): 1 = least sensitive, 10 = most.
pub const SENSITIVITY_MAX: u8 = 10;
/// Sensitivity derived from the room: the gate stands above the measured noise floor.
pub const SENSITIVITY_AUTO: u8 = 0;
pub const SENSITIVITY_DEFAULT: u8 = SENSITIVITY_AUTO;
/// The automatic gate lies this far above the noise floor (quietest 10 ms of the last seconds),
/// never above the fixed step 5 and never far below it.
const AUTO_MARGIN_DB: f32 = 18.0;
const AUTO_RANGE_DB: (f32, f32) = (-44.0, -30.0);
/// Blocks per part of the noise floor window (1 s) and parts kept (5 s).
const FLOOR_PART: u32 = 100;
const FLOOR_PARTS: usize = 5;

/// Level (dBFS, RMS of 10 ms) a sound must reach to be scored at sensitivity `level`:
/// 10 = -50 dBFS (almost everything), 5 = -30 dBFS, 1 = -14 dBFS (only close, loud singing).
/// [`SENSITIVITY_AUTO`]: the threshold before the room is measured (-30 dBFS).
pub fn sensitivity_db(level: u8) -> f32 {
    if level == SENSITIVITY_AUTO {
        return AUTO_RANGE_DB.1;
    }
    -10.0 - 4.0 * f32::from(level.min(SENSITIVITY_MAX))
}

/// Level gate of the scoring path: 10 ms blocks below the sensitivity threshold become silence,
/// so room sound, the speakers and the other singer's microphone score nothing. Opens when the
/// RMS of the running block reaches the threshold and holds 150 ms (consonants, note tails).
/// Block boundaries follow the sample stream, not the chunks `apply` is called with, so the
/// result is the same for any chunking (deterministic replay, DR-IF07).
#[derive(Debug, Clone)]
pub struct LevelGate {
    threshold: f32,
    hold: u32,
    sum_sq: f32,
    count: usize,
    opened: bool,
    /// The threshold follows the noise floor ([`SENSITIVITY_AUTO`]).
    auto: bool,
    /// Quietest block (mean square) of the last parts of a second, the running one, its length.
    floors: [f32; FLOOR_PARTS],
    floor: f32,
    part: u32,
}

impl Default for LevelGate {
    fn default() -> Self {
        let threshold = 10f32.powf(sensitivity_db(SENSITIVITY_DEFAULT) / 20.0);
        Self {
            threshold,
            hold: 0,
            sum_sq: 0.0,
            count: 0,
            opened: false,
            auto: SENSITIVITY_DEFAULT == SENSITIVITY_AUTO,
            floors: [f32::MAX; FLOOR_PARTS],
            floor: f32::MAX,
            part: 0,
        }
    }
}

impl LevelGate {
    const HOLD_BLOCKS: u32 = 15;

    pub fn set_level(&mut self, level: u8) {
        self.auto = level == SENSITIVITY_AUTO;
        if !self.auto {
            self.threshold = 10f32.powf(sensitivity_db(level) / 20.0);
        } else {
            self.threshold = self.auto_threshold();
        }
    }

    /// Threshold (dBFS) the gate applies right now.
    pub fn threshold_db(&self) -> f32 {
        20.0 * self.threshold.log10()
    }

    fn auto_threshold(&self) -> f32 {
        let floor = self.floors.iter().copied().fold(f32::MAX, f32::min);
        // nothing measured yet: the fixed step 5
        let db = if floor == f32::MAX { AUTO_RANGE_DB.1 } else { 10.0 * floor.max(1e-12).log10() + AUTO_MARGIN_DB };
        10f32.powf(db.clamp(AUTO_RANGE_DB.0, AUTO_RANGE_DB.1) / 20.0)
    }

    /// One finished block of mean square `energy` for the noise floor.
    fn hear_floor(&mut self, energy: f32) {
        self.floor = self.floor.min(energy);
        self.part += 1;
        if self.part == FLOOR_PART {
            self.floors.rotate_right(1);
            self.floors[0] = self.floor;
            (self.floor, self.part) = (f32::MAX, 0);
            if self.auto {
                self.threshold = self.auto_threshold();
            }
        }
    }

    /// Gate `buf` (mono, `rate` Hz) in place; the block state carries over to the next call.
    pub fn apply(&mut self, rate: u32, buf: &mut [f32]) {
        let block = (rate / 100).max(1) as usize;
        for x in buf.iter_mut() {
            let thr_sq = self.threshold * self.threshold;
            self.sum_sq += *x * *x;
            self.count += 1;
            if !self.opened && self.sum_sq >= thr_sq * self.count as f32 {
                self.opened = true;
                self.hold = Self::HOLD_BLOCKS;
            }
            if !self.opened && self.hold == 0 {
                *x = 0.0;
            }
            if self.count >= block {
                if !self.opened && self.hold > 0 {
                    self.hold -= 1;
                }
                self.hear_floor(self.sum_sq / self.count as f32);
                (self.sum_sq, self.count, self.opened) = (0.0, 0, false);
            }
        }
    }
}

/// What the capture of one song heard, for the product log of a song without points (#565).
#[derive(Debug, Default)]
pub struct Diag {
    /// One entry per microphone opened (more than one: it was replaced), or why none opened.
    pub sources: Vec<String>,
    pub rate: u32,
    /// Mono samples taken from the capture, those of them dropped while the song stood still,
    /// and those overwritten in the ring before they were read.
    pub samples: u64,
    pub discarded: u64,
    pub lost: u64,
    pub xruns: u64,
    /// Highest RMS (0..1) of one read.
    pub peak: f32,
}

impl Diag {
    pub fn report(&self, takeover_pending: bool, latency_s: f64) -> String {
        let source = if self.sources.is_empty() { "off".into() } else { self.sources.join(", then ") };
        let peak = if self.peak > 0.0 { format!("{:.1} dBFS", 20.0 * f64::from(self.peak).log10()) } else { "silent".into() };
        format!(
            "microphone {source}; {} samples ({:.2} s), {} discarded while stalled, {} lost, {} xruns, peak {peak}, takeover pending {}, latency {:.0} ms",
            self.samples,
            self.samples as f64 / f64::from(self.rate.max(1)),
            self.discarded,
            self.lost,
            self.xruns,
            if takeover_pending { "yes" } else { "no" },
            latency_s * 1000.0
        )
    }
}

/// Append one line, stamped with the Unix time, to the product log. Unlike the engine's log ring
/// it is never rotated away.
pub fn append_product_log(path: &std::path::Path, line: &str) -> std::io::Result<()> {
    use std::io::Write;
    let unix_s = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map_or(0, |d| d.as_secs());
    if let Some(dir) = path.parent() {
        std::fs::create_dir_all(dir)?;
    }
    writeln!(std::fs::OpenOptions::new().create(true).append(true).open(path)?, "{unix_s} {line}")
}

/// A running device input; dropping it stops the capture.
#[cfg(feature = "device")]
pub struct Input {
    pub device: String,
    pub channels: usize,
    pub format: String,
    /// The channels go to two players (see [`ChannelMap`]).
    pub split: bool,
    pub shared: Arc<Shared>,
    _stream: cpal::Stream,
}

/// Capture devices of the audio system (feature `device`). PipeWire sinks (listed as duplex:
/// their monitor) are no microphones and are left out.
#[cfg(feature = "device")]
pub fn input_devices() -> Vec<crate::devices::Device> {
    input_devices_detailed().into_iter().map(|(d, ..)| d).collect()
}

/// [`input_devices`] with each device's channel count and whether it is the system default.
#[cfg(feature = "device")]
pub fn input_devices_detailed() -> Vec<(crate::devices::Device, u16, bool)> {
    use cpal::traits::{DeviceTrait, HostTrait};
    let host = cpal::default_host();
    let cpal_default = host.default_input_device().map(|d| crate::devices::system::describe(&d).id);
    // asked only of a PipeWire host: it keeps the library initialised, and its node names mean
    // nothing to another one
    let source = Some(host.id())
        .filter(|id| id.to_string() == "pipewire")
        .and_then(|id| crate::platform::default_source_node().map(|name| cpal::DeviceId::new(id, name).to_string()));
    let Ok(all) = host.input_devices() else { return Vec::new() };
    let listed = all
        .filter(|d| !format!("{d:?}").contains("role: Sink"))
        .filter_map(|d| {
            let listed = crate::devices::system::listable(&d)?;
            Some((listed, d.default_input_config().map_or(1, |c| c.channels())))
        })
        .collect();
    mark_default(listed, cpal_default.as_deref(), source.as_deref())
}

/// Marks the listed device that "follow the default" records from: the node the audio system
/// names (`source`), else cpal's default device where that is a listed one (not under PipeWire,
/// where it is a stand-in that is not listed).
#[cfg(any(test, feature = "device"))]
fn mark_default(
    listed: Vec<(crate::devices::Device, u16)>,
    cpal_default: Option<&str>,
    source: Option<&str>,
) -> Vec<(crate::devices::Device, u16, bool)> {
    let default = source.or(cpal_default);
    listed
        .into_iter()
        .map(|(d, channels)| {
            let is_default = default == Some(d.id.as_str());
            (d, channels, is_default)
        })
        .collect()
}

/// Open a capture device (feature `device`). Mono mix of the device channels per player (`map`);
/// the callback only copies into the rings.
#[cfg(feature = "device")]
pub fn start_device(pick: &crate::devices::Pick, map: ChannelMap) -> Result<Input, String> {
    use cpal::traits::{DeviceTrait, HostTrait, StreamTrait};
    let host = cpal::default_host();
    let all = || Ok(host.input_devices().map_err(|e| e.to_string())?.collect());
    let dev = crate::devices::system::open(pick, all, host.default_input_device(), "input")?;
    let device = dev.description().map(|x| x.to_string()).unwrap_or_default();
    let cfg = dev.default_input_config().map_err(|e| e.to_string())?;
    if cfg.sample_format() != cpal::SampleFormat::F32 {
        return Err(format!("unsupported sample format {:?}", cfg.sample_format()));
    }
    let channels = usize::from(cfg.channels());
    let shared = Arc::new(Shared::new(cfg.sample_rate()));
    let (cb, err) = (Arc::clone(&shared), Arc::clone(&shared));
    let mut mono = Vec::with_capacity(8192);
    let mut mono2 = Vec::with_capacity(8192);
    let masks = lane_masks(map, channels);
    shared.split.store(masks.is_some(), Ordering::Relaxed);
    let mut last: Option<(u64, u64)> = None;
    let mut sync = Resync::default();
    let mut in_time = 0;
    let trace = Trace::from_env();
    let (tr, tr_err) = (trace.clone(), trace);
    let rate = u64::from(cfg.sample_rate());
    crate::platform::tolerate_realtime_budget();
    let mut config = cfg.config();
    config.buffer_size = crate::audio::wanted_buffer(cfg.buffer_size()); // short input buffers for the player voice (#760)
    let stream = dev
        .build_input_stream(
            config,
            move |data: &[f32], info: &cpal::InputCallbackInfo| {
                let now = crate::platform::monotonic_ns();
                match masks {
                    Some([a, b]) => {
                        downmix_mask(data, channels, a, &mut mono);
                        downmix_mask(data, channels, b, &mut mono2);
                    }
                    None => downmix(data, channels, &mut mono),
                }
                let frames = mono.len() as u64;
                // a callback gap of more than 2.5x the previous buffer is counted as a stall
                let gap = last.is_some_and(|(t, f)| now - t > f * 1_000_000_000 * 5 / (2 * rate));
                // settled: neither a burst (under half a buffer apart) nor late (over 1.5)
                let steady = last.is_some_and(|(t, f)| {
                    let buffer = f * 1_000_000_000 / rate;
                    (buffer / 2..=buffer * 3 / 2).contains(&(now - t))
                });
                let before = cb.xruns();
                if gap {
                    cb.report_xrun();
                }
                last = Some((now, frames));
                let capture_ns = info.timestamp().capture.as_nanos() as u64;
                cb.stamps.push(Stamp { capture_ns, frames });
                let cycle = crate::clock::cycle_ns(info.timestamp().callback.as_nanos(), now);
                cb.deliver_stamped_lanes(&mut sync, &mono, masks.map(|_| mono2.as_slice()), cycle, capture_ns);
                cb.note_callback(&mut in_time, steady);
                if let Some(t) = &tr {
                    let kind = match (gap, cb.xruns() - before) {
                        (true, _) => Kind::Gap,
                        (false, 0) => Kind::Callback,
                        _ => Kind::Stamp,
                    };
                    t.push(Record { input: true, ..Record::now(kind, now, frames as u32, false) });
                }
            },
            move |e: cpal::Error| match crate::audio::fault(&e) {
                crate::audio::Fault::Lost => err.report_lost(),
                crate::audio::Fault::Xrun => {
                    err.report_xrun();
                    if let Some(t) = &tr_err {
                        t.push(Record { input: true, ..Record::now(Kind::Server, crate::platform::monotonic_ns(), 0, false) });
                    }
                }
                crate::audio::Fault::NoRealtime => {}
            },
            None,
        )
        .map_err(|e| e.to_string())?;
    stream.play().map_err(|e| e.to_string())?;
    Ok(Input { device, channels, format: format!("{:?}", cfg.sample_format()), split: masks.is_some(), shared, _stream: stream })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_node_the_audio_system_names_is_the_default_though_cpal_offers_a_stand_in() {
        let dev = |id: &str| (crate::devices::Device { id: id.into(), name: id.into() }, 1);
        let marked = |cpal: &str, source| {
            let list = vec![dev("pipewire:webcam"), dev("pipewire:usb")];
            let out = mark_default(list, Some(cpal), source);
            out.into_iter().filter(|(.., default)| *default).map(|(d, ..)| d.id).collect::<Vec<_>>()
        };
        // PipeWire: the stand-in is not in the list
        assert_eq!(marked("pipewire:input_default", Some("pipewire:usb")), ["pipewire:usb"]);
        assert_eq!(marked("pipewire:input_default", None), Vec::<String>::new());
        // other hosts: cpal's default is a listed device
        assert_eq!(marked("pipewire:webcam", None), ["pipewire:webcam"]);
    }

    #[test]
    fn a_stream_is_settled_after_a_run_of_callbacks_in_time() {
        let (s, mut run) = (Shared::new(48_000), 0);
        for _ in 0..SETTLED_BUFFERS - 1 {
            s.note_callback(&mut run, true);
        }
        s.note_callback(&mut run, false); // the run starts again
        for _ in 0..SETTLED_BUFFERS - 1 {
            s.note_callback(&mut run, true);
            assert!(!s.settled());
        }
        s.note_callback(&mut run, true);
        assert!(s.settled());
        s.note_callback(&mut run, false);
        assert!(s.settled(), "a later stall does not take it back");
    }

    fn sine(rate: u32, hz: f64, secs: f64) -> Vec<f32> {
        (0..(f64::from(rate) * secs) as usize).map(|i| (0.3 * (std::f64::consts::TAU * hz * i as f64 / f64::from(rate)).sin()) as f32).collect()
    }

    #[test]
    fn the_product_log_keeps_every_line_and_the_report_names_the_microphone() {
        let d = Diag {
            sources: vec!["\"C920\" 32000 Hz 1 ch F32".into()],
            rate: 32_000,
            samples: 64_000,
            discarded: 320,
            peak: 0.1,
            ..Diag::default()
        };
        let report = d.report(false, 0.0);
        assert_eq!(
            report,
            "microphone \"C920\" 32000 Hz 1 ch F32; 64000 samples (2.00 s), 320 discarded while stalled, 0 lost, 0 xruns, peak -20.0 dBFS, takeover pending no, latency 0 ms"
        );
        assert!(Diag::default().report(true, 0.0).starts_with("microphone off; 0 samples (0.00 s)"));
        let dir = std::env::temp_dir().join(format!("usn-product-log-{}", std::process::id()));
        let path = dir.join("new/product.log");
        append_product_log(&path, "one").unwrap();
        append_product_log(&path, "two").unwrap();
        let text = std::fs::read_to_string(&path).unwrap();
        std::fs::remove_dir_all(&dir).unwrap();
        let lines: Vec<&str> = text.lines().collect();
        assert!(lines.len() == 2 && lines[0].ends_with(" one") && lines[1].ends_with(" two"), "{text}");
    }

    /// Look-ahead of the score front at 48 kHz.
    const LEAD: u64 = 144;

    /// What `Live` hands the detector for capture `x` (48 kHz): the score front's output without
    /// its priming.
    fn restored(x: &[f32]) -> Vec<f32> {
        let mut f = usn_restore::ScoreFront::new(48_000);
        let mut y = x.to_vec();
        f.process(&mut y);
        assert_eq!(f.delay() as u64, LEAD);
        y.drain(..f.delay());
        y
    }

    #[test]
    fn frames_do_not_depend_on_where_the_capture_started() {
        // one signal on the song clock, heard by captures that start 0, 1 and 5 audio cycles in
        let song = sine(48_000, 330.0, 1.0);
        let heard = |cycles: usize| {
            let from = cycles * 1024;
            let mut live = Live::new(48_000, from as f64 / 48_000.0, 0.04272).unwrap();
            live.push(&song[from..]).to_vec()
        };
        let first = heard(0);
        for cycles in [1, 5] {
            let late = heard(cycles);
            // skip the frames whose window reaches back before the later start
            for f in late.iter().skip(10) {
                let same = first.iter().find(|g| (g.t_s - f.t_s).abs() < 1e-9).unwrap_or_else(|| panic!("{cycles}: no frame at {}", f.t_s));
                // the score front's filters start from rest: the same pitch to well below a cent
                assert_eq!(same.voiced, f.voiced, "{cycles} cycles, t {}", f.t_s);
                assert!((same.f0_hz.unwrap_or(0.0) - f.f0_hz.unwrap_or(0.0)).abs() < 0.05, "{cycles} cycles, t {}", f.t_s);
            }
        }
    }

    /// Six minutes of two emulated devices, 44.1 kHz and 48 kHz, their clocks 100 ppm apart, hearing
    /// the same bursts: the pitch frames of both stay within 10 ms of each other (issue #903).
    #[test]
    fn two_devices_with_their_own_clocks_stay_in_time_over_six_minutes() {
        const SECS: usize = 360;
        let burst = |rate: u32| {
            // a 0.5 s tone every 10 s, starting at x.25 s
            let n = SECS * rate as usize;
            let samples = (0..n)
                .map(|i| {
                    let t = i as f64 / f64::from(rate);
                    if (0.25..0.75).contains(&(t % 10.0)) { (0.3 * (std::f64::consts::TAU * 330.0 * t).sin()) as f32 } else { 0.0 }
                })
                .collect();
            Pcm { rate, channels: 1, samples }
        };
        let onsets = |rate: u32, ppm: f64| {
            let mut mic = Replay::new(&burst(rate)).drifting(ppm);
            let mut live = Live::new(rate, 0.0, 0.0).unwrap();
            // the render loop at 60 Hz
            let (mut onsets, mut voiced) = (Vec::new(), false);
            for frame in 1..=(SECS * 60 + 60) {
                let due = mic.due(frame as f64 / 60.0).to_vec();
                for f in live.push(&due) {
                    if f.voiced && !voiced && onsets.last().is_none_or(|t| f.t_s - t > 5.0) {
                        onsets.push(f.t_s);
                    }
                    voiced = f.voiced;
                }
            }
            (onsets, mic.corrections())
        };
        let (fast, corrections) = onsets(44_100, 100.0);
        let (slow, _) = onsets(48_000, 0.0);
        assert!(corrections >= 5, "100 ppm over 6 min is 36 ms: the timeline was corrected, got {corrections}");
        assert_eq!((fast.len(), slow.len()), (36, 36));
        let worst = fast.iter().zip(&slow).map(|(a, b)| (a - b).abs()).fold(0.0, f64::max);
        assert!(worst <= 0.010, "offset between the singers {worst} s");
    }

    #[test]
    fn a_replay_hears_only_the_asked_channel() {
        let stereo = Pcm { rate: 48_000, channels: 2, samples: [0.5, -0.25].repeat(480) };
        assert_eq!(Replay::channels(&stereo, 1).due(1.0)[0], 0.5);
        assert_eq!(Replay::channels(&stereo, 2).due(1.0)[0], -0.25);
        assert_eq!(Replay::new(&stereo).due(1.0)[0], 0.125);
        let mono = Pcm { rate: 48_000, channels: 1, samples: vec![0.5; 480] };
        assert_eq!(Replay::channels(&mono, 2).due(1.0).iter().filter(|x| **x != 0.0).count(), 0, "a missing channel is silent");
    }

    #[test]
    fn ring_delivers_in_order_and_counts_overrun_losses() {
        let r = Ring::new(8);
        let (mut tail, mut out) = (0, Vec::new());
        r.push(&[1.0, 2.0, 3.0]);
        assert_eq!(r.drain(&mut tail, &mut out), 0);
        assert_eq!(out, [1.0, 2.0, 3.0]);
        let big: Vec<f32> = (0..13).map(|i| i as f32).collect();
        r.push(&big); // 13 > capacity 8: the consumer lost 5
        out.clear();
        assert_eq!(r.drain(&mut tail, &mut out), 5);
        assert_eq!(out, big[5..]);
    }

    #[test]
    fn stamps_arrive_in_order_and_overruns_are_counted() {
        let r = Stamps::new(4);
        let (mut tail, mut out) = (0, Vec::new());
        let st = |i: u64| Stamp { capture_ns: i * 10, frames: 480 };
        r.push(st(1));
        r.push(st(2));
        assert_eq!(r.drain(&mut tail, &mut out), 0);
        assert_eq!(out, [st(1), st(2)]);
        (3..=9).for_each(|i| r.push(st(i)));
        out.clear();
        assert_eq!(r.drain(&mut tail, &mut out), 4);
        assert_eq!(out, [st(7), st(8), st(9)]);
        assert_eq!(
            capture_log(48_000, &out[..1], 4),
            "{\"schema\":\"usn.capture-log/0\",\"rate\":48000,\"lost\":4}\n{\"capture_ns\":70,\"frames\":480}\n"
        );
    }

    #[test]
    fn origin_is_first_callback_minus_its_buffer() {
        let s = Shared::new(48_000);
        assert_eq!(s.origin_ns(), None);
        s.deliver(&[0.0; 480], 110_000_000);
        s.deliver(&[0.0; 480], 120_000_000);
        assert_eq!(s.origin_ns(), Some(100_000_000));
        s.report_xrun();
        assert_eq!(s.xruns(), 1);
    }

    /// Everything the ring holds, as the render thread would drain it.
    fn drained(s: &Shared) -> Vec<f32> {
        let mut out = Vec::new();
        s.ring.drain(&mut 0, &mut out);
        out
    }

    #[test]
    fn a_lost_buffer_becomes_silence_and_a_repeated_one_is_dropped() {
        let (s, mut r) = (Shared::new(48_000), Resync::default());
        let buf_ns = 256 * 1_000_000_000 / 48_000;
        let ramp = |k: u64| (0..256).map(|i| (k * 256 + i) as f32 + 1.0).collect::<Vec<f32>>();
        // past the stream start: [43 lost], 44, 44 again (repeated), 45 with a 40 us jitter
        for k in (0..43).chain([44, 44, 45]) {
            let jitter = if k == 45 { 40_000 } else { 0 };
            s.deliver_stamped(&mut r, &ramp(k), 1, 1_000_000_000 + k * buf_ns + jitter);
        }
        let out = drained(&s);
        assert_eq!(out.len(), 46 * 256, "one buffer in, one out: the timeline follows the capture clock");
        assert!(out[43 * 256..44 * 256].iter().all(|&x| x == 0.0));
        assert_eq!(out[44 * 256], 44.0 * 256.0 + 1.0);
        assert_eq!(out[45 * 256], 45.0 * 256.0 + 1.0);
        assert_eq!(s.xruns(), 2);
        // without timestamps nothing is corrected
        let s = Shared::new(48_000);
        s.deliver_stamped(&mut Resync::default(), &ramp(0), 1, 0);
        assert_eq!((drained(&s).len(), s.xruns()), (256, 0));
    }

    #[test]
    fn equal_start_timestamps_preserve_all_samples_without_xruns() {
        let (s, mut r) = (Shared::new(48_000), Resync::default());
        let buf_ns = 256 * 1_000_000_000 / 48_000;
        let mut expected = Vec::new();
        for k in 0..8u64 {
            let buf = vec![k as f32 + 1.0; 256];
            expected.extend_from_slice(&buf);
            let ts = 1_000_000_000 + k.saturating_sub(2) * buf_ns;
            s.deliver_stamped(&mut r, &buf, 1, ts);
        }
        assert_eq!(drained(&s), expected);
        assert_eq!(s.xruns(), 0);
    }

    #[test]
    fn advancing_then_equal_start_burst_preserves_all_samples_without_xruns() {
        let (s, mut r) = (Shared::new(48_000), Resync::default());
        let buf_ns = 256 * 1_000_000_000 / 48_000;
        let t1 = 1_000_000_000 + 3_000_000;
        let mut expected = Vec::new();
        for k in 0..12u64 {
            let buf = vec![k as f32 + 1.0; 256];
            expected.extend_from_slice(&buf);
            let ts = if k == 0 { 1_000_000_000 } else { t1 + k.saturating_sub(3) * buf_ns };
            s.deliver_stamped(&mut r, &buf, 1, ts);
        }
        assert_eq!(drained(&s), expected);
        assert_eq!(s.xruns(), 0);
    }

    #[test]
    fn a_late_repeated_stamp_at_stream_start_preserves_all_samples_without_xruns() {
        let buf_ns = 256 * 1_000_000_000 / 48_000;
        // the stamp stands still once after the clock was anchored and stays one buffer behind
        for repeat in [3u64, 11, u64::from(REPEAT_BUFFERS) - 1] {
            let (s, mut r) = (Shared::new(48_000), Resync::default());
            let mut expected = Vec::new();
            for k in 0..64u64 {
                let buf = vec![k as f32 + 1.0; 256];
                expected.extend_from_slice(&buf);
                s.deliver_stamped(&mut r, &buf, 1, 1_000_000_000 + (k - u64::from(k >= repeat)) * buf_ns);
            }
            assert_eq!(drained(&s), expected, "repeat at buffer {repeat}");
            assert_eq!(s.xruns(), 0, "repeat at buffer {repeat}");
        }
    }

    #[test]
    fn lost_second_buffer_is_absorbed_by_the_startup_phase() {
        let (s, mut r) = (Shared::new(48_000), Resync::default());
        let buf_ns = 256 * 1_000_000_000 / 48_000;
        // the clock is not steady before buffer 4: no correction, no xrun, every sample kept
        for (k, ts) in [(0u64, 0u64), (1, 2), (2, 3), (3, 4), (4, 5)] {
            s.deliver_stamped(&mut r, &[k as f32 + 1.0; 256], 1, 1_000_000_000 + ts * buf_ns);
        }
        assert_eq!((drained(&s).len(), s.xruns()), (5 * 256, 0));
    }

    #[test]
    fn a_stream_that_never_steadies_falls_back_to_the_first_stamp() {
        let (s, mut r) = (Shared::new(48_000), Resync::default());
        let buf_ns = 256 * 1_000_000_000 / 48_000;
        for k in 0..12u64 {
            s.deliver_stamped(&mut r, &[0.5; 256], 1, 1_000_000_000 + k * 2 * buf_ns);
        }
        assert!(s.xruns() > 0);
    }

    #[test]
    fn timestamp_jitter_below_a_buffer_changes_nothing() {
        let (s, mut r) = (Shared::new(48_000), Resync::default());
        let buf_ns = 256 * 1_000_000_000 / 48_000;
        for k in 0..100u64 {
            let jitter = if k % 2 == 0 { 0 } else { 2_000_000 }; // 2 ms < 3/4 buffer
            s.deliver_stamped(&mut r, &[0.5; 256], 1, 5_000_000_000 + k * buf_ns + jitter);
        }
        assert_eq!((drained(&s).len(), s.xruns()), (100 * 256, 0));
    }

    #[test]
    fn replay_frames_equal_offline_analysis_whatever_the_chunking() {
        let x = sine(48_000, 220.0, 1.0);
        let offline = usn_pitch::mpm::analyze(&restored(&x), 48_000).unwrap();
        let (mut a, mut b) = (Live::new(48_000, 0.0, 0.0).unwrap(), Live::new(48_000, 0.0, 0.0).unwrap());
        a.push(&x);
        for c in x.chunks(441) {
            b.push(c);
        }
        assert_eq!(a.frames(), &offline[..]);
        assert_eq!(a.frames(), b.frames());
        let voiced: Vec<_> = a.frames().iter().filter(|f| f.voiced).collect();
        assert!(voiced.len() > 40 && voiced.iter().all(|f| (f.f0_hz.unwrap() - 220.0).abs() < 2.0));
        assert_eq!(a.frames().iter().filter(|f| f.onset).count(), 1);
    }

    #[test]
    fn frames_are_stamped_in_song_time_after_compensation() {
        let x = sine(48_000, 220.0, 0.5);
        let mut plain = Live::new(48_000, 0.0, 0.0).unwrap();
        let mut shifted = Live::new(48_000, 2.0, 0.05).unwrap();
        plain.push(&x);
        shifted.push(&x);
        for (p, s) in plain.frames().iter().zip(shifted.frames()) {
            assert!((s.t_s - p.t_s - 1.95).abs() < 1e-9);
            assert_eq!((p.f0_hz, p.voiced), (s.f0_hz, s.voiced));
        }
    }

    #[test]
    fn a_gap_keeps_alignment_and_is_clamped() {
        let mut l = Live::new(48_000, 0.0, 0.0).unwrap();
        assert_eq!(l.gap(24_000 + LEAD).len(), 50); // 0.5 s of silence (+ the front's look-ahead)
        assert!(l.frames().iter().all(|f| !f.voiced));
        assert!(l.gap(u64::MAX).len() <= 100);
    }

    #[test]
    fn a_pause_leaves_exactly_its_length_out_of_the_capture() {
        let x = sine(48_000, 220.0, 1.0);
        let offline = usn_pitch::mpm::analyze(&restored(&x), 48_000).unwrap();
        // 0.25 s pause in the middle; the render thread discarded less, then more, than that
        for discarded in [9_000usize, 15_000] {
            let mut l = Live::new(48_000, 0.0, 0.0).unwrap();
            l.push(&x[..24_000]);
            l.discard(discarded as u64);
            let silence = l.resume(0.25).len();
            if discarded < 12_000 {
                assert_eq!(silence, 0);
                l.push(&vec![0.9; 12_000 - discarded]); // the rest of the pause: skipped
                l.push(&x[24_000..]);
                assert_eq!(l.frames(), &offline[..]);
            } else {
                l.push(&x[24_000 + (discarded - 12_000)..]); // 3000 samples too many are silence
                assert_eq!(l.frames().len(), offline.len());
            }
        }
    }

    #[test]
    fn a_replaced_microphone_continues_the_same_frame_stream() {
        let x = sine(48_000, 220.0, 0.5);
        let mut l = Live::new(48_000, 0.0, 0.0).unwrap();
        l.push(&x);
        // unplugged at 0.5 s; a 44.1 kHz microphone starts at song time 1.0 s
        l.switch(44_100, 1.0, 0.0).unwrap();
        l.push(&sine(44_100, 330.0, 0.505)); // + the front's look-ahead
        let f = l.frames();
        assert_eq!(f.len(), 150);
        assert!(f.windows(2).all(|w| (w[1].t_s - w[0].t_s - 0.01).abs() < 1e-9));
        assert!(f[50..100].iter().all(|f| !f.voiced));
        assert!((f[140].f0_hz.unwrap() - 330.0).abs() < 3.0);
        let stream = usn_pitch::json::parse(&l.log_json()).unwrap();
        assert!(usn_pitch::validate::validate(&stream, None).is_empty());
    }

    #[test]
    fn a_microphone_replaced_during_a_pause_keeps_what_is_sung_after_it() {
        // 1 s sung, pause at song position 1 s; the replacement starts `e` s into the pause of `p` s
        for (e, p) in [(0.2, 2.0), (30.0, 40.0)] {
            let mut l = Live::new(48_000, 0.0, 0.0).unwrap();
            l.push(&sine(48_000, 220.0, 1.0));
            l.discard(4_800); // the old microphone, before it vanished
            l.take_over(44_100, 1.0 + e, 0.0, Some(1.0)).unwrap();
            l.discard((44_100.0 * (p - e)) as u64);
            l.resume(p);
            l.push(&sine(44_100, 330.0, 5.0));
            let f = l.frames();
            assert!(f.windows(2).all(|w| (w[1].t_s - w[0].t_s - 0.01).abs() < 1e-9), "e={e}");
            assert!((f.last().unwrap().t_s - 6.0).abs() < 0.1, "e={e}: ends at {}", f.last().unwrap().t_s);
            let after: Vec<_> = f.iter().filter(|f| f.t_s > 1.06).collect();
            assert!(after.len() > 240 && after.iter().all(|f| f.f0_hz.is_some_and(|hz| (hz - 330.0).abs() < 3.0)), "e={e}");
        }
    }

    #[test]
    fn a_take_over_in_a_running_song_is_a_switch() {
        let (mut a, mut b) = (Live::new(48_000, 0.0, 0.0).unwrap(), Live::new(48_000, 0.0, 0.0).unwrap());
        for l in [&mut a, &mut b] {
            l.push(&sine(48_000, 220.0, 0.5));
        }
        a.switch(48_000, 1.0, 0.0).unwrap();
        b.take_over(48_000, 1.0, 0.0, None).unwrap();
        for l in [&mut a, &mut b] {
            l.push(&sine(48_000, 330.0, 0.5));
        }
        assert_eq!(a.frames(), b.frames());
    }

    #[test]
    fn replay_hands_out_samples_as_song_time_advances() {
        let pcm = Pcm { rate: 1000, channels: 2, samples: (0..40).map(|i| i as f32).collect() };
        let mut r = Replay::new(&pcm);
        assert_eq!(r.due(0.005).len(), 5);
        assert_eq!(r.due(0.004).len(), 0); // time never runs backwards
        assert_eq!(r.due(10.0).len(), 15); // 20 stereo frames in total
        assert_eq!(Replay::new(&pcm).due(1.0)[0], 0.5); // channel mean of (0, 1)
    }

    /// #565: what the microphone callback delivers reaches the scorer: tone -> `Shared::deliver`
    /// in device-sized buffers -> ring -> `Live` -> frames in song time -> `Song::score`, as the
    /// render thread of the game does it, with the capture started 80 ms before the song.
    #[test]
    fn a_tone_fed_like_the_microphone_stream_scores_points() {
        let txt = "#VERSION:1.0.0\n#TITLE:T\n#ARTIST:A\n#AUDIO:x.wav\n#BPM:240\n#GAP:500\n: 0 16 0 ba\n: 20 16 2 ko\nE\n";
        let song = crate::song::Song::from_txt(txt.as_bytes()).unwrap();
        let rate = 48_000u32;
        let tone = |i: u64| {
            let t = i as f64 / f64::from(rate);
            (0.3 * (std::f64::consts::TAU * if t < 1.5 { 261.63 } else { 293.66 } * t).sin()) as f32 // C4, then D4
        };
        let (shared, mut tail, mut live) = (Shared::new(rate), 0, None::<Live>);
        let (capture_origin_ns, song_origin_ns) = (1_000_000_000u64, 1_080_000_000u64);
        for chunk in 0..(4 * u64::from(rate) / 256) {
            let buf: Vec<f32> = (chunk * 256..(chunk + 1) * 256).map(tone).collect();
            shared.deliver(&buf, capture_origin_ns + (chunk + 1) * 256 * 1_000_000_000 / u64::from(rate));
            let origin_s = (shared.origin_ns().unwrap() as f64 - song_origin_ns as f64) / 1e9;
            let l = live.get_or_insert_with(|| Live::new(rate, origin_s, 0.0).unwrap());
            let mut drained = Vec::new();
            assert_eq!(shared.ring.drain(&mut tail, &mut drained), 0);
            l.push(&drained);
        }
        let score = song.score(live.unwrap().frames()).unwrap();
        assert!(score.points > 8000 && score.pitch_percent > 85, "{score:?}");
    }

    #[test]
    fn the_level_gate_silences_quiet_sound_and_holds_after_singing() {
        let mut g = LevelGate::default(); // -30 dBFS
        let mut quiet = vec![0.01f32; 1000]; // -40 dBFS
        g.apply(1000, &mut quiet);
        assert!(quiet.iter().all(|x| *x == 0.0));
        let mut sung: Vec<f32> = [vec![0.2f32; 10], vec![0.01; 300]].concat();
        g.apply(1000, &mut sung);
        assert!(sung[..160].iter().all(|x| *x != 0.0) && sung[170..].iter().all(|x| *x == 0.0), "held 150 ms");
        g.set_level(SENSITIVITY_MAX);
        let mut quiet = vec![0.01f32; 100];
        g.apply(1000, &mut quiet);
        assert!(quiet.iter().all(|x| *x != 0.0), "most sensitive: -50 dBFS passes");
        assert_eq!((sensitivity_db(1), sensitivity_db(10)), (-14.0, -50.0));
        assert_eq!(sensitivity_db(SENSITIVITY_AUTO), -30.0);
    }

    #[test]
    fn the_level_gate_does_not_depend_on_how_the_stream_is_chunked() {
        let sig: Vec<f32> = (0..2000).map(|i| if (300..420).contains(&i) { 0.2 } else { 0.01 + 0.03 * ((i * 7 % 13) as f32 / 13.0) }).collect();
        let whole = {
            let (mut g, mut b) = (LevelGate::default(), sig.clone());
            g.apply(1000, &mut b);
            b
        };
        for chunk in [1usize, 3, 7, 10, 64, 333] {
            let (mut g, mut out) = (LevelGate::default(), Vec::new());
            for c in sig.chunks(chunk) {
                let mut c = c.to_vec();
                g.apply(1000, &mut c);
                out.extend(c);
            }
            assert_eq!(out, whole, "chunk {chunk}");
        }
    }

    #[test]
    fn a_stereo_microphone_splits_into_two_players() {
        assert_eq!(lane_masks(UNSPLIT, 2), None);
        assert_eq!(lane_masks([1, 2], 2), Some([0b01, 0b10]));
        assert_eq!(lane_masks([2, 1], 2), Some([0b10, 0b01]));
        // a mono microphone cannot be split; a player without channel hears all of them
        assert_eq!(lane_masks([1, 2], 1), None);
        assert_eq!(lane_masks([0, 2], 2), Some([0b11, 0b10]));
        let mut out = Vec::new();
        downmix_mask(&[1.0, 3.0, 5.0, 7.0], 2, 0b10, &mut out);
        assert_eq!(out, [3.0, 7.0]);
        let s = Shared::new(1000);
        s.deliver_lanes(&[1.0, 1.0], Some(&[2.0, 2.0]), 1);
        s.deliver(&[3.0], 2);
        let (mut a, mut b) = (Vec::new(), Vec::new());
        s.ring.drain(&mut 0, &mut a);
        s.ring2.drain(&mut 0, &mut b);
        assert_eq!((a, b), (vec![1.0, 1.0, 3.0], vec![2.0, 2.0, 3.0]));
    }

    #[test]
    fn downmix_averages_channels() {
        let mut out = Vec::new();
        downmix(&[1.0, 3.0, 2.0, 4.0], 2, &mut out);
        assert_eq!(out, [2.0, 3.0]);
    }

    #[test]
    fn log_of_a_replay_is_the_dr_if07_stream() {
        let mut l = Live::new(48_000, 0.0, 0.0).unwrap();
        l.push(&sine(48_000, 330.0, 0.3));
        let j = l.log_json();
        assert!(j.starts_with("{\"schema\":\"usn.pitch-frames/0\",\"frame_rate_hz\":100,"), "{j}");
        assert!(j.contains("\"voiced\":true"));
    }

    /// Seconds of room noise, then a tone, both as amplitudes in dBFS RMS: does the tone pass?
    fn gated(level: u8, floor_db: f32, tone_db: f32, chunk: usize) -> (bool, f32) {
        let amp = |db: f32| 10f32.powf(db / 20.0);
        let mut buf: Vec<f32> = (0..48_000 * 2).map(|i| if i % 2 == 0 { amp(floor_db) } else { -amp(floor_db) }).collect();
        buf.extend((0..4_800).map(|i| amp(tone_db) * std::f32::consts::SQRT_2 * (i as f32 * 0.0288).sin()));
        let mut gate = LevelGate::default();
        gate.set_level(level);
        for part in buf.chunks_mut(chunk) {
            gate.apply(48_000, part);
        }
        (buf[96_000 + 960..].iter().any(|x| *x != 0.0), gate.threshold_db())
    }

    #[test]
    fn the_automatic_gate_follows_the_noise_floor_within_its_bounds() {
        // a quiet room: a singer far from the microphone at -38 dBFS counts, at step 5 it did not
        let (passes, threshold) = gated(SENSITIVITY_AUTO, -60.0, -38.0, 1024);
        assert!(passes && (threshold + 42.0).abs() < 0.1, "{threshold}");
        assert!(!gated(5, -60.0, -38.0, 1024).0);
        // a silent input does not open the gate further than the bound, a loud room not above step 5
        assert!((gated(SENSITIVITY_AUTO, -200.0, -20.0, 1024).1 + 44.0).abs() < 0.1);
        assert!((gated(SENSITIVITY_AUTO, -35.0, -20.0, 1024).1 + 30.0).abs() < 0.1);
        // the room itself stays shut, and chunking does not matter
        assert!(!gated(SENSITIVITY_AUTO, -50.0, -40.0, 1024).0);
        assert_eq!(gated(SENSITIVITY_AUTO, -60.0, -38.0, 1), gated(SENSITIVITY_AUTO, -60.0, -38.0, 777));
    }
}
