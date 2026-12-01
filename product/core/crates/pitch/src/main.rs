// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! `usn-pitch <input.wav>`: DR-IF07 stream JSON on stdout (replay command contract,
//! tests/conformance/frames/README.md). `usn-pitch --ops`: frames-cases adapter, one
//! `{"op", "input"}` JSON on stdin, result JSON on stdout. Exit 0 ok, 2 usage or bad input.

use std::io::{Read, Write};
use std::process::ExitCode;

fn fail(msg: &str) -> ExitCode {
    eprintln!("usn-pitch: {msg}");
    ExitCode::from(2)
}

fn emit(text: &str) -> ExitCode {
    match writeln!(std::io::stdout(), "{text}") {
        Ok(()) => ExitCode::SUCCESS,
        Err(e) => fail(&e.to_string()),
    }
}

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    match args.as_slice() {
        [flag] if flag == "--ops" => {
            let mut raw = Vec::new();
            if let Err(e) = std::io::stdin().read_to_end(&mut raw) {
                return fail(&e.to_string());
            }
            let doc = String::from_utf8(raw).map_err(|e| e.to_string()).and_then(|s| usn_pitch::json::parse(&s));
            match doc.and_then(|d| usn_pitch::validate::run_op(&d)) {
                Ok(out) => emit(&out),
                Err(e) => fail(&e),
            }
        }
        [path] => {
            let result = std::fs::read(path).map_err(|e| e.to_string()).and_then(|data| {
                let wav = usn_pitch::wav::parse(&data)?;
                usn_pitch::analyze(&wav.samples, wav.sample_rate)
            });
            match result {
                Ok(frames) => emit(&usn_pitch::stream::to_json(&frames)),
                Err(e) => fail(&e),
            }
        }
        _ => fail("usage: usn-pitch <input.wav> | --ops"),
    }
}
