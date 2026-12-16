// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Audio in memory, decoded before playback starts so the output callback never touches the
//! disk (DR-AP03). Song files are read by [`crate::decode`]; [`Pcm::parse`] reads the 16-bit PCM
//! WAV of the injected microphone, other formats are a catalogued error there, not a misread.

use std::sync::Arc;

/// Decoded audio (channels kept; the callback maps them to the device channels).
#[derive(Debug, Clone, PartialEq)]
pub struct Pcm {
    pub rate: u32,
    pub channels: usize,
    /// Interleaved samples in [-1, 1).
    pub samples: Vec<f32>,
}

fn u16le(b: &[u8], i: usize) -> Option<u16> {
    Some(u16::from_le_bytes(b.get(i..i + 2)?.try_into().ok()?))
}

fn u32le(b: &[u8], i: usize) -> Option<u32> {
    Some(u32::from_le_bytes(b.get(i..i + 4)?.try_into().ok()?))
}

impl Pcm {
    pub fn parse(b: &[u8]) -> Result<Pcm, &'static str> {
        if b.get(0..4) != Some(b"RIFF") || b.get(8..12) != Some(b"WAVE") {
            return Err("audio-not-wav");
        }
        let (mut i, mut fmt, mut data) = (12usize, None, None);
        while i + 8 <= b.len() {
            let size = u32le(b, i + 4).ok_or("audio-truncated")? as usize;
            let body = i + 8;
            let end = body.checked_add(size).ok_or("audio-truncated")?.min(b.len());
            match b.get(i..i + 4) {
                Some(b"fmt ") => fmt = Some((body, end)),
                Some(b"data") => data = Some((body, end)),
                _ => {}
            }
            i = end + (size & 1);
        }
        let (f, d) = (fmt.ok_or("audio-truncated")?, data.ok_or("audio-truncated")?);
        let (tag, ch, rate, bits) = (u16le(b, f.0), u16le(b, f.0 + 2), u32le(b, f.0 + 4), u16le(b, f.0 + 14));
        let (Some(1), Some(ch @ 1..=2), Some(rate), Some(16)) = (tag, ch, rate, bits) else {
            return Err("audio-format-unsupported");
        };
        let samples = b[d.0..d.1].chunks_exact(2).map(|c| f32::from(i16::from_le_bytes([c[0], c[1]])) / 32768.0).collect();
        Ok(Pcm { rate, channels: usize::from(ch), samples })
    }

    pub fn frames(&self) -> u64 {
        (self.samples.len() / self.channels) as u64
    }

    /// Fill interleaved `out_channels` output starting at source frame `pos`; silence past the end.
    /// No allocation, no I/O: safe in the output callback.
    pub fn fill(&self, pos: u64, out: &mut [f32], out_channels: usize) {
        let oc = out_channels.max(1);
        for (n, frame) in out.chunks_mut(oc).enumerate() {
            let at = (pos + n as u64) as usize;
            for (c, s) in frame.iter_mut().enumerate() {
                let src = c.min(self.channels - 1);
                *s = self.samples.get(at * self.channels + src).copied().unwrap_or(0.0);
            }
        }
    }
}

/// What the output plays: the song audio, or its instrumental stem plus the vocals stem at a
/// level (PFS-44). Cloning shares the samples.
#[derive(Debug, Clone)]
pub struct Mix {
    pub base: Arc<Pcm>,
    pub vocals: Option<Arc<Pcm>>,
    /// Gain of the vocals stem, 0..=1.
    pub vocals_gain: f32,
}

impl Mix {
    /// As [`Pcm::fill`], with the vocals added. No allocation, no I/O: safe in the output callback.
    pub fn fill(&self, pos: u64, out: &mut [f32], out_channels: usize) {
        self.base.fill(pos, out, out_channels);
        let Some(v) = &self.vocals else { return };
        let oc = out_channels.max(1);
        for (n, frame) in out.chunks_mut(oc).enumerate() {
            let at = (pos + n as u64) as usize;
            for (c, s) in frame.iter_mut().enumerate() {
                let src = c.min(v.channels - 1);
                *s += self.vocals_gain * v.samples.get(at * v.channels + src).copied().unwrap_or(0.0);
            }
        }
    }
}

impl Mix {
    /// Frames of the song touched ahead of the first callback ([`Mix::warm`]): 10 s.
    pub const WARM_FRAMES: u64 = 480_000;

    /// Make the first `frames` frames from `pos` resident and run the fill path once, before the
    /// output stream starts: a first callback that page-faults or runs cold code under host load
    /// misses its deadline (#671). Returns the sum of the touched samples (so the reads stay).
    pub fn warm(&self, pos: u64, frames: u64) -> f32 {
        const STEP: usize = 1024; // one 4 KiB page of f32
        let mut sum = 0.0f32;
        for pcm in std::iter::once(&self.base).chain(self.vocals.as_ref()) {
            let from = (pos as usize).saturating_mul(pcm.channels).min(pcm.samples.len());
            let to = from.saturating_add(frames as usize * pcm.channels).min(pcm.samples.len());
            sum += pcm.samples[from..to].iter().step_by(STEP).sum::<f32>();
            sum += pcm.samples[from..to].last().copied().unwrap_or(0.0);
        }
        let mut scratch = [0.0f32; 2048];
        self.fill(pos, &mut scratch, 2);
        std::hint::black_box(sum + scratch[0])
    }
}

impl From<Arc<Pcm>> for Mix {
    fn from(base: Arc<Pcm>) -> Self {
        Self { base, vocals: None, vocals_gain: 0.0 }
    }
}

/// The 44 header bytes of a 16-bit PCM WAV file holding `data_len` bytes of samples.
pub fn header(rate: u32, channels: u16, data_len: u32) -> [u8; 44] {
    let mut h = [0u8; 44];
    h[..4].copy_from_slice(b"RIFF");
    h[4..8].copy_from_slice(&(36 + data_len).to_le_bytes());
    h[8..16].copy_from_slice(b"WAVEfmt ");
    h[16..20].copy_from_slice(&16u32.to_le_bytes());
    h[20..22].copy_from_slice(&1u16.to_le_bytes());
    h[22..24].copy_from_slice(&channels.to_le_bytes());
    h[24..28].copy_from_slice(&rate.to_le_bytes());
    h[28..32].copy_from_slice(&(rate * u32::from(channels) * 2).to_le_bytes());
    h[32..34].copy_from_slice(&(channels * 2).to_le_bytes());
    h[34..36].copy_from_slice(&16u16.to_le_bytes());
    h[36..40].copy_from_slice(b"data");
    h[40..44].copy_from_slice(&data_len.to_le_bytes());
    h
}

/// 16-bit PCM WAV file bytes.
pub fn encode(rate: u32, channels: u16, samples: &[i16]) -> Vec<u8> {
    let mut v = header(rate, channels, (samples.len() * 2) as u32).to_vec();
    v.extend(samples.iter().flat_map(|s| s.to_le_bytes()));
    v
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn warm_reads_only_the_window_and_tolerates_the_end() {
        let pcm = Arc::new(Pcm { rate: 48_000, channels: 2, samples: vec![0.5; 4000] });
        let m = Mix { base: pcm.clone(), vocals: Some(pcm), vocals_gain: 0.5 };
        // window inside, straddling the end, and past the end: no panic, sample sum counted
        assert!(m.warm(0, 100) > 0.0);
        assert!(m.warm(1900, Mix::WARM_FRAMES) > 0.0);
        let _ = m.warm(10_000_000, 10);
    }

    #[test]
    fn mix_known_answers() {
        let pcm = |channels, samples: &[f32]| Arc::new(Pcm { rate: 48_000, channels, samples: samples.to_vec() });
        let inst = pcm(2, &[0.1, 0.2, 0.3, 0.4, 0.5, 0.6]);
        let voc = pcm(2, &[0.01, -0.02, 0.03, -0.04]); // shorter than the instrumental
        let play = |gain| {
            let m = Mix { base: inst.clone(), vocals: Some(voc.clone()), vocals_gain: gain };
            let mut out = [9.0f32; 8]; // one frame past the end: silence
            m.fill(0, &mut out, 2);
            out
        };
        let close = |a: [f32; 8], b: [f32; 8]| a.iter().zip(b).all(|(a, b)| (a - b).abs() < 1e-6);
        assert!(close(play(1.0), [0.11, 0.18, 0.33, 0.36, 0.5, 0.6, 0.0, 0.0]), "{:?}", play(1.0));
        assert!(close(play(0.5), [0.105, 0.19, 0.315, 0.38, 0.5, 0.6, 0.0, 0.0]));
        assert!(close(play(0.0), [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.0, 0.0]));
        // later position and a mono stem on a stereo output
        let m = Mix { base: inst, vocals: Some(pcm(1, &[0.0, 0.05])), vocals_gain: 1.0 };
        let mut out = [0.0f32; 2];
        m.fill(1, &mut out, 2);
        assert!((out[0] - 0.35).abs() < 1e-6 && (out[1] - 0.45).abs() < 1e-6, "{out:?}");
    }

    #[test]
    fn decodes_mono_and_fills_all_output_channels() {
        let p = Pcm::parse(&encode(48_000, 1, &[0, 16384, -32768])).unwrap();
        assert_eq!((p.rate, p.channels, p.frames()), (48_000, 1, 3));
        let mut out = [9.0f32; 8];
        p.fill(1, &mut out, 2);
        assert_eq!(out, [0.5, 0.5, -1.0, -1.0, 0.0, 0.0, 0.0, 0.0]);
    }

    #[test]
    fn stereo_is_kept() {
        let p = Pcm::parse(&encode(48_000, 2, &[1, 2, 3, 4])).unwrap();
        let mut out = [0.0f32; 4];
        p.fill(0, &mut out, 2);
        assert_eq!(out[0] * 32768.0, 1.0);
        assert_eq!(out[3] * 32768.0, 4.0);
    }

    #[test]
    fn bad_input_is_a_catalogued_error_never_a_panic() {
        assert_eq!(Pcm::parse(b"").unwrap_err(), "audio-not-wav");
        assert_eq!(Pcm::parse(b"RIFF\0\0\0\0WAVE").unwrap_err(), "audio-truncated");
        let mut f = encode(48_000, 1, &[0]);
        f[34] = 8; // 8 bits per sample
        assert_eq!(Pcm::parse(&f).unwrap_err(), "audio-format-unsupported");
        let good = encode(48_000, 1, &[1, 2, 3]);
        for n in 0..good.len() {
            let _ = Pcm::parse(&good[..n]);
        }
    }
}
