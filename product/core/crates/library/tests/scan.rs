// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Scan, verdict, index and search on generated synthetic trees (no corpus, no real lyrics).
//! Trees live under `USN_WORK_DIR`, else cargo's per-target scratch dir.

use std::fs;
use std::path::{Path, PathBuf};
mod platform;
use usn_library::{fold::fold, index, rescan, scan, search::search, txt, Entry};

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
    let (library, reads) = rescan(&root, None).unwrap();
    assert_eq!(reads, 2);
    let dir = scratch("index-store");
    index::save(&dir, &root, &library).unwrap();
    assert_eq!(index::load(&dir, &root), Some(library.clone()));
    assert!(index::save(&root.join("inside"), &root, &library).is_err());
    let entries = library.songs;
    assert!(!root.join("inside").exists());
    assert_eq!(search(&entries, "CAFE LUMIERE")[0], "S1");
    assert_eq!(search(&entries, "orst")[0], "S1");
    assert_eq!(search(&entries, "River Stine")[0], "S2"); // one-edit fuzzy
    assert_eq!(fold("Ångström Łódź Straße"), "angstrom lodz strasse");
}

#[test]
fn neither_field_crowds_the_other_out_of_the_first_rows() {
    let song = |path: String, artist: &str, title: &str| Entry {
        path,
        valid: true,
        reasons: Vec::new(),
        artist: artist.to_string(),
        title: title.to_string(),
        cover: String::new(),
        audio_only: false,
    };
    let mut entries: Vec<Entry> = (0..12).map(|i| song(format!("A{i:02}"), "Fjord", &format!("Lantern {i:02}"))).collect();
    entries.push(song("P".into(), "Willow", "fjordland")); // folded prefix, the weakest name tier
    entries.push(song("T".into(), "Willow", "Fjordlight")); // prefix, ahead of it
    entries.push(song("W".into(), "Willow", "Fjord Song")); // prefix ending at a word end
    let hits = search(&entries, "Fjord");
    assert_eq!(hits[..6], ["T", "A00", "W", "A01", "P", "A02"]);
    assert_eq!(hits.len(), 15);
    // the trailing space is part of the query: the title starting with the word comes first
    assert_eq!(search(&entries, "Fjord ")[0], "W");
    // an exact title stays the first row
    entries.push(song("X".into(), "Willow", "Fjord"));
    assert_eq!(search(&entries, "Fjord")[..2], ["X", "A00"]);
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

#[test]
fn rescan_parses_only_changed_text_files() {
    let root = scratch("incremental");
    for d in ["a", "b", "c"] {
        song(&root, d, &SONG.replace("#AUDIO:a.wav", "#AUDIO:a.wav\n#VIDEO:v,1.mp4"), Some(b"x"));
    }
    let (first, reads) = rescan(&root, None).unwrap();
    assert_eq!(reads, 3);
    let dir = scratch("incremental-store");
    index::save(&dir, &root, &first).unwrap();
    let stored = index::load(&dir, &root).unwrap();
    assert_eq!(stored, first);
    let (same, reads) = rescan(&root, Some(&stored)).unwrap();
    assert_eq!((reads, &same), (0, &first));
    // a referenced file changes: the verdict follows without parsing any text
    fs::remove_file(root.join("a/a.wav")).unwrap();
    let (gone, reads) = rescan(&root, Some(&same)).unwrap();
    assert_eq!(reads, 0);
    assert!(gone.songs[0].reasons.contains(&"LIB-AUDIO-MISSING".to_string()));
    // one text changes, one folder is added, one removed
    let txt = fs::read_to_string(root.join("b/s.txt")).unwrap();
    fs::write(root.join("b/s.txt"), txt.replace("Synthetic b", "Renamed title")).unwrap();
    song(&root, "d", SONG, Some(b"x"));
    fs::remove_dir_all(root.join("c")).unwrap();
    let (changed, reads) = rescan(&root, Some(&gone)).unwrap();
    assert_eq!(reads, 2);
    assert_eq!(changed, rescan(&root, None).unwrap().0);
    assert_eq!(changed.songs.iter().map(|e| e.path.as_str()).collect::<Vec<_>>(), ["a", "b", "d"]);
}

#[test]
fn plain_audio_outside_song_folders_is_listed_apart_from_the_songs() {
    let root = scratch("audio-only");
    song(&root, "song", &SONG.replace("#AUDIO:a.wav", "#AUDIO:a.wav\n#INSTRUMENTAL:stems/i.wav"), Some(b"x"));
    for f in ["loose.MP3", "album/one.flac", "album/two.wav", "album/cover.png", "song/stems/i.wav", "song/extra.mp3"] {
        let p = root.join(f);
        fs::create_dir_all(p.parent().unwrap()).unwrap();
        fs::write(p, "x").unwrap();
    }
    let (library, _) = rescan(&root, None).unwrap();
    let audio: Vec<_> = library.audio.iter().map(|e| (e.path.as_str(), e.title.as_str())).collect();
    assert_eq!(audio, [("album/one.flac", "one"), ("album/two.wav", "two"), ("loose.MP3", "loose")]);
    assert!(library.audio.iter().all(|e| e.audio_only && !e.valid && e.reasons.is_empty()));
    assert_eq!(library.songs.len(), 1);
    let dir = scratch("audio-only-store");
    index::save(&dir, &root, &library).unwrap();
    assert_eq!(index::load(&dir, &root), Some(library));
}

#[test]
fn a_damaged_or_foreign_index_is_not_used() {
    let root = scratch("damaged");
    song(&root, "a", SONG, Some(b"x"));
    let dir = scratch("damaged-store");
    index::save(&dir, &root, &rescan(&root, None).unwrap().0).unwrap();
    let file = fs::read_dir(&dir).unwrap().next().unwrap().unwrap().path();
    let text = fs::read_to_string(&file).unwrap();
    for bad in [String::new(), "x".into(), text.clone() + "Z\tjunk\n", text.replacen("index/3", "index/2", 1)] {
        fs::write(&file, bad).unwrap();
        assert_eq!(index::load(&dir, &root), None);
    }
}

#[test]
fn a_video_is_a_bare_song_only_where_it_is_the_only_media() {
    let root = scratch("video-only");
    for f in [
        "mp4/a.MP4", "mov/b.mov", "m4v/c.m4v", "mixed/d.mp4", "mixed/d.mp3", "old/e.avi", "web/f.webm",
        "web/f.mkv", "avi-and-mp4/g.avi", "avi-and-mp4/g.mp4", "loose.mp4",
    ] {
        let p = root.join(f);
        fs::create_dir_all(p.parent().unwrap()).unwrap();
        fs::write(p, "x").unwrap();
    }
    let (library, _) = rescan(&root, None).unwrap();
    let got: Vec<_> = library.audio.iter().map(|e| (e.path.as_str(), e.reasons.join(","))).collect();
    let bad = || "LIB-VIDEO-UNSUPPORTED".to_string();
    assert_eq!(
        got,
        [
            ("avi-and-mp4/g.mp4", String::new()),
            ("loose.mp4", String::new()),
            ("m4v/c.m4v", String::new()),
            ("mixed/d.mp3", String::new()),
            ("mov/b.mov", String::new()),
            ("mp4/a.MP4", String::new()),
            ("old/e.avi", bad()),
            ("web/f.mkv", bad()),
            ("web/f.webm", bad()),
        ]
    );
    assert!(library.audio.iter().all(|e| e.audio_only && !e.valid));
    // the reason is derived from the name, so it survives the index
    let dir = scratch("video-only-store");
    index::save(&dir, &root, &library).unwrap();
    assert_eq!(index::load(&dir, &root), Some(library));
}
