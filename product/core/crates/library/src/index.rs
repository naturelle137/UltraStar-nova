// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Persistent index of a scan, one file per absolute library root, kept outside the library.

use crate::Entry;
use std::fs;
use std::path::{Path, PathBuf};

const MAGIC: &str = "usn-library-index/2";

fn file_for(dir: &Path, root: &Path) -> PathBuf {
    let mut h: u64 = 0xcbf29ce484222325; // FNV-1a over the root path
    for b in root.to_string_lossy().bytes() {
        h = (h ^ u64::from(b)).wrapping_mul(0x100000001b3);
    }
    dir.join(format!("{h:016x}.idx"))
}

fn esc(s: &str) -> String {
    s.replace('\\', "\\\\").replace('\t', "\\t").replace('\n', "\\n").replace('\r', "\\r")
}

fn unesc(s: &str) -> String {
    let mut o = String::with_capacity(s.len());
    let mut it = s.chars();
    while let Some(c) = it.next() {
        if c != '\\' {
            o.push(c);
            continue;
        }
        match it.next() {
            Some('t') => o.push('\t'),
            Some('n') => o.push('\n'),
            Some('r') => o.push('\r'),
            Some(c) => o.push(c),
            None => {}
        }
    }
    o
}

/// Absolute form of `p` with its longest existing prefix canonicalised (symlinks resolved).
fn resolve(p: &Path) -> PathBuf {
    let abs = std::path::absolute(p).unwrap_or_else(|_| p.to_path_buf());
    let mut rest = Vec::new();
    let mut cur = abs.as_path();
    loop {
        if let Ok(c) = cur.canonicalize() {
            return rest.iter().rev().fold(c, |acc, n| acc.join(n));
        }
        match (cur.parent(), cur.file_name()) {
            (Some(parent), Some(name)) => {
                rest.push(name.to_os_string());
                cur = parent;
            }
            _ => return abs,
        }
    }
}

/// The index directory must not lie inside the library (scans never write there).
pub fn save(dir: &Path, root: &Path, entries: &[Entry]) -> Result<(), String> {
    if resolve(dir).starts_with(root) {
        return Err("index directory lies inside the library root".into());
    }
    fs::create_dir_all(dir).map_err(|e| e.to_string())?;
    let mut text = format!("{MAGIC}\t{}\n", esc(&root.to_string_lossy()));
    for e in entries {
        text += &format!(
            "{}\t{}\t{}\t{}\t{}\t{}\n",
            esc(&e.path),
            u8::from(e.valid),
            esc(&e.reasons.join(",")),
            esc(&e.artist),
            esc(&e.title),
            esc(&e.cover)
        );
    }
    let target = file_for(dir, root);
    let tmp = target.with_extension("tmp");
    fs::write(&tmp, text).and_then(|()| fs::rename(&tmp, &target)).map_err(|e| e.to_string())
}

/// `None` when no usable index exists for `root`.
pub fn load(dir: &Path, root: &Path) -> Option<Vec<Entry>> {
    let text = fs::read_to_string(file_for(dir, root)).ok()?;
    let mut lines = text.lines();
    let head: Vec<&str> = lines.next()?.split('\t').collect();
    if head.first() != Some(&MAGIC) || head.get(1).map(|r| unesc(r)) != Some(root.to_string_lossy().into_owned()) {
        return None;
    }
    lines
        .map(|l| {
            let f: Vec<&str> = l.split('\t').collect();
            let [path, valid, reasons, artist, title, cover] = f.as_slice() else { return None };
            Some(Entry {
                path: unesc(path),
                valid: *valid == "1",
                reasons: unesc(reasons).split(',').filter(|r| !r.is_empty()).map(str::to_string).collect(),
                artist: unesc(artist),
                title: unesc(title),
                cover: unesc(cover),
            })
        })
        .collect()
}
