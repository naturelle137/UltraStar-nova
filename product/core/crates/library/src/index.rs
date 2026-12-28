// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Persistent index of a scan, one file per absolute library root, kept outside the library.
//! The header names the parser that wrote it: an index of other parsing rules is not used.

use crate::{Entry, Library, Meta, Parsed};
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};

const MAGIC: &str = "usn-library-index/5";

fn fnv(parts: &[&str]) -> u64 {
    parts.iter().flat_map(|p| p.bytes()).fold(0xcbf29ce484222325, |h, b| (h ^ u64::from(b)).wrapping_mul(0x100000001b3))
}

/// Identifies the code whose results the index caches.
fn rules() -> String {
    format!("{:016x}", fnv(&[include_str!("txt.rs"), include_str!("legacy.rs"), include_str!("lib.rs")]))
}

fn file_for(dir: &Path, root: &Path) -> PathBuf {
    dir.join(format!("{:016x}.idx", fnv(&[&root.to_string_lossy()])))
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

fn line(tag: &str, fields: &[&str]) -> String {
    fields.iter().fold(tag.to_string(), |l, f| l + "\t" + &esc(f)) + "\n"
}

/// The index directory must not lie inside the library (scans never write there).
pub fn save(dir: &Path, root: &Path, library: &Library) -> Result<(), String> {
    if resolve(dir).starts_with(root) {
        return Err("index directory lies inside the library root".into());
    }
    fs::create_dir_all(dir).map_err(|e| e.to_string())?;
    let mut text = line(MAGIC, &[&root.to_string_lossy(), &rules()]);
    for e in &library.songs {
        let valid = if e.valid { "1" } else { "0" };
        let [g, ed, t, l, y, d, n] = meta_fields(&e.meta);
        text += &line("S", &[&e.path, valid, &e.reasons.join(","), &e.artist, &e.title, &e.cover, &g, &ed, &t, &l, &y, &d, &n]);
    }
    for e in &library.audio {
        text += &line("A", &[&e.path]);
    }
    for (folder, p) in &library.parsed {
        let [g, ed, t, l, y, d, n] = meta_fields(&p.meta);
        let head = [folder.as_str(), &p.stamp, &p.reasons.join(","), &p.audio, &p.title, &p.artist, &p.cover];
        text += &line("P", &[&head[..], &[&g, &ed, &t, &l, &y, &d, &n]].concat());
        for r in &p.optional_refs {
            text += &line("O", &[r]);
        }
        for r in &p.other_refs {
            text += &line("R", &[r]);
        }
    }
    // a name per writer: an abandoned scan may still be saving while the next one does
    static WRITES: AtomicU64 = AtomicU64::new(0);
    let target = file_for(dir, root);
    let tmp = target.with_extension(format!("{}-{}.tmp", std::process::id(), WRITES.fetch_add(1, Ordering::Relaxed)));
    fs::write(&tmp, text).and_then(|()| fs::rename(&tmp, &target)).map_err(|e| {
        let _ = fs::remove_file(&tmp);
        e.to_string()
    })
}

fn join(l: &[String]) -> String {
    l.join(",")
}

/// `genre, edition, tags, language, year` of an entry as index fields.
fn meta_fields(m: &Meta) -> [String; 7] {
    [join(&m.genre), m.edition.clone(), join(&m.tags), join(&m.language), m.year.map(|y| y.to_string()).unwrap_or_default(),
        if m.duet { "1" } else { "0" }.to_string(), m.length_s.map(|l| l.to_string()).unwrap_or_default()]
}

fn meta_of(f: &[&str]) -> Meta {
    Meta { genre: list(f[0]), edition: f[1].to_string(), tags: list(f[2]), language: list(f[3]), year: f[4].parse().ok(), duet: f[5] == "1", length_s: f[6].parse().ok(), mood: Vec::new() }
}

fn list(s: &str) -> Vec<String> {
    s.split(',').filter(|r| !r.is_empty()).map(str::to_string).collect()
}

/// `None` when no usable index exists for `root`.
pub fn load(dir: &Path, root: &Path) -> Option<Library> {
    let text = fs::read_to_string(file_for(dir, root)).ok()?;
    let mut lines = text.lines().map(|l| l.split('\t').map(unesc).collect::<Vec<_>>());
    if lines.next()? != [MAGIC.to_string(), root.to_string_lossy().into_owned(), rules()] {
        return None;
    }
    let mut out = Library::default();
    let mut folder = String::new();
    for f in lines {
        let f: Vec<&str> = f.iter().map(String::as_str).collect();
        match f.as_slice() {
            ["S", path, valid, reasons, artist, title, cover, meta @ ..] if meta.len() == 7 => out.songs.push(Entry {
                path: path.to_string(),
                valid: *valid == "1",
                reasons: list(reasons),
                artist: artist.to_string(),
                title: title.to_string(),
                cover: cover.to_string(),
                meta: meta_of(meta),
                audio_only: false,
            }),
            ["A", path] => out.audio.push(Entry::audio(path.to_string())),
            ["P", name, stamp, reasons, audio, title, artist, cover, meta @ ..] if meta.len() == 7 => {
                folder = name.to_string();
                let p = Parsed {
                    stamp: stamp.to_string(),
                    reasons: list(reasons),
                    audio: audio.to_string(),
                    title: title.to_string(),
                    artist: artist.to_string(),
                    cover: cover.to_string(),
                    meta: meta_of(meta),
                    ..Parsed::default()
                };
                out.parsed.insert(folder.clone(), p);
            }
            ["O", r] => out.parsed.get_mut(&folder)?.optional_refs.push(r.to_string()),
            ["R", r] => out.parsed.get_mut(&folder)?.other_refs.push(r.to_string()),
            _ => return None,
        }
    }
    Some(out)
}
