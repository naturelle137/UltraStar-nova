// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Scan, verdict, index and search on generated synthetic trees (no corpus, no real lyrics).
//! Trees live under `USN_WORK_DIR`, else cargo's per-target scratch dir.

use std::fs;
use std::path::{Path, PathBuf};
use usn_library::{fold::fold, index, scan, search::search, txt};

const SONG: &str = "#VERSION:1.0.0\n#TITLE:Synthetic One\n#ARTIST:Gen Erator\n#AUDIO:a.wav\n#BPM:120\n#GAP:0\n: 0 4 0 la\n- 8\n* 8 4 2 la\nE\n";

fn scratch(name: &str) -> PathBuf {
    let base = std::env::var_os("USN_WORK_DIR")
        .map_or_else(|| PathBuf::from(env!("CARGO_TARGET_TMPDIR")), PathBuf::from);
    let d = base.join(format!("usn-library-test-{name}"));
    let _ = fs::remove_dir_all(&d);
    fs::create_dir_all(&d).unwrap();
    d
}

fn song(root: &Path, dir: &str, txt: &str, audio: Option<&[u8]>) {
    let txt = &txt.replace("Synthetic One", &format!("Synthetic {dir}")); // unique: no duplicates
    let d = root.join(dir);
    fs::create_dir_all(&d).unwrap();
    fs::write(d.join("s.txt"), txt).unwrap();
    if let Some(a) = audio {
        fs::write(d.join("a.wav"), a).unwrap();
    }
}

fn reasons(root: &Path, dir: &str) -> (bool, Vec<String>) {
    let e = scan(root).unwrap().into_iter().find(|e| e.path == dir).unwrap();
    (e.valid, e.reasons)
}

#[test]
fn verdicts() {
    let root = scratch("verdicts");
    song(&root, "ok", SONG, Some(b"x"));
    song(&root, "no-audio", SONG, None);
    song(&root, "empty-audio", SONG, Some(b""));
    song(&root, "extra", SONG, Some(b"x"));
    fs::write(root.join("extra/notes.dat"), "y").unwrap();
    song(&root, "traversal", &SONG.replace("a.wav", "../ok/a.wav"), Some(b"x"));
    assert_eq!(reasons(&root, "ok"), (true, vec![]));
    assert_eq!(reasons(&root, "no-audio"), (false, vec!["LIB-AUDIO-MISSING".to_string()]));
    assert_eq!(reasons(&root, "empty-audio"), (false, vec!["LIB-AUDIO-EMPTY".to_string()]));
    assert_eq!(reasons(&root, "extra"), (true, vec!["LIB-EXTRA-FILE".to_string()]));
    assert_eq!(reasons(&root, "traversal").1, vec!["LIB-AUDIO-MISSING".to_string()]);
}

#[cfg(unix)]
#[test]
fn symlinks_and_unreadable() {
    use std::os::unix::fs::{symlink, PermissionsExt};
    let root = scratch("links");
    song(&root, "loop-dir", SONG, Some(b"x"));
    symlink(".", root.join("loop-dir/loop")).unwrap();
    symlink("..", root.join("loop-dir/up")).unwrap();
    fs::create_dir_all(root.join("self")).unwrap();
    symlink("s.txt", root.join("self/s.txt")).unwrap();
    song(&root, "locked", SONG, Some(b"x"));
    fs::set_permissions(root.join("locked/s.txt"), fs::Permissions::from_mode(0)).unwrap();
    assert_eq!(reasons(&root, "loop-dir"), (true, vec!["LIB-SYMLINK-LOOP-SKIPPED".to_string()]));
    assert_eq!(reasons(&root, "self"), (false, vec!["LIB-SYMLINK-LOOP".to_string()]));
    assert_eq!(reasons(&root, "locked"), (false, vec!["LIB-FILE-UNREADABLE".to_string()]));
    fs::set_permissions(root.join("locked/s.txt"), fs::Permissions::from_mode(0o600)).unwrap();
}

#[test]
fn scan_is_read_only_and_flags_duplicates() {
    let root = scratch("readonly");
    for d in ["b", "a"] {
        fs::create_dir_all(root.join(d)).unwrap();
        fs::write(root.join(d).join("s.txt"), SONG).unwrap(); // same artist and title
        fs::write(root.join(d).join("a.wav"), "x").unwrap();
    }
    let listing = |p: &Path| -> Vec<(String, u64)> {
        let mut v: Vec<_> = fs::read_dir(p)
            .unwrap()
            .map(|e| {
                let e = e.unwrap();
                (e.file_name().to_string_lossy().into_owned(), e.metadata().unwrap().len())
            })
            .collect();
        v.sort();
        v
    };
    let before = (listing(&root), listing(&root.join("a")), fs::metadata(&root).unwrap().modified().unwrap());
    let entries = scan(&root).unwrap();
    let after = (listing(&root), listing(&root.join("a")), fs::metadata(&root).unwrap().modified().unwrap());
    assert_eq!(before, after);
    let dup: Vec<_> = entries.iter().map(|e| (e.path.as_str(), e.reasons.len())).collect();
    assert_eq!(dup, vec![("a", 0), ("b", 1)]); // canonical = smallest path
    assert!(scan(&root.join("missing")).is_err());
}

#[test]
fn index_roundtrip_and_search() {
    let root = scratch("index");
    song(&root, "S1", &SONG.replace("Synthetic One", "Café Lumière").replace("Gen Erator", "Ørsted"), Some(b"x"));
    song(&root, "S2", &SONG.replace("Synthetic One", "River Stone"), Some(b"x"));
    let entries = scan(&root).unwrap();
    let dir = scratch("index-store");
    index::save(&dir, &root, &entries).unwrap();
    assert_eq!(index::load(&dir, &root), Some(entries.clone()));
    assert!(index::save(&root.join("inside"), &root, &entries).is_err());
    assert!(!root.join("inside").exists());
    assert_eq!(search(&entries, "CAFE LUMIERE")[0], "S1");
    assert_eq!(search(&entries, "orst")[0], "S1");
    assert_eq!(search(&entries, "River Stine")[0], "S2"); // one-edit fuzzy
    assert_eq!(fold("Ångström Łódź Straße"), "angstrom lodz strasse");
}

#[test]
fn malformed_input_never_panics() {
    let mut x: u64 = 0x9e3779b97f4a7c15;
    let mut next = || {
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        x
    };
    for round in 0..2000 {
        let mut data = SONG.as_bytes().to_vec();
        for _ in 0..(round % 7 + 1) {
            let i = (next() as usize) % data.len();
            match next() % 3 {
                0 => data[i] = next() as u8,
                1 => data.truncate(i),
                _ => data.insert(i, next() as u8),
            }
            if data.is_empty() {
                break;
            }
        }
        let _ = txt::check(&data);
    }
    for case in [&b""[..], b"#", b"#BPM", b"\xef\xbb\xbf", b"\xff\xfe", b"#VERSION:99999999999999999999.0\n"] {
        let _ = txt::check(case);
    }
}

#[test]
fn extra_files_duplicates_and_refs_follow_the_reference() {
    let root = scratch("reference-rules");
    song(&root, "gone", SONG, None); // audio missing: leftovers are still named
    fs::write(root.join("gone/notes.dat"), "y").unwrap();
    fs::write(root.join("gone/second.txt"), "z").unwrap();
    assert_eq!(
        reasons(&root, "gone"),
        (false, vec!["LIB-AUDIO-MISSING".to_string(), "LIB-EXTRA-FILE".to_string()])
    );
    let same = |d: &str| {
        let dir = root.join(d);
        fs::create_dir_all(&dir).unwrap();
        fs::write(dir.join("s.txt"), SONG).unwrap(); // same artist and title, audio missing
    };
    same("dup-a");
    same("dup-b");
    let b = reasons(&root, "dup-b");
    assert!(!b.0 && b.1.contains(&"LIB-DUPLICATE".to_string()), "{b:?}");
    // an undecodable text still names its audio file
    let dir = root.join("enc");
    fs::create_dir_all(&dir).unwrap();
    fs::write(dir.join("s.txt"), b"#TITLE:x\n#ENCODING:klingon\n#AUDIO:a.wav\n").unwrap();
    assert!(reasons(&root, "enc").1.contains(&"LIB-AUDIO-MISSING".to_string()));
    fs::write(dir.join("a.wav"), "x").unwrap();
    assert!(!reasons(&root, "enc").1.contains(&"LIB-AUDIO-MISSING".to_string()));
}
