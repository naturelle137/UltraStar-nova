// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! `usn-timeline`: one JSON request on stdin, one JSON response on stdout (see the crate docs).
//! Exit 0 ok, 2 when the request is unreadable or invalid.

use std::io::Read;
use std::process::ExitCode;

fn main() -> ExitCode {
    let mut input = Vec::new();
    if let Err(e) = std::io::stdin().read_to_end(&mut input) {
        eprintln!("usn-timeline: {e}");
        return ExitCode::from(2);
    }
    match String::from_utf8(input).map_err(|e| e.to_string()).and_then(|t| usn_timeline::respond(&t)) {
        Ok(out) => {
            println!("{out}");
            ExitCode::SUCCESS
        }
        Err(e) => {
            eprintln!("usn-timeline: {e}");
            ExitCode::from(2)
        }
    }
}
