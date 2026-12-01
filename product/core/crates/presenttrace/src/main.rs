// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! `usn-presenttrace`: reads one request on stdin, writes one response on stdout (readiness
//! conformance contract, tests/conformance/readiness/README.md). Exit 0 ok, 2 malformed/IO.

use std::io::{Read, Write};
use std::process::ExitCode;

fn main() -> ExitCode {
    let mut input = Vec::new();
    if let Err(e) = std::io::stdin().read_to_end(&mut input) {
        eprintln!("usn-presenttrace: {e}");
        return ExitCode::from(2);
    }
    let result = String::from_utf8(input).map_err(|e| e.to_string()).and_then(|s| usn_presenttrace::contract::respond(&s));
    match result {
        Ok(out) => match writeln!(std::io::stdout(), "{out}") {
            Ok(()) => ExitCode::SUCCESS,
            Err(e) => {
                eprintln!("usn-presenttrace: {e}");
                ExitCode::from(2)
            }
        },
        Err(e) => {
            eprintln!("usn-presenttrace: malformed request: {e}");
            ExitCode::from(2)
        }
    }
}
