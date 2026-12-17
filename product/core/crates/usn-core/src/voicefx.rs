// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Player voice (#760): studio effect presets for the player voice and a howl
//! (feedback) suppressor. Port of the owner's causal reference implementation
//! (`skripte-studio/studiodsp.py`, variants 20-26): every block is sample by sample, keeps its
//! state, allocates nothing after construction. Oversampling of the reference is replaced by a
//! cheap 2x linear-interpolation stage; the 1024-tap match FIR by six peaking biquads with the
//! same curve; the look-ahead limiter by the voice's final soft limit.

pub const SR: f32 = 48_000.0;

#[derive(Clone, Copy, Default)]
pub(crate) struct Biquad {
    b: [f32; 3],
    a: [f32; 2],
    z: [f32; 2],
}

/// RBJ cookbook filters.
#[derive(Clone, Copy)]
pub(crate) enum Kind {
    Hp,
    Lp,
    Bp,
    Peak,
    LowShelf,
    HighShelf,
}

impl Biquad {
    pub(crate) fn new(kind: Kind, f: f32, q: f32, db: f32) -> Self {
        let w = std::f32::consts::TAU * f / SR;
        let (sn, cs) = w.sin_cos();
        let al = sn / (2.0 * q);
        let a = 10f32.powf(db / 40.0);
        let sq = 2.0 * a.sqrt() * al;
        let (b0, b1, b2, a0, a1, a2) = match kind {
            Kind::Hp => ((1.0 + cs) / 2.0, -(1.0 + cs), (1.0 + cs) / 2.0, 1.0 + al, -2.0 * cs, 1.0 - al),
            Kind::Lp => ((1.0 - cs) / 2.0, 1.0 - cs, (1.0 - cs) / 2.0, 1.0 + al, -2.0 * cs, 1.0 - al),
            Kind::Bp => (al, 0.0, -al, 1.0 + al, -2.0 * cs, 1.0 - al),
            Kind::Peak => (1.0 + al * a, -2.0 * cs, 1.0 - al * a, 1.0 + al / a, -2.0 * cs, 1.0 - al / a),
            Kind::LowShelf => (
                a * ((a + 1.0) - (a - 1.0) * cs + sq),
                2.0 * a * ((a - 1.0) - (a + 1.0) * cs),
                a * ((a + 1.0) - (a - 1.0) * cs - sq),
                (a + 1.0) + (a - 1.0) * cs + sq,
                -2.0 * ((a - 1.0) + (a + 1.0) * cs),
                (a + 1.0) + (a - 1.0) * cs - sq,
            ),
            Kind::HighShelf => (
                a * ((a + 1.0) + (a - 1.0) * cs + sq),
                -2.0 * a * ((a - 1.0) + (a + 1.0) * cs),
                a * ((a + 1.0) + (a - 1.0) * cs - sq),
                (a + 1.0) - (a - 1.0) * cs + sq,
                2.0 * ((a - 1.0) - (a + 1.0) * cs),
                (a + 1.0) - (a - 1.0) * cs - sq,
            ),
        };
        Self { b: [b0 / a0, b1 / a0, b2 / a0], a: [a1 / a0, a2 / a0], z: [0.0; 2] }
    }
    #[inline]
    pub(crate) fn run(&mut self, x: f32) -> f32 {
        let y = self.b[0] * x + self.z[0];
        self.z[0] = self.b[1] * x - self.a[0] * y + self.z[1];
        self.z[1] = self.b[2] * x - self.a[1] * y;
        y
    }
}

fn coef(ms: f32) -> f32 {
    if ms > 0.0 {
        (-1.0 / (ms * 1e-3 * SR)).exp()
    } else {
        0.0
    }
}

#[inline]
fn db(x: f32) -> f32 {
    20.0 * (x.abs() + 1e-9).log10()
}

#[inline]
fn undb(d: f32) -> f32 {
    10f32.powf(d / 20.0)
}

#[derive(Clone)]
struct Chain(Vec<Biquad>);

impl Chain {
    fn new(specs: &[(Kind, f32, f32, f32)]) -> Self {
        Self(specs.iter().map(|s| Biquad::new(s.0, s.1, s.2, s.3)).collect())
    }
    #[inline]
    fn run(&mut self, mut x: f32) -> f32 {
        for b in self.0.iter_mut() {
            x = b.run(x);
        }
        x
    }
}

#[derive(Clone)]
struct Expander {
    env: f32,
    g: f32,
    h: u32,
    thr: f32,
    ratio: f32,
    range: f32,
    att: f32,
    rel: f32,
    hold: u32,
    env_rel: f32,
}

impl Expander {
    fn new(thr: f32, ratio: f32, range: f32, att_ms: f32, rel_ms: f32, hold_ms: f32, env_rel_ms: f32) -> Self {
        Self { env: 0.0, g: 0.0, h: 0, thr, ratio, range, att: coef(att_ms), rel: coef(rel_ms), hold: (hold_ms * 48.0) as u32, env_rel: coef(env_rel_ms) }
    }
    #[inline]
    fn run(&mut self, x: f32) -> f32 {
        let a = x.abs();
        self.env = if a > self.env { a } else { self.env_rel * self.env + (1.0 - self.env_rel) * a };
        let ed = db(self.env);
        let tgt = if ed < self.thr { ((ed - self.thr) * (self.ratio - 1.0)).max(-self.range) } else { 0.0 };
        if tgt >= self.g {
            self.g = self.att * self.g + (1.0 - self.att) * tgt;
            self.h = self.hold;
        } else if self.h > 0 {
            self.h -= 1;
        } else {
            self.g = self.rel * self.g + (1.0 - self.rel) * tgt;
        }
        x * undb(self.g)
    }
}

/// Feed-forward log-domain compressor with soft knee (Giannoulis/Massberg/Reiss 2012).
#[derive(Clone)]
struct Comp {
    yl: f32,
    thr: f32,
    ratio: f32,
    knee: f32,
    att: f32,
    rel: f32,
    makeup: f32,
}

impl Comp {
    fn new(thr: f32, ratio: f32, knee: f32, att_ms: f32, rel_ms: f32, makeup: f32) -> Self {
        Self { yl: 0.0, thr, ratio, knee, att: coef(att_ms), rel: coef(rel_ms), makeup }
    }
    #[inline]
    fn run(&mut self, x: f32) -> f32 {
        let xg = db(x);
        let d = xg - self.thr;
        let yg = if 2.0 * d < -self.knee {
            xg
        } else if 2.0 * d.abs() <= self.knee {
            xg + (1.0 / self.ratio - 1.0) * (d + self.knee / 2.0).powi(2) / (2.0 * self.knee)
        } else {
            self.thr + d / self.ratio
        };
        let xl = xg - yg;
        self.yl = if xl > self.yl { self.att * self.yl + (1.0 - self.att) * xl } else { self.rel * self.yl + (1.0 - self.rel) * xl };
        x * undb(self.makeup - self.yl)
    }
}

/// Dynamic band cut (de-esser, dynamic EQ): `out = x + (g-1)*band`; the detector is the band
/// energy relative to the full signal, so it does not depend on the level.
#[derive(Clone)]
struct DynBand {
    band: Chain,
    sc: Option<Chain>,
    es: f32,
    ef: f32,
    g_db: f32,
    rel_thr: f32,
    ratio: f32,
    max_db: f32,
    att: f32,
    rel: f32,
}

impl DynBand {
    fn deesser() -> Self {
        Self::make(Chain::new(&[(Kind::Hp, 5500.0, 0.707, 0.0)]), Some(Chain::new(&[(Kind::Hp, 5000.0, 0.707, 0.0), (Kind::Lp, 10_000.0, 0.707, 0.0)])), -14.0, 4.0, 7.0, 1.5, 60.0)
    }
    fn eq(f: f32, q: f32, rel_thr: f32, max_db: f32) -> Self {
        Self::make(Chain::new(&[(Kind::Bp, f, q, 0.0)]), None, rel_thr, 3.0, max_db, 5.0, 80.0)
    }
    fn make(band: Chain, sc: Option<Chain>, rel_thr: f32, ratio: f32, max_db: f32, att: f32, rel: f32) -> Self {
        Self { band, sc, es: 0.0, ef: 0.0, g_db: 0.0, rel_thr, ratio, max_db, att: coef(att), rel: coef(rel) }
    }
    #[inline]
    fn run(&mut self, x: f32) -> f32 {
        let b = self.band.run(x);
        let s = match self.sc.as_mut() {
            Some(c) => c.run(x),
            None => b,
        };
        let (s2, f2) = (s * s, x * x);
        self.es = if s2 > self.es { self.att * self.es + (1.0 - self.att) * s2 } else { self.rel * self.es + (1.0 - self.rel) * s2 };
        self.ef = if f2 > self.ef { self.att * self.ef + (1.0 - self.att) * f2 } else { self.rel * self.ef + (1.0 - self.rel) * f2 };
        let mut tgt = 0.0;
        if 10.0 * (self.ef + 1e-12).log10() > -55.0 {
            let r = 10.0 * ((self.es + 1e-12) / (self.ef + 1e-12)).log10() - self.rel_thr;
            if r > 0.0 {
                tgt = -(r * (1.0 - 1.0 / self.ratio)).min(self.max_db);
            }
        }
        self.g_db = if tgt < self.g_db { self.att * self.g_db + (1.0 - self.att) * tgt } else { self.rel * self.g_db + (1.0 - self.rel) * tgt };
        x + (undb(self.g_db) - 1.0) * b
    }
}

#[inline]
fn shape(x: f32, drive: f32, bias: f32) -> f32 {
    ((drive * (x + bias)).tanh() - (drive * bias).tanh()) / drive
}

/// tanh saturation with 2x (linear) oversampling, asymmetric bias, DC blocker, wet mix.
#[derive(Clone)]
struct Saturate {
    prev: f32,
    dc: Biquad,
    drive: f32,
    bias: f32,
    wet: f32,
}

impl Saturate {
    fn new(drive: f32, bias: f32, wet: f32) -> Self {
        Self { prev: 0.0, dc: Biquad::new(Kind::Hp, 20.0, 0.707, 0.0), drive, bias, wet }
    }
    #[inline]
    fn run(&mut self, x: f32) -> f32 {
        let mid = 0.5 * (self.prev + x);
        self.prev = x;
        let w = 0.5 * (shape(mid, self.drive, self.bias) + shape(x, self.drive, self.bias));
        (1.0 - self.wet) * x + self.wet * self.dc.run(w)
    }
}

#[derive(Clone)]
struct Exciter {
    pre: Chain,
    post: Biquad,
    prev: f32,
    drive: f32,
    amount: f32,
}

impl Exciter {
    fn new(f: f32, drive: f32, amount: f32) -> Self {
        Self { pre: Chain::new(&[(Kind::Hp, f, 0.707, 0.0), (Kind::Hp, f, 0.707, 0.0)]), post: Biquad::new(Kind::Hp, f, 0.707, 0.0), prev: 0.0, drive, amount }
    }
    #[inline]
    fn run(&mut self, x: f32) -> f32 {
        let h = self.pre.run(x);
        let mid = 0.5 * (self.prev + h);
        self.prev = h;
        let s = 0.5 * (shape(mid, self.drive, 0.0) + shape(h, self.drive, 0.0));
        x + self.amount * self.post.run(s)
    }
}

/// Delay-line pitch shifter voice (two taps, sin² crossfade) with slow LFO: one doubler side.
#[derive(Clone)]
struct PitchVoice {
    buf: Vec<f32>,
    w: usize,
    ph: f32,
    inc: f32,
    win: f32,
    base: f32,
    lfo: f32,
    lfo_step: f32,
    lfo_depth: f32,
}

impl PitchVoice {
    fn new(cents: f32, base_ms: f32, win_ms: f32, lfo_hz: f32, lfo_ms: f32) -> Self {
        let r = 2f32.powf(cents / 1200.0);
        let win = win_ms * 48.0;
        let base = base_ms * 48.0;
        let len = (base + win + lfo_ms * 48.0 + 8.0) as usize;
        Self { buf: vec![0.0; len], w: 0, ph: 0.0, inc: (1.0 - r) / win, win, base, lfo: 0.0, lfo_step: std::f32::consts::TAU * lfo_hz / SR, lfo_depth: lfo_ms * 48.0 }
    }
    #[inline]
    fn run(&mut self, x: f32) -> f32 {
        let len = self.buf.len();
        self.buf[self.w] = x;
        self.ph = (self.ph + self.inc).rem_euclid(1.0);
        self.lfo = (self.lfo + self.lfo_step) % std::f32::consts::TAU;
        let m = self.lfo_depth * 0.5 * (1.0 + self.lfo.sin());
        let mut o = 0.0;
        for k in 0..2 {
            let p = (self.ph + 0.5 * k as f32).rem_euclid(1.0);
            let d = self.base + m + p * self.win;
            let rp = (self.w as f32 - d).rem_euclid(len as f32);
            let i0 = rp as usize % len;
            let fr = rp - rp.floor();
            let s = self.buf[i0] * (1.0 - fr) + self.buf[(i0 + 1) % len] * fr;
            o += s * (std::f32::consts::PI * p).sin().powi(2);
        }
        self.w = (self.w + 1) % len;
        o
    }
}

#[derive(Clone)]
struct Allpass {
    buf: Vec<f32>,
    i: usize,
    g: f32,
}

impl Allpass {
    fn new(ms: f32, g: f32) -> Self {
        Self { buf: vec![0.0; (ms * 48.0) as usize], i: 0, g }
    }
    #[inline]
    fn run(&mut self, x: f32) -> f32 {
        let v = self.buf[self.i];
        let u = x + self.g * v;
        self.buf[self.i] = u;
        self.i = (self.i + 1) % self.buf.len();
        v - self.g * u
    }
}

/// 8-line FDN plate (Householder feedback, damping in the loop), input diffusion, pre-delay.
#[derive(Clone)]
struct Plate {
    pre: Vec<f32>,
    pi: usize,
    band: Chain,
    diff: Vec<Allpass>,
    lines: Vec<Vec<f32>>,
    idx: [usize; 8],
    lp: [f32; 8],
    gains: [f32; 8],
    damp: [f32; 8],
}

impl Plate {
    fn new(rt60: f32, predelay_ms: f32, lo: f32, hi: f32) -> Self {
        let ms = [29.7f32, 37.1, 41.1, 43.7, 47.9, 53.3, 59.9, 67.7];
        let mut gains = [0.0; 8];
        let mut damp = [0.0; 8];
        let lines = ms
            .iter()
            .enumerate()
            .map(|(i, m)| {
                let dl = m * 48.0;
                gains[i] = 10f32.powf(-3.0 * dl / (rt60 * SR));
                let ghf = 10f32.powf(-3.0 * dl / (rt60 * 0.5 * SR));
                damp[i] = (1.0 - ghf / gains[i]).clamp(0.0, 0.9) * 0.6;
                vec![0.0; dl as usize]
            })
            .collect();
        Self {
            pre: vec![0.0; ((predelay_ms * 48.0) as usize).max(1)],
            pi: 0,
            band: Chain::new(&[(Kind::Hp, lo, 0.707, 0.0), (Kind::Lp, hi, 0.707, 0.0)]),
            diff: vec![Allpass::new(4.77, 0.75), Allpass::new(3.59, 0.75), Allpass::new(12.73, 0.625), Allpass::new(9.31, 0.625)],
            lines,
            idx: [0; 8],
            lp: [0.0; 8],
            gains,
            damp,
        }
    }
    #[inline]
    fn run(&mut self, x: f32) -> (f32, f32) {
        let d = self.pre[self.pi];
        self.pre[self.pi] = x;
        self.pi = (self.pi + 1) % self.pre.len();
        let mut u = self.band.run(d);
        for a in self.diff.iter_mut() {
            u = a.run(u);
        }
        const SL: [f32; 8] = [1.0, -1.0, 1.0, -1.0, 1.0, -1.0, 1.0, -1.0];
        const SRR: [f32; 8] = [1.0, 1.0, -1.0, -1.0, 1.0, 1.0, -1.0, -1.0];
        let mut v = [0.0f32; 8];
        let mut s = 0.0;
        for i in 0..8 {
            let o = self.lines[i][self.idx[i]];
            self.lp[i] = (1.0 - self.damp[i]) * o + self.damp[i] * self.lp[i];
            v[i] = self.lp[i] * self.gains[i];
            s += v[i];
        }
        s *= 2.0 / 8.0;
        let (mut l, mut r) = (0.0, 0.0);
        for i in 0..8 {
            l += SL[i] * v[i];
            r += SRR[i] * v[i];
            self.lines[i][self.idx[i]] = v[i] - s + u;
            self.idx[i] = (self.idx[i] + 1) % self.lines[i].len();
        }
        (l * 0.35, r * 0.35)
    }
}

/// Ping-pong delay with filtered feedback, ducked while the dry voice sings.
#[derive(Clone)]
struct PingPong {
    l: Vec<f32>,
    r: Vec<f32>,
    i: usize,
    fb: f32,
    hp_a: f32,
    lp_a: f32,
    hpz: f32,
    hpx: f32,
    lpz: f32,
    // ducking
    e: f32,
    gd: f32,
    d_att: f32,
    d_rel: f32,
}

impl PingPong {
    fn new(sec: f32, fb: f32) -> Self {
        let d = (sec * SR) as usize;
        Self {
            l: vec![0.0; d],
            r: vec![0.0; d],
            i: 0,
            fb,
            hp_a: (-std::f32::consts::TAU * 300.0 / SR).exp(),
            lp_a: (-std::f32::consts::TAU * 3500.0 / SR).exp(),
            hpz: 0.0,
            hpx: 0.0,
            lpz: 0.0,
            e: 0.0,
            gd: 0.0,
            d_att: coef(20.0),
            d_rel: coef(350.0),
        }
    }
    #[inline]
    fn run(&mut self, x: f32) -> (f32, f32) {
        let (l, r) = (self.l[self.i], self.r[self.i]);
        let f = r * self.fb;
        self.lpz = self.lp_a * self.lpz + (1.0 - self.lp_a) * f;
        let h = self.hp_a * (self.hpz + self.lpz - self.hpx);
        self.hpx = self.lpz;
        self.hpz = h;
        self.l[self.i] = x + h;
        self.r[self.i] = l;
        self.i = (self.i + 1) % self.l.len();
        let a = x.abs();
        self.e = if a > self.e { a } else { 0.9995 * self.e };
        let tgt = if db(self.e) > -36.0 { -8.0 } else { 0.0 };
        self.gd = if tgt < self.gd { self.d_att * self.gd + (1.0 - self.d_att) * tgt } else { self.d_rel * self.gd + (1.0 - self.d_rel) * tgt };
        let g = undb(self.gd);
        (l * g, r * g)
    }
}

/// Three-band compressor with Linkwitz-Riley crossovers (4th order).
#[derive(Clone)]
struct Multiband {
    lo: Chain,
    rest: Chain,
    lo_ap_l: Chain,
    lo_ap_h: Chain,
    mid: Chain,
    hi: Chain,
    comps: [Comp; 3],
}

impl Multiband {
    fn new() -> Self {
        let lr = |k: Kind, f: f32| Chain::new(&[(k, f, 0.7071, 0.0), (k, f, 0.7071, 0.0)]);
        Self {
            lo: lr(Kind::Lp, 250.0),
            rest: lr(Kind::Hp, 250.0),
            lo_ap_l: lr(Kind::Lp, 3000.0),
            lo_ap_h: lr(Kind::Hp, 3000.0),
            mid: lr(Kind::Lp, 3000.0),
            hi: lr(Kind::Hp, 3000.0),
            comps: [Comp::new(-28.0, 3.0, 6.0, 20.0, 150.0, 1.5), Comp::new(-24.0, 2.0, 6.0, 10.0, 120.0, 1.0), Comp::new(-34.0, 2.0, 6.0, 3.0, 80.0, 1.0)],
        }
    }
    #[inline]
    fn run(&mut self, x: f32) -> f32 {
        let lo = self.lo.run(x);
        let rest = self.rest.run(x);
        let lo = self.lo_ap_l.run(lo) + self.lo_ap_h.run(lo);
        let (mid, hi) = (self.mid.run(rest), self.hi.run(rest));
        self.comps[0].run(lo) + self.comps[1].run(mid) + self.comps[2].run(hi)
    }
}

/// Preset ids in switching order (the game shows them through its catalogue). 0 is the voice's
/// own chain (voice.rs); 1..=7 are the reference variants 20..=26.
pub const PRESETS: [&str; 8] = ["natural", "studio-dry", "studio-space", "tina-match", "dense", "doubler", "radio-lead", "live-lean"];

/// Centres of the six match bands (the peaking filters of the "tina-match" preset).
const MATCH_HZ: [f32; 6] = [250.0, 400.0, 630.0, 1000.0, 1600.0, 2500.0];
/// Gains (dB) of the reference match curve: the fixed curve that is used until a song's vocal
/// stem gives a profile and while the player's voice has not been heard long enough.
const MATCH_FIXED_DB: [f32; 6] = [-2.8, -4.2, -4.2, 4.2, 1.3, -0.9];
const MATCH_Q: f32 = 1.4;
/// Largest correction of one band.
const MATCH_MAX_DB: f32 = 6.0;

/// Indices of the 100 ms blocks (of `channels` interleaved samples) that carry a stem's active
/// part: the loudest half, at most 300 of them spread over the song (bounded work on the game
/// thread). `None` for a short or silent stem.
pub(crate) fn active_blocks(samples: &[f32], channels: usize) -> Option<Vec<usize>> {
    let block = 4800 * channels.max(1);
    let rms = |b: &[f32]| (b.iter().map(|x| x * x).sum::<f32>() / b.len().max(1) as f32).sqrt();
    let mut blocks: Vec<(f32, usize)> = samples.chunks_exact(block).enumerate().map(|(i, b)| (rms(b), i)).collect();
    if blocks.len() < 10 {
        return None;
    }
    blocks.sort_by(|a, b| a.0.total_cmp(&b.0));
    let active = &blocks[blocks.len() / 2..];
    if active[0].0 < 1e-4 {
        return None;
    }
    let stride = active.len().div_ceil(300);
    Some(active.iter().step_by(stride).map(|b| b.1).collect())
}

/// Band levels (dB, mean over the six bands removed) of the active part of `samples`
/// (interleaved, 48 kHz): the long-term spectrum shape of a song's vocal stem, the target of the
/// "tina-match" preset (#767). `None` for a silent or short stem.
pub fn band_profile(samples: &[f32], channels: usize) -> Option<[f32; 6]> {
    let ch = channels.max(1);
    let block = 4800 * ch;
    let mut e = [0f64; 6];
    for i in active_blocks(samples, ch)? {
        let mut bp = MATCH_HZ.map(|f| Biquad::new(Kind::Bp, f, MATCH_Q, 0.0));
        for frame in samples[i * block..(i + 1) * block].chunks(ch) {
            let x = frame.iter().sum::<f32>() / ch as f32;
            for (b, e) in bp.iter_mut().zip(e.iter_mut()) {
                let y = b.run(x);
                *e += f64::from(y * y);
            }
        }
    }
    centred_db(e.map(|v| v as f32))
}

fn centred_db(e: [f32; 6]) -> Option<[f32; 6]> {
    if e.iter().any(|v| !v.is_finite() || *v <= 1e-12) {
        return None;
    }
    let d = e.map(|v| 10.0 * v.log10());
    let mean = d.iter().sum::<f32>() / 6.0;
    Some(d.map(|v| v - mean))
}

/// The match EQ of the "tina-match" preset: the six peaks follow the difference between the
/// song's vocal-stem profile and what the player's voice shows (long-term, while singing).
#[derive(Clone)]
struct MatchEq {
    an: [Biquad; 6],
    peaks: Chain,
    e: [f32; 6],
    env: f32,
    gain: [f32; 6],
    target: Option<[f32; 6]>,
    k: u32,
}

impl MatchEq {
    fn new() -> Self {
        let mut m = Self {
            an: MATCH_HZ.map(|f| Biquad::new(Kind::Bp, f, MATCH_Q, 0.0)),
            peaks: Chain(Vec::new()),
            e: [1e-9; 6],
            env: 0.0,
            gain: MATCH_FIXED_DB,
            target: None,
            k: 0,
        };
        m.rebuild();
        m
    }

    fn rebuild(&mut self) {
        let specs: Vec<_> = MATCH_HZ.iter().zip(self.gain).map(|(f, g)| (Kind::Peak, *f, MATCH_Q, g)).collect();
        self.peaks = Chain::new(&specs);
    }

    #[inline]
    fn run(&mut self, x: f32) -> f32 {
        self.env += (x.abs() - self.env) * 0.001;
        let singing = self.env > 0.003;
        for (b, e) in self.an.iter_mut().zip(self.e.iter_mut()) {
            let y = b.run(x);
            if singing {
                *e += (y * y - *e) * 0.00007;
            }
        }
        self.k += 1;
        if self.k % 512 == 0 {
            if let (Some(t), Some(p)) = (self.target, centred_db(self.e)) {
                for i in 0..6 {
                    let want = (0.8 * (t[i] - p[i])).clamp(-MATCH_MAX_DB, MATCH_MAX_DB);
                    self.gain[i] += (want - self.gain[i]) * 0.02;
                }
                self.rebuild();
            }
        }
        self.peaks.run(x)
    }
}

/// One studio chain (presets 1..=7): mono in, stereo out.
#[derive(Clone)]
pub struct Studio {
    front: Option<Chain>,
    expander: Option<Expander>,
    match_eq: Option<MatchEq>,
    eq: Option<Chain>,
    dyn_eqs: Vec<DynBand>,
    eq2: Option<Chain>,
    comp: Option<Comp>,
    par: Option<Comp>,
    sat: Option<Saturate>,
    exc: Option<Exciter>,
    multi: Option<Multiband>,
    eq3: Option<Chain>,
    deess: Option<DynBand>,
    doubler: Option<(PitchVoice, PitchVoice, f32)>,
    plate: Option<(Plate, f32)>,
    delay: Option<(PingPong, f32)>,
}

impl Studio {
    pub fn new(preset: usize) -> Option<Self> {
        let hpf = || Chain::new(&[(Kind::Hp, 90.0, 0.54, 0.0), (Kind::Hp, 90.0, 1.31, 0.0)]);
        let exp = || Expander::new(-46.0, 2.0, 15.0, 1.0, 150.0, 50.0, 80.0);
        let static_eq = || {
            Chain::new(&[
                (Kind::LowShelf, 220.0, 0.7, -5.0),
                (Kind::Peak, 400.0, 1.0, -3.0),
                (Kind::Peak, 1740.0, 4.0, -3.5),
                (Kind::Peak, 3600.0, 0.9, 3.0),
                (Kind::HighShelf, 10_000.0, 0.7, 3.0),
            ])
        };
        let comp = || Comp::new(-24.0, 3.0, 6.0, 12.0, 130.0, 5.0);
        let q8 = 60.0 / 103.6 / 2.0; // eighth note of the test song
        let blank = Studio {
            front: Some(hpf()),
            expander: Some(exp()),
            match_eq: None,
            eq: None,
            dyn_eqs: Vec::new(),
            eq2: None,
            comp: None,
            par: None,
            sat: None,
            exc: None,
            multi: None,
            eq3: None,
            deess: Some(DynBand::deesser()),
            doubler: None,
            plate: None,
            delay: None,
        };
        let dense = |mut s: Studio| {
            s.eq = Some(static_eq());
            s.comp = Some(Comp::new(-22.0, 2.5, 6.0, 12.0, 130.0, 3.0));
            s.par = Some(Comp::new(-38.0, 8.0, 3.0, 3.0, 80.0, 14.0));
            s.sat = Some(Saturate::new(3.0, 0.08, 0.2));
            s.exc = Some(Exciter::new(3500.0, 8.0, 0.12));
            s
        };
        let space = |mut s: Studio, rt: f32, wet: f32, dly: f32| {
            s.plate = Some((Plate::new(rt, 25.0, 200.0, 6000.0), wet));
            s.delay = Some((PingPong::new(q8, 0.3), dly));
            s
        };
        let doubler = |db: f32| (PitchVoice::new(-7.0, 18.0, 40.0, 0.23, 2.0), PitchVoice::new(8.0, 25.0, 40.0, 0.31, 2.0), undb(db));
        Some(match preset {
            1 => Studio { eq: Some(static_eq()), comp: Some(comp()), ..blank },
            2 => space(Studio { eq: Some(static_eq()), comp: Some(comp()), ..blank }, 1.3, 0.14, 0.06),
            3 => space(
                Studio {
                    match_eq: Some(MatchEq::new()),
                    dyn_eqs: vec![DynBand::eq(1740.0, 4.0, -15.0, 5.0), DynBand::eq(330.0, 1.5, -6.0, 4.0)],
                    eq2: Some(Chain::new(&[(Kind::Peak, 3600.0, 0.9, 2.5), (Kind::HighShelf, 10_000.0, 0.7, 2.5)])),
                    comp: Some(comp()),
                    ..blank
                },
                1.3,
                0.14,
                0.06,
            ),
            4 => space(dense(blank), 1.3, 0.14, 0.06),
            5 => {
                let mut s = space(dense(blank), 1.3, 0.14, 0.06);
                s.doubler = Some(doubler(-14.0));
                s
            }
            6 => {
                let mut s = space(
                    Studio {
                        match_eq: Some(MatchEq::new()),
                        dyn_eqs: vec![DynBand::eq(1740.0, 4.0, -15.0, 5.0), DynBand::eq(330.0, 1.5, -6.0, 4.0)],
                        comp: Some(Comp::new(-22.0, 2.5, 6.0, 12.0, 130.0, 3.0)),
                        par: Some(Comp::new(-38.0, 8.0, 3.0, 3.0, 80.0, 14.0)),
                        sat: Some(Saturate::new(3.0, 0.08, 0.2)),
                        exc: Some(Exciter::new(3500.0, 8.0, 0.14)),
                        multi: Some(Multiband::new()),
                        eq3: Some(Chain::new(&[(Kind::Peak, 3600.0, 0.9, 2.5), (Kind::HighShelf, 8000.0, 0.7, 3.0)])),
                        ..blank
                    },
                    1.6,
                    0.16,
                    0.07,
                );
                s.doubler = Some(doubler(-13.0));
                s
            }
            7 => Studio {
                front: Some(Chain::new(&[(Kind::Hp, 100.0, 0.707, 0.0)])),
                expander: None,
                eq: Some(static_eq()),
                comp: Some(comp()),
                plate: Some((Plate::new(1.1, 20.0, 250.0, 5500.0), 0.12)),
                ..blank
            },
            _ => return None,
        })
    }

    /// Target profile of the match EQ (a song's [`band_profile`]); other presets ignore it.
    pub fn set_match_target(&mut self, target: Option<[f32; 6]>) {
        if let Some(m) = self.match_eq.as_mut() {
            m.target = target;
        }
    }

    #[inline]
    pub fn run(&mut self, x: f32) -> (f32, f32) {
        let mut v = x;
        if let Some(f) = self.front.as_mut() {
            v = f.run(v);
        }
        if let Some(e) = self.expander.as_mut() {
            v = e.run(v);
        }
        if let Some(m) = self.match_eq.as_mut() {
            v = m.run(v);
        }
        if let Some(f) = self.eq.as_mut() {
            v = f.run(v);
        }
        for d in self.dyn_eqs.iter_mut() {
            v = d.run(v);
        }
        if let Some(f) = self.eq2.as_mut() {
            v = f.run(v);
        }
        if let Some(c) = self.comp.as_mut() {
            v = c.run(v);
        }
        if let Some(p) = self.par.as_mut() {
            v += 0.35 * p.run(v);
        }
        if let Some(s) = self.sat.as_mut() {
            v = s.run(v);
        }
        if let Some(e) = self.exc.as_mut() {
            v = e.run(v);
        }
        if let Some(m) = self.multi.as_mut() {
            v = m.run(v);
        }
        if let Some(f) = self.eq3.as_mut() {
            v = f.run(v);
        }
        if let Some(d) = self.deess.as_mut() {
            v = d.run(v);
        }
        let (mut l, mut r) = (v, v);
        if let Some((a, b, g)) = self.doubler.as_mut() {
            l += *g * a.run(v);
            r += *g * b.run(v);
        }
        if let Some((p, wet)) = self.plate.as_mut() {
            let (pl, pr) = p.run(v);
            l += *wet * pl;
            r += *wet * pr;
        }
        if let Some((d, wet)) = self.delay.as_mut() {
            let (dl, dr) = d.run(v);
            l += *wet * dl;
            r += *wet * dr;
        }
        (l, r)
    }
}

/// Howl (acoustic feedback) suppressor. A howl is a narrow, steady peak in the microphone
/// spectrum that holds or grows. First hit: the voice is ducked by 10 dB (released over ~3 s;
/// a false alarm costs a short dip). The same frequency again within 10 s: a narrow notch
/// (-15 dB, Q 20) stays there until the song ends (at most 6).
#[derive(Clone)]
pub struct Howl {
    re: Vec<f32>,
    im: Vec<f32>,
    win: Vec<f32>,
    mag: Vec<f32>,
    cand_bin: usize,
    cand_frames: u32,
    cand_level: f32,
    /// Range of the interpolated peak frequency over the candidate's frames.
    cand_hz: (f32, f32),
    last_hit: Option<(usize, u64)>,
    frame: u64,
    pub(crate) notches: Vec<(f32, Biquad)>,
    pub duck_db: f32,
    pub hits: u32,
    rate: f32,
}

const HOWL_N: usize = 1024;
/// Largest spread of a howl's frequency over its half second (fraction of the frequency, #767).
const HOWL_STEADY: f32 = 0.003;

impl Howl {
    /// `rate`: sample rate of the analysed signal (the 12 kHz pitch decimation).
    pub fn new(rate: f32) -> Self {
        Self {
            re: vec![0.0; HOWL_N],
            im: vec![0.0; HOWL_N],
            win: (0..HOWL_N).map(|i| 0.5 - 0.5 * (std::f32::consts::TAU * i as f32 / HOWL_N as f32).cos()).collect(),
            mag: vec![0.0; HOWL_N / 2],
            cand_bin: 0,
            cand_frames: 0,
            cand_level: 0.0,
            cand_hz: (0.0, 0.0),
            last_hit: None,
            frame: 0,
            notches: Vec::with_capacity(6),
            duck_db: 0.0,
            hits: 0,
            rate,
        }
    }

    /// Analyse the last `HOWL_N` samples of the ring `buf` ending before `end` (every ~21 ms).
    pub fn analyse(&mut self, buf: &[f32], end: usize, frame_s: f32) {
        self.frame += 1;
        let len = buf.len();
        for i in 0..HOWL_N {
            self.re[i] = buf[(end + len - HOWL_N + i) % len] * self.win[i];
            self.im[i] = 0.0;
        }
        fft(&mut self.re, &mut self.im);
        let bin_hz = self.rate / HOWL_N as f32;
        let (k0, k1) = ((200.0 / bin_hz) as usize, ((5500.0 / bin_hz) as usize).min(HOWL_N / 2 - 9));
        let mut total = 0.0;
        let (mut kp, mut mp) = (0, 0.0);
        for k in k0..k1 {
            let m = self.re[k] * self.re[k] + self.im[k] * self.im[k];
            self.mag[k] = m;
            total += m;
            if m > mp {
                (kp, mp) = (k, m);
            }
        }
        if mp <= 0.0 {
            // digital silence: no peak at all (and no neighbours to interpolate with)
            self.cand_frames = 0;
            self.cand_level = -200.0;
            return;
        }
        // energy in a narrow band (about +-3 %) around the peak against the whole band
        let half = ((kp as f32 * 0.03) as usize).max(2);
        let band: f32 = self.mag[kp.saturating_sub(half).max(k0)..(kp + half + 1).min(k1)].iter().sum();
        let level = 10.0 * (band + 1e-12).log10();
        let peak_hz = kp as f32 * bin_hz;
        let howl_like = band > 0.6 * total && peak_hz >= 300.0 && level > -10.0;
        let near = |b: usize| (b as f32 - kp as f32).abs() <= (kp as f32 * 0.04).max(1.0);
        // frequency of the peak between the bins (parabola through the log magnitudes)
        let pf = {
            let l = |k: usize| (self.mag[k] + 1e-20).ln();
            let (a, b, c) = (l(kp - 1), l(kp), l(kp + 1));
            let den = a - 2.0 * b + c;
            (kp as f32 + if den.abs() > 1e-9 { (0.5 * (a - c) / den).clamp(-1.0, 1.0) } else { 0.0 }) * bin_hz
        };
        if howl_like && near(self.cand_bin) && level >= self.cand_level - 6.0 {
            self.cand_frames += 1;
            self.cand_hz = (self.cand_hz.0.min(pf), self.cand_hz.1.max(pf));
            // feedback holds its frequency to a fraction of a percent; a voice, even a held pure
            // vowel (soprano), wanders more: it is not a howl, count again from here
            if self.cand_hz.1 - self.cand_hz.0 > HOWL_STEADY * pf {
                self.cand_frames = 1;
                self.cand_hz = (pf, pf);
            }
        } else if howl_like {
            self.cand_bin = kp;
            self.cand_frames = 1;
            self.cand_hz = (pf, pf);
        } else {
            self.cand_frames = 0;
        }
        self.cand_level = if howl_like { level } else { -200.0 };
        // half a second steady
        if self.cand_frames as f32 * frame_s >= 0.5 {
            self.cand_frames = 0;
            self.hits += 1;
            self.duck_db = -10.0;
            let again = self.last_hit.is_some_and(|(b, f)| (b as f32 - kp as f32).abs() <= (kp as f32 * 0.04).max(2.0) && (self.frame - f) as f32 * frame_s < 10.0);
            if again && self.notches.len() < 6 && !self.notches.iter().any(|(f, _)| (f / (kp as f32 * bin_hz) - 1.0).abs() < 0.02) {
                let f = kp as f32 * bin_hz;
                self.notches.push((f, Biquad::new(Kind::Peak, f, 20.0, -15.0)));
            }
            self.last_hit = Some((kp, self.frame));
        }
    }

    /// Per output sample: duck release and notches.
    #[inline]
    pub fn run(&mut self, x: f32) -> f32 {
        let mut v = x;
        for (_, n) in self.notches.iter_mut() {
            v = n.run(v);
        }
        if self.duck_db < 0.0 {
            self.duck_db = (self.duck_db + 10.0 / (3.0 * SR)).min(0.0);
            v *= undb(self.duck_db);
        }
        v
    }
}

/// In-place iterative radix-2 FFT (n a power of two).
fn fft(re: &mut [f32], im: &mut [f32]) {
    let n = re.len();
    let mut j = 0;
    for i in 1..n {
        let mut bit = n >> 1;
        while j & bit != 0 {
            j ^= bit;
            bit >>= 1;
        }
        j |= bit;
        if i < j {
            re.swap(i, j);
            im.swap(i, j);
        }
    }
    let mut len = 2;
    while len <= n {
        let ang = -std::f32::consts::TAU / len as f32;
        let (ws, wc) = ang.sin_cos();
        for start in (0..n).step_by(len) {
            let (mut cr, mut ci) = (1.0f32, 0.0f32);
            for k in 0..len / 2 {
                let (a, b) = (start + k, start + k + len / 2);
                let tr = re[b] * cr - im[b] * ci;
                let ti = re[b] * ci + im[b] * cr;
                re[b] = re[a] - tr;
                im[b] = im[a] - ti;
                re[a] += tr;
                im[a] += ti;
                let nc = cr * wc - ci * ws;
                ci = cr * ws + ci * wc;
                cr = nc;
            }
        }
        len <<= 1;
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_preset_is_finite_and_bounded() {
        for p in 1..PRESETS.len() {
            let mut s = Studio::new(p).unwrap();
            let mut peak = 0f32;
            for i in 0..48_000 {
                let x = 0.1 * (std::f32::consts::TAU * 220.0 * i as f32 / SR).sin() + 0.02 * (std::f32::consts::TAU * 3100.0 * i as f32 / SR).sin();
                let (l, r) = s.run(x);
                assert!(l.is_finite() && r.is_finite(), "preset {p}");
                peak = peak.max(l.abs()).max(r.abs());
            }
            assert!(peak > 0.01 && peak < 4.0, "preset {p} peak {peak}");
        }
    }

    #[test]
    fn a_steady_howl_is_ducked_and_notched_but_a_sung_vowel_is_not() {
        let rate = 12_000.0;
        let mut buf = vec![0.0f32; 1024];
        let run = |sig: &dyn Fn(usize) -> f32, h: &mut Howl, buf: &mut Vec<f32>| {
            let mut n = 0usize;
            for frame in 0..200 {
                for _ in 0..256 {
                    buf[n % 1024] = sig(n);
                    n += 1;
                }
                let _ = frame;
                h.analyse(buf, n % 1024, 256.0 / rate);
            }
        };
        // a pure 1.2 kHz tone (feedback) for ~4 s
        let mut h = Howl::new(rate);
        run(&|n| 0.3 * (std::f32::consts::TAU * 1200.0 * n as f32 / rate).sin(), &mut h, &mut buf);
        assert!(h.hits >= 2 && h.notches.len() == 1, "hits {} notches {}", h.hits, h.notches.len());
        assert!((h.notches[0].0 - 1200.0).abs() < 20.0);
        // a sung vowel: 220 Hz with ten harmonics and vibrato
        let mut v = Howl::new(rate);
        run(
            &|n| {
                let t = n as f32 / rate;
                let f = 220.0 * (1.0 + 0.01 * (std::f32::consts::TAU * 5.5 * t).sin());
                (1..=10).map(|k| 0.3 / k as f32 * (std::f32::consts::TAU * f * k as f32 * t).sin()).sum()
            },
            &mut v,
            &mut buf,
        );
        assert_eq!((v.hits, v.notches.len()), (0, 0));
    }

    /// Female voices (#767): a high sustained pure vowel (strong fundamental, harmonics 25-40 dB
    /// down) with the small, slow wander of a held note, with and without vibrato, is no howl;
    /// a perfectly steady tone at the same pitch still is.
    #[test]
    fn a_high_sustained_female_vowel_is_no_howl_but_a_steady_tone_at_that_pitch_is() {
        let rate = 12_000.0;
        let tau = std::f32::consts::TAU;
        let run = |sig: &dyn Fn(f32) -> f32| {
            let mut h = Howl::new(rate);
            let mut buf = vec![0.0f32; 1024];
            let mut n = 0usize;
            for _ in 0..(6.0 * rate / 256.0) as usize {
                for _ in 0..256 {
                    buf[n % 1024] = sig(n as f32 / rate);
                    n += 1;
                }
                h.analyse(&buf, n % 1024, 256.0 / rate);
            }
            h.hits
        };
        for f0 in [698.0f32, 880.0, 1047.0, 1175.0] {
            for (vib_hz, vib_depth) in [(0.0f32, 0.0f32), (5.5, 0.006), (6.0, 0.012)] {
                // the held note wanders by about 1 % over a second (drift and jitter); the phase is
                // the integral of the frequency f0 * (1 + a sin(2 pi g t) ...)
                let hits = run(&|t| {
                    let integral = |depth: f32, hz: f32, ph: f32| depth * ((tau * hz * 0.0 + ph).cos() - (tau * hz * t + ph).cos()) / (tau * hz);
                    let mut phase = t + integral(0.006, 0.7, 0.0) + integral(0.002, 3.1, 1.0);
                    if vib_hz > 0.0 {
                        phase += integral(vib_depth, vib_hz, 0.0);
                    }
                    let th = tau * f0 * phase;
                    0.3 * th.sin() + 0.02 * (2.0 * th).sin() + 0.008 * (3.0 * th).sin()
                });
                assert_eq!(hits, 0, "{f0} Hz, vibrato {vib_hz} Hz x {vib_depth}");
            }
            let steady = run(&|t| 0.3 * (tau * f0 * t).sin());
            assert!(steady >= 2, "{f0} Hz steady tone is a howl, hits {steady}");
        }
    }

    #[test]
    fn digital_silence_is_no_howl_and_no_panic() {
        let mut h = Howl::new(12_000.0);
        let buf = vec![0.0f32; 1024];
        for _ in 0..100 {
            h.analyse(&buf, 0, 256.0 / 12_000.0);
        }
        assert_eq!((h.hits, h.notches.len()), (0, 0));
    }

    fn noise(n: usize, seed: u32) -> Vec<f32> {
        let mut x = seed;
        (0..n)
            .map(|_| {
                x = x.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
                (x >> 8) as f32 / (1u32 << 24) as f32 * 2.0 - 1.0
            })
            .collect()
    }

    #[test]
    fn band_profile_finds_the_band_a_stem_is_loud_in() {
        let tone = |hz: f32| (0..48_000 * 6).map(|i| 0.3 * (std::f32::consts::TAU * hz * i as f32 / SR).sin()).collect::<Vec<_>>();
        let top = |hz: f32| {
            let p = band_profile(&tone(hz), 1).unwrap();
            p.iter().position(|v| *v == p.iter().cloned().fold(f32::MIN, f32::max)).unwrap()
        };
        assert_eq!((top(250.0), top(1000.0), top(2500.0)), (0, 3, 5));
        let mean: f32 = band_profile(&tone(630.0), 1).unwrap().iter().sum::<f32>() / 6.0;
        assert!(mean.abs() < 1e-3, "centred");
        assert!(band_profile(&vec![0.0; 48_000 * 6], 1).is_none(), "silence");
        assert!(band_profile(&tone(1000.0)[..20_000], 1).is_none(), "too short");
    }

    #[test]
    fn the_match_eq_pulls_a_voice_towards_the_stem_profile_of_each_song() {
        // white noise (flat profile) as the voice; the stems ask for a dark and a bright voice
        let voice: Vec<f32> = noise(48_000 * 12, 7).iter().map(|v| 0.2 * v).collect();
        let dark = [4.0, 3.0, 1.0, -1.0, -3.0, -4.0];
        let bright = dark.map(|v| -v);
        let run = |target: Option<[f32; 6]>| {
            let mut st = Studio::new(3).unwrap();
            st.set_match_target(target);
            let out: Vec<f32> = voice.iter().map(|v| st.run(*v).0).collect();
            band_profile(&out[48_000 * 6..], 1).unwrap()
        };
        let err = |p: [f32; 6], t: [f32; 6]| p.iter().zip(t).map(|(a, b)| (a - b).abs()).sum::<f32>() / 6.0;
        let fixed = run(None);
        let (d, b) = (run(Some(dark)), run(Some(bright)));
        assert!(err(d, dark) < err(fixed, dark), "dark: {d:?} vs fixed {fixed:?}");
        assert!(err(b, bright) < err(fixed, bright), "bright: {b:?} vs fixed {fixed:?}");
        assert!(d[0] - d[5] > b[0] - b[5] + 4.0, "the two songs give different voices");
    }
}
