// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! `usn-loop --library DIR --song ID --highscores FILE [--take WAV] [--player NAME]
//! [--timestamp N] [--voice ID] [--abort]`: one lyric-free JSON record on stdout. Exit 0 take scored and
//! submitted (STORED or DUPLICATE), 1 with a reason code, 2 usage error.
//! A duet needs `--voice`; refusals NO_SELECTION, UNKNOWN_VOICE, VOICE_WITHOUT_NOTES (usn.duetloop).

use std::process::ExitCode;
use usn_loop::{run, Request};

const USAGE: &str = "usage: usn-loop --library DIR --song ID --highscores FILE [--take WAV] [--player NAME] [--timestamp N] [--voice ID] [--abort]";

fn usage() -> ExitCode {
    eprintln!("usn-loop: {USAGE}");
    ExitCode::from(2)
}

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let (mut library, mut song, mut take, mut hs, mut voice) = (None, None, None, None, None);
    let (mut player, mut timestamp, mut abort) = ("player".to_string(), 0u64, false);
    let mut it = args.iter();
    while let Some(flag) = it.next() {
        if flag == "--abort" {
            abort = true;
            continue;
        }
        let Some(v) = it.next() else { return usage() };
        match flag.as_str() {
            "--library" => library = Some(v.clone()),
            "--song" => song = Some(v.clone()),
            "--take" => take = Some(v.clone()),
            "--highscores" => hs = Some(v.clone()),
            "--voice" => voice = Some(v.clone()),
            "--player" => player = v.clone(),
            "--timestamp" => match v.parse() {
                Ok(n) => timestamp = n,
                Err(_) => return usage(),
            },
            _ => return usage(),
        }
    }
    let (Some(library), Some(song), Some(hs)) = (library, song, hs) else { return usage() };
    let rec = run(&Request {
        library: library.into(),
        song,
        take_wav: take.map(Into::into),
        player,
        timestamp,
        highscores: hs.into(),
        abort,
        voice,
    });
    println!("{}", rec.to_json());
    if rec.ok() { ExitCode::SUCCESS } else { ExitCode::from(1) }
}
