// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! `usn-settings`: one JSON request on stdin, one JSON response on stdout (see `run_request`).
//! Exit 0 ok, 2 usage / IO / malformed request.

use std::io::{Read, Write};
use std::process::ExitCode;

fn fail(msg: impl std::fmt::Display) -> ExitCode {
    eprintln!("usn-settings: {msg}");
    ExitCode::from(2)
}

fn main() -> ExitCode {
    if std::env::args().len() > 1 {
        return fail("usage: usn-settings < request.json");
    }
    let mut raw = Vec::new();
    let out = std::io::stdin()
        .read_to_end(&mut raw)
        .map_err(|e| e.to_string())
        .and_then(|_| String::from_utf8(raw).map_err(|e| e.to_string()))
        .and_then(|s| usn_settings::run_request(&s));
    match out {
        Ok(doc) => match std::io::stdout().write_all(doc.as_bytes()) {
            Ok(()) => ExitCode::SUCCESS,
            Err(e) => fail(e),
        },
        Err(e) => fail(e),
    }
}
