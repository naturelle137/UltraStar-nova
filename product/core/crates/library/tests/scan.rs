// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Scan, verdict, index and search on generated synthetic trees (no corpus, no real lyrics).
//! Trees live under `USN_WORK_DIR`, else cargo's per-target scratch dir.

use std::fs;
use std::path::{Path, PathBuf};
mod platform;
use usn_library::{filter::Filter, fold::fold, index, rescan, scan, search::search, txt, Entry, Meta};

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
        meta: Default::default(),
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
    for bad in [String::new(), "x".into(), text.clone() + "Z\tjunk\n", text.replacen("index/5", "index/4", 1)] {
        fs::write(&file, bad).unwrap();
        assert_eq!(index::load(&dir, &root), None);
    }
}

/// DS-FIX song `id` (tests/fixtures/txt) as text.
fn fixture(id: &str) -> String {
    let p = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../../tests/fixtures/txt").join(id).join("input.txt");
    fs::read_to_string(p).unwrap()
}

/// `library-tags` (German, 1987, Pop, "Synthetic Hits", tags Party/Ballade/Café), the same with
/// other values, and a song without library tags (`version-modern`).
fn tagged(name: &str) -> (PathBuf, Vec<Entry>) {
    let root = scratch(name);
    let base = fixture("library-tags").replace("#AUDIO:library-tags.wav", "#AUDIO:a.wav");
    song(&root, "A", &base, Some(b"x"));
    let other = base
        .replace("#GENRE:Pop", "#GENRE:Rock, Électro")
        .replace("#LANGUAGE:German", "#LANGUAGE:English,French")
        .replace("#YEAR:1987", "#YEAR:1995")
        .replace("#EDITION:Synthetic Hits", "#EDITION:Other Edition")
        .replace("#TAGS:Party, Ballade ,, Café", "#TAGS:cafe,Rock Ballad");
    song(&root, "B", &other, Some(b"x"));
    song(&root, "C", &fixture("version-modern").replace("#AUDIO:version-modern.wav", "#AUDIO:a.wav"), Some(b"x"));
    let entries = scan(&root).unwrap();
    (root, entries)
}

fn paths(f: &Filter, entries: &[Entry]) -> Vec<String> {
    f.apply(entries)
}

fn strs(v: &[&str]) -> Vec<String> {
    v.iter().map(|s| s.to_string()).collect()
}

#[test]
fn library_tags_of_a_1_1_0_header_are_read_split_and_trimmed() {
    let (_, entries) = tagged("meta");
    let a = &entries[0].meta;
    assert_eq!(a.genre, ["Pop"]);
    assert_eq!(a.edition, "Synthetic Hits");
    assert_eq!(a.tags, ["Party", "Ballade", "Café"]); // blank item dropped
    assert_eq!(a.language, ["German"]);
    assert_eq!(a.year, Some(1987));
    assert_eq!(entries[1].meta.genre, ["Rock", "Électro"]);
    assert_eq!(entries[1].meta.language, ["English", "French"]);
    assert_eq!(Meta { length_s: None, ..entries[2].meta.clone() }, Default::default()); // no tags: empty, not an error
    assert!(entries.iter().all(|e| e.valid));
    // #VOCALS is a referenced file like #INSTRUMENTAL: named in the header, absent on disk
    assert!(entries[0].reasons.iter().any(|r| r == "LIB-REF-MISSING"));
}

#[test]
fn filters_fold_case_and_accents_and_accept_several_values() {
    let (_, e) = tagged("filter");
    let f = |f: Filter| paths(&f, &e);
    assert_eq!(f(Filter::default()), ["A", "B", "C"]);
    assert_eq!(f(Filter { genre: strs(&["POP"]), ..Filter::default() }), ["A"]);
    assert_eq!(f(Filter { genre: strs(&["electro"]), ..Filter::default() }), ["B"]); // accent folded, multi-genre song
    assert_eq!(f(Filter { genre: strs(&["pop", "ROCK"]), ..Filter::default() }), ["A", "B"]); // any of the values
    assert_eq!(f(Filter { genre: strs(&["po"]), ..Filter::default() }), Vec::<String>::new()); // whole values only
    assert_eq!(f(Filter { edition: strs(&["synthetic hits"]), ..Filter::default() }), ["A"]);
    assert_eq!(f(Filter { tag: strs(&["CAFE"]), ..Filter::default() }), ["A", "B"]); // Café and cafe
    assert_eq!(f(Filter { tag: strs(&["rock ballad", "party"]), ..Filter::default() }), ["A", "B"]);
    assert_eq!(f(Filter { language: strs(&["french"]), ..Filter::default() }), ["B"]);
    assert_eq!(f(Filter { decade: vec![1980], ..Filter::default() }), ["A"]);
    assert_eq!(f(Filter { decade: vec![1980, 1990], ..Filter::default() }), ["A", "B"]); // no year: never matches
    assert_eq!(f(Filter { decade: vec![2000], ..Filter::default() }), Vec::<String>::new());
    // facets combine with AND
    assert_eq!(f(Filter { tag: strs(&["cafe"]), decade: vec![1990], ..Filter::default() }), ["B"]);
    assert_eq!(f(Filter { genre: strs(&["pop"]), language: strs(&["french"]), ..Filter::default() }), Vec::<String>::new());
    assert!(Filter::default().is_empty() && !Filter { tag: strs(&["x"]), ..Filter::default() }.is_empty());
    // the artist: whole, folded, combined with the other facets; the facet lists each artist once
    let artist = e[0].artist.clone();
    assert!(!artist.is_empty());
    let own = f(Filter { artist: strs(&[&artist.to_uppercase()]), ..Filter::default() });
    assert!(own.contains(&e[0].path) && own.len() <= 3);
    assert_eq!(f(Filter { artist: strs(&[&artist[..1]]), ..Filter::default() }), Vec::<String>::new());
    assert_eq!(f(Filter { artist: strs(&[&artist]), genre: strs(&["rock"]), ..Filter::default() }), f(Filter { genre: strs(&["rock"]), artist: strs(&[&artist]), ..Filter::default() }));
    assert!(usn_library::filter::Facets::of(&e).artist.contains(&artist));
    assert_eq!(usn_library::filter::decade(1989), 1980);
    assert_eq!(usn_library::filter::decade(2000), 2000);
}

#[test]
fn the_index_keeps_the_metadata_and_an_older_schema_is_rebuilt() {
    let (root, entries) = tagged("index-meta");
    let (library, reads) = rescan(&root, None).unwrap();
    assert_eq!(reads, 3);
    let dir = scratch("index-meta-store");
    index::save(&dir, &root, &library).unwrap();
    let loaded = index::load(&dir, &root).unwrap();
    assert_eq!(loaded, library);
    assert_eq!(loaded.songs.iter().map(|s| s.meta.clone()).collect::<Vec<_>>(), entries.iter().map(|s| s.meta.clone()).collect::<Vec<_>>());
    assert_eq!(rescan(&root, Some(&loaded)).unwrap().1, 0); // nothing re-read
    // an index of the previous schema (no metadata columns) is not used: everything is read again
    let file = fs::read_dir(&dir).unwrap().next().unwrap().unwrap().path();
    let text = fs::read_to_string(&file).unwrap();
    let old: String = text
        .lines()
        .enumerate()
        .map(|(i, l)| {
            let f: Vec<&str> = l.split('\t').collect();
            let keep = match f[0] {
                _ if i == 0 => return l.replacen("index/5", "index/4", 1) + "\n",
                "S" => 7,
                "P" => 8,
                _ => f.len(),
            };
            f[..keep].join("\t") + "\n"
        })
        .collect();
    fs::write(&file, old).unwrap();
    let previous = index::load(&dir, &root);
    assert_eq!(previous, None);
    assert_eq!(rescan(&root, previous.as_ref()).unwrap().1, 3);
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

#[test]
fn cover_rungs_in_order_for_songs_and_bare_media() {
    let root = scratch("cover-rungs");
    let touch = |f: &str, data: &[u8]| {
        let p = root.join(f);
        fs::create_dir_all(p.parent().unwrap()).unwrap();
        fs::write(p, data).unwrap();
    };
    let cover = |path: &str| {
        let (library, _) = rescan(&root, None).unwrap();
        let e = library.songs.iter().chain(&library.audio).find(|e| e.path == path).unwrap().clone();
        usn_library::cover_file(&root, &e).map(|p| p.strip_prefix(&root).unwrap().to_str().unwrap().to_string())
    };
    // song folders: #COVER first, then [CO], cover.*, the only image; two unrelated images: none
    for d in ["s1", "s2", "s3", "s4", "s5"] {
        song(&root, d, SONG, Some(b"x"));
    }
    fs::write(root.join("s1/s.txt"), SONG.replace("#AUDIO", "#COVER:own.png\n#AUDIO")).unwrap();
    touch("s1/own.png", b"x");
    touch("s1/Gen - One [CO].jpg", b"x");
    touch("s2/Gen - Two [CO].jpg", b"x");
    touch("s2/cover.png", b"x");
    touch("s3/COVER.PNG", b"x");
    touch("s3/other.png", b"x");
    touch("s4/only.webp", b"x");
    touch("s5/a.png", b"x");
    touch("s5/b.png", b"x");
    assert_eq!(cover("s1").as_deref(), Some("s1/own.png"));
    assert_eq!(cover("s2").as_deref(), Some("s2/Gen - Two [CO].jpg"));
    assert_eq!(cover("s3").as_deref(), Some("s3/COVER.PNG"));
    assert_eq!(cover("s4").as_deref(), Some("s4/only.webp"));
    assert_eq!(cover("s5"), None);
    // a #COVER that is missing falls to the next rung
    fs::write(root.join("s1/own.png"), b"").unwrap();
    assert_eq!(cover("s1").as_deref(), Some("s1/Gen - One [CO].jpg"));
    // bare media: own [CO] file, then cover.* / only image of a folder of its own
    touch("loose.mp3", b"x");
    touch("loose [CO].png", b"x");
    touch("stray.png", b"x");
    touch("v1/clip.mp4", b"x");
    touch("v1/pic.jpg", b"x");
    touch("v2/clip.mp4", b"x");
    touch("v2/clip [CO].png", b"x");
    touch("v2/pic.jpg", b"x");
    touch("album/one.flac", b"x");
    touch("album/two.flac", b"x");
    touch("album/cover.png", b"x");
    touch("album/pic.png", b"x");
    touch("big/clip.mp4", b"x");
    touch("big/huge.png", &[]);
    assert_eq!(cover("loose.mp3").as_deref(), Some("loose [CO].png"));
    assert_eq!(cover("v1/clip.mp4").as_deref(), Some("v1/pic.jpg"));
    assert_eq!(cover("v2/clip.mp4").as_deref(), Some("v2/clip [CO].png"));
    assert_eq!(cover("album/one.flac").as_deref(), Some("album/cover.png"));
    assert_eq!(cover("album/two.flac").as_deref(), Some("album/cover.png"));
    assert_eq!(cover("big/clip.mp4"), None, "an empty image is no cover");
    touch("noimg/clip.mp4", b"x");
    touch("noimg/notes.txt.png.bak", b"x");
    assert_eq!(cover("noimg/clip.mp4"), None);
}

#[test]
fn a_chart_beside_a_plain_file_is_found_only_where_the_pairing_is_clear() {
    use usn_library::chart_beside;
    let root = scratch("chart-beside");
    let by_path = |d: &str| scan(&root).unwrap().into_iter().find(|e| e.path == d).unwrap();
    // the player's chart names the file it was made on; one plain file of their own beside it
    let chart = SONG.replace("a.wav", "Original Release.mp3");
    song(&root, "one", &chart, None);
    fs::write(root.join("one/mine.flac"), "x").unwrap();
    let beside = chart_beside(&root, &by_path("one")).expect("the plain file");
    assert_eq!((beside.path.as_str(), beside.audio_only, beside.title.as_str()), ("one/mine.flac", true, "mine"));
    // the scan itself keeps the verdict of the folder
    assert_eq!(reasons(&root, "one"), (false, vec!["LIB-AUDIO-MISSING".to_string()]));
    // a video with a demuxer is a plain file too
    song(&root, "video", &chart, None);
    fs::write(root.join("video/mine.mp4"), "x").unwrap();
    assert_eq!(chart_beside(&root, &by_path("video")).unwrap().path, "video/mine.mp4");
    // two media files, a container without a demuxer, no media: nothing to pair
    song(&root, "two", &chart, None);
    fs::write(root.join("two/a.mp3"), "x").unwrap();
    fs::write(root.join("two/b.mp3"), "x").unwrap();
    song(&root, "avi", &chart, None);
    fs::write(root.join("avi/mine.avi"), "x").unwrap();
    song(&root, "none", &chart, None);
    for d in ["two", "avi", "none"] {
        assert!(chart_beside(&root, &by_path(d)).is_none(), "{d}");
    }
    // a chart that names an existing file is that file's song; a defective chart stays a defect
    song(&root, "named", &chart.replace("Original Release.mp3", "mine.flac"), None);
    fs::write(root.join("named/mine.flac"), "x").unwrap();
    song(&root, "broken", &chart.replace("#BPM:120\n", ""), None);
    fs::write(root.join("broken/mine.flac"), "x").unwrap();
    for d in ["named", "broken"] {
        assert!(chart_beside(&root, &by_path(d)).is_none(), "{d}");
    }
    // a plain entry is not a folder song
    let plain = chart_beside(&root, &beside);
    assert!(plain.is_none());
}

#[test]
fn a_chart_tells_its_voices_and_length_and_the_index_keeps_both() {
    let root = scratch("facts");
    // 4 beats of 15/120 s = 0.5 s each: GAP 2000 ms + the last note ends at beat 400 = 50 s: 52 s
    let solo = "#TITLE:Solo\n#ARTIST:A\n#AUDIO:a.wav\n#BPM:120\n#GAP:2000\n: 0 4 0 la\n- 8\n: 396 4 0 la\nE\n";
    let duet = "#TITLE:Duet\n#ARTIST:A\n#AUDIO:a.wav\n#BPM:120\nP1\n: 0 4 0 la\n- 8\nP2\n: 0 4 0 la\n: 596 4 0 la\nE\n";
    let nobpm = "#TITLE:Nobpm\n#ARTIST:A\n#AUDIO:a.wav\n: 0 4 0 la\nE\n";
    song(&root, "solo", solo, Some(b"x"));
    song(&root, "duet", duet, Some(b"x"));
    song(&root, "nobpm", nobpm, Some(b"x"));
    let (library, _) = rescan(&root, None).unwrap();
    let facts = |p: &str| library.songs.iter().find(|e| e.path == p).map(|e| (e.meta.duet, e.meta.length_s)).unwrap();
    assert_eq!(facts("solo"), (false, Some(52)));
    assert_eq!(facts("duet"), (true, Some(75)));
    assert_eq!(facts("nobpm"), (false, None));
    let dir = scratch("facts-store");
    index::save(&dir, &root, &library).unwrap();
    assert_eq!(index::load(&dir, &root), Some(library));
}
