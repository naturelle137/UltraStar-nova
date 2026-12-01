// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! `usn-i18n`: reads one JSON request on stdin, writes one JSON response on stdout
//! (tests/conformance/i18n-format/README.md). Exit 0 ok, 2 malformed/IO.

use std::io::{Read, Write};
use std::process::ExitCode;

fn main() -> ExitCode {
    let mut input = Vec::new();
    if let Err(e) = std::io::stdin().read_to_end(&mut input) {
        eprintln!("usn-i18n: {e}");
        return ExitCode::from(2);
    }
    let result = String::from_utf8(input).map_err(|e| e.to_string()).and_then(|s| usn_i18n::respond(&s));
    match result {
        Ok(out) => match writeln!(std::io::stdout(), "{out}") {
            Ok(()) => ExitCode::SUCCESS,
            Err(e) => {
                eprintln!("usn-i18n: {e}");
                ExitCode::from(2)
            }
        },
        Err(e) => {
            eprintln!("usn-i18n: malformed request: {e}");
            ExitCode::from(2)
        }
    }
}
