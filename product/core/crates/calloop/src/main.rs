// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! `usn-calloop SONG.json TRACK.json EVENTS.json --duration SECONDS [--voice ID]`: one JSON
//! record on stdout (the `usn.calloop` contract). Exit 0 ok, 1 invalid input (stderr message,
//! nothing on stdout), 2 usage error.

use std::process::ExitCode;

const USAGE: &str = "usage: usn-calloop SONG.json TRACK.json EVENTS.json --duration SECONDS [--voice ID]";

fn fail(code: u8, msg: &str) -> ExitCode {
    eprintln!("usn-calloop: {msg}");
    ExitCode::from(code)
}

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let (mut files, mut duration, mut voice) = (vec![], None, None);
    let mut it = args.iter();
    while let Some(a) = it.next() {
        match a.as_str() {
            "--duration" => match it.next().map(|v| v.parse::<f64>()) {
                Some(Ok(d)) => duration = Some(d),
                _ => return fail(2, USAGE),
            },
            "--voice" => match it.next() {
                Some(v) => voice = Some(v.clone()),
                None => return fail(2, USAGE),
            },
            _ => files.push(a.clone()),
        }
    }
    let (Some(duration), [song, track, events]) = (duration, files.as_slice()) else {
        return fail(2, USAGE);
    };
    let read = |p: &String| std::fs::read(p).map_err(|e| e.to_string());
    let result = (|| {
        let song = String::from_utf8(read(song)?).map_err(|_| "song is not UTF-8")?;
        let track = String::from_utf8(read(track)?).map_err(|_| "pitch track is not UTF-8")?;
        usn_calloop::run(&song, &track, &read(events)?, duration, voice.as_deref())
    })();
    match result {
        Ok(out) => {
            println!("{out}");
            ExitCode::SUCCESS
        }
        Err(e) => fail(1, &e),
    }
}
