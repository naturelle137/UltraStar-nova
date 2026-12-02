// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! `usn-audiotrace`: reads one trace on stdin, writes the verdict JSON on stdout (audio-trace
//! conformance contract, tests/conformance/audio-trace/README.md). Exit 0 ok, 2 unreadable input.

use std::io::{Read, Write};
use std::process::ExitCode;

fn main() -> ExitCode {
    let mut input = Vec::new();
    if let Err(e) = std::io::stdin().read_to_end(&mut input) {
        eprintln!("usn-audiotrace: {e}");
        return ExitCode::from(2);
    }
    let Ok(text) = String::from_utf8(input) else {
        eprintln!("usn-audiotrace: input is not UTF-8");
        return ExitCode::from(2);
    };
    match writeln!(std::io::stdout(), "{}", usn_audiotrace::report(&text)) {
        Ok(()) => ExitCode::SUCCESS,
        Err(e) => {
            eprintln!("usn-audiotrace: {e}");
            ExitCode::from(2)
        }
    }
}
