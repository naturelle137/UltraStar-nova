// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Last cover rung (PFS-33): the picture embedded in a song's audio or video file (ID3 `APIC`,
//! FLAC picture, MP4 `covr`, MP4 attached-picture stream), read through Symphonia, offline.
//! The picture is written once to `<dir>/covers/<key>.img` (key of [`crate::prepare::key`]: a
//! changed file is a new key), so the cover cache of the view loads it like a cover file. A file
//! without a usable picture leaves a `<key>.none` marker: it is not probed again. The song folder
//! is never written.

use std::fs;
use std::path::{Path, PathBuf};
use symphonia::core::codecs::CodecParameters;
use symphonia::core::formats::probe::Hint;
use symphonia::core::formats::{FormatOptions, FormatReader};
use symphonia::core::io::MediaSourceStream;
use symphonia::core::common::Limit;
use symphonia::core::meta::{MetadataOptions, StandardVisualKey};

use usn_library::COVER_MAX_BYTES;

/// Cached cover picture of `media`, extracted now if needed; `None` when the file has none.
pub fn embedded(media: &Path, dir: &Path) -> Option<PathBuf> {
    let key = crate::prepare::key(media)?;
    let (img, none) = (dir.join("covers").join(format!("{key}.img")), dir.join("covers").join(format!("{key}.none")));
    if img.is_file() {
        return Some(img);
    }
    if none.is_file() {
        return None;
    }
    let found = picture(media).filter(|d| !d.is_empty() && d.len() as u64 <= COVER_MAX_BYTES && is_image(d));
    fs::create_dir_all(img.parent()?).ok()?;
    let write = |p: &Path, data: &[u8]| {
        // temporary name + rename: a reader never sees half a picture
        let tmp = p.with_extension(format!("tmp{}", std::process::id()));
        fs::write(&tmp, data).and_then(|()| fs::rename(&tmp, p)).inspect_err(|_| {
            let _ = fs::remove_file(&tmp);
        })
    };
    match found {
        Some(data) => write(&img, &data).ok().map(|()| img),
        None => {
            let _ = write(&none, b"");
            None
        }
    }
}

/// PNG, JPEG, WebP or BMP by content.
fn is_image(d: &[u8]) -> bool {
    d.starts_with(b"\x89PNG\r\n\x1a\n") || d.starts_with(&[0xff, 0xd8, 0xff]) || d.starts_with(b"BM") || (d.starts_with(b"RIFF") && d.get(8..12) == Some(b"WEBP"))
}

/// The best embedded picture: a front cover first, else the first one.
fn picture(media: &Path) -> Option<Vec<u8>> {
    let file = fs::File::open(media).ok()?;
    let mut hint = Hint::new();
    if let Some(ext) = media.extension().and_then(|e| e.to_str()) {
        hint.with_extension(ext);
    }
    let mss = MediaSourceStream::new(Box::new(file), Default::default());
    let opts = MetadataOptions::default().limit_visual_bytes(Limit::Maximum(COVER_MAX_BYTES as usize));
    let mut format = symphonia::default::get_probe().probe(&hint, mss, FormatOptions::default(), opts).ok()?;
    let tagged = {
        let mut meta = format.metadata();
        let rev = meta.skip_to_latest()?.clone();
        let all: Vec<_> = rev.media.visuals.iter().chain(rev.per_track.iter().flat_map(|t| &t.metadata.visuals)).collect();
        all.iter().find(|v| v.usage == Some(StandardVisualKey::FrontCover)).or(all.first()).map(|v| v.data.to_vec())
    };
    tagged.or_else(|| attached_stream(&mut *format))
}

/// An MP4 attached-picture stream: a still-image track holding a single picture packet.
fn attached_stream(format: &mut dyn FormatReader) -> Option<Vec<u8>> {
    let ids: Vec<u32> = format
        .tracks()
        .iter()
        .filter(|t| matches!(&t.codec_params, Some(CodecParameters::Video(_))))
        .map(|t| t.id)
        .collect();
    // still-image tracks are tiny: look through a bounded number of packets
    for _ in 0..64 {
        let packet = format.next_packet().ok()??;
        if ids.contains(&packet.track_id) && is_image(&packet.data) {
            return Some(packet.data.to_vec());
        }
    }
    None
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::process::Command;

    fn dir(name: &str) -> PathBuf {
        let d = std::env::temp_dir().join(format!("usn-cover-{}-{name}", std::process::id()));
        let _ = fs::remove_dir_all(&d);
        fs::create_dir_all(&d).unwrap();
        d
    }

    fn ffmpeg(args: &[&str], out: &Path) {
        let status = Command::new("ffmpeg").args(["-hide_banner", "-loglevel", "error", "-nostdin", "-y"]).args(args).arg(out).status();
        assert!(status.expect("ffmpeg is required for the cover fixtures").success(), "ffmpeg failed for {out:?}");
    }

    /// A 16x16 picture (`png` or `jpg`) and a half-second tone, encoded by FFmpeg at test time.
    fn media(d: &Path, ext: &str, img: &str, extra: &[&str]) -> PathBuf {
        let pic = d.join(format!("pic.{img}"));
        if !pic.exists() {
            ffmpeg(&["-f", "lavfi", "-i", "testsrc=size=16x16:rate=1", "-frames:v", "1"], &pic);
        }
        let out = d.join(format!("song.{ext}"));
        let mut args = vec!["-f", "lavfi", "-i", "sine=frequency=330:duration=0.5", "-i", pic.to_str().unwrap(), "-map", "0:a", "-map", "1:v"];
        args.extend_from_slice(extra);
        ffmpeg(&args, &out);
        out
    }

    #[test]
    fn mp3_flac_m4a_and_mp4_pictures_are_cached_once() {
        let d = dir("each");
        let cache = d.join("cache");
        let cases: [(&str, &str, &[&str]); 5] = [
            ("mp3", "jpg", &["-c:a", "libmp3lame", "-c:v", "copy", "-id3v2_version", "3"]),
            ("flac", "png", &["-c:a", "flac", "-c:v", "copy", "-disposition:v", "attached_pic"]),
            ("m4a", "jpg", &["-c:a", "aac", "-c:v", "copy", "-disposition:v", "attached_pic"]),
            ("mp4", "png", &["-c:a", "aac", "-c:v", "copy", "-disposition:v", "attached_pic"]),
            ("m4v", "png", &["-c:a", "aac", "-c:v", "copy", "-disposition:v", "attached_pic"]),
        ];
        for (ext, img, args) in cases {
            let m = media(&d, ext, img, args);
            let got = embedded(&m, &cache).unwrap_or_else(|| panic!("{ext}: no picture"));
            assert_eq!(got.parent().unwrap(), cache.join("covers"));
            assert_eq!(fs::read(&got).unwrap(), fs::read(d.join(format!("pic.{img}"))).unwrap(), "{ext}: not the embedded bytes");
            assert_eq!(embedded(&m, &cache), Some(got), "{ext}: second call reads the cache");
        }
    }

    #[test]
    fn a_file_without_picture_is_marked_and_not_probed_again() {
        let d = dir("none");
        let cache = d.join("cache");
        let plain = d.join("plain.flac");
        ffmpeg(&["-f", "lavfi", "-i", "sine=frequency=330:duration=0.5"], &plain);
        let junk = d.join("junk.mp3");
        fs::write(&junk, b"not media").unwrap();
        for m in [&plain, &junk, &d.join("missing.mp3")] {
            assert_eq!(embedded(m, &cache), None);
        }
        assert_eq!(fs::read_dir(cache.join("covers")).unwrap().count(), 2, "one marker per existing file");
        // the marker answers without opening the file
        assert_eq!(embedded(&plain, &cache), None);
    }

    #[test]
    fn a_picture_that_is_no_image_is_refused() {
        assert!(is_image(b"\x89PNG\r\n\x1a\nrest") && is_image(&[0xff, 0xd8, 0xff, 0xe0]) && is_image(b"RIFF\0\0\0\0WEBPVP8 "));
        assert!(!is_image(b"GIF89a") && !is_image(b""));
    }
}
