// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Case- and diacritics-insensitive sort key (Latin-1 Supplement and Latin Extended-A;
//! combining marks dropped so decomposed text folds like composed text).

use crate::foldtab::{FIRST, FOLD};

pub fn fold(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    for c in s.chars() {
        let u = c as u32;
        if (0x300..0x370).contains(&u) {
            continue;
        }
        match u.checked_sub(FIRST).and_then(|i| FOLD.get(i as usize)) {
            Some(f) => out.push_str(f),
            None => out.extend(c.to_lowercase()),
        }
    }
    out
}

