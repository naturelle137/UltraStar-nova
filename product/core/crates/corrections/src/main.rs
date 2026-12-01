// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! `usn-corrections`: the corrections conformance CLI contract
//! (tests/conformance/corrections/README.md). Reads one JSON request on stdin, prints
//! `{"results":[...]}`. Exit 0; 2 when stdin is not a well-formed request.

use std::io::Read;
use std::process::ExitCode;

fn main() -> ExitCode {
    let mut input = Vec::new();
    if let Err(e) = std::io::stdin().read_to_end(&mut input) {
        eprintln!("usn-corrections: {e}");
        return ExitCode::from(2);
    }
    let result = String::from_utf8(input).map_err(|e| e.to_string()).and_then(|t| usn_corrections::session::run(&t));
    match result {
        Ok(out) => {
            println!("{out}");
            ExitCode::SUCCESS
        }
        Err(e) => {
            eprintln!("usn-corrections: {e}");
            ExitCode::from(2)
        }
    }
}
