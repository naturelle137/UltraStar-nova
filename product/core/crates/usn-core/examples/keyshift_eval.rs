// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Fairness and cost of the key change (#862):
//! `cargo run --release -p usn-core --example keyshift_eval -- SONG.txt VOCALS_AUDIO [SEMITONES...]`.
//! The original vocal stem is the microphone signal at key 0. For each key the stem is shifted by
//! that many semitones (the vocals stem of the audio chain) and scored against the song shifted the
//! same (`Song::transpose`); the points are compared with the original key. Prints points, the
//! ratio to the original key and the CPU time of the shift per minute of stereo audio. Never
//! prints title or lyrics.

use usn_core::capture::Live;
use usn_core::shift::shift_pcm;
use usn_core::song::Song;
use usn_core::wav::Pcm;

const RATE: u32 = 48_000;

/// CPU seconds the process has used so far (all threads).
fn cpu_s() -> f64 {
    let mut t = libc::timespec { tv_sec: 0, tv_nsec: 0 };
    // SAFETY: `t` is a valid out pointer for the call.
    unsafe { libc::clock_gettime(libc::CLOCK_PROCESS_CPUTIME_ID, &mut t) };
    t.tv_sec as f64 + t.tv_nsec as f64 * 1e-9
}

fn sing(pcm: &Pcm) -> Vec<usn_pitch::Frame> {
    let ch = pcm.channels.max(1);
    let mono: Vec<f32> = pcm.samples.chunks(ch).map(|f| f.iter().sum::<f32>() / ch as f32).collect();
    let mut live = Live::new(RATE, 0.0, 0.0).expect("rate");
    for part in mono.chunks(1024) {
        live.hear(part, 0.0);
        live.push(part);
    }
    live.finish()
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let [txt, audio, keys @ ..] = args.as_slice() else { panic!("usage: keyshift_eval SONG.txt VOCALS_AUDIO [SEMITONES...]") };
    // "12a": audio-only control, the stem shifted by an octave (the rules fold octaves) against the
    // song in its original key: what the shifter alone costs
    let keys: Vec<(i8, bool)> = if keys.is_empty() {
        vec![(-6, false), (-3, false), (3, false), (6, false)]
    } else {
        keys.iter().map(|k| (k.trim_end_matches('a').parse().expect("semitones"), k.ends_with('a'))).collect()
    };
    let bytes = std::fs::read(txt).expect("txt");
    let pcm = usn_core::decode::load(audio.as_ref(), RATE).expect("audio");
    let minutes = pcm.frames() as f64 / f64::from(RATE) / 60.0;
    let base = Song::from_txt(&bytes).expect("song").score(&sing(&pcm)).expect("score").points;
    println!("key 0: {base} points ({minutes:.1} min of audio)");
    for (k, audio_only) in keys {
        let (t, c) = (std::time::Instant::now(), cpu_s());
        let shifted = shift_pcm(&pcm, k);
        let (wall, cpu) = (t.elapsed().as_secs_f64(), cpu_s() - c);
        let mut song = Song::from_txt(&bytes).expect("song");
        if !audio_only {
            song.transpose(k).expect("key");
        }
        let points = song.score(&sing(&shifted)).expect("score").points;
        // the vocal as it was against the moved notes: what the score would be without the shifted music
        let mut wrong = Song::from_txt(&bytes).expect("song");
        if !audio_only {
            wrong.transpose(k).expect("key");
        }
        let unshifted = wrong.score(&sing(&pcm)).expect("score").points;
        println!(
            "key {k:+}{}: {points} points = {:.1} % of the original key; unshifted vocal against the moved notes {unshifted}; shift of this stem {cpu:.1} s CPU, {wall:.1} s wall ({:.2} s CPU per stereo minute of one stem)",
            if audio_only { " (audio only)" } else { "" },
            100.0 * f64::from(points) / f64::from(base.max(1)),
            cpu / minutes
        );
    }
}
