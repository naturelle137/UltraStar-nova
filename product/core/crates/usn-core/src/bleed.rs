// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Speaker bleed on the scoring path (ADR-0044): what the loudspeakers put into the microphone
//! scores nothing.
//!
//! The reference is the song as played (instrumental plus vocals at the player's level), read at
//! song time. A linear echo canceller (partitioned-block frequency-domain NLMS, a foreground and
//! a background filter) predicts the part of the microphone signal that comes from it. A block
//! whose prediction holds more energy than the rest is speaker sound; its pitch frames are not
//! scored. The canceller only judges: the signal the pitch detector reads is never changed, so a
//! singer cannot be damaged by it.
//!
//! Output latency: a cross-correlation (PHAT) finds the delay of the echo against the reference
//! and places the filter there. Clock drift between the output and the capture device moves the
//! echo by a few samples per second; the filter follows it, and a delay that leaves the filter is
//! found again. Blocks are judged after the fact where needed: nothing is judged before the delay
//! is known, then everything from the start of the song is.
//!
//! The player's own voice on the speakers is not part of the reference: it is a delayed copy of
//! the singer, and cancelling it would cancel the singing.
//!
//! The result depends on the samples and their song times only, not on how they are chunked.

use crate::wav::Mix;
use std::f64::consts::TAU;
use std::sync::atomic::{AtomicI64, Ordering};
use std::sync::mpsc::{channel, Sender};
use std::sync::{Arc, Mutex, MutexGuard};
use std::thread::JoinHandle;

/// Processing rate; bleed pitch and its harmonics that matter lie below 8 kHz.
const RATE: u32 = 16_000;
/// Block of one decision (16 ms) and of the filter's partitions.
const BLOCK: usize = 256;
const FFT: usize = 2 * BLOCK;
const BINS: usize = BLOCK + 1;
/// Filter length in blocks (256 ms): latency error, room reverberation and drift.
const PARTS: usize = 16;
/// The filter starts this far before the found delay (32 ms).
const PRE: i64 = 512;
const STEP_SIZE: f32 = 0.5;
/// Delay search: microphone window (2 s), echo ahead of the reference at most `LEAD` (the stored
/// latency calibration was too large), behind at most `LAG` (no calibration, Bluetooth, TV).
const WINDOW: usize = 1 << 15;
const SEARCH: usize = 1 << 16;
const LEAD: i64 = 4_800;
const LAG: i64 = 11_200;
/// The reference is kept this far ahead of the microphone.
const AHEAD: usize = LEAD as usize + FFT;
/// An echo path is proven by two windows whose correlation peak stands this far above the rest
/// and lies at the same delay (32 ms apart at most). Singing along on headphones does not do this.
const CLEAR_PEAK: f32 = 10.0;
/// Windows with a sounding reference and no echo path after which the blocks count as the
/// singer's own (headphones). An echo found later judges them again.
const GIVE_UP: u32 = 4;
/// A block this much above the speaker coupling (6 dB would be twice the amplitude) is louder
/// than the speakers can make it: somebody sings into the microphone.
const LOUDER: f32 = 8.0;
/// Share of the blocks whose microphone to reference ratio lies below the speaker coupling: the
/// blocks nobody sings in are the quietest.
const COUPLING_QUANTILE: f32 = 0.1;
/// Blocks on each side that vote on a moment (96 ms).
const VOTE: usize = 6;
/// Bins (31 Hz each) the judgement compares: 62 Hz to 2 kHz, where the pitch is. Above, clock
/// drift spoils the prediction of the high drums without saying anything about a singer.
const BAND: std::ops::Range<usize> = 2..64;
/// A block is speaker sound when the predicted echo holds this much more energy than the rest.
const EXPLAINS: f32 = 1.5;
/// Mean square of the reference below which a window says nothing about the delay (-60 dBFS).
const REF_ACTIVE: f32 = 1e-6;
/// Early blocks whose delay changes are judged again from the start of the song (30 s).
const REDO_BLOCKS: usize = 30 * RATE as usize / BLOCK;

#[derive(Clone, Copy, Default)]
struct C {
    re: f32,
    im: f32,
}

impl C {
    fn mul(self, o: C) -> C {
        C { re: self.re * o.re - self.im * o.im, im: self.re * o.im + self.im * o.re }
    }
    fn conj(self) -> C {
        C { re: self.re, im: -self.im }
    }
    fn add(self, o: C) -> C {
        C { re: self.re + o.re, im: self.im + o.im }
    }
    fn sub(self, o: C) -> C {
        C { re: self.re - o.re, im: self.im - o.im }
    }
    fn norm(self) -> f32 {
        self.re * self.re + self.im * self.im
    }
}

/// Radix-2 FFT of a power-of-two length; twiddles computed once.
struct Fft {
    twiddle: Vec<C>,
}

impl Fft {
    fn new(n: usize) -> Self {
        let twiddle = (0..n / 2)
            .map(|k| {
                let a = -TAU * k as f64 / n as f64;
                C { re: a.cos() as f32, im: a.sin() as f32 }
            })
            .collect();
        Self { twiddle }
    }

    fn run(&self, x: &mut [C], inverse: bool) {
        let n = x.len();
        let mut j = 0;
        for i in 1..n {
            let mut bit = n >> 1;
            while j & bit != 0 {
                j ^= bit;
                bit >>= 1;
            }
            j |= bit;
            if i < j {
                x.swap(i, j);
            }
        }
        let mut len = 2;
        while len <= n {
            let stride = 2 * self.twiddle.len() / len;
            for start in (0..n).step_by(len) {
                for k in 0..len / 2 {
                    let w = self.twiddle[k * stride];
                    let w = if inverse { w.conj() } else { w };
                    let a = x[start + k];
                    let b = x[start + k + len / 2].mul(w);
                    x[start + k] = a.add(b);
                    x[start + k + len / 2] = a.sub(b);
                }
            }
            len <<= 1;
        }
        if inverse {
            let s = 1.0 / n as f32;
            x.iter_mut().for_each(|v| *v = C { re: v.re * s, im: v.im * s });
        }
    }
}

type Spectrum = Box<[C; BINS]>;

fn zero() -> Spectrum {
    Box::new([C::default(); BINS])
}

/// The adaptive filter pair and its reference history.
struct Canceller {
    fft: Fft,
    /// Spectra of the last `PARTS` reference blocks, newest at `head`.
    x: Vec<Spectrum>,
    head: usize,
    power: Vec<f32>,
    fore: Vec<Spectrum>,
    back: Vec<Spectrum>,
    /// Smoothed residual energies of both filters.
    fore_err: f32,
    back_err: f32,
}

impl Canceller {
    fn new() -> Self {
        let parts = || (0..PARTS).map(|_| zero()).collect::<Vec<_>>();
        Self { fft: Fft::new(FFT), x: parts(), head: 0, power: vec![0.0; BINS], fore: parts(), back: parts(), fore_err: 0.0, back_err: 0.0 }
    }

    fn spectrum(&self, block: &[f32; FFT]) -> Spectrum {
        let mut t: Vec<C> = block.iter().map(|&re| C { re, im: 0.0 }).collect();
        self.fft.run(&mut t, false);
        let mut s = zero();
        s.copy_from_slice(&t[..BINS]);
        s
    }

    fn time(&self, s: &[C; BINS]) -> Vec<C> {
        let mut t = vec![C::default(); FFT];
        t[..BINS].copy_from_slice(s);
        for k in BINS..FFT {
            t[k] = s[FFT - k].conj();
        }
        self.fft.run(&mut t, true);
        t
    }

    /// Echo predicted by `w` for the newest block.
    fn predict(&self, w: &[Spectrum]) -> [f32; BLOCK] {
        let mut y = zero();
        for (p, w) in w.iter().enumerate() {
            let x = &self.x[(self.head + p) % PARTS];
            for k in 0..BINS {
                y[k] = y[k].add(x[k].mul(w[k]));
            }
        }
        let t = self.time(&y);
        std::array::from_fn(|i| t[BLOCK + i].re)
    }

    /// One block: `x` the reference of this block and the one before, `d` the microphone. Returns
    /// the energies in [`BAND`] of the predicted echo and of the rest, of the filter that explains
    /// more, and adapts the background filter.
    fn step(&mut self, x: &[f32; FFT], d: &[f32; BLOCK]) -> (f32, f32) {
        self.head = (self.head + PARTS - 1) % PARTS;
        self.x[self.head] = self.spectrum(x);
        for k in 0..BINS {
            let total: f32 = self.x.iter().map(|x| x[k].norm()).sum();
            self.power[k] = 0.8 * self.power[k] + 0.2 * total;
        }
        let energy = |v: &[f32]| v.iter().map(|x| x * x).sum::<f32>();
        let (fy, by) = (self.predict(&self.fore), self.predict(&self.back));
        let fe: [f32; BLOCK] = std::array::from_fn(|i| d[i] - fy[i]);
        let be: [f32; BLOCK] = std::array::from_fn(|i| d[i] - by[i]);
        let (fee, bee) = (energy(&fe), energy(&be));
        let (oy, oe) = if bee < fee { (&by, &be) } else { (&fy, &fe) };
        let band = |v: &[f32; BLOCK]| {
            let mut t = [0.0f32; FFT];
            t[BLOCK..].copy_from_slice(v);
            self.spectrum(&t)[BAND].iter().map(|c| c.norm()).sum::<f32>() / FFT as f32
        };
        let out = (band(oy), band(oe));

        let mut t = [0.0f32; FFT];
        t[BLOCK..].copy_from_slice(&be);
        let e = self.spectrum(&t);
        for p in 0..PARTS {
            let x = &self.x[(self.head + p) % PARTS];
            let mut g = zero();
            for k in 0..BINS {
                let mu = STEP_SIZE / (self.power[k] + 1e-3);
                let v = x[k].conj().mul(e[k]);
                g[k] = C { re: v.re * mu, im: v.im * mu };
            }
            // gradient constraint: only the causal half of the partition
            let mut c = self.time(&g);
            c[BLOCK..].iter_mut().for_each(|v| *v = C::default());
            c[..BLOCK].iter_mut().for_each(|v| v.im = 0.0);
            self.fft.run(&mut c, false);
            for k in 0..BINS {
                self.back[p][k] = self.back[p][k].add(c[k]);
            }
        }
        self.fore_err = 0.7 * self.fore_err + 0.3 * fee;
        self.back_err = 0.7 * self.back_err + 0.3 * bee;
        if self.back_err < 0.8 * self.fore_err {
            for (f, b) in self.fore.iter_mut().zip(&self.back) {
                f.copy_from_slice(&**b);
            }
            self.fore_err = self.back_err;
        } else if self.back_err > 4.0 * self.fore_err {
            // the background filter ran away (the singer): start again from the good one
            for (b, f) in self.back.iter_mut().zip(&self.fore) {
                b.copy_from_slice(&**f);
            }
            self.back_err = self.fore_err;
        }
        out
    }
}

/// Mean of the source samples falling into each sample of the processing rate.
#[derive(Default)]
struct Bin {
    index: usize,
    sum: f32,
    n: u32,
}

/// The bleed judgement of one microphone lane for one song.
struct Bleed {
    reference: Mix,
    /// Microphone and reference on song time at [`RATE`].
    mic: Vec<f32>,
    refr: Vec<f32>,
    bin: Bin,
    /// Delay of the echo in the microphone against the reference; none before it is found.
    delay: Option<i64>,
    /// Delays of the clear correlation peaks seen so far.
    peaks: Vec<i64>,
    /// Active windows searched without finding an echo path.
    fruitless: u32,
    searched: usize,
    /// The reference has made a sound: blocks wait for the delay from here on.
    heard: bool,
    filter: Canceller,
    /// Per judged block: the canceller explains it, microphone and reference energy.
    blocks: Vec<(bool, f32, f32)>,
    /// Microphone energy per reference energy when only the speakers are heard.
    coupling: f32,
    /// Judgement per block: true = speaker sound.
    verdict: Vec<bool>,
}

impl Bleed {
    fn new(reference: Mix) -> Self {
        Self {
            reference,
            mic: Vec::new(),
            refr: Vec::new(),
            bin: Bin::default(),
            delay: None,
            peaks: Vec::new(),
            fruitless: 0,
            searched: 0,
            heard: false,
            filter: Canceller::new(),
            blocks: Vec::new(),
            coupling: f32::MAX,
            verdict: Vec::new(),
        }
    }

    /// The vocals level the song is played with from here on.
    fn set_vocals_gain(&mut self, gain: f32) {
        self.reference.vocals_gain = gain;
    }

    /// The reference sample at `i` of the processing rate: the mean of the song frames in it.
    fn source(&self, i: usize) -> f32 {
        let at = |pcm: &crate::wav::Pcm, i: usize| {
            let step = f64::from(pcm.rate) / f64::from(RATE);
            let from = (i as f64 * step) as usize;
            let to = (((i + 1) as f64 * step) as usize).max(from + 1);
            let ch = pcm.channels.max(1);
            let s = pcm.samples.get(from * ch..(to * ch).min(pcm.samples.len())).unwrap_or(&[]);
            s.iter().sum::<f32>() / ((to - from) * ch) as f32
        };
        at(&self.reference.base, i) + self.reference.vocals.as_ref().map_or(0.0, |v| self.reference.vocals_gain * at(v, i))
    }

    /// Microphone samples (mono, `rate` Hz), the first of them heard at song time `t_s`.
    fn push(&mut self, t_s: f64, rate: u32, samples: &[f32]) {
        for (n, &x) in samples.iter().enumerate() {
            let at = (t_s + n as f64 / f64::from(rate)) * f64::from(RATE);
            if at < 0.0 {
                continue;
            }
            // the tolerance keeps the chunk's own rounding from moving a sample across a bin
            let index = (at + 1e-6) as usize;
            if index != self.bin.index && self.bin.n > 0 {
                self.flush();
            }
            self.bin.index = index;
            self.bin.sum += x;
            self.bin.n += 1;
        }
        self.advance();
    }

    fn flush(&mut self) {
        let Bin { index, sum, n } = std::mem::take(&mut self.bin);
        if n == 0 || index < self.mic.len() {
            return; // time never runs backwards within a song
        }
        let value = sum / n as f32;
        // a microphone rate below the processing rate leaves single holes; longer ones are gaps
        let fill = if index - self.mic.len() < 3 { value } else { 0.0 };
        self.mic.resize(index, fill);
        self.mic.push(value);
        while self.refr.len() < self.mic.len() + AHEAD {
            let v = self.source(self.refr.len());
            self.refr.push(v);
        }
    }

    /// Judge what can be judged, block by block and window by window in song order, so that the
    /// judgement does not depend on the size of the pushed chunks.
    fn advance(&mut self) {
        loop {
            let boundary = self.searched + WINDOW;
            self.judge_to(self.mic.len().min(boundary));
            if self.mic.len() < boundary {
                return;
            }
            self.search(self.searched);
            self.searched = boundary;
        }
    }

    /// Judge the blocks that end by sample `end`, as far as the echo path allows.
    fn judge_to(&mut self, end: usize) {
        while (self.verdict.len() + 1) * BLOCK <= end {
            let j = self.verdict.len();
            let v = match self.delay {
                Some(delay) => {
                    let block = self.judge(j, delay);
                    self.blocks.push(block);
                    self.speakers(block)
                }
                None => {
                    // while the song has not made a sound, nothing can come from the speakers
                    let from = (j * BLOCK).min(self.refr.len());
                    let block = &self.refr[from..((j + 1) * BLOCK + LEAD as usize).min(self.refr.len())];
                    self.heard |= block.iter().map(|x| x * x).sum::<f32>() >= REF_ACTIVE * block.len() as f32;
                    if self.heard && self.fruitless < GIVE_UP {
                        return;
                    }
                    false
                }
            };
            self.verdict.push(v);
        }
    }

    /// The canceller explains the block, and it is not louder than the speakers can make it.
    fn speakers(&self, (explained, mic, reference): (bool, f32, f32)) -> bool {
        explained && mic <= LOUDER * self.coupling.min(f32::MAX / LOUDER) * reference
    }

    fn learn_coupling(&mut self) {
        let mut ratio: Vec<f32> =
            self.blocks.iter().filter(|b| b.2 > REF_ACTIVE * BLOCK as f32).map(|b| b.1 / b.2).collect();
        if !ratio.is_empty() {
            let k = ((ratio.len() - 1) as f32 * COUPLING_QUANTILE) as usize;
            self.coupling = *ratio.select_nth_unstable_by(k, f32::total_cmp).1;
        }
    }

    /// Cross-correlate the window from `from`; place or move the filter once a peak is confirmed.
    fn search(&mut self, from: usize) {
        let end = (from + WINDOW).min(self.mic.len());
        if end <= from {
            return;
        }
        let at = |v: &[f32], i: i64| usize::try_from(i).ok().and_then(|i| v.get(i)).copied().unwrap_or(0.0);
        let active = self.refr[from.min(self.refr.len())..end.min(self.refr.len())].iter().map(|x| x * x).sum::<f32>();
        if active < REF_ACTIVE * (end - from) as f32 {
            return;
        }
        self.learn_coupling();
        let fft = Fft::new(SEARCH);
        let mut m = vec![C::default(); SEARCH];
        let mut r = vec![C::default(); SEARCH];
        for i in from..end {
            m[i - from].re = self.mic[i];
        }
        // r[n] = reference at from - LAG + n, so lag = LAG - (correlation shift)
        for (n, v) in r.iter_mut().enumerate().take(end - from + (LAG + LEAD) as usize) {
            v.re = at(&self.refr, from as i64 - LAG + n as i64);
        }
        fft.run(&mut m, false);
        fft.run(&mut r, false);
        for (r, m) in r.iter_mut().zip(&m) {
            let c = r.mul(m.conj());
            let n = c.norm().sqrt();
            *r = if n > 1e-12 { C { re: c.re / n, im: c.im / n } } else { C::default() };
        }
        fft.run(&mut r, true);
        let peaks: Vec<f32> = (-LEAD..LAG).map(|lag| r[(LAG - lag) as usize].re.abs()).collect();
        let rms = (peaks.iter().map(|p| p * p).sum::<f32>() / peaks.len() as f32).sqrt();
        let (i, &top) = peaks.iter().enumerate().max_by(|a, b| a.1.total_cmp(b.1)).unwrap_or((0, &0.0));
        let best = i as i64 - LEAD;
        let near = |d: i64| (best - d).abs() <= PRE;
        // a peak at the edge of the search is one that lies outside it
        let clear = top > CLEAR_PEAK * rms && i > 0 && i + 1 < peaks.len();
        let confirmed = clear && self.peaks.iter().any(|&p| near(p));
        if clear {
            self.peaks.push(best);
        }
        if self.delay.is_none() && !confirmed {
            self.fruitless += 1;
        }
        // a delay that still fits the filter stays
        if !confirmed || self.delay.is_some_and(|d| (best - d).abs() <= PRE * 3 / 4) {
            return;
        }
        self.peaks = vec![best];
        let first = self.delay.is_none();
        self.delay = Some(best);
        self.filter = Canceller::new();
        if first || self.verdict.len() <= REDO_BLOCKS {
            self.verdict.clear();
            self.blocks.clear();
        }
        // adapt on what was just heard before anything is judged with this filter
        let (a, b) = if self.verdict.is_empty() { (0, end / BLOCK) } else { (from / BLOCK, self.verdict.len()) };
        for _ in 0..2 {
            for j in a..b {
                self.judge(j, best);
            }
        }
    }

    /// Run the filter over block `j`: does its echo explain most of the block, and the energies
    /// of microphone and reference (the loudest of this and the reverberating blocks before).
    fn judge(&mut self, j: usize, delay: i64) -> (bool, f32, f32) {
        let start = (j * BLOCK) as i64;
        let x: [f32; FFT] = std::array::from_fn(|i| {
            let k = start - BLOCK as i64 + i as i64 - (delay - PRE);
            usize::try_from(k).ok().and_then(|k| self.refr.get(k)).copied().unwrap_or(0.0)
        });
        let d: [f32; BLOCK] = std::array::from_fn(|i| self.mic[j * BLOCK + i]);
        let (echo, rest) = self.filter.step(&x, &d);
        let mut reference = 0.0f32;
        for back in 0..8 {
            let from = start - back * BLOCK as i64 - delay;
            let e: f32 = (from..from + BLOCK as i64)
                .filter_map(|k| usize::try_from(k).ok().and_then(|k| self.refr.get(k)))
                .map(|x| x * x)
                .sum();
            reference = reference.max(e * 0.8f32.powi(back as i32));
        }
        let explained = echo > EXPLAINS * rest && echo > 1e-8 * BLOCK as f32;
        (explained, d.iter().map(|x| x * x).sum(), reference)
    }

    /// The song is over (or its score is wanted): judge everything that was heard.
    fn finish(&mut self) {
        self.flush();
        self.advance();
        if self.delay.is_none() {
            self.verdict.resize(self.mic.len() / BLOCK, false);
        } else {
            // with the coupling of the whole song
            self.learn_coupling();
            let done = self.verdict.len() - self.blocks.len();
            for (i, &block) in self.blocks.iter().enumerate() {
                self.verdict[done + i] = self.speakers(block);
            }
        }
        // the last, partial block is judged like the one before it
        if let Some(&last) = self.verdict.last() {
            self.verdict.push(last);
        }
    }
}

/// Is the sound at song time `t_s` speaker sound? `None`: not judged yet. A third of the blocks
/// around it decides: a sung note is longer than this window, a gap in the canceller is not.
fn at(verdict: &[bool], t_s: f64) -> Option<bool> {
    let j = (t_s.max(0.0) * f64::from(RATE)) as usize / BLOCK;
    if j >= verdict.len() {
        return None;
    }
    let near = &verdict[j.saturating_sub(VOTE)..(j + VOTE + 1).min(verdict.len())];
    Some(near.iter().filter(|b| **b).count() * 3 >= near.len())
}

enum Heard {
    Samples(f64, u32, Vec<f32>),
    VocalsGain(f32),
}

/// [`Bleed`] on a thread of its own: the delay search and the judgement of the first seconds take
/// longer than a frame of the game.
pub struct Judge {
    send: Option<Sender<Heard>>,
    thread: Option<JoinHandle<()>>,
    verdict: Arc<Mutex<Vec<bool>>>,
    /// The found delay in samples, [`i64::MIN`] before.
    delay: Arc<AtomicI64>,
    vocals_gain: f32,
}

fn locked(v: &Mutex<Vec<bool>>) -> MutexGuard<'_, Vec<bool>> {
    v.lock().unwrap_or_else(|e| e.into_inner())
}

impl Judge {
    pub fn new(reference: Mix) -> Self {
        let (send, heard) = channel::<Heard>();
        let verdict = Arc::new(Mutex::new(Vec::new()));
        let delay = Arc::new(AtomicI64::new(i64::MIN));
        let (out, found, vocals_gain) = (Arc::clone(&verdict), Arc::clone(&delay), reference.vocals_gain);
        let thread = std::thread::spawn(move || {
            let mut bleed = Bleed::new(reference);
            let publish = |b: &Bleed| {
                locked(&out).clone_from(&b.verdict);
                found.store(b.delay.unwrap_or(i64::MIN), Ordering::Relaxed);
            };
            for h in heard {
                match h {
                    Heard::Samples(t_s, rate, samples) => {
                        bleed.push(t_s, rate, &samples);
                        publish(&bleed);
                    }
                    Heard::VocalsGain(g) => bleed.set_vocals_gain(g),
                }
            }
            bleed.finish();
            publish(&bleed);
        });
        Self { send: Some(send), thread: Some(thread), verdict, delay, vocals_gain }
    }

    /// The vocals level the song is played with from here on.
    pub fn set_vocals_gain(&mut self, gain: f32) {
        if gain != self.vocals_gain {
            self.vocals_gain = gain;
            if let Some(s) = &self.send {
                let _ = s.send(Heard::VocalsGain(gain));
            }
        }
    }

    /// Microphone samples (mono, `rate` Hz), the first of them heard at song time `t_s`.
    pub fn push(&self, t_s: f64, rate: u32, samples: &[f32]) {
        if let Some(s) = &self.send {
            if !samples.is_empty() {
                let _ = s.send(Heard::Samples(t_s, rate, samples.to_vec()));
            }
        }
    }

    /// Is the sound at song time `t_s` speaker sound? `None`: not judged (yet).
    pub fn is_bleed(&self, t_s: f64) -> Option<bool> {
        at(&locked(&self.verdict), t_s)
    }

    /// Judge everything heard; waits for it. Nothing more is taken afterwards.
    pub fn finish(&mut self) {
        self.send = None;
        if let Some(t) = self.thread.take() {
            if t.join().is_err() {
                eprintln!("usn: the speaker bleed judgement failed");
            }
        }
    }

    /// The found delay of the echo in ms (diagnostics).
    pub fn delay_ms(&self) -> Option<f64> {
        let d = self.delay.load(Ordering::Relaxed);
        (d != i64::MIN).then(|| d as f64 * 1000.0 / f64::from(RATE))
    }
}

impl Drop for Judge {
    fn drop(&mut self) {
        self.send = None; // the thread ends on its own; nobody waits for it
    }
}
