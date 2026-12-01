// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Ranked search over the indexed songs of one library: exact, folded, prefix, all-words and
//! (last) one-edit fuzzy matches on title and artist. Result ids are the song folder paths.

use crate::fold::{fold, within_one_edit};
use crate::Entry;

const LIMIT: usize = 100;

/// Match tiers, best first.
const TIERS: usize = 6;

fn tokens(s: &str) -> Vec<String> {
    fold(s).split_whitespace().map(str::to_string).collect()
}

pub fn search(entries: &[Entry], query: &str) -> Vec<String> {
    let fq = fold(query);
    let qwords = tokens(query);
    // tier -> [title matches, artist matches]; the two fields alternate within a tier.
    let mut buckets: Vec<[Vec<&str>; 2]> = (0..TIERS).map(|_| [Vec::new(), Vec::new()]).collect();
    for e in entries.iter().filter(|e| e.valid) {
        let fields = [&e.title, &e.artist];
        for (i, f) in fields.into_iter().enumerate() {
            if f.is_empty() {
                continue;
            }
            let ff = fold(f);
            let tier = if f == query {
                0
            } else if ff == fq {
                1
            } else if f.starts_with(query) {
                2
            } else if ff.starts_with(&fq) {
                3
            } else if i == 0 && within_one_edit(&ff, &fq) {
                5
            } else {
                continue;
            };
            buckets[tier][i].push(&e.path);
        }
        if !qwords.is_empty() {
            let have = tokens(&format!("{} {}", e.artist, e.title));
            if qwords.iter().all(|w| have.contains(w)) {
                buckets[4][0].push(&e.path);
            }
        }
    }
    let mut out: Vec<String> = Vec::new();
    for [a, b] in &buckets {
        let (mut a, mut b) = (a.iter(), b.iter());
        loop {
            let (x, y) = (a.next(), b.next());
            if x.is_none() && y.is_none() {
                break;
            }
            for id in x.into_iter().chain(y) {
                if !out.iter().any(|o| o == id) {
                    out.push((*id).to_string());
                }
            }
            if out.len() >= LIMIT {
                return out;
            }
        }
    }
    out
}
