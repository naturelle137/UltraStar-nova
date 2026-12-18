// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Scoring honesty (#797, ADR-0044): the song on the speakers scores nothing, and the singer
//! keeps the score. The product's capture path (level gate, speaker-bleed judgement, pitch
//! detector) and its score run over a generated song heard through a simulated room.

use std::f64::consts::TAU;
use std::sync::Arc;
use usn_core::bleed::Judge;
use usn_core::capture::{LevelGate, Live};
use usn_core::song::Song;
use usn_core::wav::{Mix, Pcm};

const RATE: u32 = 48_000;
const SECONDS: f64 = 24.0;
/// Pitches of the melody in semitones above C4.
const MELODY: [i32; 8] = [0, 2, 4, 7, 9, 7, 4, 2];
/// One note per 0.6 s, sounding for 0.5 s.
const STEP: f64 = 0.6;
const HELD: f64 = 0.5;

fn noise(state: &mut u64) -> f64 {
    *state ^= *state << 13;
    *state ^= *state >> 7;
    *state ^= *state << 17;
    (*state >> 11) as f64 / (1u64 << 52) as f64 - 1.0
}

/// A sung line over the melody from `intro` on: harmonics, vibrato, breathy noise. `timbre`
/// gives the original singer and the player different voices on the same notes.
fn voice(intro: f64, timbre: u64, level: f64) -> Vec<f32> {
    let (vibrato_hz, vibrato_st, tilt, offset) = if timbre == 0 { (5.5, 0.25, 1.0, 0.0) } else { (4.7, 0.18, 1.6, 0.023) };
    let mut state = 0x9E37_79B9_7F4A_7C15 ^ timbre;
    let mut phase = 0.0;
    (0..(SECONDS * f64::from(RATE)) as usize)
        .map(|i| {
            let t = i as f64 / f64::from(RATE) - intro - offset;
            let n = (t / STEP).floor();
            let within = t - n * STEP;
            if t < 0.0 || within >= HELD {
                return 0.0;
            }
            let semi = f64::from(MELODY[n as usize % MELODY.len()]) + vibrato_st * (TAU * vibrato_hz * t).sin();
            phase += TAU * 261.625_565 * 2f64.powf(semi / 12.0) / f64::from(RATE);
            let env = (within / 0.02).min(1.0).min((HELD - within) / 0.04);
            let tone: f64 = (1..=6).map(|h| (phase * f64::from(h)).sin() / f64::from(h).powf(tilt)).sum();
            (level * env * (tone + 0.05 * noise(&mut state))) as f32
        })
        .collect()
}

/// Bass, a chord an octave below and drum hits: broadband and unlike the melody.
fn instrumental() -> Vec<f32> {
    let mut state = 0x1234_5678_9ABC_DEF1;
    (0..(SECONDS * f64::from(RATE)) as usize)
        .map(|i| {
            let t = i as f64 / f64::from(RATE);
            let beat = t % 0.5;
            let bass = [65.4, 87.3, 98.0, 73.4][(t / 2.4) as usize % 4];
            let tone = |f: f64| (TAU * f * t).sin();
            let drum = (-beat * 30.0).exp() * noise(&mut state);
            (0.09 * tone(bass) + 0.03 * (tone(bass * 3.02) + tone(bass * 4.01)) + 0.12 * drum) as f32
        })
        .collect()
}

fn pcm(samples: &[f32]) -> Arc<Pcm> {
    Arc::new(Pcm { rate: RATE, channels: 1, samples: samples.to_vec() })
}

/// The classic chart of the melody from `intro` on (1 beat = 0.05 s).
fn chart(intro: f64) -> Song {
    let mut txt = format!("#TITLE:Bleed\n#ARTIST:Test\n#BPM:300\n#GAP:{}\n#MP3:a.wav\n", (intro * 1000.0) as u64);
    let notes = ((SECONDS - intro - 0.5) / STEP) as usize;
    for n in 0..notes {
        txt.push_str(&format!(": {} 10 {} la \n", n * 12, MELODY[n % MELODY.len()]));
        if n % 4 == 3 && n + 1 < notes {
            txt.push_str(&format!("- {}\n", n * 12 + 11));
        }
    }
    txt.push_str("E\n");
    Song::from_txt(txt.as_bytes()).unwrap()
}

/// What the speakers put into the microphone.
#[derive(Clone, Copy)]
struct Room {
    /// Delay of the direct sound against song time after the latency calibration.
    delay_s: f64,
    gain: f64,
    /// Capture clock against the output clock.
    drift: f64,
}

const ROOM: Room = Room { delay_s: 0.137, gain: 0.9, drift: 80e-6 };

/// Direct sound, early reflections, a 0.3 s tail and a soft-clipping loudspeaker.
fn speakers(room: Room, mix: &[f32]) -> Vec<f32> {
    let mut state = 0xDEAD_BEEF_u64;
    let mut taps: Vec<(f64, f64)> = vec![(0.0, 1.0), (0.0041, 0.5), (0.0093, -0.4), (0.017, 0.3), (0.029, -0.22)];
    taps.extend((0..120).map(|i| {
        let at = 0.035 + 0.265 * f64::from(i) / 120.0;
        (at, 0.07 * (-at * 9.0).exp() * noise(&mut state))
    }));
    let driven: Vec<f64> = mix.iter().map(|&x| (f64::from(x) * 1.5).tanh() / 1.5).collect();
    let taps: Vec<(usize, f64)> = taps.iter().map(|&(t, a)| (((room.delay_s + t) * f64::from(RATE)).round() as i64 as usize, a)).collect();
    let early = (-room.delay_s * f64::from(RATE)).max(0.0) as usize;
    (0..mix.len())
        .map(|i| {
            let i = (i as f64 * (1.0 + room.drift)) as i64;
            let delay = (room.delay_s * f64::from(RATE)).round() as i64;
            let direct = |d: i64| usize::try_from(i - d).ok().and_then(|k| driven.get(k)).copied().unwrap_or(0.0);
            let sum: f64 = if early == 0 {
                taps.iter().map(|&(d, a)| a * direct(d as i64)).sum()
            } else {
                direct(delay)
            };
            (room.gain * sum) as f32
        })
        .collect()
}

struct Take {
    room: Option<Room>,
    singer: bool,
    /// The judgement is off: what the capture path did before ADR-0044.
    unjudged: bool,
    sensitivity: u8,
    mic_rate: u32,
    chunk: usize,
    intro: f64,
}

impl Default for Take {
    fn default() -> Self {
        Self { room: Some(ROOM), singer: false, unjudged: false, sensitivity: 5, mic_rate: RATE, chunk: 1024, intro: 4.0 }
    }
}

/// Points of one take, and the frames that counted.
fn sing(take: Take) -> (u32, Vec<usn_pitch::Frame>) {
    let (inst, original) = (instrumental(), voice(take.intro, 0, 0.16));
    let song: Vec<f32> = inst.iter().zip(&original).map(|(a, b)| a + b).collect();
    let mut mic = take.room.map_or_else(|| vec![0.0; song.len()], |r| speakers(r, &song));
    let mut state = 7u64;
    let singer = voice(take.intro, 1, 0.2);
    for (i, m) in mic.iter_mut().enumerate() {
        *m += (0.001 * noise(&mut state)) as f32 + if take.singer { singer[i] } else { 0.0 };
    }
    let step = f64::from(RATE) / f64::from(take.mic_rate);
    let mic: Vec<f32> = (0..(mic.len() as f64 / step) as usize).map(|i| mic[(i as f64 * step) as usize]).collect();

    let mut live = Live::new(take.mic_rate, 0.0, 0.0).unwrap();
    if !take.unjudged {
        live.against(Some(Judge::new(Mix { base: pcm(&inst), vocals: Some(pcm(&original)), vocals_gain: 1.0 })));
    }
    let mut gate = LevelGate::default();
    gate.set_level(take.sensitivity);
    for part in mic.chunks(take.chunk) {
        live.hear(part, 1.0);
        let mut gated = part.to_vec();
        gate.apply(take.mic_rate, &mut gated);
        live.push(&gated);
    }
    let frames = live.finish();
    (chart(take.intro).score(&frames).unwrap().points, frames)
}

#[test]
fn the_original_vocals_on_the_speakers_score_nothing() {
    for sensitivity in [0, 5, 10] {
        let before = sing(Take { unjudged: true, sensitivity, ..Take::default() }).0;
        assert!(before > 4000, "the bleed must be loud enough to score without the judgement: {before}");
        assert_eq!(sing(Take { sensitivity, ..Take::default() }).0, 0, "sensitivity {sensitivity}");
    }
}

#[test]
fn a_song_that_starts_with_vocals_scores_nothing_either() {
    assert_eq!(sing(Take { intro: 0.0, sensitivity: 10, ..Take::default() }).0, 0);
}

#[test]
fn latency_drift_and_microphone_rate_do_not_let_bleed_through() {
    // calibrated too short and too long, a slow TV path, both directions of clock drift
    for (delay_s, drift, mic_rate) in [(-0.08, 80e-6, RATE), (0.012, -150e-6, 44_100), (0.52, 150e-6, 32_000), (0.25, 0.0, 16_000)] {
        let room = Some(Room { delay_s, drift, ..ROOM });
        let points = sing(Take { room, mic_rate, sensitivity: 8, ..Take::default() }).0;
        assert_eq!(points, 0, "delay {delay_s} s, drift {drift}, {mic_rate} Hz");
    }
}

#[test]
fn a_singer_in_unison_with_the_original_keeps_the_score() {
    let alone = sing(Take { room: None, singer: true, unjudged: true, ..Take::default() }).0;
    assert!(alone > 8000, "reference take: {alone}");
    // headphones: nothing to remove
    let headphones = sing(Take { room: None, singer: true, ..Take::default() }).0;
    assert!(headphones * 100 >= alone * 97, "headphones {headphones} of {alone}");
    // speakers in the room, the singer closer to the microphone
    let room = Some(Room { gain: 0.25, ..ROOM });
    let speakers = sing(Take { room, singer: true, ..Take::default() }).0;
    assert!(speakers * 100 >= alone * 90, "speakers {speakers} of {alone}");
}

#[test]
fn the_judgement_does_not_depend_on_the_chunks() {
    let take = |chunk| sing(Take { room: Some(Room { gain: 0.25, ..ROOM }), singer: true, chunk, ..Take::default() }).1;
    let whole = take(usize::MAX);
    for chunk in [256, 1024, 4799] {
        assert_eq!(take(chunk), whole, "chunk {chunk}");
    }
}
