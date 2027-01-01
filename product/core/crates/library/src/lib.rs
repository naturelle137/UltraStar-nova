// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Song library scan, verdicts and search index (ML-C5). Pure Rust, std only, no Godot
//! dependency (ADR-0028). Verdict rules and reason codes: tests/conformance/library/README.md.
//! A scan only reads: it never writes into the song folder.

pub mod filter;
pub mod fold;
pub mod genre;
mod platform;
mod foldtab;
pub mod index;
pub mod identity;
pub mod json;
mod legacy;
pub mod lyrics;
pub mod mood;
pub mod mood_weights;
pub mod search;
pub mod txt;

pub use txt::Meta;

use std::collections::{BTreeMap, HashSet};
use std::fs;
use std::path::{Component, Path, PathBuf};

/// One song folder of the library, or (`audio_only`) one plain audio file outside song folders.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Entry {
    /// Folder path relative to the scan root, `/`-separated.
    pub path: String,
    pub valid: bool,
    pub reasons: Vec<String>,
    pub artist: String,
    pub title: String,
    /// `#COVER` as written (relative to the song folder); empty when absent.
    pub cover: String,
    /// Genre, edition, tags, language and year of the header (the input of [`filter::Filter`]).
    pub meta: Meta,
    /// A plain MP3/WAV/FLAC/M4A file or MP4/M4V/MOV video without a `.txt`; `path` names the file,
    /// `title` is its stem. A video container without a demuxer carries [`VIDEO_UNSUPPORTED`].
    pub audio_only: bool,
}

impl Entry {
    fn audio(path: String) -> Self {
        let name = path.rsplit('/').next().unwrap_or_default();
        let title = name.rsplit_once('.').map_or(name, |(stem, _)| stem).to_string();
        let reasons = if is_unsupported_video(name) { vec![VIDEO_UNSUPPORTED.to_string()] } else { Vec::new() };
        Entry { path, valid: false, reasons, artist: String::new(), title, cover: String::new(), meta: Meta::default(), audio_only: true }
    }
}

/// Content of one parsed `.txt` and the file state it was read from.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Parsed {
    pub stamp: String,
    pub reasons: Vec<String>,
    pub audio: String,
    pub title: String,
    pub artist: String,
    pub cover: String,
    pub meta: Meta,
    pub optional_refs: Vec<String>,
    pub other_refs: Vec<String>,
}

impl Parsed {
    fn read(stamp: String, data: &[u8]) -> Self {
        let i = txt::check(data);
        Parsed {
            stamp,
            reasons: i.reasons.iter().map(|r| r.to_string()).collect(),
            audio: i.audio,
            title: i.title,
            artist: i.artist,
            cover: i.cover,
            meta: i.meta,
            optional_refs: i.optional_refs,
            other_refs: i.other_refs,
        }
    }
}

/// Reason of a video file in a container the product cannot decode (not fatal for the library).
pub const VIDEO_UNSUPPORTED: &str = "LIB-VIDEO-UNSUPPORTED";

/// Result of a scan; what the index keeps.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Library {
    /// One entry per song folder, sorted by path.
    pub songs: Vec<Entry>,
    /// Plain audio files in folders without a `.txt` that no song refers to, sorted by path.
    pub audio: Vec<Entry>,
    /// Song folder -> parsed `.txt`, reused while the file is unchanged.
    pub parsed: BTreeMap<String, Parsed>,
}

fn lib_fatal(code: &str) -> bool {
    matches!(
        code,
        "LIB-AUDIO-MISSING" | "LIB-AUDIO-EMPTY" | "LIB-FILE-UNREADABLE" | "LIB-SYMLINK-LOOP"
    )
}

/// True when a reason code makes the song unusable (`RC-*` by the codec verdict, `LIB-*` here).
pub fn is_fatal(code: &str) -> bool {
    if code.starts_with("RC-") { txt::is_fatal(code) } else { lib_fatal(code) }
}

fn is_txt(name: &str) -> bool {
    name.len() > 4 && name.get(name.len() - 4..).is_some_and(|e| e.eq_ignore_ascii_case(".txt"))
}

fn has_ext(name: &str, exts: &[&str]) -> bool {
    let n = name.to_lowercase();
    exts.iter().any(|e| n.ends_with(e))
}

fn is_audio(name: &str) -> bool {
    has_ext(name, &[".mp3", ".wav", ".flac", ".m4a"])
}

/// Video containers the product decoder demuxes (its default audio track plays live, PFS-30).
pub fn is_video(name: &str) -> bool {
    has_ext(name, &[".mp4", ".m4v", ".mov"])
}

/// Video containers without a demuxer: listed, with [`VIDEO_UNSUPPORTED`].
fn is_unsupported_video(name: &str) -> bool {
    has_ext(name, &[".avi", ".mkv", ".webm", ".wmv", ".flv", ".mpg", ".mpeg", ".ts", ".ogv", ".3gp"])
}

/// A file the scan lists as a song by itself: audio, or a video container (also one without demuxer).
pub fn is_media(name: &str) -> bool {
    is_audio(name) || is_video(name) || is_unsupported_video(name)
}

/// True when following the symlink chain from `p` never ends (self or cyclic link).
fn link_loop(p: &Path) -> bool {
    let mut cur = p.to_path_buf();
    let mut seen = HashSet::new();
    for _ in 0..40 {
        match fs::symlink_metadata(&cur) {
            Ok(m) if m.file_type().is_symlink() => {}
            _ => return false,
        }
        if !seen.insert(cur.clone()) {
            return true;
        }
        let Ok(target) = fs::read_link(&cur) else { return false };
        cur = cur.parent().map_or(target.clone(), |d| d.join(&target));
    }
    true
}

/// A relative file name inside the song folder (no `..`, no absolute path).
fn inside(dir: &Path, name: &str) -> Option<PathBuf> {
    let rel = Path::new(name);
    rel.components().all(|c| matches!(c, Component::Normal(_))).then(|| dir.join(rel))
}

/// Largest cover file offered for display.
pub const COVER_MAX_BYTES: u64 = 16 << 20;

/// Image file names the cover rungs accept (the product decoder reads them by content).
fn is_image(name: &str) -> bool {
    has_ext(name, &[".jpg", ".jpeg", ".png", ".webp", ".bmp"])
}

/// A cover candidate: readable, non-empty regular file of at most `COVER_MAX_BYTES`.
fn usable(p: &Path) -> bool {
    fs::metadata(p).is_ok_and(|m| m.is_file() && !platform::no_read_bits(&m) && (1..=COVER_MAX_BYTES).contains(&m.len()))
}

/// Which cover files of a folder a song may take (rung 2 of PFS-33).
#[derive(Clone, Copy)]
enum Rung<'a> {
    /// `<stem> [CO].*` only: loose media files share their folder with other songs.
    Own(&'a str),
    /// `cover.*` of the folder (album folder with several tracks).
    Folder,
    /// Any ` [CO]` file, `cover.*`, or the only image of the folder (song folder, one-media folder).
    Alone,
}

fn folder_cover(dir: &Path, rung: Rung) -> Option<PathBuf> {
    let mut images: Vec<(String, PathBuf)> = fs::read_dir(dir)
        .ok()?
        .flatten()
        .filter_map(|f| f.file_name().into_string().ok().map(|n| (n, f.path())))
        .filter(|(n, p)| is_image(n) && usable(p))
        .collect();
    images.sort();
    let stem_of = |n: &str| n.rsplit_once('.').map_or(n.to_lowercase(), |(s, _)| s.to_lowercase());
    let pick = |f: &dyn Fn(&str) -> bool| images.iter().find(|(n, _)| f(&stem_of(n))).map(|(_, p)| p.clone());
    match rung {
        Rung::Own(stem) => pick(&|s| s == format!("{} [co]", stem.to_lowercase())),
        Rung::Folder => pick(&|s| s == "cover"),
        Rung::Alone => pick(&|s| s.ends_with(" [co]")).or_else(|| pick(&|s| s == "cover")).or_else(|| (images.len() == 1).then(|| images[0].1.clone())),
    }
}

/// The cover image file of a scanned song: `#COVER` resolved inside the song folder, else
/// `<name> [CO].*`, `cover.*` or the only image of the folder (PFS-33). Each must be a readable,
/// non-empty regular file of at most `COVER_MAX_BYTES`. Says nothing about whether the content
/// decodes; a cover never changes the verdict of a song.
pub fn cover_file(root: &Path, e: &Entry) -> Option<PathBuf> {
    let base = root.join(&e.path);
    if !e.cover.is_empty() {
        if let Some(p) = inside(&base, &e.cover).filter(|p| usable(p)) {
            return Some(p);
        }
    }
    if e.audio_only {
        let stem = base.file_stem()?.to_str()?;
        let dir = base.parent()?;
        // alone in its own folder, a media file is the song of the folder
        let shared = if dir == root { None } else if media_in(dir) == 1 { Some(Rung::Alone) } else { Some(Rung::Folder) };
        folder_cover(dir, Rung::Own(stem)).or_else(|| shared.and_then(|r| folder_cover(dir, r)))
    } else {
        folder_cover(&base, Rung::Alone)
    }
}

fn media_in(dir: &Path) -> usize {
    let names = fs::read_dir(dir).into_iter().flatten().flatten().filter_map(|f| f.file_name().into_string().ok());
    names.filter(|n| is_audio(n) || is_video(n)).count()
}

/// The media file whose embedded picture is the last cover rung: the file of a bare entry, else the
/// first audio or video file of the song folder.
pub fn media_file(root: &Path, e: &Entry) -> Option<PathBuf> {
    let base = root.join(&e.path);
    if e.audio_only {
        return Some(base);
    }
    let mut names: Vec<String> = fs::read_dir(&base).ok()?.flatten().filter_map(|f| f.file_name().into_string().ok()).filter(|n| is_audio(n) || is_video(n)).collect();
    names.sort();
    names.first().map(|n| base.join(n))
}

/// A chart beside a plain file (issue #826): a song folder whose only fault is that its `.txt` names
/// no existing audio file, and that holds exactly one plain audio or video file. The player saved a
/// chart (for example from USDB) next to a file of their own; the preparation fits the chart to that
/// file's audio (the worker decides, PFS-53), and without a fitting chart the file is generated as
/// any plain file. Returns the entry of the plain file. [`scan`] itself keeps reporting the folder
/// as the song with the missing audio (the library verdicts of ML-C5).
pub fn chart_beside(root: &Path, e: &Entry) -> Option<Entry> {
    let fatal: Vec<&String> = e.reasons.iter().filter(|r| is_fatal(r)).collect();
    if e.audio_only || e.path.is_empty() || fatal.len() != 1 || fatal[0] != "LIB-AUDIO-MISSING" {
        return None;
    }
    let dir = root.join(&e.path);
    let mut media = fs::read_dir(&dir).ok()?.flatten().filter_map(|f| {
        let name = f.file_name().into_string().ok()?;
        (is_media(&name) && fs::metadata(f.path()).ok()?.is_file()).then_some(name)
    });
    let (file, rest) = (media.next()?, media.next());
    // a second media file would make the pairing a guess; unsupported containers are never prepared
    (rest.is_none() && !is_unsupported_video(&file)).then(|| Entry::audio(format!("{}/{file}", e.path)))
}

/// Reason for a referenced file that must exist (`audio`) or may be absent.
enum Probe {
    Ok,
    Missing,
    Empty,
    Unreadable,
}

fn probe(dir: &Path, name: &str) -> Probe {
    let Some(p) = inside(dir, name) else { return Probe::Missing };
    match fs::metadata(&p) {
        Ok(m) if m.is_dir() => Probe::Missing,
        Ok(m) if platform::no_read_bits(&m) => Probe::Unreadable,
        Ok(m) if m.len() == 0 => Probe::Empty,
        Ok(_) => Probe::Ok,
        Err(e) if e.kind() == std::io::ErrorKind::NotFound && !link_loop(&p) => Probe::Missing,
        Err(_) => Probe::Unreadable,
    }
}

fn push(reasons: &mut Vec<String>, code: &str) {
    if !reasons.iter().any(|r| r == code) {
        reasons.push(code.to_string());
    }
}

fn evaluate(
    dir: &Path,
    path: String,
    txt_name: &str,
    names: &[(String, bool)],
    previous: Option<&Parsed>,
    reads: &mut usize,
) -> (Entry, Option<Parsed>) {
    let mut e = Entry { path, valid: true, reasons: Vec::new(), artist: String::new(), title: String::new(), cover: String::new(), meta: Meta::default(), audio_only: false };
    let txt_path = dir.join(txt_name);
    let info = if link_loop(&txt_path) {
        push(&mut e.reasons, "LIB-SYMLINK-LOOP");
        None
    } else {
        match fs::metadata(&txt_path) {
            Ok(m) if !platform::no_read_bits(&m) => {
                // taken before the read: a change during the read shows up in the next scan
                let stamp = format!("{txt_name}/{}", platform::stamp(&m));
                match previous.filter(|p| p.stamp == stamp) {
                    Some(p) => Some(p.clone()),
                    None => fs::read(&txt_path).ok().map(|data| {
                        *reads += 1;
                        Parsed::read(stamp, &data)
                    }),
                }
            }
            _ => None,
        }
    };
    let Some(info) = info else {
        if e.reasons.is_empty() {
            push(&mut e.reasons, "LIB-FILE-UNREADABLE");
        }
        e.valid = false;
        return (e, None);
    };
    for r in &info.reasons {
        push(&mut e.reasons, r);
    }
    e.artist = info.artist.clone();
    e.title = info.title.clone();
    e.cover = info.cover.clone();
    e.meta = info.meta.clone();
    if !info.audio.is_empty() {
        match probe(dir, &info.audio) {
            Probe::Ok => {}
            Probe::Missing => push(&mut e.reasons, "LIB-AUDIO-MISSING"),
            Probe::Empty => push(&mut e.reasons, "LIB-AUDIO-EMPTY"),
            Probe::Unreadable => push(&mut e.reasons, "LIB-FILE-UNREADABLE"),
        }
    }
    if info.optional_refs.iter().any(|r| matches!(probe(dir, r), Probe::Missing)) {
        push(&mut e.reasons, "LIB-REF-MISSING");
    }
    // Leftover files: neither the song's `.txt`, a referenced file nor an audio file.
    let refs: HashSet<&str> = std::iter::once(info.audio.as_str())
        .chain(info.optional_refs.iter().chain(&info.other_refs).map(String::as_str))
        .collect();
    for (name, is_link_dir) in names {
        if *is_link_dir {
            push(&mut e.reasons, "LIB-SYMLINK-LOOP-SKIPPED");
        } else if name != txt_name && !is_audio(name) && !refs.contains(name.as_str()) {
            push(&mut e.reasons, "LIB-EXTRA-FILE");
        }
    }
    e.valid = !e.reasons.iter().any(|r| is_fatal(r));
    (e, Some(info))
}

fn walk(dir: &Path, rel: &str, previous: Option<&Library>, out: &mut Library, reads: &mut usize) -> std::io::Result<()> {
    let mut files: Vec<(String, bool)> = Vec::new(); // (name, symlink to directory or cyclic)
    let mut dirs: Vec<String> = Vec::new();
    for item in fs::read_dir(dir)? {
        let item = item?;
        let name = item.file_name().to_string_lossy().into_owned();
        let ft = item.file_type()?;
        if ft.is_dir() {
            dirs.push(name);
        } else if ft.is_symlink() {
            let p = dir.join(&name);
            let skipped = link_loop(&p) && !is_txt(&name) || fs::metadata(&p).is_ok_and(|m| m.is_dir());
            files.push((name, skipped));
        } else {
            files.push((name, false));
        }
    }
    files.sort();
    dirs.sort();
    let join = |name: &str| if rel.is_empty() { name.to_string() } else { format!("{rel}/{name}") };
    match files.iter().find(|(n, _)| is_txt(n)) {
        Some((txt_name, _)) => {
            if !rel.is_empty() {
                let cached = previous.and_then(|p| p.parsed.get(rel));
                let (entry, parsed) = evaluate(dir, rel.to_string(), txt_name, &files, cached, reads);
                out.songs.push(entry);
                if let Some(p) = parsed {
                    out.parsed.insert(rel.to_string(), p);
                }
            }
        }
        None => {
            let media = |pick: fn(&str) -> bool| {
                files
                    .iter()
                    .filter(|(n, skipped)| !skipped && pick(n) && fs::metadata(dir.join(n)).is_ok_and(|m| m.is_file()))
                    .map(|(n, _)| Entry::audio(join(n)))
                    .collect::<Vec<_>>()
            };
            // a video is a song only where it is the folder's only media (PFS-30)
            let mut found = media(is_audio);
            if found.is_empty() {
                found = media(is_video);
            }
            if found.is_empty() {
                found = media(is_unsupported_video);
            }
            out.audio.extend(found);
        }
    }
    for d in dirs {
        // An unreadable sub folder is skipped, not fatal for the library.
        let _ = walk(&dir.join(&d), &join(&d), previous, out, reads);
    }
    Ok(())
}

/// Scan `root`: one entry per song folder (a folder holding a `.txt`), sorted by path. Songs
/// whose `.txt` the codec accepts (also with a fatal file-level fault such as missing audio)
/// sharing artist and title with an earlier path carry `LIB-DUPLICATE`.
pub fn scan(root: &Path) -> Result<Vec<Entry>, String> {
    Ok(rescan(root, None)?.0.songs)
}

/// Scan `root`, reusing `previous` for every `.txt` whose file state is unchanged. Referenced
/// files are always looked at again. Also returns the number of `.txt` files read and parsed.
pub fn rescan(root: &Path, previous: Option<&Library>) -> Result<(Library, usize), String> {
    let mut out = Library::default();
    let mut reads = 0;
    walk(root, "", previous, &mut out, &mut reads).map_err(|e| format!("{}: {e}", root.display()))?;
    out.songs.sort_by(|a, b| a.path.cmp(&b.path));
    let referenced: HashSet<String> = out
        .parsed
        .iter()
        .flat_map(|(folder, p)| {
            std::iter::once(&p.audio)
                .chain(&p.optional_refs)
                .chain(&p.other_refs)
                .map(move |r| format!("{folder}/{r}"))
        })
        .collect();
    out.audio.retain(|e| !referenced.contains(&e.path));
    out.audio.sort_by(|a, b| a.path.cmp(&b.path));
    let mut seen = HashSet::new();
    let accepted = |e: &Entry| {
        !e.title.is_empty() && !e.reasons.iter().any(|r| r.starts_with("RC-") && txt::is_fatal(r))
    };
    for e in out.songs.iter_mut().filter(|e| accepted(e)) {
        if !seen.insert((fold::fold(&e.artist), fold::fold(&e.title))) {
            push(&mut e.reasons, "LIB-DUPLICATE");
        }
    }
    Ok((out, reads))
}
