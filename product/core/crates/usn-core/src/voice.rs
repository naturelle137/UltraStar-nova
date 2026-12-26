// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Player voice (#760): the player's voice through the speakers, polished.
//!
//! Runs inside the output callback after the song mix: microphone samples (read from the capture
//! ring without allocation) are resampled to the output rate, restored (`usn-restore` monitor
//! front: declipper, plosive/thump and proximity low-band guard; 3 ms look-ahead), pitch-detected (YIN on a 12 kHz
//! decimation), pulled onto the chart note sung at that time (score-aware autotune, TD-PSOLA
//! with ~26 ms delay including the restoration look-ahead; shorter for higher voices on
//! request, #798), polished (gate, EQ with de-nasal cut and warmth, adaptive presence for
//! weak voices, compressor, small reverb), levelled to the song's vocal stem and added.
//! Scoring never sees this signal: it keeps reading the raw capture ring.
//!
//! One live slider (`VoiceCtl::step`, 0..=10) with the owner's three points (2026-12-16):
//! 0 = original vocals 100 %, own voice off; 5 = original 53 % (heard as "40 %" in the offline
//! test), own voice +3.8 dB over the vocal stem's active level; 10 = original 0 %, own voice
//! +9.8 dB. Linear in amplitude between the points.

use crate::capture::Shared;
use std::sync::atomic::{AtomicU32, Ordering};
use std::sync::{Arc, Mutex};

pub const STEPS: u32 = 10;
/// Output latency of the song stream (callback to audible), written by the output callback.
pub static OUTPUT_LATENCY_NS: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
const SR: f32 = 48_000.0;
/// Delay (samples) of look-ahead plus PSOLA: two periods at the lowest pitch (80 Hz) plus a
/// margin (~26 ms).
const DELAY: i64 = 1240;
/// Short PSOLA delay (#798, ~5 ms): only a floor. A grain never reads ahead of the input, so the
/// delay of a voiced sound follows the period sung: about two periods, below [`DELAY`] for every
/// pitch above 80 Hz.
const SHORT_DELAY: i64 = 256;
/// Grain half width (samples) without a pitch. Unshifted grains rebuild the input exactly at any
/// width; the short path needs a small one so consonants are not held back as long as a low note.
const T_UNVOICED: i64 = 480;
const SHORT_T_UNVOICED: i64 = 128;
const T_MAX: f32 = 600.0;
const BUF: usize = 8192;
const DEC: usize = 4; // 48 kHz -> 12 kHz for pitch detection
const YIN_W: usize = 384;
const TAU_MIN: usize = 15; // 800 Hz at 12 kHz
const TAU_MAX: usize = 150; // 80 Hz
const HOP: usize = 64; // decimated samples per pitch frame (5.3 ms)
/// Song time between what the output plays now and the singing that reaches us now.
const SING_LAG_S: f64 = 0.2;
const KEEP_VIBRATO: f32 = 0.5;
/// Gate gain for loud unvoiced sound that is no sibilant (breath, rubbing): -9 dB, not muted.
const BREATH_GAIN: f32 = 0.35;
/// Share of energy above 4 kHz from which unvoiced sound counts as a sibilant ("s", "z", "sch").
const SIBILANT_SHARE: f32 = 0.35;
/// Loud unvoiced sound shorter than this (samples, 60 ms) is never dipped: it may be a note onset
/// the pitch tracker has not reported yet.
const BREATH_HOLDOFF: u32 = 2880;
/// Presence reference (dB, band 1.8-5 kHz over < 800 Hz) calibrated on the S1/03 test: used for
/// a song without a usable vocal stem; with one the reference comes from the stem (#767).
const PRESENCE_REF_DB: f32 = -13.5;
/// A stem's own presence ratio is kept in this range (separation artefacts, extreme voices).
const PRESENCE_REF_RANGE: (f32, f32) = (-20.0, -8.0);
const ORIG_AT_MID: f32 = 0.533;
const OWN_MID_DB: f32 = 3.8;
const OWN_END_DB: f32 = 9.8;

/// Shared between the game thread and the output callback.
#[derive(Default)]
pub struct VoiceCtl {
    step: AtomicU32,
    preset: AtomicU32,
    /// Howl hits of the running song (the overlay shows a notice when it grows).
    pub howl_hits: AtomicU32,
    mic: Mutex<Option<Arc<Shared>>>,
    second_mic: Mutex<Option<Arc<Shared>>>,
}

impl VoiceCtl {
    pub fn step(&self) -> u32 {
        self.step.load(Ordering::Relaxed).min(STEPS)
    }
    /// Move the slider by `delta` steps; returns the new step.
    pub fn nudge(&self, delta: i32) -> u32 {
        let s = (self.step() as i32 + delta).clamp(0, STEPS as i32) as u32;
        self.step.store(s, Ordering::Relaxed);
        s
    }
    /// Current effect preset (index into [`crate::voicefx::PRESETS`]).
    pub fn preset(&self) -> usize {
        (self.preset.load(Ordering::Relaxed) as usize).min(crate::voicefx::PRESETS.len() - 1)
    }
    /// Switch the preset by `delta`, wrapping; returns the new one.
    pub fn cycle_preset(&self, delta: i32) -> usize {
        let n = crate::voicefx::PRESETS.len() as i32;
        let p = (self.preset() as i32 + delta).rem_euclid(n) as usize;
        self.preset.store(p as u32, Ordering::Relaxed);
        p
    }
    /// Slider step and preset a song starts with (the saved settings, #767).
    pub fn set_start(&self, step: u8, preset: u8) {
        self.step.store(u32::from(step).min(STEPS), Ordering::Relaxed);
        self.preset.store(u32::from(preset), Ordering::Relaxed);
    }
    pub fn set_mic(&self, mic: Option<Arc<Shared>>) {
        *self.mic.lock().unwrap_or_else(|e| e.into_inner()) = mic;
    }
    /// The second singer's own stream (two devices); none: they share the first one's lanes.
    pub fn set_second_mic(&self, mic: Option<Arc<Shared>>) {
        *self.second_mic.lock().unwrap_or_else(|e| e.into_inner()) = mic;
    }
    fn second_mic(&self) -> Option<Arc<Shared>> {
        self.second_mic.try_lock().ok().and_then(|m| m.clone())
    }
    fn mic(&self) -> Option<Arc<Shared>> {
        // never blocks the callback: a busy slot is the same as no microphone for this buffer
        self.mic.try_lock().ok().and_then(|m| m.clone())
    }
}

/// `USN_VOICE_LATENCY=short` asks for the short PSOLA delay (#798); anything else keeps the long one.
pub fn short_delay_wanted() -> bool {
    std::env::var("USN_VOICE_LATENCY").is_ok_and(|v| v == "short")
}

/// Gains of the slider: (original vocals 0..1, own voice level in dB over the stem, None = off).
pub fn mix_at(step: u32) -> (f32, Option<f32>) {
    let s = step.min(STEPS) as f32 / STEPS as f32;
    let a = |db: f32| 10f32.powf(db / 20.0);
    if s <= 0.0 {
        return (1.0, None);
    }
    let (orig, own) = if s <= 0.5 {
        let k = s / 0.5;
        (1.0 + k * (ORIG_AT_MID - 1.0), k * a(OWN_MID_DB))
    } else {
        let k = (s - 0.5) / 0.5;
        (ORIG_AT_MID * (1.0 - k), a(OWN_MID_DB) + k * (a(OWN_END_DB) - a(OWN_MID_DB)))
    };
    (orig, Some(20.0 * own.log10()))
}

#[derive(Clone, Copy, Default)]
struct Biquad {
    b: [f32; 3],
    a: [f32; 2],
    z: [f32; 2],
}

impl Biquad {
    fn rbj(kind: u8, f: f32, q: f32, db: f32) -> Self {
        let w = std::f32::consts::TAU * f / SR;
        let (sn, cs) = w.sin_cos();
        let al = sn / (2.0 * q);
        let a = 10f32.powf(db / 40.0);
        let (b0, b1, b2, a0, a1, a2) = match kind {
            0 => ((1.0 + cs) / 2.0, -(1.0 + cs), (1.0 + cs) / 2.0, 1.0 + al, -2.0 * cs, 1.0 - al), // highpass
            1 => ((1.0 - cs) / 2.0, 1.0 - cs, (1.0 - cs) / 2.0, 1.0 + al, -2.0 * cs, 1.0 - al),    // lowpass
            2 => (al, 0.0, -al, 1.0 + al, -2.0 * cs, 1.0 - al),                                     // bandpass
            3 => (1.0 + al * a, -2.0 * cs, 1.0 - al * a, 1.0 + al / a, -2.0 * cs, 1.0 - al / a),     // peak
            _ => {
                // high shelf (S = 1)
                let sq = 2.0 * a.sqrt() * al;
                (
                    a * ((a + 1.0) + (a - 1.0) * cs + sq),
                    -2.0 * a * ((a - 1.0) + (a + 1.0) * cs),
                    a * ((a + 1.0) + (a - 1.0) * cs - sq),
                    (a + 1.0) - (a - 1.0) * cs + sq,
                    2.0 * ((a - 1.0) - (a + 1.0) * cs),
                    (a + 1.0) - (a - 1.0) * cs - sq,
                )
            }
        };
        Self { b: [b0 / a0, b1 / a0, b2 / a0], a: [a1 / a0, a2 / a0], z: [0.0; 2] }
    }
    fn set(&mut self, other: Biquad) {
        self.b = other.b;
        self.a = other.a;
    }
    #[inline]
    fn run(&mut self, x: f32) -> f32 {
        let y = self.b[0] * x + self.z[0];
        self.z[0] = self.b[1] * x - self.a[0] * y + self.z[1];
        self.z[1] = self.b[2] * x - self.a[1] * y;
        y
    }
}

#[derive(Clone)]
struct Reverb {
    combs: [(Vec<f32>, usize, f32); 4],
    aps: [(Vec<f32>, usize); 2],
}

impl Reverb {
    fn new() -> Self {
        let c = |n: usize| (vec![0.0; n * 48 / 44], 0, 0.0);
        let a = |n: usize| (vec![0.0; n * 48 / 44], 0);
        Self { combs: [c(1116), c(1188), c(1277), c(1356)], aps: [a(556), a(441)] }
    }
    #[inline]
    fn run(&mut self, x: f32) -> f32 {
        let (fb, damp) = (0.80, 0.6);
        let mut out = 0.0;
        for (buf, i, lp) in self.combs.iter_mut() {
            let y = buf[*i];
            *lp = y * (1.0 - damp) + *lp * damp;
            buf[*i] = x + *lp * fb;
            *i = (*i + 1) % buf.len();
            out += y;
        }
        for (buf, i) in self.aps.iter_mut() {
            let b = buf[*i];
            buf[*i] = out + b * 0.5;
            out = b - out;
            *i = (*i + 1) % buf.len();
        }
        out * 0.25
    }
}

/// The voice processor owned by the output callback; built (and allocated) before the stream.
#[derive(Clone)]
pub struct Voice {
    ctl: Arc<VoiceCtl>,
    notes: Arc<Vec<(f64, f64, f64)>>,
    stem_rms: f32,
    // microphone input and resampling
    tail: Option<u64>,
    mic_rate: f32,
    fifo: Vec<f32>,
    fifo_len: usize,
    frac: f64,
    min_backlog: usize,
    min_age: usize,
    drift: f64,
    scratch: Vec<f32>,
    // pitch detection
    dec: Vec<f32>,
    dec_n: usize,
    dec_acc: f32,
    dec_k: usize,
    hop_k: usize,
    diff: Vec<f32>,
    period: f32,
    voiced: bool,
    shift_st: f32,
    target_s: f32,
    m_slow: f32,
    // PSOLA
    x: Vec<f32>,
    y: Vec<f32>,
    w: Vec<f32>,
    delay: i64,
    t_unvoiced: i64,
    n_in: i64,
    next_ts: i64,
    ta: i64,
    // restoration and breath detection
    front: usn_restore::MonitorFront,
    hf: Biquad,
    e_hf: f32,
    e_all: f32,
    unvoiced_loud: u32,
    // polish
    hpf: Biquad,
    eq: [Biquad; 5],
    pres: Biquad,
    pres_hi: Biquad,
    pres_lo: Biquad,
    e_hi: f32,
    e_lo: f32,
    pres_db: f32,
    pres_ref_db: f32,
    blk_acc: f32,
    blk_n: u32,
    blk_rms: f32,
    nf: f32,
    voiced_hold: u32,
    gate_gain: f32,
    agc_rms: f32,
    comp_env: f32,
    out_rms: f32,
    out_gain: f32,
    verb: Reverb,
    voice_gain: f32,
    studios: Vec<crate::voicefx::Studio>,
    pub howl: crate::voicefx::Howl,
    howl_k: u32,
    /// Which player's capture lane this voice sings (0 or 1, [`Shared::lane`]).
    lane: usize,
    #[cfg(test)]
    no_howl: bool,
    #[cfg(test)]
    pub dbg: Vec<(f64, f32, f32, f32)>,
    /// Per voiced grain: how many samples old its source is when it is heard.
    #[cfg(test)]
    grain_delays: Vec<i64>,
    #[cfg(test)]
    identity: bool,
}

impl Voice {
    /// `notes` from [`crate::song::Song::note_targets`]; `stem` the vocals stem (or the song
    /// audio when the song has no stems) whose active level the own voice is set against.
    pub fn new(ctl: Arc<VoiceCtl>, notes: Vec<(f64, f64, f64)>, stem: Option<&crate::wav::Pcm>, no_stems: bool) -> Self {
        let own_stem = stem.filter(|p| !no_stems && p.rate == 48_000);
        let pres_ref_db = own_stem.and_then(|p| presence_ref_db(&p.samples, p.channels)).unwrap_or(PRESENCE_REF_DB);
        let profile = own_stem.and_then(|p| crate::voicefx::band_profile(&p.samples, p.channels));
        let stem_rms = stem.map_or(0.05, |p| active_rms(&p.samples, p.channels)) * if no_stems { 0.5 } else { 1.0 };
        let eq = [
            Biquad::rbj(3, 280.0, 0.8, 2.5),   // warmth
            Biquad::rbj(3, 1000.0, 1.4, -3.5), // nasal
            Biquad::rbj(3, 1800.0, 2.0, -1.5),
            Biquad::rbj(3, 3500.0, 0.9, 2.0), // presence
            Biquad::rbj(4, 9000.0, 0.7, 2.5), // air
        ];
        let front = usn_restore::MonitorFront::new(SR as u32);
        let front_delay = front.delay() as i64;
        Self {
            ctl,
            notes: Arc::new(notes),
            stem_rms: stem_rms.max(1e-4),
            tail: None,
            mic_rate: 48_000.0,
            fifo: vec![0.0; 1 << 15],
            fifo_len: 0,
            frac: 0.0,
            min_backlog: usize::MAX,
            min_age: 0,
            drift: 0.0,
            scratch: vec![0.0; 1 << 14],
            dec: vec![0.0; 1024],
            dec_n: 0,
            dec_acc: 0.0,
            dec_k: 0,
            hop_k: 0,
            diff: vec![0.0; TAU_MAX + 2],
            period: 480.0,
            voiced: false,
            shift_st: 0.0,
            target_s: 0.0,
            m_slow: 0.0,
            x: vec![0.0; BUF],
            y: vec![0.0; BUF],
            w: vec![0.0; BUF],
            // the restoration front's look-ahead runs inside the PSOLA delay (#798): PSOLA never
            // reads ahead, so only pitches near 80 Hz still get it on top
            delay: DELAY - front_delay,
            t_unvoiced: T_UNVOICED,
            n_in: 0,
            next_ts: 0,
            ta: 0,
            front,
            hf: Biquad::rbj(0, 4000.0, 0.707, 0.0),
            e_hf: 0.0,
            e_all: 1e-9,
            unvoiced_loud: 0,
            hpf: Biquad::rbj(0, 80.0, 0.707, 0.0),
            eq,
            pres: Biquad::rbj(3, 3200.0, 0.6, 0.0),
            pres_hi: Biquad::rbj(2, 3000.0, 0.6, 0.0),
            pres_lo: Biquad::rbj(1, 800.0, 0.707, 0.0),
            e_hi: 1e-9,
            e_lo: 1e-9,
            pres_db: 0.0,
            pres_ref_db,
            blk_acc: 0.0,
            blk_n: 0,
            blk_rms: 0.0,
            nf: 0.001,
            voiced_hold: 0,
            gate_gain: 0.0,
            agc_rms: 0.05,
            comp_env: 0.0,
            out_rms: 0.05,
            out_gain: 1.0,
            verb: Reverb::new(),
            voice_gain: 0.0,
            studios: (1..crate::voicefx::PRESETS.len())
                .filter_map(crate::voicefx::Studio::new)
                .map(|mut s| {
                    s.set_match_target(profile);
                    s
                })
                .collect(),
            howl: crate::voicefx::Howl::new(SR / DEC as f32),
            howl_k: 0,
            lane: 0,
            #[cfg(test)]
            no_howl: false,
            #[cfg(test)]
            dbg: Vec::new(),
            #[cfg(test)]
            grain_delays: Vec::new(),
            #[cfg(test)]
            identity: false,
        }
    }

    /// This voice sings the capture lane of player `lane + 1` (duet, two players at once).
    pub fn for_lane(mut self, lane: usize) -> Self {
        self.lane = lane.min(1);
        self
    }

    /// Short PSOLA delay for higher voices (#798), off by default: see [`short_delay_wanted`].
    pub fn short_delay(mut self, on: bool) -> Self {
        let (floor, t_unvoiced) = if on { (SHORT_DELAY, SHORT_T_UNVOICED) } else { (DELAY, T_UNVOICED) };
        (self.delay, self.t_unvoiced) = (floor - self.front.delay() as i64, t_unvoiced);
        self
    }

    /// Gain of the vocals stem for the slider (multiplied with the player's song vocals level).
    pub fn orig_gain(&self) -> f32 {
        mix_at(self.ctl.step()).0
    }

    /// Add the processed voice to `out` (interleaved, `channels`), song time `song_s` at its start.
    pub fn process(&mut self, song_s: f64, out: &mut [f32], channels: usize) {
        let own = if self.lane > 0 { self.ctl.second_mic() } else { None };
        let second_device = own.is_some();
        let Some(mic) = own.or_else(|| self.ctl.mic()) else {
            self.tail = None;
            return;
        };
        if self.lane > 0 && !second_device && !mic.split.load(Ordering::Relaxed) {
            return; // an unsplit microphone is one voice: the second would double it
        }
        let ring = mic.lane(if second_device { 0 } else { self.lane });
        let tail = self.tail.get_or_insert_with(|| ring.written());
        self.mic_rate = mic.rate as f32;
        // pull everything new into the fifo
        let room = self.fifo.len() - self.fifo_len;
        let want = room.min(self.scratch.len());
        let n = ring.read(tail, &mut self.scratch[..want]);
        self.fifo[self.fifo_len..self.fifo_len + n].copy_from_slice(&self.scratch[..n]);
        self.fifo_len += n;
        let target_db = mix_at(self.ctl.step()).1;
        let frames = out.len() / channels.max(1);
        // drift control on the lowest backlog seen per ~0.25 s (the input buffer size makes the
        // backlog saw-tooth): keep that minimum at ~2 ms, the rest is latency for nothing
        self.min_backlog = self.min_backlog.min(self.fifo_len);
        self.min_age += frames;
        let margin = (self.mic_rate * 0.002) as usize;
        if self.min_age >= 12_000 {
            let excess = self.min_backlog.saturating_sub(margin);
            if excess > (self.mic_rate * 0.008) as usize {
                // far too much buffered (start, a stall): drop it at once
                self.fifo.copy_within(excess..self.fifo_len, 0);
                self.fifo_len -= excess;
                self.drift = 0.0;
            } else {
                self.drift = (excess as f64 - margin as f64 * 0.5) / f64::from(self.mic_rate) * 0.5;
                self.drift = self.drift.clamp(-0.004, 0.004);
            }
            self.min_backlog = usize::MAX;
            self.min_age = 0;
        }
        let step = self.mic_rate as f64 / f64::from(SR) * (1.0 + self.drift);
        let mut used = 0usize;
        for (i, frame) in out.chunks_mut(channels.max(1)).enumerate() {
            let j = self.frac as usize;
            let s = if j + 1 < self.fifo_len {
                let f = (self.frac - j as f64) as f32;
                let v = self.fifo[j] * (1.0 - f) + self.fifo[j + 1] * f;
                self.frac += step;
                v
            } else {
                0.0 // underrun: silence, no advance
            };
            used = self.frac as usize;
            let t = song_s + i as f64 / f64::from(SR);
            let (l, r) = self.sample(s, t, target_db);
            match frame {
                [m] => *m += 0.5 * (l + r),
                [a, b, rest @ ..] => {
                    *a += l;
                    *b += r;
                    rest.iter_mut().for_each(|o| *o += 0.5 * (l + r));
                }
                [] => {}
            }
        }
        let used = used.min(self.fifo_len);
        self.fifo.copy_within(used..self.fifo_len, 0);
        self.fifo_len -= used;
        self.frac -= used as f64;
        let _ = frames;
    }

    #[inline]
    fn sample(&mut self, raw: f32, song_s: f64, target_db: Option<f32>) -> (f32, f32) {
        // gate: open while singing (pitch found, plus a hold for the consonants after it) or for
        // a sibilant clearly above the room noise; other loud unvoiced sound (breath, rubbing) is
        // dipped by 9 dB; the noise floor is tracked per 10 ms block
        let h = self.hpf.run(self.front.run(raw));
        let hf = self.hf.run(h);
        self.e_hf += (hf * hf - self.e_hf) * 0.004; // ~5 ms
        self.e_all += (h * h - self.e_all) * 0.004;
        self.blk_acc += h * h;
        self.blk_n += 1;
        if self.blk_n == 480 {
            let r = (self.blk_acc / 480.0).sqrt().max(1e-6);
            // floor: falls at once to a quieter block, rises by ~3 dB per second
            self.nf = if r < self.nf { r } else { (self.nf * 1.0035).min(r) };
            self.blk_rms = r;
            self.blk_acc = 0.0;
            self.blk_n = 0;
        }
        if self.voiced {
            self.voiced_hold = 7200; // 150 ms
        } else {
            self.voiced_hold = self.voiced_hold.saturating_sub(1);
        }
        let loud = self.blk_rms > (self.nf * 10.0).max(0.0005);
        // the pitch tracker reports a vowel 20-40 ms after it starts: loud unvoiced sound is only
        // dipped once it has lasted longer than that, so note attacks keep their level
        self.unvoiced_loud = if self.voiced_hold == 0 && loud { self.unvoiced_loud.saturating_add(1) } else { 0 };
        let g_target = if self.voiced_hold > 0 {
            1.0
        } else if loud {
            if self.unvoiced_loud < BREATH_HOLDOFF || self.e_hf > SIBILANT_SHARE * self.e_all { 1.0 } else { BREATH_GAIN }
        } else {
            0.03
        };
        self.gate_gain += (g_target - self.gate_gain) * if g_target > self.gate_gain { 0.01 } else { 0.0003 };
        let x = h * self.gate_gain;
        // pitch detection input
        self.dec_acc += h; // pitch detection sees the ungated signal
        self.dec_k += 1;
        if self.dec_k == DEC {
            let d = self.dec_acc / DEC as f32;
            self.dec_acc = 0.0;
            self.dec_k = 0;
            let len = self.dec.len();
            self.dec[self.dec_n % len] = d;
            self.dec_n += 1;
            self.hop_k += 1;
            if self.hop_k == HOP {
                self.hop_k = 0;
                self.pitch_frame(song_s);
            }
        }
        // PSOLA
        #[cfg(test)]
        if self.identity {
            let y = self.psola(h);
            return (y, y);
        }
        let y = self.psola(x);
        self.polish(y, target_db)
    }

    fn pitch_frame(&mut self, song_s: f64) {
        if self.dec_n < YIN_W + TAU_MAX {
            return;
        }
        let len = self.dec.len();
        self.howl_k += 1;
        #[cfg(test)]
        if self.no_howl {
            self.howl_k = 0;
        }
        if self.howl_k == 4 {
            self.howl_k = 0;
            self.howl.analyse(&self.dec, self.dec_n % len, (HOP * 4 * DEC) as f32 / SR);
            self.ctl.howl_hits.store(self.howl.hits, Ordering::Relaxed);
        }
        let at = |k: usize| self.dec[k % len];
        let start = self.dec_n - YIN_W - TAU_MAX;
        let mut energy = 0.0;
        for i in 0..YIN_W {
            energy += at(start + i) * at(start + i);
        }
        let rms = (energy / YIN_W as f32).sqrt();
        // YIN difference with cumulative mean normalisation
        let mut cum = 0.0;
        self.diff[0] = 1.0;
        let mut best = None;
        for tau in 1..=TAU_MAX {
            let mut d = 0.0;
            for i in 0..YIN_W {
                let e = at(start + i) - at(start + i + tau);
                d += e * e;
            }
            cum += d;
            self.diff[tau] = if cum > 0.0 { d * tau as f32 / cum } else { 1.0 };
            if best.is_none() && tau > TAU_MIN && tau >= 2 && self.diff[tau - 1] < 0.2 && self.diff[tau - 1] <= self.diff[tau] {
                best = Some(tau - 1);
            }
        }
        if best.is_none() {
            // no dip under the threshold: the global minimum, if it is still clearly periodic
            let (mut bi, mut bv) = (0, f32::MAX);
            for tau in TAU_MIN..TAU_MAX {
                if self.diff[tau] < bv {
                    (bi, bv) = (tau, self.diff[tau]);
                }
            }
            if bv < 0.35 {
                best = Some(bi);
            }
        }
        let tau = best.filter(|_| rms > (self.nf * 3.0).max(0.0005));
        let Some(tau) = tau else {
            self.voiced = false;
            self.shift_st = 0.0;
            return;
        };
        // parabolic refinement
        let (a, b, c) = (self.diff[tau - 1], self.diff[tau], self.diff[tau + 1]);
        let den = a - 2.0 * b + c;
        let t = tau as f32 + if den.abs() > 1e-9 { 0.5 * (a - c) / den } else { 0.0 };
        self.period = (t * DEC as f32).clamp(60.0, T_MAX);
        let f0 = SR / self.period;
        let m = 69.0 + 12.0 * (f0 / 440.0).log2();
        // target: the chart note sung now, in the singer's octave
        let ts = song_s - SING_LAG_S;
        let notes = &self.notes;
        let from = notes.partition_point(|n| n.1 < ts - 0.15);
        let mut target: Option<f32> = None;
        for n in notes[from..].iter().take_while(|n| n.0 <= ts + 0.12) {
            let p = n.2 as f32;
            let k = ((m - p) / 12.0).round().clamp(-3.0, 1.0);
            let cand = p + 12.0 * k;
            if target.is_none_or(|t| (cand - m).abs() < (t - m).abs()) {
                target = Some(cand);
            }
        }
        let hop_s = (HOP * DEC) as f32 / SR;
        if !self.voiced {
            self.m_slow = m;
            self.target_s = target.unwrap_or(m.round());
        }
        self.voiced = true;
        self.m_slow += (m - self.m_slow) * (1.0 - (-hop_s / 0.12).exp());
        let detail = (m - self.m_slow).clamp(-0.7, 0.7);
        let corrected = match target {
            Some(t) => {
                self.target_s += (t - self.target_s) * (1.0 - (-hop_s / 0.02).exp());
                self.target_s + KEEP_VIBRATO * detail
            }
            None => {
                self.target_s = m;
                m + 0.5 * (m.round() - m)
            }
        };
        self.shift_st = (corrected - m).clamp(-8.0, 8.0);
        #[cfg(test)]
        if self.identity {
            self.shift_st = 0.0;
        }
        #[cfg(test)]
        self.dbg.push((song_s, m, target.unwrap_or(f32::NAN), self.shift_st));
    }

    #[inline]
    fn psola(&mut self, x: f32) -> f32 {
        let m = BUF as i64;
        self.x[(self.n_in.rem_euclid(m)) as usize] = x;
        self.n_in += 1;
        let n_out = self.n_in - self.delay;
        let (t_in, t_out) = if self.voiced {
            let ti = self.period.round().max(32.0) as i64;
            (ti, ((self.period / 2f32.powf(self.shift_st / 12.0)).round() as i64).clamp(32, 800))
        } else {
            (self.t_unvoiced, self.t_unvoiced)
        };
        // just in time: a grain is laid when its first sample is next but one to be emitted; its
        // analysis mark lags the synthesis mark by less than one period, so the source is there
        while self.next_ts <= n_out + t_in + 32 {
            let ts = self.next_ts;
            // the analysis mark only ever moves by whole periods (pitch synchronous): it skips a
            // period when the output runs ahead (pitch down) and repeats one when it lags (up)
            if self.ta < ts - 8 * t_in || self.ta > ts + 8 * t_in {
                self.ta = ts; // lost (start): re-anchor once
            }
            while self.ta + t_in <= ts {
                self.ta += t_in;
            }
            while self.ta > ts || self.ta + t_in >= self.n_in {
                self.ta -= t_in;
            }
            #[cfg(test)]
            if self.voiced {
                self.grain_delays.push(self.delay + ts - self.ta);
            }
            if ts - t_in > n_out {
                let tf = t_in as f32;
                for k in -t_in..t_in {
                    let w = 0.5 * (1.0 + (std::f32::consts::PI * k as f32 / tf).cos());
                    let src = self.x[((self.ta + k).rem_euclid(m)) as usize];
                    let j = ((ts + k).rem_euclid(m)) as usize;
                    self.y[j] += w * src;
                    self.w[j] += w;
                }
            }
            self.next_ts += t_out;
        }
        if n_out < 0 {
            return 0.0;
        }
        let i = (n_out.rem_euclid(m)) as usize;
        // overlap normalisation: where grains pile up (pitch up) the window sum exceeds 1
        let v = self.y[i] / self.w[i].max(1.0);
        self.y[i] = 0.0;
        self.w[i] = 0.0;
        v
    }

    #[inline]
    fn polish(&mut self, x: f32, target_db: Option<f32>) -> (f32, f32) {
        let open = self.gate_gain > 0.5 && self.voiced;  // level meters learn from singing only
        // pre level: active RMS to about -18 dBFS
        if open {
            self.agc_rms = (self.agc_rms * self.agc_rms * 0.99995 + x * x * 0.00005).sqrt();
        }
        let agc = (0.125 / self.agc_rms.max(1e-4)).clamp(0.25, 16.0);
        let mut v = self.howl.run(x * agc);
        let preset = self.ctl.preset();
        if preset > 0 {
            if let Some(st) = self.studios.get_mut(preset - 1) {
                let (l, r) = st.run(v);
                return self.level(l, r, open, target_db);
            }
        }
        for f in self.eq.iter_mut() {
            v = f.run(v);
        }
        // adaptive presence: only a voice weaker than the reference gets more (0..6 dB)
        let hi = self.pres_hi.run(v);
        let lo = self.pres_lo.run(v);
        if open && self.voiced {
            self.e_hi += (hi * hi - self.e_hi) * 0.00007;
            self.e_lo += (lo * lo - self.e_lo) * 0.00007;
        }
        if self.n_in % 512 == 0 {
            let ratio = 10.0 * (self.e_hi.max(1e-12) / self.e_lo.max(1e-12)).log10();
            let want = (0.8 * (self.pres_ref_db - ratio)).clamp(0.0, 6.0);
            self.pres_db += (want - self.pres_db) * 0.1;
            self.pres.set(Biquad::rbj(3, 3200.0, 0.6, self.pres_db));
        }
        v = self.pres.run(v);
        // compressor: -20 dBFS, 2.5:1
        let a = v.abs();
        self.comp_env += (a - self.comp_env) * if a > self.comp_env { 0.006 } else { 0.0002 };
        let env_db = 20.0 * self.comp_env.max(1e-6).log10();
        let gr = if env_db > -20.0 { (env_db + 20.0) * (1.0 / 2.5 - 1.0) } else { 0.0 };
        v *= 10f32.powf(gr / 20.0);
        // reverb
        v = v * 0.92 + 0.13 * self.verb.run(v);
        self.level(v, v, open, target_db)
    }

    /// Level against the vocal stem, soft limit.
    #[inline]
    fn level(&mut self, l: f32, r: f32, open: bool, target_db: Option<f32>) -> (f32, f32) {
        let v = 0.5 * (l + r);
        if open {
            self.out_rms = (self.out_rms * self.out_rms * 0.99997 + v * v * 0.00003).sqrt();
        }
        let gain_target = match target_db {
            Some(db) => self.stem_rms * 10f32.powf(db / 20.0) / self.out_rms.max(1e-4),
            None => 0.0,
        };
        self.out_gain += (gain_target.min(8.0) - self.out_gain) * 0.0005;
        self.voice_gain = self.out_gain;
        let g = self.out_gain;
        // soft limit at 0.9 (linear below ~0.4)
        (0.9 * (l * g / 0.9).tanh(), 0.9 * (r * g / 0.9).tanh())
    }
}

/// Presence ratio (dB, band 1.8-5 kHz over < 800 Hz, as the live measurement) of a vocal stem's
/// active part; the voice is lifted until it shows as much presence as the song's singer (#767).
fn presence_ref_db(samples: &[f32], channels: usize) -> Option<f32> {
    let ch = channels.max(1);
    let block = 4800 * ch;
    let (mut hi_e, mut lo_e) = (0f64, 0f64);
    for i in crate::voicefx::active_blocks(samples, ch)? {
        let (mut hi, mut lo) = (Biquad::rbj(2, 3000.0, 0.6, 0.0), Biquad::rbj(1, 800.0, 0.707, 0.0));
        for frame in samples[i * block..(i + 1) * block].chunks(ch) {
            let x = frame.iter().sum::<f32>() / ch as f32;
            let (h, l) = (hi.run(x), lo.run(x));
            hi_e += f64::from(h * h);
            lo_e += f64::from(l * l);
        }
    }
    if hi_e <= 1e-12 || lo_e <= 1e-12 {
        return None;
    }
    let ratio = (10.0 * (hi_e / lo_e).log10()) as f32;
    Some(ratio.clamp(PRESENCE_REF_RANGE.0, PRESENCE_REF_RANGE.1))
}

/// RMS of the loudest half of 100 ms blocks (the "active RMS" of the offline test).
fn active_rms(samples: &[f32], channels: usize) -> f32 {
    let ch = channels.max(1);
    let block = 4800 * ch;
    let mut r: Vec<f32> = samples.chunks(block).map(|b| (b.iter().map(|s| s * s).sum::<f32>() / b.len().max(1) as f32).sqrt()).collect();
    if r.is_empty() {
        return 0.05;
    }
    r.sort_by(f32::total_cmp);
    let top = &r[r.len() / 2..];
    (top.iter().map(|x| x * x).sum::<f32>() / top.len() as f32).sqrt()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_presence_reference_comes_from_the_songs_vocal_stem() {
        let tone = |hi: f32| -> Vec<f32> {
            (0..48_000 * 6)
                .map(|i| {
                    let t = i as f32 / 48_000.0;
                    0.3 * (std::f32::consts::TAU * 150.0 * t).sin() + hi * (std::f32::consts::TAU * 3000.0 * t).sin()
                })
                .collect()
        };
        let (dark, bright) = (presence_ref_db(&tone(0.035), 1).unwrap(), presence_ref_db(&tone(0.07), 1).unwrap());
        assert!(dark < bright - 4.0, "{dark} {bright}");
        assert!((PRESENCE_REF_RANGE.0..=PRESENCE_REF_RANGE.1).contains(&dark) && (PRESENCE_REF_RANGE.0..=PRESENCE_REF_RANGE.1).contains(&bright));
        assert!(presence_ref_db(&vec![0.0; 48_000 * 6], 1).is_none());
        // the song's own stem sets the reference, a song without stems keeps the fixed one
        let pcm = |s: Vec<f32>| crate::wav::Pcm { rate: 48_000, channels: 1, samples: s };
        let ctl = Arc::new(VoiceCtl::default());
        let own = Voice::new(Arc::clone(&ctl), vec![], Some(&pcm(tone(0.07))), false);
        let none = Voice::new(Arc::clone(&ctl), vec![], Some(&pcm(tone(0.07))), true);
        assert!((own.pres_ref_db - bright).abs() < 1e-3 && none.pres_ref_db == PRESENCE_REF_DB);
    }

    /// Output RMS of voices `lanes` fed over the shared microphone (`lane_tones`: Hz per lane, 0 = silence).
    fn duet_rms(split: bool, lane_tones: [f32; 2]) -> [f32; 2] {
        let ctl = Arc::new(VoiceCtl::default());
        let shared = Arc::new(Shared::new(48_000));
        shared.split.store(split, Ordering::Relaxed);
        ctl.set_mic(Some(Arc::clone(&shared)));
        ctl.nudge(10);
        let base = Voice::new(Arc::clone(&ctl), vec![(0.0, 10.0, 55.0)], None, false);
        let mut voices = [base.clone().for_lane(0), base.for_lane(1)];
        let mut phase = [0.0f32; 2];
        let mut acc = [0.0f64; 2];
        let mut n = 0usize;
        let mut outs = [vec![0.0f32; 512], vec![0.0f32; 512]];
        for b in 0..300 {
            let mut tone = |lane: usize| -> Vec<f32> {
                (0..512)
                    .map(|_| {
                        phase[lane] = (phase[lane] + lane_tones[lane] / 48_000.0).fract();
                        if lane_tones[lane] > 0.0 { 0.3 * (phase[lane] * std::f32::consts::TAU).sin() } else { 0.0 }
                    })
                    .collect()
            };
            let (t1, t2) = (tone(0), tone(1));
            shared.ring.push(&t1);
            shared.ring2.push(&t2);
            for (lane, v) in voices.iter_mut().enumerate() {
                outs[lane].iter_mut().for_each(|o| *o = 0.0);
                v.process(0.5 + b as f64 * 512.0 / 48_000.0, &mut outs[lane], 1);
                if b > 100 {
                    acc[lane] += outs[lane].iter().map(|x| f64::from(x * x)).sum::<f64>();
                }
            }
            if b > 100 {
                n += 512;
            }
        }
        [(acc[0] / n as f64).sqrt() as f32, (acc[1] / n as f64).sqrt() as f32]
    }

    #[test]
    fn a_duet_gives_each_player_an_own_voice_from_the_own_microphone_channel() {
        // both channels sing: both voices sound
        let both = duet_rms(true, [200.0, 300.0]);
        assert!(both[0] > 0.01 && both[1] > 0.01, "{both:?}");
        // only player 2 sings: player 1's voice stays quiet, player 2's does not
        let second = duet_rms(true, [0.0, 300.0]);
        assert!(second[0] < both[0] * 0.1 && second[1] > 0.01, "{second:?} {both:?}");
        // only player 1 sings
        let first = duet_rms(true, [200.0, 0.0]);
        assert!(first[1] < both[1] * 0.1 && first[0] > 0.01, "{first:?}");
    }

    #[test]
    fn without_a_split_microphone_the_second_voice_stays_silent() {
        // one microphone is one voice: the second would double it
        let out = duet_rms(false, [200.0, 200.0]);
        assert!(out[0] > 0.01 && out[1] == 0.0, "{out:?}");
    }

    fn voice(short: bool) -> Voice {
        Voice::new(Arc::new(VoiceCtl::default()), vec![], None, false).short_delay(short)
    }

    /// Delay (samples) of a tone's onset through unshifted PSOLA at its own period.
    fn onset_delay(short: bool, period: usize) -> usize {
        let mut v = voice(short);
        (v.voiced, v.period) = (true, period as f32);
        let start = 9_600;
        let tone = |i: usize| if i < start { 0.0 } else { (std::f32::consts::TAU * (i - start) as f32 / period as f32).cos() };
        let at = (0..24_000).map(|i| {
            let x = v.front.run(tone(i));
            v.psola(x)
        });
        let at = at.collect::<Vec<_>>().iter().position(|y| y.abs() > 0.2);
        at.expect("the tone comes out") - start
    }

    #[test]
    fn the_short_delay_follows_the_period_sung() {
        // 600 Hz, 480 Hz, 200 Hz, 100 Hz, 80 Hz
        for period in [80, 100, 240, 480, 600] {
            let (short, long) = (onset_delay(true, period), onset_delay(false, period));
            let floor = (2 * period + 33).max(SHORT_DELAY as usize);
            // half a grain fade on either side of the bound
            assert!(short + period >= floor && short <= floor + 2 * period, "{period}: {short}");
            assert!(long + period >= DELAY as usize, "{period}: {long}");
            // at 80 Hz both sit at two periods and only the grain phase differs
            assert!(short <= long + period, "{period}: {short} {long}");
        }
        // from 200 Hz up the short path saves at least 10 ms
        assert!(onset_delay(false, 240) - onset_delay(true, 240) >= 480);
        assert!(onset_delay(false, 100) - onset_delay(true, 100) >= 480);
    }

    #[test]
    fn without_a_pitch_the_output_is_the_input_delayed_by_the_delay() {
        for (short, lag_max) in [(true, 2 * SHORT_T_UNVOICED + 33 + SHORT_DELAY), (false, DELAY + T_UNVOICED)] {
            let mut v = voice(short);
            let mut seed = 1u32;
            let x: Vec<f32> = (0..24_000)
                .map(|_| {
                    seed = seed.wrapping_mul(1_103_515_245).wrapping_add(12_345);
                    (seed >> 16) as f32 / 32_768.0 - 1.0
                })
                .collect();
            let y: Vec<f32> = x.iter().map(|s| v.psola(*s)).collect();
            let error = |lag: usize| (9_600..24_000).map(|i| (y[i] - x[i - lag]).abs()).fold(0.0f32, f32::max);
            let lag = (0..2_500).find(|lag| error(*lag) < 1e-3).expect("a pure delay");
            // the restoration's look-ahead comes on top of this and stays within the floor
            let chain = (lag + v.front.delay()) as i64;
            assert!(lag as i64 >= v.delay - 1 && chain <= lag_max, "{short}: {lag}");
        }
    }

    #[test]
    fn the_restoration_look_ahead_runs_inside_the_psola_delay() {
        let ahead = usn_restore::MonitorFront::new(48_000).delay() as i64;
        assert_eq!(ahead, 144);
        for (short, floor) in [(false, DELAY), (true, SHORT_DELAY)] {
            assert_eq!(voice(short).delay + ahead, floor);
        }
        assert_eq!(voice(true).short_delay(false).delay + ahead, DELAY);
    }

    /// Output of `process` for a steady sung tone against a chart note, blocks of 256.
    fn sung(short: bool, hz: f32, note: f64) -> Vec<f32> {
        let ctl = Arc::new(VoiceCtl::default());
        let shared = Arc::new(Shared::new(48_000));
        ctl.set_mic(Some(Arc::clone(&shared)));
        ctl.nudge(10);
        let mut v = Voice::new(Arc::clone(&ctl), vec![(0.0, 10.0, note)], None, false).short_delay(short);
        let (mut phase, mut all) = (0.0f32, Vec::new());
        for b in 0..600 {
            let tone: Vec<f32> = (0..256)
                .map(|_| {
                    phase = (phase + hz / 48_000.0).fract();
                    0.3 * (phase * std::f32::consts::TAU).sin()
                })
                .collect();
            shared.ring.push(&tone);
            let mut out = vec![0.0f32; 256];
            v.process(0.5 + b as f64 * 256.0 / 48_000.0, &mut out, 1);
            all.extend_from_slice(&out);
        }
        all.split_off(96_000)
    }

    /// Fundamental (Hz): the shortest lag (70..700 Hz) that correlates nearly as well as the best.
    fn fundamental_hz(x: &[f32]) -> f32 {
        let x = &x[..24_000];
        let r: Vec<f32> = (68..=686).map(|lag| (0..x.len() - 686).map(|i| x[i] * x[i + lag]).sum()).collect();
        let best = r.iter().fold(0.0f32, |m, v| m.max(*v));
        let first = r.iter().position(|v| *v > 0.9 * best).expect("periodic");
        let peak = (first..r.len() - 1).find(|&i| r[i] >= r[i + 1]).expect("a peak");
        48_000.0 / (68 + peak) as f32
    }

    #[test]
    fn a_corrected_tone_sounds_the_same_with_the_short_delay() {
        // (sung Hz, chart note, expected Hz): slightly flat/sharp singing from low to high
        for (hz, note, want) in [(108.0, 45.0, 110.0), (200.0, 55.0, 196.0), (320.0, 64.0, 329.6), (540.0, 72.0, 523.3)] {
            // quietest over loudest 20 ms block: holes would pull it down
            let even = [false, true].map(|short| {
                let y = sung(short, hz, note);
                let got = fundamental_hz(&y);
                assert!((got / want - 1.0).abs() < 0.02, "{short} {hz}: {got}");
                let rms: Vec<f32> = y.chunks_exact(960).map(|c| (c.iter().map(|s| s * s).sum::<f32>() / 960.0).sqrt()).collect();
                let (low, high) = rms.iter().fold((f32::MAX, 0.0f32), |(l, h), r| (l.min(*r), h.max(*r)));
                low / high
            });
            assert!(even[1] > 0.5 && even[1] > even[0] - 0.1, "{hz}: {even:?}");
        }
    }

    #[test]
    fn the_slider_points_are_the_owners() {
        assert_eq!(mix_at(0), (1.0, None));
        let (o, d) = mix_at(5);
        assert!((o - ORIG_AT_MID).abs() < 1e-6 && (d.unwrap() - OWN_MID_DB).abs() < 1e-4);
        let (o, d) = mix_at(10);
        assert!(o.abs() < 1e-6 && (d.unwrap() - OWN_END_DB).abs() < 1e-4);
    }

    #[test]
    fn a_flat_sung_tone_is_pulled_onto_the_note() {
        // 200 Hz sung (MIDI 55.35) against a chart note G4 (67) -> target G3 (55, 196 Hz)
        let ctl = Arc::new(VoiceCtl::default());
        let shared = Arc::new(Shared::new(48_000));
        ctl.set_mic(Some(Arc::clone(&shared)));
        ctl.nudge(10);
        let mut v = Voice::new(Arc::clone(&ctl), vec![(0.0, 10.0, 67.0)], None, false);
        let mut out = vec![0.0f32; 512 * 2];
        let mut phase = 0.0f32;
        let mut shifts = Vec::new();
        for b in 0..400 {
            let tone: Vec<f32> = (0..512).map(|_| { phase = (phase + 200.0 / 48_000.0).fract(); 0.3 * (phase * std::f32::consts::TAU).sin() }).collect();
            shared.ring.push(&tone);
            out.iter_mut().for_each(|o| *o = 0.0);
            v.process(0.5 + b as f64 * 512.0 / 48_000.0, &mut out, 2);
            if b > 100 {
                shifts.push(v.shift_st);
            }
        }
        let mean = shifts.iter().sum::<f32>() / shifts.len() as f32;
        assert!((mean - (55.0 - 55.35)).abs() < 0.1, "shift {mean}");
        assert!(out.iter().all(|s| s.is_finite()) && out.iter().any(|s| s.abs() > 1e-4));
    }

    /// Offline run of the real-time path over a take (manual: USN_VOICE_WAV=take.wav
    /// USN_VOICE_TXT=song.txt USN_VOICE_OUT=out.wav USN_VOICE_START=2.3).
    #[test]
    #[ignore]
    fn offline_take() {
        let (Ok(w), Ok(t), Ok(o)) = (std::env::var("USN_VOICE_WAV"), std::env::var("USN_VOICE_TXT"), std::env::var("USN_VOICE_OUT")) else { return };
        let start: f64 = std::env::var("USN_VOICE_START").ok().and_then(|s| s.parse().ok()).unwrap_or(0.0);
        let bytes = std::fs::read(w).unwrap();
        let at = bytes.windows(4).position(|x| x == b"data").unwrap() + 8;
        let pcm: Vec<f32> = bytes[at..].chunks_exact(2).map(|c| f32::from(i16::from_le_bytes([c[0], c[1]])) / 32768.0).collect();
        let song = crate::song::Song::from_txt(&std::fs::read(t).unwrap()).unwrap();
        let ctl = Arc::new(VoiceCtl::default());
        let shared = Arc::new(Shared::new(48_000));
        ctl.set_mic(Some(Arc::clone(&shared)));
        ctl.nudge(10);
        let preset: i32 = std::env::var("USN_VOICE_PRESET").ok().and_then(|s| s.parse().ok()).unwrap_or(0);
        ctl.cycle_preset(preset);
        let mut v = Voice::new(Arc::clone(&ctl), song.note_targets(), None, false).short_delay(short_delay_wanted());
        let mut res = Vec::with_capacity(pcm.len());
        let mut out = vec![0.0f32; 512];
        let t0 = std::time::Instant::now();
        for (b, chunk) in pcm.chunks(512).enumerate() {
            shared.ring.push(chunk);
            out.iter_mut().for_each(|x| *x = 0.0);
            v.process(b as f64 * 512.0 / 48_000.0 - start, &mut out[..chunk.len()], 1);
            res.extend_from_slice(&out[..chunk.len()]);
        }
        eprintln!("preset {preset}: processed {:.1} s of audio in {:.2} s; howl hits {} notches {:?}", pcm.len() as f64 / 48_000.0, t0.elapsed().as_secs_f64(), v.howl.hits, v.howl.notches.iter().map(|n| n.0).collect::<Vec<_>>());
        let mut f = Vec::new();
        f.extend_from_slice(&crate::wav::header(48_000, 1, (res.len() * 2) as u32));
        for s in res {
            f.extend_from_slice(&((s.clamp(-1.0, 1.0) * 32767.0) as i16).to_le_bytes());
        }
        std::fs::write(&o, f).unwrap();
        let csv: String = v.dbg.iter().map(|d| format!("{},{},{},{}\n", d.0, d.1, d.2, d.3)).collect();
        std::fs::write(format!("{o}.csv"), csv).unwrap();
    }

    /// TD-PSOLA at factor 1.0 over a take: the output must be the input, delayed (manual, like
    /// `offline_take`; prints the reconstruction SNR).
    #[test]
    #[ignore]
    fn identity_snr() {
        let Ok(w) = std::env::var("USN_VOICE_WAV") else { return };
        let bytes = std::fs::read(w).unwrap();
        let at = bytes.windows(4).position(|x| x == b"data").unwrap() + 8;
        let pcm: Vec<f32> = bytes[at..].chunks_exact(2).map(|c| f32::from(i16::from_le_bytes([c[0], c[1]])) / 32768.0).collect();
        let ctl = Arc::new(VoiceCtl::default());
        let mut v = Voice::new(ctl, vec![], None, false);
        v.identity = true;
        let mut hp = Biquad::rbj(0, 80.0, 0.707, 0.0);
        let inp: Vec<f32> = pcm.iter().map(|x| hp.run(*x)).collect();
        let out: Vec<f32> = pcm.iter().map(|x| v.sample(*x, 0.0, None).0).collect();
        let (a, b) = (48_000 * 60, 48_000 * 120);
        let mut best = (f64::MIN, 0);
        for lag in 0..3000 {
            let (mut s, mut e) = (0f64, 0f64);
            for i in (a..b).step_by(7) {
                let x = f64::from(inp[i - lag]);
                let d = f64::from(out[i]) - x;
                s += x * x;
                e += d * d;
            }
            let snr = 10.0 * (s / e.max(1e-12)).log10();
            if snr > best.0 {
                best = (snr, lag);
            }
        }
        eprintln!("identity: SNR {:.1} dB at lag {} samples", best.0, best.1);
        let mut f = Vec::new();
        f.extend_from_slice(&crate::wav::header(48_000, 1, (out.len() * 2) as u32));
        for s in &out {
            f.extend_from_slice(&((s.clamp(-1.0, 1.0) * 32767.0) as i16).to_le_bytes());
        }
        if let Ok(o) = std::env::var("USN_VOICE_OUT") {
            std::fs::write(o, f).unwrap();
        }
    }

    /// CPU of the restoration fronts alone (VIN-P05), one lane, run in RC-SIM (manual).
    #[test]
    #[ignore]
    fn cpu_restoration() {
        // 30 s of a loud tone, clipped, so the declipper has work: at 0.5 the runs stay within the
        // look-ahead, at 0.15 most are longer (extrapolated, the costly path)
        for (label, ceiling) in [("short runs", 0.5f32), ("long runs", 0.15)] {
            let x: Vec<f32> = (0..48_000 * 30)
                .map(|i| (0.8 * (std::f32::consts::TAU * 130.0 * i as f32 / 48_000.0).sin()).clamp(-ceiling, ceiling))
                .collect();
            let mut monitor = usn_restore::MonitorFront::new(48_000);
            let mut score = usn_restore::ScoreFront::new(48_000);
            for (name, run) in [
                ("monitor", &mut (|b: &mut [f32]| b.iter_mut().for_each(|s| *s = monitor.run(*s))) as &mut dyn FnMut(&mut [f32])),
                ("score", &mut |b: &mut [f32]| score.process(b)),
            ] {
                let mut y = x.clone();
                let (wall, cpu) = (std::time::Instant::now(), crate::platform::thread_cpu_ns());
                y.chunks_mut(256).for_each(&mut *run);
                let cpu = (crate::platform::thread_cpu_ns() - cpu) as f64 / 1e9;
                let wall = wall.elapsed().as_secs_f64();
                std::hint::black_box(&y);
                eprintln!("cpu restoration {label} {name}: wall {:.2} %, CPU {:.2} % of a core", 100.0 * wall / 30.0, 100.0 * cpu / 30.0);
            }
        }
    }

    /// Delay and reconstruction of both PSOLA delays over a real take, unshifted (manual, like
    /// `offline_take`; with USN_VOICE_OUT also writes the pitch-corrected A/B files).
    #[test]
    #[ignore]
    fn delay_on_a_take() {
        let Ok(w) = std::env::var("USN_VOICE_WAV") else { return };
        let pcm = crate::wav::Pcm::parse(&std::fs::read(&w).unwrap()).unwrap();
        assert_eq!((pcm.rate, pcm.channels), (48_000, 1));
        for short in [false, true] {
            let mut v = voice(short);
            v.identity = true;
            let mut hp = Biquad::rbj(0, 80.0, 0.707, 0.0);
            let mut front = usn_restore::MonitorFront::new(48_000);
            let inp: Vec<f32> = pcm.samples.iter().map(|x| hp.run(front.run(*x))).collect();
            let out: Vec<f32> = pcm.samples.iter().map(|x| v.sample(*x, 0.0, None).0).collect();
            // per 10 ms block of sound: SNR against the input at the best constant lag
            let mut snr: Vec<f64> = (4_800..out.len().saturating_sub(480))
                .step_by(480)
                .filter(|&a| inp[a..a + 480].iter().map(|x| x * x).sum::<f32>() > 480.0 * 1e-4)
                .map(|a| {
                    (0..2_400).fold(f64::MIN, |best, lag| {
                        let (mut s, mut e) = (0f64, 0f64);
                        for i in a..a + 480 {
                            let x = f64::from(inp[i - lag]);
                            s += x * x;
                            e += (f64::from(out[i]) - x).powi(2);
                        }
                        best.max(10.0 * (s / e.max(1e-12)).log10())
                    })
                })
                .collect();
            snr.sort_by(f64::total_cmp);
            let ahead = v.front.delay() as i64;
            let mut d: Vec<i64> = std::mem::take(&mut v.grain_delays).into_iter().map(|d| d + ahead).collect();
            d.sort_unstable();
            let ms = |q: usize| d[(d.len() - 1) * q / 100] as f64 / 48.0;
            eprintln!(
                "{}: voiced delay ms p10 {:.1} p50 {:.1} p90 {:.1}; block SNR dB p10 {:.1} p50 {:.1} ({} blocks)",
                if short { "short" } else { "long " }, ms(10), ms(50), ms(90), snr[snr.len() / 10], snr[snr.len() / 2], snr.len()
            );
            if let Ok(dir) = std::env::var("USN_VOICE_OUT") {
                let ctl = Arc::new(VoiceCtl::default());
                let shared = Arc::new(Shared::new(48_000));
                ctl.set_mic(Some(Arc::clone(&shared)));
                ctl.nudge(10);
                let mut v = Voice::new(ctl, vec![], None, false).short_delay(short);
                let mut res = Vec::new();
                for (b, chunk) in pcm.samples.chunks(256).enumerate() {
                    shared.ring.push(chunk);
                    let mut out = vec![0.0f32; chunk.len()];
                    v.process(b as f64 * 256.0 / 48_000.0, &mut out, 1);
                    res.extend_from_slice(&out);
                }
                let mut f = crate::wav::header(48_000, 1, (res.len() * 2) as u32).to_vec();
                res.iter().for_each(|s| f.extend_from_slice(&((s.clamp(-1.0, 1.0) * 32767.0) as i16).to_le_bytes()));
                let name = std::path::Path::new(&w).file_stem().unwrap().to_string_lossy().into_owned();
                std::fs::write(format!("{dir}/{name}.{}.wav", if short { "short" } else { "long" }), f).unwrap();
            }
        }
    }

    /// CPU of the vocal chain for two players (manual, run in RC-SIM): wall time of one output
    /// buffer (both voices) per preset and buffer size, against the buffer's duration; wall time
    /// for the mean (RC-SIM's slower core), thread CPU time for the tail.
    #[test]
    #[ignore]
    fn cpu_two_lanes() {
        // two sung tones with harmonics and a slow vibrato
        let tone = |hz: f32| -> Vec<f32> {
            let mut phase = 0.0f32;
            (0..48_000 * 4)
                .map(|i| {
                    let vibrato = 1.0 + 0.01 * (std::f32::consts::TAU * 5.0 * i as f32 / 48_000.0).sin();
                    phase = (phase + hz * vibrato / 48_000.0).fract();
                    (1..8).map(|k| (std::f32::consts::TAU * k as f32 * phase).sin() / k as f32).sum::<f32>() * 0.15
                })
                .collect()
        };
        let (a, b) = (tone(131.0), tone(247.0));
        for frames in [256, 128] {
            for preset in 0..crate::voicefx::PRESETS.len() {
                let ctl = Arc::new(VoiceCtl::default());
                let shared = Arc::new(Shared::new(48_000));
                shared.split.store(true, Ordering::Relaxed);
                ctl.set_mic(Some(Arc::clone(&shared)));
                ctl.nudge(10);
                ctl.cycle_preset(preset as i32);
                let base = Voice::new(Arc::clone(&ctl), vec![(0.0, 60.0, 50.0)], None, false);
                let mut voices = [base.clone().for_lane(0), base.for_lane(1)];
                let mut out = vec![0.0f32; frames * 2];
                let mut wall = 0.0;
                let mut us: Vec<f64> = (a.chunks_exact(frames).zip(b.chunks_exact(frames)).enumerate())
                    .map(|(n, (a, b))| {
                        shared.ring.push(a);
                        shared.ring2.push(b);
                        out.fill(0.0);
                        let (t, c) = (std::time::Instant::now(), crate::platform::thread_cpu_ns());
                        for v in &mut voices {
                            v.process((n * frames) as f64 / 48_000.0, &mut out, 2);
                        }
                        wall += t.elapsed().as_secs_f64() * 1e6;
                        (crate::platform::thread_cpu_ns() - c) as f64 / 1e3
                    })
                    .collect();
                let mean = wall / us.len() as f64;
                us.sort_by(f64::total_cmp);
                let period = frames as f64 / 0.048;
                eprintln!(
                    "cpu frames {frames} preset {preset}: wall mean {:.1} % of a core, CPU p99 {:.0} us, max {:.0} us of {period:.0} us",
                    100.0 * mean / period, us[us.len() * 99 / 100], us[us.len() - 1]
                );
            }
        }
    }

    /// Acoustic loop: the voice output comes back into the microphone 30 ms later through a
    /// room resonance at 1.5 kHz with a loop gain above 1 there (manual, prints the levels).
    #[test]
    #[ignore]
    fn feedback_loop() {
        let (Ok(w), Ok(t)) = (std::env::var("USN_VOICE_WAV"), std::env::var("USN_VOICE_TXT")) else { return };
        let bytes = std::fs::read(w).unwrap();
        let at = bytes.windows(4).position(|x| x == b"data").unwrap() + 8;
        let pcm: Vec<f32> = bytes[at..].chunks_exact(2).map(|c| f32::from(i16::from_le_bytes([c[0], c[1]])) / 32768.0).collect();
        let song = crate::song::Song::from_txt(&std::fs::read(t).unwrap()).unwrap();
        for no_howl in [true, false] {
            let ctl = Arc::new(VoiceCtl::default());
            let shared = Arc::new(Shared::new(48_000));
            ctl.set_mic(Some(Arc::clone(&shared)));
            ctl.nudge(10);
            let mut v = Voice::new(Arc::clone(&ctl), song.note_targets(), None, false);
            v.no_howl = no_howl;
            let fr: f32 = std::env::var("USN_FB_HZ").ok().and_then(|s| s.parse().ok()).unwrap_or(1500.0);
            let mut room = Biquad::rbj(2, fr, 4.0, 0.0);
            let delay = 1440usize;
            let gain: f32 = std::env::var("USN_FB_GAIN").ok().and_then(|s| s.parse().ok()).unwrap_or(2.0);
            let mut out_hist: Vec<f32> = Vec::with_capacity(pcm.len());
            let mut out = vec![0.0f32; 512];
            let mut levels = Vec::new();
            for (b, chunk) in pcm.chunks(512).enumerate().take(48_000 * 120 / 512) {
                let base = b * 512;
                let mic: Vec<f32> = chunk.iter().enumerate().map(|(i, x)| {
                    let j = base + i;
                    let fb = if j >= delay && j - delay < out_hist.len() { out_hist[j - delay] } else { 0.0 };
                    (x + room.run(gain * fb)).clamp(-1.0, 1.0)
                }).collect();
                shared.ring.push(&mic);
                out.iter_mut().for_each(|x| *x = 0.0);
                v.process(b as f64 * 512.0 / 48_000.0 - 2.3, &mut out[..chunk.len()], 1);
                out_hist.extend_from_slice(&out[..chunk.len()]);
            }
            for sec in (0..out_hist.len() / 48_000).step_by(20) {
                let s = &out_hist[sec * 48_000..(sec + 20).min(out_hist.len() / 48_000) * 48_000];
                levels.push(20.0 * ((s.iter().map(|x| x * x).sum::<f32>() / s.len() as f32).sqrt() + 1e-9).log10());
            }
            {
                let mut f = Vec::new();
                f.extend_from_slice(&crate::wav::header(48_000, 1, (out_hist.len() * 2) as u32));
                for s in &out_hist {
                    f.extend_from_slice(&((s.clamp(-1.0, 1.0) * 32767.0) as i16).to_le_bytes());
                }
                if let Ok(o) = std::env::var("USN_VOICE_OUT") {
                    std::fs::write(format!("{o}.{}.wav", if no_howl { "off" } else { "on" }), f).unwrap();
                }
            }
            eprintln!("suppressor {}: output RMS per 20 s {:?} dB, hits {}, notches {:?}", if no_howl { "OFF" } else { "ON " }, levels.iter().map(|l| (l * 10.0).round() / 10.0).collect::<Vec<_>>(), v.howl.hits, v.howl.notches.iter().map(|n| n.0.round()).collect::<Vec<_>>());
        }
    }
}
