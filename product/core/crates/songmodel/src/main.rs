// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! `usn-songmodel`: reads one song model as JSON on stdin, writes
//! `{"valid":bool,"invariants":[...]}` on stdout (tests/conformance/song-model-cases/README.md).
//! Exit 0 on success, 2 when stdin is not UTF-8 JSON.

use std::io::Read;
use std::process::ExitCode;

fn main() -> ExitCode {
    let mut input = Vec::new();
    if let Err(e) = std::io::stdin().read_to_end(&mut input) {
        eprintln!("usn-songmodel: {e}");
        return ExitCode::from(2);
    }
    let result = String::from_utf8(input).map_err(|e| e.to_string()).and_then(|t| usn_songmodel::check_text(&t));
    match result {
        Ok(r) => {
            println!("{}", r.to_json());
            ExitCode::SUCCESS
        }
        Err(e) => {
            eprintln!("usn-songmodel: {e}");
            ExitCode::from(2)
        }
    }
}
