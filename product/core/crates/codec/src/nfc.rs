// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Unicode NFC (std only) from the generated tables in `tables.rs`.

use crate::tables::{CCC, COMP, DECOMP};

const S_BASE: u32 = 0xAC00;
const L_BASE: u32 = 0x1100;
const V_BASE: u32 = 0x1161;
const T_BASE: u32 = 0x11A7;
const L_COUNT: u32 = 19;
const V_COUNT: u32 = 21;
const T_COUNT: u32 = 28;
const N_COUNT: u32 = V_COUNT * T_COUNT;
const S_COUNT: u32 = L_COUNT * N_COUNT;

fn ccc(c: u32) -> u8 {
    CCC.binary_search_by_key(&c, |e| e.0).map(|i| CCC[i].1).unwrap_or(0)
}

fn decompose(c: char, out: &mut Vec<u32>) {
    let cp = c as u32;
    if (S_BASE..S_BASE + S_COUNT).contains(&cp) {
        let s = cp - S_BASE;
        out.push(L_BASE + s / N_COUNT);
        out.push(V_BASE + (s % N_COUNT) / T_COUNT);
        if s % T_COUNT != 0 {
            out.push(T_BASE + s % T_COUNT);
        }
    } else if let Ok(i) = DECOMP.binary_search_by_key(&cp, |e| e.0) {
        out.extend_from_slice(DECOMP[i].1);
    } else {
        out.push(cp);
    }
}

fn compose_pair(a: u32, b: u32) -> Option<u32> {
    if (L_BASE..L_BASE + L_COUNT).contains(&a) && (V_BASE..V_BASE + V_COUNT).contains(&b) {
        return Some(S_BASE + ((a - L_BASE) * V_COUNT + (b - V_BASE)) * T_COUNT);
    }
    if (S_BASE..S_BASE + S_COUNT).contains(&a)
        && (a - S_BASE) % T_COUNT == 0
        && (T_BASE + 1..T_BASE + T_COUNT).contains(&b)
    {
        return Some(a + (b - T_BASE));
    }
    COMP.binary_search_by(|e| (e.0, e.1).cmp(&(a, b))).ok().map(|i| COMP[i].2)
}

pub fn nfc(s: &str) -> String {
    if s.is_ascii() {
        return s.to_string();
    }
    let mut d: Vec<u32> = Vec::with_capacity(s.len());
    for c in s.chars() {
        decompose(c, &mut d);
    }
    // canonical ordering: stable sort of each run of non-starters by combining class
    let mut i = 0;
    while i < d.len() {
        if ccc(d[i]) == 0 {
            i += 1;
            continue;
        }
        let mut j = i;
        while j < d.len() && ccc(d[j]) != 0 {
            j += 1;
        }
        d[i..j].sort_by_key(|&c| ccc(c));
        i = j;
    }
    // canonical composition
    let mut out: Vec<u32> = Vec::with_capacity(d.len());
    let mut starter: Option<usize> = None;
    let mut last_ccc: i32 = -1; // class of the last character appended after the starter
    for &c in &d {
        let cc = i32::from(ccc(c));
        if let Some(si) = starter {
            let blocked = last_ccc != -1 && (last_ccc >= cc || last_ccc == 0);
            if !blocked {
                if let Some(p) = compose_pair(out[si], c) {
                    out[si] = p;
                    continue;
                }
            }
        }
        if cc == 0 {
            starter = Some(out.len());
            last_ccc = -1;
        } else {
            last_ccc = cc;
        }
        out.push(c);
    }
    out.into_iter().filter_map(char::from_u32).collect()
}

pub fn is_nfc(s: &str) -> bool {
    nfc(s) == s
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn composes_and_orders() {
        assert_eq!(nfc("Cafe\u{301}"), "Caf\u{e9}");
        assert_eq!(nfc("u\u{308} "), "\u{fc} ");
        assert_eq!(nfc("a\u{323}\u{307}"), "\u{1ea1}\u{307}");
        assert_eq!(nfc("a\u{307}\u{323}"), "\u{1ea1}\u{307}");
        assert_eq!(nfc("\u{212b}"), "\u{c5}"); // singleton decomposition
        assert_eq!(nfc("\u{1100}\u{1161}\u{11a8}"), "\u{ac01}"); // Hangul jamo
        assert_eq!(nfc("\u{ac00}\u{11a8}"), "\u{ac01}");
        assert_eq!(nfc("\u{ac01}"), "\u{ac01}");
        assert!(is_nfc("plain") && !is_nfc("e\u{301}"));
    }
}
