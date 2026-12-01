// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! `usn-library`: reads one JSON request on stdin, writes one JSON response on stdout (adapter
//! contract of tests/conformance/library/README.md). Ops: `scan`, `rescan` (both rebuild the
//! persisted index of `root`) and `search`. The index lives in `$USN_INDEX_DIR`, else
//! `$USN_WORK_DIR/usn-library-index`. Exit 0 on success, 2 on a bad request or I/O failure.

use std::io::Read;
use std::path::{Path, PathBuf};
use std::process::ExitCode;
use usn_library::{index, json::{parse_object, quote}, scan, search::search};

fn index_dir() -> Result<PathBuf, String> {
    if let Some(d) = std::env::var_os("USN_INDEX_DIR") {
        return Ok(d.into());
    }
    std::env::var_os("USN_WORK_DIR")
        .map(|w| Path::new(&w).join("usn-library-index"))
        .ok_or_else(|| "set USN_INDEX_DIR or USN_WORK_DIR".to_string())
}

fn run() -> Result<String, String> {
    let mut input = String::new();
    std::io::stdin().read_to_string(&mut input).map_err(|e| e.to_string())?;
    let req = parse_object(&input)?;
    let get = |k: &str| req.iter().find(|(n, _)| n == k).map(|(_, v)| v.as_str());
    let root = Path::new(get("root").ok_or("missing root")?);
    let root = root.canonicalize().map_err(|e| format!("{}: {e}", root.display()))?;
    let dir = index_dir()?;
    match get("op").ok_or("missing op")? {
        "scan" | "rescan" => {
            let entries = scan(&root)?;
            index::save(&dir, &root, &entries)?;
            let rows: Vec<String> = entries
                .iter()
                .map(|e| {
                    let reasons: Vec<String> = e.reasons.iter().map(|r| quote(r)).collect();
                    format!(
                        "{{\"path\":{},\"verdict\":\"{}\",\"reasons\":[{}]}}",
                        quote(&e.path),
                        if e.valid { "valid" } else { "invalid" },
                        reasons.join(",")
                    )
                })
                .collect();
            Ok(format!("{{\"entries\":[{}]}}", rows.join(",")))
        }
        "search" => {
            let entries = match index::load(&dir, &root) {
                Some(e) => e,
                None => {
                    let e = scan(&root)?;
                    index::save(&dir, &root, &e)?;
                    e
                }
            };
            let ids: Vec<String> = search(&entries, get("query").ok_or("missing query")?).iter().map(|i| quote(i)).collect();
            Ok(format!("{{\"ids\":[{}]}}", ids.join(",")))
        }
        op => Err(format!("unknown op {op:?}")),
    }
}

fn main() -> ExitCode {
    match run() {
        Ok(out) => {
            println!("{out}");
            ExitCode::SUCCESS
        }
        Err(e) => {
            eprintln!("usn-library: {e}");
            ExitCode::from(2)
        }
    }
}
