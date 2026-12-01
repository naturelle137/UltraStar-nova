// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! `usn-latcal`: reads one events JSON object on stdin, writes one report JSON on stdout (the
//! latcal conformance command contract, tests/conformance/latcal/README.md). Exit 0 for every
//! well-formed input (rejection is a successful response), 2 for unreadable or malformed input.

use std::io::Read;
use std::process::ExitCode;

fn main() -> ExitCode {
    let mut data = Vec::new();
    if let Err(e) = std::io::stdin().read_to_end(&mut data) {
        eprintln!("usn-latcal: {e}");
        return ExitCode::from(2);
    }
    match usn_latcal::parse_events(&data) {
        Ok((cues, resp)) => {
            println!("{}", usn_latcal::estimate(&cues, &resp).to_json());
            ExitCode::SUCCESS
        }
        Err(e) => {
            eprintln!("usn-latcal: invalid input: {e}");
            ExitCode::from(2)
        }
    }
}
