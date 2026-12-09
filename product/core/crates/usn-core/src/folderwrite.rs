// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! The prepared UltraStar `.txt` in the song folder (PFS-45, ADR-0032 C-21): a song prepared from
//! a bare audio file becomes a classic song other UltraStar games read.
//!
//! The file is `<Artist> - <Title>.txt` with `#PROVIDEDBY:UltraStar nova` and the application
//! header `#USNOVA-GENERATED:<pipeline id>`. It is written to a temporary file in the folder and
//! linked or renamed into place. A file without the application header is never overwritten or
//! deleted; a folder that is not writable, the library root and a folder with other media files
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

fn header_value(txt: &[u8], tag: &str) -> Option<String> {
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

/// Write the prepared `txt` (the store copy) next to `audio`, a file below `root`.
pub fn write(root: &Path, audio: &Path, txt: &[u8], pipeline: &str) -> Outcome {
    let (Some(dir), Some(audio_name)) = (audio.parent(), audio.file_name().and_then(|n| n.to_str())) else { return Outcome::Shared };
    if dir.canonicalize().ok() == root.canonicalize().ok() {
        return Outcome::Shared;
    }
    let text = stamp(txt, pipeline);
    let name = file_name(&text);
    let Ok(listing) = fs::read_dir(dir) else { return Outcome::ReadOnly };
    let mut replace = false;
    for item in listing.filter_map(Result::ok) {
        let other = item.file_name().to_string_lossy().into_owned();
        if other == audio_name {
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
    fn stamped_header_names_and_replaces_only_its_own_file() {
        let d = scratch("own");
        let (root, dir) = (d.join("lib"), d.join("lib/song"));
        let out = write(&root, &dir.join("tune.wav"), TXT, "usn-prep/1");
        let Outcome::Written(path) = out else { panic!("{out:?}") };
        assert_eq!(path, dir.join("Some Band - Tune.txt"));
        let text = fs::read(&path).unwrap();
        assert!(text.starts_with(b"#VERSION:1.1.0\n#PROVIDEDBY:UltraStar nova\n#USNOVA-GENERATED:usn-prep/1\n#TITLE:Tune\n"));
        assert!(ours(&text) && !ours(TXT));
        // again: our own file is replaced, nothing else is left behind
        assert!(matches!(write(&root, &dir.join("tune.wav"), TXT, "usn-prep/2"), Outcome::Written(_)));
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
            assert_eq!(write(&root, &dir.join("tune.wav"), TXT, "p"), Outcome::Foreign);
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
        assert_eq!(write(&root, &root.join("bare.wav"), TXT, "p"), Outcome::Shared);
        fs::write(dir.join("second.mp3"), b"ID3").unwrap();
        assert_eq!(write(&root, &dir.join("tune.wav"), TXT, "p"), Outcome::Shared);
        fs::remove_file(dir.join("second.mp3")).unwrap();
        let mut mode = fs::metadata(&dir).unwrap().permissions();
        mode.set_readonly(true);
        fs::set_permissions(&dir, mode.clone()).unwrap();
        let out = write(&root, &dir.join("tune.wav"), TXT, "p");
        // root may write regardless of the mode bits
        if File::create(dir.join("probe")).is_err() {
            assert_eq!(out, Outcome::ReadOnly);
        }
        mode.set_readonly(false);
        fs::set_permissions(&dir, mode).unwrap();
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
