// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! `usn-collections [store-path]`: reads `{"ops": [...]}` on stdin, writes `{"results": [...]}`
//! on stdout (tests/conformance/collections/README.md). Without a path the store is a fresh
//! temporary directory under USN_WORK_DIR, removed afterwards. Exit 0 ok, 2 usage/IO/bad request.

use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::process::ExitCode;

fn fail(msg: impl std::fmt::Display) -> ExitCode {
    eprintln!("usn-collections: {msg}");
    ExitCode::from(2)
}

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let (store, scratch): (PathBuf, Option<PathBuf>) = match args.as_slice() {
        [path] => (path.into(), None),
        [] => {
            let Some(work) = std::env::var_os("USN_WORK_DIR").filter(|w| !w.is_empty()) else {
                return fail("USN_WORK_DIR is not set (or pass a store path)");
            };
            let nanos = std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .map_or(0, |d| d.subsec_nanos());
            let dir = Path::new(&work).join(format!("collections-{}-{nanos}", std::process::id()));
            if let Err(e) = std::fs::create_dir_all(&dir) {
                return fail(e);
            }
            (dir.join("store.json"), Some(dir))
        }
        _ => return fail("usage: usn-collections [store-path] < request.json"),
    };
    let mut raw = Vec::new();
    let out = std::io::stdin()
        .read_to_end(&mut raw)
        .map_err(|e| e.to_string())
        .and_then(|_| String::from_utf8(raw).map_err(|e| e.to_string()))
        .and_then(|s| usn_collections::run_request(&store, &s));
    if let Some(dir) = scratch {
        let _ = std::fs::remove_dir_all(dir);
    }
    match out {
        Ok(doc) => match std::io::stdout().write_all(doc.as_bytes()) {
            Ok(()) => ExitCode::SUCCESS,
            Err(e) => fail(e),
        },
        Err(e) => fail(e),
    }
}
