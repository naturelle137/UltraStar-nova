// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! `usn-codec parse <input.txt>` / `usn-codec write <model.json>`: the codec conformance CLI
//! contract (tests/conformance/codec/README.md). Exit 0 ok/warning, 1 fatal/invalid, 2 usage/IO.

use std::io::Write;
use std::process::ExitCode;

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let [cmd, path] = args.as_slice() else {
        eprintln!("usage: usn-codec parse <input.txt> | write <model.json>");
        return ExitCode::from(2);
    };
    let data = match std::fs::read(path) {
        Ok(d) => d,
        Err(e) => {
            eprintln!("usn-codec: {e}");
            return ExitCode::from(2);
        }
    };
    match cmd.as_str() {
        "parse" => {
            let report = usn_codec::parse(&data);
            println!("{}", report.to_json());
            ExitCode::from(u8::from(report.status() == usn_codec::Status::Fatal))
        }
        "write" => {
            let written = String::from_utf8(data).map_err(|e| e.to_string()).and_then(|s| usn_codec::write(&s));
            match written {
                Ok(bytes) => match std::io::stdout().write_all(&bytes) {
                    Ok(()) => ExitCode::SUCCESS,
                    Err(e) => {
                        eprintln!("usn-codec: {e}");
                        ExitCode::from(2)
                    }
                },
                Err(e) => {
                    eprintln!("usn-codec: {e}");
                    ExitCode::from(1)
                }
            }
        }
        _ => {
            eprintln!("usage: usn-codec parse <input.txt> | write <model.json>");
            ExitCode::from(2)
        }
    }
}
