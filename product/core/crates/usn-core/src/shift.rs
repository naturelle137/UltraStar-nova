// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Key change of a song (#862): the song audio is shifted by whole semitones at constant tempo
//! before the song starts. Own code, no library: a phase vocoder (Hann window, 2048 samples,
//! hop 512, Laroche-Dolson identity phase locking) stretches the signal by the pitch ratio, then a
//! resampler reads it back at that ratio, so the result has the length of the input and every
//! sample position keeps its song time. The shifted audio sits in memory like the original: the
//! output callback reads it unchanged, so it needs no shifter, no extra latency and no latency
//! compensation, and key 0 does not pass through here at all (the original samples are played).

use crate::wav::{Mix, Pcm};
use std::f32::consts::TAU;
use std::sync::Arc;

/// Largest key change in semitones either way.
pub const MAX_KEY: i8 = 6;

const N: usize = 2048;
const HOP: usize = 512;
const BINS: usize = N / 2 + 1;

/// Frequency ratio of a key change of `semitones`.
pub fn ratio(semitones: i8) -> f64 {
    2f64.powf(f64::from(semitones) / 12.0)
}

struct Fft {
    cos: Vec<f32>,
    sin: Vec<f32>,
    rev: Vec<usize>,
}

impl Fft {
    fn new() -> Self {
        let bits = N.trailing_zeros();
        Self {
            cos: (0..N / 2).map(|i| (TAU as f64 * i as f64 / N as f64).cos() as f32).collect(),
            sin: (0..N / 2).map(|i| (-(TAU as f64) * i as f64 / N as f64).sin() as f32).collect(),
            rev: (0..N).map(|i| i.reverse_bits() >> (usize::BITS - bits)).collect(),
        }
    }

    /// In-place forward transform.
    fn run(&self, re: &mut [f32], im: &mut [f32]) {
        for i in 0..N {
            let j = self.rev[i];
            if i < j {
                re.swap(i, j);
                im.swap(i, j);
            }
        }
        let mut len = 2;
        while len <= N {
            let step = N / len;
            for start in (0..N).step_by(len) {
                for k in 0..len / 2 {
                    let (c, s) = (self.cos[k * step], self.sin[k * step]);
                    let (a, b) = (start + k, start + k + len / 2);
                    let tr = re[b] * c - im[b] * s;
                    let ti = re[b] * s + im[b] * c;
                    re[b] = re[a] - tr;
                    im[b] = im[a] - ti;
                    re[a] += tr;
                    im[a] += ti;
                }
            }
            len <<= 1;
        }
    }
}

fn wrap(x: f32) -> f32 {
    x - TAU * (x / TAU).round()
}

/// One channel shifted by `ratio` (> 0); the result has the length of `x`.
fn shift_channel(x: &[f32], ratio: f64) -> Vec<f32> {
    let len = x.len();
    if len == 0 || (ratio - 1.0).abs() < 1e-9 {
        return x.to_vec();
    }
    let fft = Fft::new();
    let window: Vec<f32> = (0..N).map(|i| 0.5 - 0.5 * (TAU * i as f32 / N as f32).cos()).collect();
    let frames = len.div_ceil(HOP) + 1;
    let out_len = (len as f64 * ratio).ceil() as usize + N;
    // `PAD` shifts the buffer so that a frame centred at 0 still fits
    const PAD: usize = N / 2;
    let mut stretched = vec![0.0f32; out_len + N];
    let mut wsum = vec![0.0f32; out_len + N];
    let (mut re, mut im) = (vec![0.0f32; N], vec![0.0f32; N]);
    let (mut prev_phase, mut synth_phase) = (vec![0.0f32; BINS], vec![0.0f32; BINS]);
    let (mut mag, mut phase) = (vec![0.0f32; BINS], vec![0.0f32; BINS]);
    let mut peaks: Vec<usize> = Vec::new();
    let mut last_pos = 0usize;
    // bins above this carry nothing the shifted result may keep (they would fold back when read faster)
    let cutoff = if ratio > 1.0 { ((BINS - 1) as f64 / ratio) as usize } else { BINS - 1 };
    for m in 0..frames {
        let centre = (m * HOP) as isize;
        for i in 0..N {
            let at = centre + i as isize - PAD as isize;
            re[i] = if at >= 0 && (at as usize) < len { x[at as usize] * window[i] } else { 0.0 };
            im[i] = 0.0;
        }
        fft.run(&mut re, &mut im);
        for k in 0..BINS {
            mag[k] = (re[k] * re[k] + im[k] * im[k]).sqrt();
            phase[k] = im[k].atan2(re[k]);
        }
        let pos = (m as f64 * HOP as f64 * ratio).round() as usize;
        let hs = (pos - last_pos) as f32;
        if m == 0 {
            synth_phase.copy_from_slice(&phase);
        } else {
            peaks.clear();
            for k in 0..BINS {
                let lo = k.saturating_sub(2);
                let hi = (k + 2).min(BINS - 1);
                if mag[k] > 0.0 && (lo..=hi).all(|j| mag[j] <= mag[k]) && peaks.last().is_none_or(|&p| k - p > 2) {
                    peaks.push(k);
                }
            }
            for &p in &peaks {
                let w = TAU * p as f32 / N as f32;
                let d = wrap(phase[p] - prev_phase[p] - w * HOP as f32);
                synth_phase[p] = wrap(synth_phase[p] + (w + d / HOP as f32) * hs);
            }
            // every other bin keeps its phase relation to the peak of its region
            let mut at = 0;
            for k in 0..BINS {
                while at + 1 < peaks.len() && k.abs_diff(peaks[at + 1]) < k.abs_diff(peaks[at]) {
                    at += 1;
                }
                if let Some(&p) = peaks.get(at) {
                    if k != p {
                        synth_phase[k] = wrap(synth_phase[p] + phase[k] - phase[p]);
                    }
                }
            }
        }
        prev_phase.copy_from_slice(&phase);
        for k in 0..BINS {
            let m = if k <= cutoff { mag[k] } else { 0.0 };
            re[k] = m * synth_phase[k].cos();
            im[k] = -(m * synth_phase[k].sin()); // conjugate: the forward transform inverts it
            if k > 0 && k < N / 2 {
                re[N - k] = re[k];
                im[N - k] = -im[k];
            }
        }
        fft.run(&mut re, &mut im);
        for i in 0..N {
            let at = pos + i;
            if at >= stretched.len() {
                break;
            }
            // real part of conj(forward(conj(X))) / N is the inverse transform
            stretched[at] += re[i] / N as f32 * window[i];
            wsum[at] += window[i] * window[i];
        }
        last_pos = pos;
    }
    for (s, w) in stretched.iter_mut().zip(&wsum) {
        if *w > 1e-3 {
            *s /= w;
        }
    }
    // read back at `ratio`: song time t of the input is at PAD + t * ratio in `stretched`
    let at = |i: isize| -> f32 {
        if i < 0 { 0.0 } else { stretched.get(i as usize).copied().unwrap_or(0.0) }
    };
    (0..len)
        .map(|n| {
            let p = PAD as f64 + n as f64 * ratio;
            let (i, f) = (p.floor() as isize, (p - p.floor()) as f32);
            // Catmull-Rom between the two nearest samples
            let (a, b, c, d) = (at(i - 1), at(i), at(i + 1), at(i + 2));
            b + 0.5 * f * (c - a + f * (2.0 * a - 5.0 * b + 4.0 * c - d + f * (3.0 * (b - c) + d - a)))
        })
        .collect()
}

/// `pcm` shifted by `semitones` (channels in parallel); the same length, rate and channels.
pub fn shift_pcm(pcm: &Pcm, semitones: i8) -> Pcm {
    if semitones == 0 || pcm.channels == 0 {
        return pcm.clone();
    }
    let r = ratio(semitones);
    let split: Vec<Vec<f32>> = (0..pcm.channels).map(|c| pcm.samples.iter().skip(c).step_by(pcm.channels).copied().collect()).collect();
    let shifted: Vec<Vec<f32>> = std::thread::scope(|s| {
        let jobs: Vec<_> = split.iter().map(|ch| s.spawn(move || shift_channel(ch, r))).collect();
        jobs.into_iter().zip(&split).map(|(j, ch)| j.join().unwrap_or_else(|_| ch.clone())).collect()
    });
    let mut samples = vec![0.0f32; pcm.samples.len()];
    for (c, ch) in shifted.iter().enumerate() {
        for (n, v) in ch.iter().enumerate() {
            samples[n * pcm.channels + c] = if v.is_finite() { v.clamp(-1.0, 1.0) } else { 0.0 };
        }
    }
    Pcm { rate: pcm.rate, channels: pcm.channels, samples }
}

/// The song audio in another key: the instrumental and the vocals stem each shifted when there are
/// both, else the mix. Key 0 returns the mix itself.
pub fn shift_mix(mix: &Mix, semitones: i8) -> Mix {
    let semitones = semitones.clamp(-MAX_KEY, MAX_KEY);
    if semitones == 0 {
        return mix.clone();
    }
    let (base, vocals) = std::thread::scope(|s| {
        let v = mix.vocals.as_ref().map(|v| s.spawn(move || Arc::new(shift_pcm(v, semitones))));
        let b = Arc::new(shift_pcm(&mix.base, semitones));
        (b, v.and_then(|j| j.join().ok()))
    });
    Mix { base, vocals: vocals.or_else(|| mix.vocals.clone()), vocals_gain: mix.vocals_gain }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sine(hz: f32, seconds: f32, rate: u32) -> Vec<f32> {
        (0..(seconds * rate as f32) as usize).map(|i| 0.5 * (TAU * hz * i as f32 / rate as f32).sin()).collect()
    }

    /// Frequency by upward zero crossings in `from..to` (samples).
    fn freq(x: &[f32], rate: u32, from: usize, to: usize) -> f32 {
        let cross: Vec<usize> = (from + 1..to).filter(|&i| x[i - 1] < 0.0 && x[i] >= 0.0).collect();
        let (a, b) = (cross[0], *cross.last().unwrap());
        (cross.len() - 1) as f32 * rate as f32 / (b - a) as f32
    }

    #[test]
    fn a_sine_moves_by_the_semitones_and_keeps_its_length_and_level() {
        let x = sine(440.0, 2.0, 48_000);
        for st in [-6i8, -3, -1, 1, 3, 6] {
            let y = shift_channel(&x, ratio(st));
            assert_eq!(y.len(), x.len());
            let want = 440.0 * ratio(st) as f32;
            let got = freq(&y, 48_000, 20_000, 80_000);
            assert!((got / want - 1.0).abs() < 0.01, "{st}: {got} vs {want}");
            let rms = |v: &[f32]| (v[20_000..80_000].iter().map(|s| s * s).sum::<f32>() / 60_000.0).sqrt();
            assert!((rms(&y) / rms(&x) - 1.0).abs() < 0.15, "{st}: level {} vs {}", rms(&y), rms(&x));
        }
    }

    #[test]
    fn an_impulse_keeps_its_song_time() {
        // a click at 1.0 s stays at 1.0 s: the shifted audio needs no latency compensation
        let mut x = vec![0.0f32; 96_000];
        for i in 0..64 {
            x[48_000 + i] = (1.0 - i as f32 / 64.0) * if i % 2 == 0 { 1.0 } else { -0.5 };
        }
        for st in [-6i8, 4] {
            let y = shift_channel(&x, ratio(st));
            let peak = y.iter().enumerate().max_by(|a, b| a.1.abs().total_cmp(&b.1.abs())).unwrap().0;
            assert!(peak.abs_diff(48_000) < 600, "{st}: click at {peak}");
        }
    }

    #[test]
    fn key_zero_and_silence_and_short_input_are_safe() {
        let pcm = Pcm { rate: 48_000, channels: 2, samples: sine(300.0, 0.5, 48_000).iter().flat_map(|s| [*s, -*s]).collect() };
        assert_eq!(shift_pcm(&pcm, 0), pcm);
        let mix = Mix { base: Arc::new(pcm.clone()), vocals: None, vocals_gain: 0.3 };
        assert!(Arc::ptr_eq(&shift_mix(&mix, 0).base, &mix.base), "key 0 plays the original samples");
        let moved = shift_mix(&mix, 2);
        assert_eq!((moved.base.samples.len(), moved.base.channels, moved.vocals_gain), (pcm.samples.len(), 2, 0.3));
        assert!(moved.base.samples.iter().all(|s| s.is_finite() && s.abs() <= 1.0));
        let silent = Pcm { rate: 48_000, channels: 1, samples: vec![0.0; 10_000] };
        assert!(shift_pcm(&silent, -5).samples.iter().all(|s| *s == 0.0));
        for n in [0usize, 1, 100, 2047, 2049] {
            let short = Pcm { rate: 48_000, channels: 1, samples: vec![0.2; n] };
            assert_eq!(shift_pcm(&short, 3).samples.len(), n);
        }
    }

    #[test]
    fn both_stems_are_shifted_when_present() {
        let inst = Arc::new(Pcm { rate: 48_000, channels: 1, samples: sine(220.0, 1.0, 48_000) });
        let voc = Arc::new(Pcm { rate: 48_000, channels: 1, samples: sine(440.0, 1.0, 48_000) });
        let m = shift_mix(&Mix { base: inst, vocals: Some(voc), vocals_gain: 1.0 }, 12.min(MAX_KEY));
        let (a, b) = (freq(&m.base.samples, 48_000, 8_000, 40_000), freq(&m.vocals.unwrap().samples, 48_000, 8_000, 40_000));
        assert!((a / (220.0 * ratio(6) as f32) - 1.0).abs() < 0.01 && (b / (440.0 * ratio(6) as f32) - 1.0).abs() < 0.01, "{a} {b}");
    }
}
