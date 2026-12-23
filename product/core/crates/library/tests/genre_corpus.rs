// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Genre coverage of a real library (issue #861), aggregate numbers only. Ignored: run by
//! `product/tests/measure_genre.py` under with-corpus. Reads `USN_CORPUS_DIR`; writes the artists
//! without any genre to `$USN_WORK_DIR/genre-open.json` (outside the repo) and reads the online
//! answers from `$USN_WORK_DIR/$USN_GENRE_ONLINE` (default `genre-online.json`) (artist -> "Genre|Genre") when the file exists.

use std::collections::BTreeMap;
use std::path::PathBuf;
use usn_library::{fold::fold, genre, scan, Entry};

fn covered(entries: &[Entry]) -> usize {
    entries.iter().filter(|e| e.meta.genre.iter().any(|g| !g.trim().is_empty())).count()
}

#[test]
#[ignore = "needs the owner corpus; run by product/tests/measure_genre.py"]
fn genre_coverage_of_the_corpus() {
    let root = PathBuf::from(std::env::var_os("USN_CORPUS_DIR").expect("USN_CORPUS_DIR"));
    let work = PathBuf::from(std::env::var_os("USN_WORK_DIR").expect("USN_WORK_DIR"));
    let entries: Vec<Entry> = scan(&root).unwrap().into_iter().filter(|e| e.valid).collect();
    let total = entries.len();
    let own = covered(&entries);
    let mut by_artist = entries.clone();
    let d = genre::derive(&mut by_artist, &BTreeMap::new());
    let artist_only = covered(&by_artist);
    let online: BTreeMap<String, Vec<String>> = std::fs::read_to_string(work.join(std::env::var("USN_GENRE_ONLINE").unwrap_or("genre-online.json".into())))
        .ok()
        .and_then(|t| serde_json_lite(&t))
        .unwrap_or_default();
    let mut with_online = entries.clone();
    genre::derive(&mut with_online, &online);
    let full = covered(&with_online);
    let pct = |n: usize| 100.0 * n as f64 / total.max(1) as f64;
    println!("songs {total}");
    println!("own genre {own} ({:.1} %)", pct(own));
    println!("with artist derivation {artist_only} ({:.1} %)", pct(artist_only));
    println!("artists still open {}", d.unresolved.len());
    println!("online answers on file {}", online.len());
    println!("with online lookup {full} ({:.1} %)", pct(full));
    let open = d.unresolved.iter().map(|a| format!("{:?}", a)).collect::<Vec<_>>().join(",");
    std::fs::write(work.join("genre-open.json"), format!("[{open}]")).unwrap();
}

/// `{"Artist": ["Genre", ...], ...}` with folded keys; the file is written by the measure script.
fn serde_json_lite(text: &str) -> Option<BTreeMap<String, Vec<String>>> {
    let o = usn_library::json::parse_object(text).ok()?;
    Some(o.into_iter().map(|(k, v)| (fold(&k), v.split('|').filter(|g| !g.is_empty()).map(String::from).collect())).collect())
}
