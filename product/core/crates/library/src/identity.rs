// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Display and lookup identity for plain media; never writes source metadata.
use std::path::Path;

fn split(s: &str) -> Option<(&str, &str)> {
    let (a, t) = s.split_once(" - ")?;
    (!a.trim().is_empty() && !t.trim().is_empty()).then_some((a.trim(), t.trim()))
}

fn clean_title(s: &str) -> String {
    let mut result = s.trim().to_owned();
    loop {
        let lower = result.to_lowercase();
        let mut cut = None;
        for marker in ["(official", "[official", "(audio)", "[audio]", "(lyrics", "[lyrics", "(lyric video", "[lyric video", "[hd]", "(hd)", " official music video", " official video", " lyrics"] {
            if let Some(i) = lower.find(marker) { cut = Some(cut.map_or(i, |old: usize| old.min(i))); }
        }
        match cut {
            Some(i) if i > 0 => result = result[..i].trim_end_matches([' ', '-', '|']).to_owned(),
            _ => break,
        }
    }
    result
}

fn junk_artist(s: &str) -> bool {
    let s = s.to_lowercase();
    ["vevo", "official", "records", "recordings", "music channel", "musikverlag", "music label", " | ", " - topic"].iter().any(|x| s.contains(x))
}

/// Resolve tags and file/folder names conservatively for a plain file.
pub fn resolve(path: &Path, artist: Option<&str>, title: Option<&str>) -> (String, String) {
    let stem = path.file_stem().and_then(|v| v.to_str()).unwrap_or("");
    let folder = path.parent().and_then(Path::file_name).and_then(|v| v.to_str()).unwrap_or("");
    let fallback = split(folder).or_else(|| split(stem));
    let title_tag = title.map(str::trim).filter(|s| !s.is_empty());
    let artist_tag = artist.map(str::trim).filter(|s| !s.is_empty());
    let dirty_title = title_tag.is_some_and(|s| clean_title(s) != s || split(s).is_some());
    let corroborated = title_tag.and_then(split).zip(fallback).is_some_and(|((p, _), (a, _))| p.eq_ignore_ascii_case(a));
    let dirty_artist = artist_tag.is_none_or(junk_artist) || (corroborated && title_tag.and_then(split).is_some_and(|(p, _)| artist_tag.is_some_and(|x| !x.eq_ignore_ascii_case(p))));
    let (a, t) = if let Some((a, t)) = fallback.filter(|_| dirty_artist || dirty_title || title_tag.is_none()) {
        (if dirty_artist { a } else { artist_tag.unwrap_or(a) }, t)
    } else {
        (artist_tag.unwrap_or(""), title_tag.unwrap_or(stem))
    };
    let (a, t) = match split(t) {
        Some((prefix, rest)) if a.is_empty() || prefix.eq_ignore_ascii_case(a) => (if a.is_empty() { prefix } else { a }, rest),
        _ => (a, t),
    };
    (a.to_string(), clean_title(t))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn junk_and_clean_tags() {
        assert_eq!(resolve(Path::new("Artist - Title/file.mp3"), Some("Label | Channel"), Some("Artist - Title (Official Video)")), ("Artist".into(), "Title".into()));
        assert_eq!(resolve(Path::new("Artist - Title.mp3"), None, None), ("Artist".into(), "Title".into()));
        assert_eq!(resolve(Path::new("folder/file.mp3"), Some("Artist"), Some("Title [HD]")), ("Artist".into(), "Title".into()));
        assert_eq!(resolve(Path::new("Other - Name/file.mp3"), Some("Artist"), Some("Title (Live)")), ("Artist".into(), "Title (Live)".into()));
        assert_eq!(resolve(Path::new("Fixture Artist - Fixture Song.flac"), Some("Uploader Channel"), Some("Fixture Artist - Fixture Song (Official Video)")), ("Fixture Artist".into(), "Fixture Song".into()));
        assert_eq!(resolve(Path::new("Fixture Artist - Fixture Song.flac"), Some("Fixture Artist"), Some("Fixture Song")), ("Fixture Artist".into(), "Fixture Song".into()));
    }
    #[test]
    #[ignore = "requires the owner corpus through with-corpus"]
    fn corpus_filename_aggregate() {
        fn walk(path: &Path, total: &mut usize, changed: &mut usize) {
            for entry in std::fs::read_dir(path).unwrap().flatten() {
                let p = entry.path();
                if p.is_dir() {
                    walk(&p, total, changed);
                } else if p.extension().and_then(|s| s.to_str()).is_some_and(|s| ["mp3", "flac", "wav", "m4a", "mp4", "mkv", "webm"].contains(&s.to_lowercase().as_str())) {
                    *total += 1;
                    let stem = p.file_stem().and_then(|s| s.to_str()).unwrap_or("");
                    let old = split(stem).unwrap_or(("", stem));
                    let actual = resolve(&p, None, None);
                    if (actual.0.as_str(), actual.1.as_str()) != old { *changed += 1; }
                }
            }
        }
        let root = std::env::var("USN_CORPUS_DIR").expect("use with-corpus");
        let (mut total, mut changed) = (0, 0);
        walk(Path::new(&root), &mut total, &mut changed);
        assert!(total > 0);
        println!("media entries: {total}; changed: {changed}");
    }

}
