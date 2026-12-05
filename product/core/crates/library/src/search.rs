// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Ranked search over the indexed songs of one library: name matches on title or artist (exact,
//! folded, prefix, folded prefix), then all-words, then (last) one-edit fuzzy matches on the title.
//! Name matches are split by matched field, each list sorted by that tier, and the two alternate,
//! title first, so that many songs of one field cannot crowd the other out of the first rows (as
//! `usn.libsearch`). The query is taken as typed: a trailing space ends a prefix at a word end.
//! Result ids are the song folder paths.

use crate::fold::{fold, within_one_edit};
use crate::Entry;

const LIMIT: usize = 100;

fn tokens(s: &str) -> Vec<String> {
    fold(s).split_whitespace().map(str::to_string).collect()
}

pub fn search(entries: &[Entry], query: &str) -> Vec<String> {
    let fq = fold(query);
    let qwords = tokens(query);
    // [title, artist] name matches with their tier (0 exact .. 3 folded prefix).
    let mut names: [Vec<(u8, &str)>; 2] = Default::default();
    let (mut all_words, mut fuzzy): (Vec<&str>, Vec<&str>) = Default::default();
    for e in entries.iter().filter(|e| e.valid) {
        let mut best: Option<(u8, usize)> = None; // (tier, field): the title wins a tie
        for (i, f) in [&e.title, &e.artist].into_iter().enumerate() {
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
            } else {
                if i == 0 && within_one_edit(&ff, &fq) {
                    fuzzy.push(&e.path);
                }
                continue;
            };
            best = Some(best.map_or((tier, i), |b| b.min((tier, i))));
        }
        if let Some((tier, i)) = best {
            names[i].push((tier, &e.path));
        }
        if !qwords.is_empty() {
            let have = tokens(&format!("{} {}", e.artist, e.title));
            if qwords.iter().all(|w| have.contains(w)) {
                all_words.push(&e.path);
            }
        }
    }
    let [title, artist] = names.map(|mut n| {
        n.sort_by_key(|&(tier, _)| tier); // stable: index order within a tier
        n.into_iter().map(|(_, id)| id).collect::<Vec<_>>()
    });
    let alternated = (0..title.len().max(artist.len())).flat_map(|i| [title.get(i), artist.get(i)]).flatten();
    let mut out: Vec<String> = Vec::new();
    for id in alternated.chain(&all_words).chain(&fuzzy) {
        if !out.iter().any(|o| o == id) {
            out.push((*id).to_string());
            if out.len() >= LIMIT {
                break;
            }
        }
    }
    out
}
