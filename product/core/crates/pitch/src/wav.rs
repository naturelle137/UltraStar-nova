// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Minimal RIFF/WAVE reader: PCM 8/16/24/32 bit and IEEE float 32/64 bit, any channel count
//! (mixed down to mono). Malformed input returns `Err`, never panics.

pub struct Wav {
    pub sample_rate: u32,
    /// Mono, full scale +-1.0.
    pub samples: Vec<f32>,
}

fn u16le(b: &[u8], i: usize) -> u16 {
    u16::from_le_bytes([b[i], b[i + 1]])
}

fn u32le(b: &[u8], i: usize) -> u32 {
    u32::from_le_bytes([b[i], b[i + 1], b[i + 2], b[i + 3]])
}

pub fn parse(b: &[u8]) -> Result<Wav, String> {
    if b.len() < 12 || &b[0..4] != b"RIFF" || &b[8..12] != b"WAVE" {
        return Err("not a RIFF/WAVE file".into());
    }
    let mut fmt: Option<(u16, u16, u32, u16)> = None; // tag, channels, rate, bits
    let mut data: Option<&[u8]> = None;
    let mut i = 12;
    while i + 8 <= b.len() {
        let size = u32le(b, i + 4) as usize;
        let body = i + 8;
        let end = body.saturating_add(size).min(b.len()); // a truncated last chunk is read as far as it goes
        match &b[i..i + 4] {
            b"fmt " => {
                if end - body < 16 {
                    return Err("fmt chunk too short".into());
                }
                let mut tag = u16le(b, body);
                if tag == 0xFFFE {
                    if end - body < 26 {
                        return Err("extensible fmt chunk too short".into());
                    }
                    tag = u16le(b, body + 24);
                }
                fmt = Some((tag, u16le(b, body + 2), u32le(b, body + 4), u16le(b, body + 14)));
            }
            b"data" => {
                data = Some(&b[body..end]);
                break;
            }
            _ => {}
        }
        i = body.saturating_add(size).saturating_add(size & 1);
    }
    let (tag, channels, sample_rate, bits) = fmt.ok_or("no fmt chunk")?;
    let data = data.ok_or("no data chunk")?;
    if channels == 0 {
        return Err("zero channels".into());
    }
    let bytes = match (tag, bits) {
        (1, 8) => 1,
        (1, 16) => 2,
        (1, 24) => 3,
        (1, 32) | (3, 32) => 4,
        (3, 64) => 8,
        _ => return Err(format!("unsupported format tag {tag} with {bits} bits")),
    };
    let one = |s: &[u8]| -> f64 {
        match (tag, bytes) {
            (1, 1) => (f64::from(s[0]) - 128.0) / 128.0,
            (1, 2) => f64::from(i16::from_le_bytes([s[0], s[1]])) / 32768.0,
            (1, 3) => f64::from(i32::from_le_bytes([0, s[0], s[1], s[2]]) >> 8) / 8_388_608.0,
            (1, _) => f64::from(i32::from_le_bytes([s[0], s[1], s[2], s[3]])) / 2_147_483_648.0,
            (_, 4) => f64::from(f32::from_le_bytes([s[0], s[1], s[2], s[3]])),
            _ => f64::from_le_bytes([s[0], s[1], s[2], s[3], s[4], s[5], s[6], s[7]]),
        }
    };
    let ch = usize::from(channels);
    let samples = data
        .chunks_exact(bytes * ch)
        .map(|frame| {
            let sum: f64 = frame.chunks_exact(bytes).map(one).sum();
            let m = sum / ch as f64;
            if m.is_finite() { m as f32 } else { 0.0 }
        })
        .collect();
    Ok(Wav { sample_rate, samples })
}

/// 16-bit mono PCM WAV bytes (used by tests).
pub fn write_pcm16(samples: &[f32], sample_rate: u32) -> Vec<u8> {
    let n = samples.len() * 2;
    let mut o = Vec::with_capacity(44 + n);
    o.extend_from_slice(b"RIFF");
    o.extend_from_slice(&(36 + n as u32).to_le_bytes());
    o.extend_from_slice(b"WAVEfmt ");
    o.extend_from_slice(&16u32.to_le_bytes());
    o.extend_from_slice(&1u16.to_le_bytes());
    o.extend_from_slice(&1u16.to_le_bytes());
    o.extend_from_slice(&sample_rate.to_le_bytes());
    o.extend_from_slice(&(sample_rate * 2).to_le_bytes());
    o.extend_from_slice(&2u16.to_le_bytes());
    o.extend_from_slice(&16u16.to_le_bytes());
    o.extend_from_slice(b"data");
    o.extend_from_slice(&(n as u32).to_le_bytes());
    for s in samples {
        o.extend_from_slice(&((s.clamp(-1.0, 1.0) * 32767.0).round() as i16).to_le_bytes());
    }
    o
}
