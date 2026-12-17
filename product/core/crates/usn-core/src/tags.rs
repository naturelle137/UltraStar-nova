// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Title and artist of a plain audio file from its tags (ID3, Vorbis comment, MP4 atoms), read
//! through Symphonia, offline (WP-M4-07, ML-C6). No picture is loaded; the file is never written.
//! A file without tags, or with unreadable ones, gives nothing: the caller keeps the file name.

use std::path::Path;
use symphonia::core::common::Limit;
use symphonia::core::formats::probe::Hint;
use symphonia::core::formats::FormatOptions;
use symphonia::core::io::MediaSourceStream;
use symphonia::core::meta::{MetadataOptions, StandardTag, Tag};

/// Longest tag text taken over (a corrupt tag must not fill the list).
const MAX_CHARS: usize = 200;

#[derive(Debug, Default, PartialEq, Eq)]
pub struct Tags {
    pub title: Option<String>,
    pub artist: Option<String>,
}

/// One line of text: a control character or a run of white space inside the tag becomes one space.
fn text(s: &str) -> Option<String> {
    let t = s.split(|c: char| c.is_whitespace() || c.is_control()).filter(|w| !w.is_empty()).collect::<Vec<_>>().join(" ");
    (!t.is_empty()).then(|| t.chars().take(MAX_CHARS).collect())
}

fn pick(tags: &[Tag], out: &mut Tags) {
    for t in tags {
        match &t.std {
            Some(StandardTag::TrackTitle(v)) if out.title.is_none() => out.title = text(v),
            Some(StandardTag::Artist(v)) if out.artist.is_none() => out.artist = text(v),
            _ => {}
        }
    }
}

/// Title and artist tags of `media`; empty when there are none.
pub fn read(media: &Path) -> Tags {
    let mut out = Tags::default();
    let Ok(file) = std::fs::File::open(media) else { return out };
    let mut hint = Hint::new();
    if let Some(ext) = media.extension().and_then(|e| e.to_str()) {
        hint.with_extension(ext);
    }
    let mss = MediaSourceStream::new(Box::new(file), Default::default());
    let opts = MetadataOptions::default().limit_visual_bytes(Limit::Maximum(0));
    let Ok(mut format) = symphonia::default::get_probe().probe(&hint, mss, FormatOptions::default(), opts) else { return out };
    let mut meta = format.metadata();
    if let Some(rev) = meta.skip_to_latest() {
        pick(&rev.media.tags, &mut out);
        for t in &rev.per_track {
            pick(&t.metadata.tags, &mut out);
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::process::Command;

    fn tagged(case: &str, ext: &str, args: &[&str], meta: &[&str]) -> (std::path::PathBuf, std::path::PathBuf) {
        let d = std::env::temp_dir().join(format!("usn-tags-{}-{case}", std::process::id()));
        let _ = std::fs::remove_dir_all(&d);
        std::fs::create_dir_all(&d).unwrap();
        let out = d.join(format!("file.{ext}"));
        let mut a = vec!["-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-f", "lavfi", "-i", "sine=frequency=330:duration=0.5"];
        a.extend_from_slice(args);
        for m in meta {
            a.extend(["-metadata", m]);
        }
        let ok = Command::new("ffmpeg").args(&a).arg(&out).status().expect("ffmpeg is required for the tag fixtures").success();
        assert!(ok, "ffmpeg failed for {ext}");
        (d, out)
    }

    #[test]
    fn title_and_artist_come_from_the_tags_of_every_container() {
        for (ext, args) in [("mp3", &["-c:a", "libmp3lame", "-id3v2_version", "3"][..]), ("flac", &["-c:a", "flac"]), ("m4a", &["-c:a", "aac"])] {
            let (d, f) = tagged("each", ext, args, &["title=  Blue Moon ", "artist=The Fixtures"]);
            assert_eq!(read(&f), Tags { title: Some("Blue Moon".into()), artist: Some("The Fixtures".into()) }, "{ext}");
            std::fs::remove_dir_all(d).unwrap();
        }
    }

    #[test]
    fn control_characters_and_runs_of_white_space_inside_a_tag_become_one_space() {
        assert_eq!(text("Tab\there\nline\u{7}bell  twice\u{a0}\u{3000}end").as_deref(), Some("Tab here line bell twice end"));
        assert_eq!(text("\u{7}\n \t").as_deref(), None);
        assert_eq!(text(&"L".repeat(500)).map(|t| t.chars().count()), Some(MAX_CHARS));
    }

    #[test]
    fn a_file_without_tags_or_not_audio_gives_nothing() {
        let (d, f) = tagged("none", "flac", &["-c:a", "flac"], &[]);
        assert_eq!(read(&f), Tags::default());
        let junk = d.join("junk.mp3");
        std::fs::write(&junk, b"not audio").unwrap();
        assert_eq!(read(&junk), Tags::default());
        assert_eq!(read(&d.join("missing.mp3")), Tags::default());
        std::fs::remove_dir_all(d).unwrap();
    }
}
