// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! `usn-highscores <store-path>`: reads `{"ops": [...]}` on stdin, writes `{"results": [...]}`
//! on stdout (tests/conformance/highscores/README.md). Exit 0 ok, 2 usage/IO/bad request.

use std::io::{Read, Write};
use std::path::Path;
use std::process::ExitCode;

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let [path] = args.as_slice() else {
        eprintln!("usage: usn-highscores <store-path> < request.json");
        return ExitCode::from(2);
    };
    let mut raw = Vec::new();
    if let Err(e) = std::io::stdin().read_to_end(&mut raw) {
        eprintln!("usn-highscores: {e}");
        return ExitCode::from(2);
    }
    let out = String::from_utf8(raw)
        .map_err(|e| e.to_string())
        .and_then(|s| usn_highscores::run_request(Path::new(path), &s));
    match out {
        Ok(doc) => match std::io::stdout().write_all(doc.as_bytes()) {
            Ok(()) => ExitCode::SUCCESS,
            Err(e) => {
                eprintln!("usn-highscores: {e}");
                ExitCode::from(2)
            }
        },
        Err(e) => {
            eprintln!("usn-highscores: {e}");
            ExitCode::from(2)
        }
    }
}
