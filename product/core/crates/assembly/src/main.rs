// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! `usn-assembly`: reads one `usn.strands/0` object as JSON on stdin and writes
//! `{"model":..,"txt":..,"reasons":[..]}` on stdout (tests/conformance/assembly/README.md).
//! Input that is not UTF-8 JSON gives the verdict RC-ASM-INPUT-INVALID. Exit 0 on a verdict,
//! 2 when stdin cannot be read.

use std::io::Read;
use std::process::ExitCode;

fn main() -> ExitCode {
    let mut input = Vec::new();
    if let Err(e) = std::io::stdin().read_to_end(&mut input) {
        eprintln!("usn-assembly: {e}");
        return ExitCode::from(2);
    }
    let out = match String::from_utf8(input) {
        Ok(text) => usn_assembly::assemble_text(&text),
        Err(_) => usn_assembly::invalid_input(),
    };
    println!("{}", out.to_json());
    ExitCode::SUCCESS
}
