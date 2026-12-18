// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Speaker-bleed evaluation on real songs (ADR-0044):
//! `cargo run --release -p usn-core --example bleed_eval -- SONG.txt AUDIO [BLEED_DBFS]`.
//! The song is heard through a simulated room (delay, reflections, tail, soft clipping, clock
//! drift) at `BLEED_DBFS` RMS; the player is a synthetic voice on the chart's notes. Prints
//! points only, no title or lyrics.

use std::f64::consts::TAU;
use std::sync::Arc;
use usn_core::bleed::Judge;
use usn_core::capture::{LevelGate, Live};
use usn_core::song::Song;
use usn_core::wav::{Mix, Pcm};

const RATE: u32 = 48_000;
/// Level of the synthetic player at the microphone (RMS while singing).
const SINGER_DBFS: f64 = -14.0;

fn noise(state: &mut u64) -> f64 {
    *state ^= *state << 13;
    *state ^= *state >> 7;
    *state ^= *state << 17;
    (*state >> 11) as f64 / (1u64 << 52) as f64 - 1.0
}

/// The song as the microphone hears it, scaled to `dbfs` RMS.
fn room(song: &Pcm, dbfs: f64) -> Vec<f32> {
    let ch = song.channels.max(1);
    let driven: Vec<f64> = song
        .samples
        .chunks(ch)
        .map(|f| (f.iter().map(|&x| f64::from(x)).sum::<f64>() / ch as f64 * 1.5).tanh() / 1.5)
        .collect();
    let mut state = 0xDEAD_BEEF_u64;
    let mut taps: Vec<(f64, f64)> = vec![(0.0, 1.0), (0.0041, 0.5), (0.0093, -0.4), (0.017, 0.3), (0.029, -0.22)];
    taps.extend((0..120).map(|i| {
        let at = 0.035 + 0.265 * f64::from(i) / 120.0;
        (at, 0.07 * (-at * 9.0).exp() * noise(&mut state))
    }));
    let taps: Vec<(usize, f64)> = taps.iter().map(|&(t, a)| (((0.137 + t) * f64::from(RATE)) as usize, a)).collect();
    let mut out: Vec<f64> = (0..driven.len())
        .map(|i| {
            let i = (i as f64 * (1.0 + 80e-6)) as usize;
            taps.iter().map(|&(d, a)| a * i.checked_sub(d).and_then(|k| driven.get(k)).copied().unwrap_or(0.0)).sum()
        })
        .collect();
    let rms = (out.iter().map(|x| x * x).sum::<f64>() / out.len().max(1) as f64).sqrt();
    let gain = 10f64.powf(dbfs / 20.0) / rms.max(1e-9);
    out.iter_mut().for_each(|x| *x *= gain);
    out.into_iter().map(|x| x as f32).collect()
}

fn singer(song: &Song, len: usize) -> Vec<f32> {
    let mut out = vec![0.0f32; len];
    let amp = 10f64.powf(SINGER_DBFS / 20.0) * std::f64::consts::SQRT_2 / 1.2;
    let mut phase = 0.0;
    for (start, end, pitch) in song.note_targets() {
        let (a, b) = ((start * f64::from(RATE)) as usize, ((end * f64::from(RATE)) as usize).min(len));
        for (i, o) in out.iter_mut().enumerate().take(b).skip(a) {
            let t = (i - a) as f64 / f64::from(RATE);
            let semi = pitch.rem_euclid(12.0) + 0.18 * (TAU * 4.7 * t).sin();
            phase += TAU * 261.625_565 * 2f64.powf(semi / 12.0) / f64::from(RATE);
            let env = (t / 0.02).min(1.0).min((b - i) as f64 / (0.02 * f64::from(RATE)));
            let tone: f64 = (1..=6).map(|h| (phase * f64::from(h)).sin() / f64::from(h).powf(1.6)).sum();
            *o = (amp * env * tone) as f32;
        }
    }
    out
}

fn points(song: &Song, mix: Option<&Mix>, mic: &[f32], sensitivity: u8) -> (u32, Option<f64>) {
    let started = std::time::Instant::now();
    let mut live = Live::new(RATE, 0.0, 0.0).expect("rate");
    live.against(mix.map(|m| Judge::new(m.clone())));
    let mut gate = LevelGate::default();
    gate.set_level(sensitivity);
    for part in mic.chunks(1024) {
        live.hear(part, 0.0);
        let mut gated = part.to_vec();
        gate.apply(RATE, &mut gated);
        live.push(&gated);
    }
    let frames = live.finish();
    let fed = started.elapsed();
    let points = song.score(&frames).expect("score").points;
    eprintln!("time: capture {fed:?}, with score {:?}, {:.0} s of song", started.elapsed(), mic.len() as f64 / f64::from(RATE));
    (points, live.bleed_delay_ms())
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let [txt, audio, rest @ ..] = args.as_slice() else { panic!("usage: bleed_eval SONG.txt AUDIO [BLEED_DBFS]") };
    let dbfs: f64 = rest.first().and_then(|v| v.parse().ok()).unwrap_or(-22.0);
    let song = Song::from_txt(&std::fs::read(txt).expect("txt")).expect("song");
    let pcm = Arc::new(usn_core::decode::load(audio.as_ref(), RATE).expect("audio"));
    let mix = Mix { base: Arc::clone(&pcm), vocals: None, vocals_gain: 0.0 };
    let bleed = room(&pcm, dbfs);
    let player = singer(&song, bleed.len());
    let both: Vec<f32> = bleed.iter().zip(&player).map(|(a, b)| a + b).collect();
    print!("bleed {dbfs} dBFS");
    for s in [5, 10] {
        let before = points(&song, None, &bleed, s).0;
        let (after, delay) = points(&song, Some(&mix), &bleed, s);
        print!(" | s{s} nobody: {before} -> {after} (delay {delay:.0?} ms)");
    }
    let alone = points(&song, None, &player, 5).0;
    let headphones = points(&song, Some(&mix), &player, 5).0;
    let speakers = points(&song, Some(&mix), &both, 5).0;
    let unjudged = points(&song, None, &both, 5).0;
    println!(" | player {alone}, headphones {headphones}, speakers {speakers} (unjudged {unjudged})");
}
