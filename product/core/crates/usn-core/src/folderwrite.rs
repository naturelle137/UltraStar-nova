// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! The prepared UltraStar `.txt` in the song folder (PFS-45, ADR-0032 C-21): a song prepared from
//! a bare audio file becomes a classic song other UltraStar games read.
//!
//! The file is `<Artist> - <Title>.txt` with `#PROVIDEDBY:UltraStar nova` and the application
//! header `#USNOVA-GENERATED:<pipeline id>`. It is written to a temporary file in the folder and
//! linked or renamed into place. A file without the application header is never overwritten or
//! deleted; the kept stems (`<name> [INSTR].flac`, `<name> [VOC].flac`, PFS-43) follow the same
//! rule: they are written only beside a `.txt` of ours, replace only files that `.txt` replaced,
//! and without them the written `.txt` carries no `#INSTRUMENTAL`/`#VOCALS`. A folder that is not writable, the library root and a folder with other media files
//! (they would vanish from the list behind one `.txt`) keep the store copy only.

use std::fs::{self, File};
use std::io::Write;
use std::path::{Path, PathBuf};

/// Application header: marks a `.txt` this game wrote; its value is the pipeline id.
pub const HEADER: &str = "USNOVA-GENERATED";
/// `#PROVIDEDBY` of a written file.
pub const PROVIDED_BY: &str = "UltraStar nova";
/// Catalogue id of the event for a name clash with a file the game did not write.
pub const FOREIGN: &str = "songs.folder-file-foreign";

/// What became of the folder copy; the store copy exists in every case.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Outcome {
    Written(PathBuf),
    /// A `.txt` without the application header is in the way: nothing was written.
    Foreign,
    /// Not writable.
    ReadOnly,
    /// Not an own folder (library root, other media beside the audio file).
    Shared,
}

fn is_txt(name: &str) -> bool {
    name.len() > 4 && name.get(name.len() - 4..).is_some_and(|e| e.eq_ignore_ascii_case(".txt"))
}

/// True when the header block of `text` carries the application header.
pub fn ours(text: &[u8]) -> bool {
    let tag = format!("#{HEADER}:");
    text.split(|b| *b == b'\n').take_while(|l| l.starts_with(b"#")).any(|l| l.starts_with(tag.as_bytes()))
}

/// `txt` with `#PROVIDEDBY` and the application header after its `#VERSION` line (kept when present).
pub fn stamp(txt: &[u8], pipeline: &str) -> Vec<u8> {
    let eol: &[u8] = if txt.windows(2).any(|w| w == b"\r\n") { b"\r\n" } else { b"\n" };
    let head: Vec<&[u8]> = txt.split(|b| *b == b'\n').take_while(|l| l.starts_with(b"#")).collect();
    let has = |tag: &str| head.iter().any(|l| l.starts_with(format!("#{tag}:").as_bytes()));
    let mut add = Vec::new();
    if !has("PROVIDEDBY") {
        add.extend_from_slice(format!("#PROVIDEDBY:{PROVIDED_BY}").as_bytes());
        add.extend_from_slice(eol);
    }
    if !has(HEADER) {
        add.extend_from_slice(format!("#{HEADER}:{pipeline}").as_bytes());
        add.extend_from_slice(eol);
    }
    let at = if head.first().is_some_and(|l| l.starts_with(b"#VERSION:")) {
        txt.iter().position(|b| *b == b'\n').map_or(txt.len(), |i| i + 1)
    } else {
        0
    };
    let mut out = txt[..at].to_vec();
    if at > 0 && !out.ends_with(b"\n") {
        out.extend_from_slice(eol);
    }
    out.extend_from_slice(&add);
    out.extend_from_slice(&txt[at..]);
    out
}

/// `txt` with `#VIDEO` naming `audio_name` and `#VIDEOGAP:0` when that file is a video container
/// and the header has neither: a bare video is its own picture (PFS-30). Tags present are kept.
pub fn with_video(txt: &[u8], audio_name: &str) -> Vec<u8> {
    if !usn_library::is_video(audio_name) {
        return txt.to_vec();
    }
    let eol: &[u8] = if txt.windows(2).any(|w| w == b"\r\n") { b"\r\n" } else { b"\n" };
    let head: Vec<&[u8]> = txt.split(|b| *b == b'\n').take_while(|l| l.starts_with(b"#")).collect();
    let has = |tag: &str| head.iter().any(|l| l.starts_with(format!("#{tag}:").as_bytes()));
    let mut add = Vec::new();
    if !has("VIDEO") {
        add.extend_from_slice(format!("#VIDEO:{audio_name}").as_bytes());
        add.extend_from_slice(eol);
    }
    if !has("VIDEOGAP") {
        add.extend_from_slice(b"#VIDEOGAP:0");
        add.extend_from_slice(eol);
    }
    let at: usize = head.iter().map(|l| l.len() + 1).sum::<usize>().min(txt.len());
    let mut out = txt[..at].to_vec();
    if at > 0 && !out.ends_with(b"\n") {
        out.extend_from_slice(eol);
    }
    out.extend_from_slice(&add);
    out.extend_from_slice(&txt[at..]);
    out
}

pub(crate) fn header_value(txt: &[u8], tag: &str) -> Option<String> {
    let key = format!("#{tag}:");
    let line = txt.split(|b| *b == b'\n').take_while(|l| l.starts_with(b"#")).find(|l| l.starts_with(key.as_bytes()))?;
    let v = String::from_utf8_lossy(&line[key.len()..]);
    let v = v.trim();
    (!v.is_empty()).then(|| v.to_string())
}

/// `<Artist> - <Title>.txt`, safe as a file name on every file system.
pub fn file_name(txt: &[u8]) -> String {
    let clean = |s: String| -> String {
        let s: String = s.chars().map(|c| if c.is_control() || "/\\:*?\"<>|".contains(c) { '_' } else { c }).collect();
        s.trim_matches(|c: char| c == ' ' || c == '.').chars().take(100).collect()
    };
    let title = header_value(txt, "TITLE").map(clean).filter(|t| !t.is_empty()).unwrap_or_else(|| "song".into());
    match header_value(txt, "ARTIST").map(clean).filter(|a| !a.is_empty()) {
        Some(a) => format!("{a} - {title}.txt"),
        None => format!("{title}.txt"),
    }
}

/// `text` without its `#INSTRUMENTAL` and `#VOCALS` lines.
pub(crate) fn without_stems(text: &[u8]) -> Vec<u8> {
    let mut head = true;
    let mut out = Vec::with_capacity(text.len());
    for line in text.split_inclusive(|b| *b == b'\n') {
        head &= line.starts_with(b"#");
        if !(head && (line.starts_with(b"#INSTRUMENTAL:") || line.starts_with(b"#VOCALS:"))) {
            out.extend_from_slice(line);
        }
    }
    out
}

/// Copy `from` to `to` through a temporary file; `replace`: an existing `to` is ours and goes.
pub(crate) fn place(from: &Path, to: &Path, replace: bool) -> bool {
    let (Some(dir), Some(name)) = (to.parent(), to.file_name().and_then(|n| n.to_str())) else { return false };
    let tmp = dir.join(format!(".{name}.{}.usn-tmp", std::process::id()));
    let copied = File::open(from).and_then(|mut src| {
        let mut dst = File::options().write(true).create_new(true).open(&tmp)?;
        std::io::copy(&mut src, &mut dst)?;
        dst.sync_all()
    });
    let placed = copied.is_ok()
        && if replace {
            fs::rename(&tmp, to).is_ok()
        } else {
            fs::hard_link(&tmp, to).is_ok() && fs::remove_file(&tmp).is_ok()
        };
    if !placed {
        let _ = fs::remove_file(&tmp);
    }
    placed
}

/// Write the prepared `txt` (the store copy) and its `stems` (store files) next to `audio`, a file below `root`.
pub fn write(root: &Path, audio: &Path, txt: &[u8], pipeline: &str, stems: &[PathBuf]) -> Outcome {
    let (Some(dir), Some(audio_name)) = (audio.parent(), audio.file_name().and_then(|n| n.to_str())) else { return Outcome::Shared };
    if dir.canonicalize().ok() == root.canonicalize().ok() {
        return Outcome::Shared;
    }
    let mut text = with_video(&stamp(txt, pipeline), audio_name);
    let name = file_name(&text);
    let Ok(listing) = fs::read_dir(dir) else { return Outcome::ReadOnly };
    let mut replace = false;
    let mut stem_present = false;
    for item in listing.filter_map(Result::ok) {
        let other = item.file_name().to_string_lossy().into_owned();
        if other == audio_name {
            continue;
        }
        if stems.iter().any(|s| s.file_name().is_some_and(|n| *n == *other)) {
            stem_present = true;
            continue;
        }
        if usn_library::is_media(&other) {
            return Outcome::Shared;
        }
        if is_txt(&other) {
            // only a file of ours under the very name is replaced
            if other != name || !fs::read(item.path()).is_ok_and(|b| ours(&b)) {
                return Outcome::Foreign;
            }
            replace = true;
        }
    }
    if stem_present && !replace {
        return Outcome::Shared; // a file under a stem's name that we did not write: foreign media
    }
    let mut placed_stems = Vec::new();
    for stem in stems {
        let to = stem.file_name().map(|n| dir.join(n));
        if to.as_ref().is_some_and(|to| place(stem, to, replace && to.is_file())) {
            placed_stems.extend(to);
        } else {
            // a stem that cannot be kept: no stem is referenced, those placed are removed again
            for p in &placed_stems {
                let _ = fs::remove_file(p);
            }
            placed_stems.clear();
            break;
        }
    }
    if stems.is_empty() || placed_stems.len() != stems.len() {
        text = without_stems(&text);
    }
    let target = dir.join(&name);
    let tmp = dir.join(format!(".{name}.{}.usn-tmp", std::process::id()));
    let written = File::options().write(true).create_new(true).open(&tmp).and_then(|mut f| {
        f.write_all(&text)?;
        f.sync_all()
    });
    if written.is_err() {
        let _ = fs::remove_file(&tmp);
        return Outcome::ReadOnly;
    }
    let placed = if replace {
        fs::rename(&tmp, &target)
    } else {
        // linking fails when the name appeared meanwhile; file systems without links fall back to a rename
        match fs::hard_link(&tmp, &target) {
            Ok(()) => fs::remove_file(&tmp),
            Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists => {
                let _ = fs::remove_file(&tmp);
                return Outcome::Foreign;
            }
            Err(_) if target.symlink_metadata().is_ok() => {
                let _ = fs::remove_file(&tmp);
                return Outcome::Foreign;
            }
            Err(_) => fs::rename(&tmp, &target),
        }
    };
    if placed.is_err() {
        let _ = fs::remove_file(&tmp);
        return Outcome::ReadOnly;
    }
    Outcome::Written(target)
}

#[cfg(test)]
mod tests {
    use super::*;

    const TXT: &[u8] = b"#VERSION:1.1.0\n#TITLE:Tune\n#ARTIST:Some Band\n#AUDIO:tune.wav\n#BPM:300\n#GAP:0\n: 0 4 0 la\nE\n";

    fn scratch(tag: &str) -> PathBuf {
        let d = std::env::temp_dir().join(format!("usn-folderwrite-{tag}-{}", std::process::id()));
        let _ = fs::remove_dir_all(&d);
        fs::create_dir_all(d.join("lib/song")).unwrap();
        fs::write(d.join("lib/song/tune.wav"), b"RIFF").unwrap();
        d
    }

    #[test]
    fn a_video_container_gets_video_and_videogap_after_the_header_and_other_audio_none() {
        let t = b"#VERSION:1.1.0\n#TITLE:T\n#AUDIO:a.mp4\n#BPM:300\n: 0 4 0 la\nE\n";
        let out = with_video(t, "a.mp4");
        assert_eq!(out, b"#VERSION:1.1.0\n#TITLE:T\n#AUDIO:a.mp4\n#BPM:300\n#VIDEO:a.mp4\n#VIDEOGAP:0\n: 0 4 0 la\nE\n");
        assert_eq!(with_video(&out, "a.mp4"), out, "idempotent");
        assert_eq!(with_video(t, "a.wav"), t);
        let own = b"#TITLE:T\n#VIDEO:other.mp4\n#VIDEOGAP:3\n: 0 4 0 la\nE\n";
        assert_eq!(with_video(own, "a.mp4"), own, "tags of the song are kept");
        let d = scratch("video");
        let (root, dir) = (d.join("lib"), d.join("lib/song"));
        fs::rename(dir.join("tune.wav"), dir.join("tune.mp4")).unwrap();
        let Outcome::Written(path) = write(&root, &dir.join("tune.mp4"), TXT, "p", &[]) else { panic!() };
        let text = String::from_utf8(fs::read(path).unwrap()).unwrap();
        assert!(text.contains("#VIDEO:tune.mp4\n#VIDEOGAP:0\n"), "{text}");
        fs::remove_dir_all(&d).unwrap();
    }

    #[test]
    fn stamped_header_names_and_replaces_only_its_own_file() {
        let d = scratch("own");
        let (root, dir) = (d.join("lib"), d.join("lib/song"));
        let out = write(&root, &dir.join("tune.wav"), TXT, "usn-prep/1", &[]);
        let Outcome::Written(path) = out else { panic!("{out:?}") };
        assert_eq!(path, dir.join("Some Band - Tune.txt"));
        let text = fs::read(&path).unwrap();
        assert!(text.starts_with(b"#VERSION:1.1.0\n#PROVIDEDBY:UltraStar nova\n#USNOVA-GENERATED:usn-prep/1\n#TITLE:Tune\n"));
        assert!(ours(&text) && !ours(TXT));
        // again: our own file is replaced, nothing else is left behind
        assert!(matches!(write(&root, &dir.join("tune.wav"), TXT, "usn-prep/2", &[]), Outcome::Written(_)));
        assert!(ours(&fs::read(&path).unwrap()));
        let names: Vec<_> = fs::read_dir(&dir).unwrap().map(|e| e.unwrap().file_name()).collect();
        assert_eq!(names.len(), 2, "{names:?}");
        fs::remove_dir_all(&d).unwrap();
    }

    #[test]
    fn a_foreign_file_is_never_touched() {
        let d = scratch("foreign");
        let (root, dir) = (d.join("lib"), d.join("lib/song"));
        for name in ["Some Band - Tune.txt", "other.txt"] {
            let foreign = dir.join(name);
            fs::write(&foreign, b"#TITLE:mine\n").unwrap();
            assert_eq!(write(&root, &dir.join("tune.wav"), TXT, "p", &[]), Outcome::Foreign);
            assert_eq!(fs::read(&foreign).unwrap(), b"#TITLE:mine\n");
            assert_eq!(fs::read_dir(&dir).unwrap().count(), 2, "nothing else was written");
            fs::remove_file(&foreign).unwrap();
        }
        fs::remove_dir_all(&d).unwrap();
    }

    #[test]
    fn a_read_only_folder_the_root_and_a_shared_folder_are_skipped() {
        let d = scratch("skip");
        let (root, dir) = (d.join("lib"), d.join("lib/song"));
        fs::write(root.join("bare.wav"), b"RIFF").unwrap();
        assert_eq!(write(&root, &root.join("bare.wav"), TXT, "p", &[]), Outcome::Shared);
        fs::write(dir.join("second.mp3"), b"ID3").unwrap();
        assert_eq!(write(&root, &dir.join("tune.wav"), TXT, "p", &[]), Outcome::Shared);
        fs::remove_file(dir.join("second.mp3")).unwrap();
        let mut mode = fs::metadata(&dir).unwrap().permissions();
        mode.set_readonly(true);
        fs::set_permissions(&dir, mode.clone()).unwrap();
        let out = write(&root, &dir.join("tune.wav"), TXT, "p", &[]);
        // root may write regardless of the mode bits
        if File::create(dir.join("probe")).is_err() {
            assert_eq!(out, Outcome::ReadOnly);
        }
        mode.set_readonly(false);
        fs::set_permissions(&dir, mode).unwrap();
        fs::remove_dir_all(&d).unwrap();
    }

    const STEMMED: &[u8] = b"#VERSION:1.1.0\n#TITLE:Tune\n#ARTIST:Some Band\n#AUDIO:tune.wav\n#INSTRUMENTAL:tune [INSTR].flac\n#VOCALS:tune [VOC].flac\n#BPM:300\n#GAP:0\n: 0 4 0 la\nE\n";

    fn stems(d: &Path) -> Vec<PathBuf> {
        fs::create_dir_all(d.join("store")).unwrap();
        ["tune [INSTR].flac", "tune [VOC].flac"].map(|n| {
            fs::write(d.join("store").join(n), b"fLaC new").unwrap();
            d.join("store").join(n)
        }).to_vec()
    }

    #[test]
    fn stems_are_written_beside_the_txt_and_only_our_own_are_replaced() {
        let d = scratch("stems");
        let (root, dir) = (d.join("lib"), d.join("lib/song"));
        let kept = stems(&d);
        assert!(matches!(write(&root, &dir.join("tune.wav"), STEMMED, "p", &kept), Outcome::Written(_)));
        for n in ["tune [INSTR].flac", "tune [VOC].flac"] {
            assert_eq!(fs::read(dir.join(n)).unwrap(), b"fLaC new");
        }
        let text = fs::read(dir.join("Some Band - Tune.txt")).unwrap();
        assert!(text.windows(14).any(|w| w == b"#INSTRUMENTAL:") && text.windows(7).any(|w| w == b"#VOCALS"));
        // again: our stems are replaced (the folder is still ours although it holds FLAC files now)
        fs::write(d.join("store/tune [VOC].flac"), b"fLaC newer").unwrap();
        assert!(matches!(write(&root, &dir.join("tune.wav"), STEMMED, "p", &kept), Outcome::Written(_)));
        assert_eq!(fs::read(dir.join("tune [VOC].flac")).unwrap(), b"fLaC newer");
        assert_eq!(fs::read_dir(&dir).unwrap().count(), 4, "no temporary file is left");
        // a file the game did not write under a stem's name: nothing is written
        fs::remove_file(dir.join("Some Band - Tune.txt")).unwrap();
        fs::write(dir.join("tune [INSTR].flac"), b"mine").unwrap();
        assert_eq!(write(&root, &dir.join("tune.wav"), STEMMED, "p", &kept), Outcome::Shared);
        assert_eq!(fs::read(dir.join("tune [INSTR].flac")).unwrap(), b"mine");
        assert!(!dir.join("Some Band - Tune.txt").exists());
        fs::remove_dir_all(&d).unwrap();
    }

    #[test]
    fn a_stem_that_cannot_be_kept_is_not_referenced() {
        let d = scratch("nostem");
        let (root, dir) = (d.join("lib"), d.join("lib/song"));
        let mut kept = stems(&d);
        fs::remove_file(&kept[1]).unwrap();
        let Outcome::Written(path) = write(&root, &dir.join("tune.wav"), STEMMED, "p", &kept) else { panic!() };
        let text = fs::read_to_string(path).unwrap();
        assert!(!text.contains("INSTRUMENTAL") && !text.contains("VOCALS") && text.contains("#BPM:300"));
        assert_eq!(fs::read_dir(&dir).unwrap().count(), 2, "the stem placed first was taken back");
        kept.clear();
        assert!(matches!(write(&root, &dir.join("tune.wav"), STEMMED, "p", &kept), Outcome::Written(_)));
        fs::remove_dir_all(&d).unwrap();
    }

    #[test]
    fn the_written_file_reads_like_the_prepared_one() {
        // KPI-16: the Rust codec reads the written file (the Python codec: tools/tests/test_codec.py)
        let plain = crate::song::Song::from_txt(TXT).unwrap();
        let stamped = crate::song::Song::from_txt(&stamp(TXT, "usn-prep/1")).unwrap();
        assert_eq!((stamped.note_count(), plain.note_count()), (1, 1));
    }

    #[test]
    fn file_names_are_safe() {
        assert_eq!(file_name(b"#TITLE:A/B: C?\n#ARTIST: ..X.\n"), "X - A_B_ C_.txt");
        assert_eq!(file_name(b"#TITLE:Only\n"), "Only.txt");
        assert_eq!(file_name(b"#BPM:1\n"), "song.txt");
    }
}
