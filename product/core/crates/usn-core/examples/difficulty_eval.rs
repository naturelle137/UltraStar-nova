// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Points of one performance per difficulty level (rules v1):
//! `cargo run --release -p usn-core --example difficulty_eval -- SONG.txt VOCALS_AUDIO`.
//! The audio (an original vocal stem) is fed to the capture as the microphone signal.
//! Prints points only, no title or lyrics.

use usn_core::capture::Live;
use usn_core::song::Song;

const RATE: u32 = 48_000;

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let [txt, audio] = args.as_slice() else { panic!("usage: difficulty_eval SONG.txt VOCALS_AUDIO") };
    let song = Song::from_txt(&std::fs::read(txt).expect("txt")).expect("song");
    let pcm = usn_core::decode::load(audio.as_ref(), RATE).expect("audio");
    let ch = pcm.channels.max(1);
    let mono: Vec<f32> = pcm.samples.chunks(ch).map(|f| f.iter().sum::<f32>() / ch as f32).collect();
    let mut live = Live::new(RATE, 0.0, 0.0).expect("rate");
    for part in mono.chunks(1024) {
        live.hear(part, 0.0);
        live.push(part);
    }
    let frames = live.finish();
    for d in ["easy", "normal", "hard"] {
        let s = song.score_difficulty(&frames, d).expect("score");
        println!("{d}: {} points (pitch {} %)", s.points, s.pitch_percent);
    }
}
