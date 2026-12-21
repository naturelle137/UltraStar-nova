// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Correction path of a prepared song (ML-A7, SP-F8, ADR-0020, WP-M4-08): the player exports the
//! prepared song as a classic `.txt` next to its audio file, edits it in an external editor and
//! the normal scan lists it as the classic song it is (the auto entry of that audio file is gone,
//! the song is scored by its notes, ADR-0034).
//!
//! The export is written only on the explicit action, never over an existing file, never into the
//! library root or a folder shared with other media (the audio files there would vanish behind one
//! `.txt`). It carries `#USNOVA-EXPORT:<identity>`, the identity of the song file and its prepared
//! model (`usn-corrections`, SHA-256). A scan that finds the header checks that identity against
//! the store: a match is a correction of the prepared model and a manual intervention (KPI-G20,
//! the song leaves the TL-K1 count); anything else is a plain classic import. Holds no user-facing
//! text: reasons are catalogue ids (DR-IF15).

use crate::folderwrite::{header_value, place, without_stems};
use crate::prepare::{self, Prepared};
use serde_json::{json, Value};
use std::collections::HashMap;
use std::fs::{self, File};
use std::io::Write;
use std::path::{Path, PathBuf};
use std::sync::{Mutex, OnceLock};
use std::time::SystemTime;
use usn_corrections::Changes;

/// Application header of an exported file: the identity of song and prepared model.
pub const HEADER: &str = "USNOVA-EXPORT";

/// Catalogue ids of a refused export.
pub const NOT_PREPARED: &str = "SONG_EXPORT_NOT_PREPARED";
pub const READ_ONLY: &str = "SONG_EXPORT_READ_ONLY";
pub const SHARED: &str = "SONG_EXPORT_SHARED";
pub const EXISTS: &str = "SONG_EXPORT_EXISTS";
pub const FAILED: &str = "SONG_EXPORT_FAILED";

/// What a scan makes of a song folder whose `.txt` carries the export header.
#[derive(Debug, Clone, PartialEq)]
pub enum Origin {
    /// The identity matches the stored preparation: a correction of the prepared model. The
    /// counts are those of `usn-corrections`; `None` when the codec rejects the edit as a correction.
    Correction(Option<Changes>),
    /// The identity does not match (another audio file, changed or missing store entry): a
    /// classic import, not a correction of the prepared model (ADR-0020).
    Imported,
}

impl Origin {
    /// A correction is a manual intervention; a plain classic import is not an auto song at all.
    pub fn manual_intervention(&self) -> bool {
        matches!(self, Origin::Correction(_))
    }
}

/// The prepared model of `audio` as the bytes the identity binds to: the stored song with the
/// preparation stamp and the real audio file name.
fn base(p: &Prepared, audio: &Path, video: bool) -> Option<Vec<u8>> {
    let name = audio.file_name()?.to_str()?;
    let stored = fs::read(&p.txt).ok()?;
    let mut model: Value = serde_json::from_str(&usn_codec::parse(&stored).model_json?).ok()?;
    model["provenance"]["stamp"] = json!(prepare::PIPELINE);
    model["media"]["audio"] = json!(name);
    if video && usn_library::is_video(name) {
        // a video container is its own picture: exported with `#VIDEO` and `#VIDEOGAP:0`
        model["media"]["video"] = json!(name);
        model["timing"]["video_gap_s"] = json!(0);
    }
    serde_json::to_vec(&model).ok()
}

/// `text` with the header line after its `#VERSION` line (or first).
fn tagged(text: &[u8], tag: &str) -> Vec<u8> {
    let eol: &[u8] = if text.windows(2).any(|w| w == b"\r\n") { b"\r\n" } else { b"\n" };
    let at = if text.starts_with(b"#VERSION:") { text.iter().position(|b| *b == b'\n').map_or(text.len(), |i| i + 1) } else { 0 };
    let mut out = text[..at].to_vec();
    out.extend_from_slice(format!("#{HEADER}:{tag}").as_bytes());
    out.extend_from_slice(eol);
    out.extend_from_slice(&text[at..]);
    out
}

/// Export the prepared song `p` of `audio` (a file below `root`) as `<audio stem>.txt` beside it,
/// with its kept stems. Returns the written file. The song folder is written only here, and only
/// when nothing of that name exists.
pub fn export(root: &Path, audio: &Path, p: &Prepared) -> Result<PathBuf, &'static str> {
    let (Some(dir), Some(stem), Some(audio_name)) = (audio.parent(), audio.file_stem().and_then(|s| s.to_str()), audio.file_name().and_then(|n| n.to_str())) else {
        return Err(FAILED);
    };
    if dir.canonicalize().ok() == root.canonicalize().ok() {
        return Err(SHARED);
    }
    let target = dir.join(format!("{stem}.txt"));
    let mut stem_names = Vec::new();
    for item in fs::read_dir(dir).map_err(|_| READ_ONLY)?.filter_map(Result::ok) {
        let other = item.file_name().to_string_lossy().into_owned();
        if other == audio_name {
            continue;
        }
        if other.len() > 4 && other.get(other.len() - 4..).is_some_and(|e| e.eq_ignore_ascii_case(".txt")) {
            return Err(EXISTS);
        }
        if usn_library::is_media(&other) {
            if p.stems.iter().any(|s| s.file_name().is_some_and(|n| *n == *other)) {
                stem_names.push(other); // a stem of an earlier export: kept, not replaced
            } else {
                return Err(SHARED);
            }
        }
    }
    let song = fs::read(audio).map_err(|_| FAILED)?;
    let base = base(p, audio, true).ok_or(NOT_PREPARED)?;
    let tag = usn_corrections::identity_tag(&base, &song).map_err(|_| NOT_PREPARED)?;
    let mut text = tagged(&usn_corrections::export(&base, &song).map_err(|_| FAILED)?, &tag);
    // the stems the text references go beside it; one that cannot be kept strips every reference
    let mut placed = Vec::new();
    let all = !p.stems.is_empty()
        && stem_names.is_empty()
        && p.stems.iter().all(|s| {
            let to = s.file_name().map(|n| dir.join(n));
            let ok = to.as_ref().is_some_and(|to| !to.exists() && place(s, to, false));
            placed.extend(to.filter(|_| ok));
            ok
        });
    if !all {
        for f in &placed {
            let _ = fs::remove_file(f);
        }
        text = without_stems(&text);
    }
    let name = target.file_name().and_then(|n| n.to_str()).ok_or(FAILED)?;
    let tmp = dir.join(format!(".{name}.{}.usn-tmp", std::process::id()));
    let written = File::options().write(true).create_new(true).open(&tmp).and_then(|mut f| {
        f.write_all(&text)?;
        f.sync_all()
    });
    let undo = |placed: &[PathBuf]| {
        let _ = fs::remove_file(&tmp);
        if all {
            placed.iter().for_each(|f| drop(fs::remove_file(f)));
        }
    };
    if written.is_err() {
        undo(&placed);
        return Err(READ_ONLY);
    }
    // linking fails when the name appeared meanwhile: an existing file is never replaced
    let linked = match fs::hard_link(&tmp, &target) {
        Ok(()) => Ok(()),
        Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists => Err(EXISTS),
        Err(_) if target.symlink_metadata().is_ok() => Err(EXISTS),
        Err(_) => fs::rename(&tmp, &target).map_err(|_| FAILED),
    };
    let _ = fs::remove_file(&tmp);
    if let Err(code) = linked {
        undo(&placed);
        return Err(code);
    }
    Ok(target)
}

type Memo = HashMap<(PathBuf, (u64, Option<SystemTime>), (u64, Option<SystemTime>), u64), Origin>;

fn memo() -> &'static Mutex<Memo> {
    static MEMO: OnceLock<Mutex<Memo>> = OnceLock::new();
    MEMO.get_or_init(Default::default)
}

fn state(p: &Path) -> Option<(u64, Option<SystemTime>)> {
    fs::metadata(p).ok().map(|m| (m.len(), m.modified().ok()))
}

fn fnv(bytes: &[u8]) -> u64 {
    bytes.iter().fold(0xcbf29ce484222325u64, |h, b| (h ^ u64::from(*b)).wrapping_mul(0x100000001b3))
}

/// What the `.txt` `txt` in song folder `dir` is: `None` when it does not carry the export
/// header, else whether it is a correction of the prepared model in `store` or a classic import.
pub fn classify(txt: &[u8], dir: &Path, store: &Path) -> Option<Origin> {
    let tag = header_value(txt, HEADER)?;
    let audio = dir.join(Path::new(&header_value(txt, "AUDIO").or_else(|| header_value(txt, "MP3"))?).file_name()?);
    let Some(p) = prepare::lookup(store, &audio) else { return Some(Origin::Imported) };
    // the identity hashes the whole song file: once per state of the audio file, the prepared song and the text
    let key = state(&audio).zip(state(&p.txt)).map(|(a, s)| (audio.clone(), a, s, fnv(txt)));
    if let Some(hit) = key.as_ref().and_then(|k| memo().lock().ok()?.get(k).cloned()) {
        return Some(hit);
    }
    let origin = (|| {
        // an export of before `#VIDEO` was written is bound to the model without it
        let base = base(&p, &audio, header_value(txt, "VIDEO").is_some())?;
        let song = fs::read(&audio).ok()?;
        (usn_corrections::identity_tag(&base, &song).ok()? == tag).then(|| {
            Origin::Correction(usn_corrections::create(&base, &song, "import", None, Some(txt)).ok().and_then(|c| c.changes))
        })
    })()
    .unwrap_or(Origin::Imported);
    if let (Some(k), Ok(mut m)) = (key, memo().lock()) {
        m.insert(k, origin.clone());
    }
    Some(origin)
}

#[cfg(test)]
mod tests {
    use super::*;

    const STORED: &[u8] = b"#TITLE:Tune\n#ARTIST:Some Band\n#AUDIO:x.wav\n#BPM:300\n#GAP:0\n: 0 4 0 la\nE\n";

    /// `<tmp>/lib/song/{tune.wav}`, a store with the prepared song, and its `Prepared`.
    fn scratch(tag: &str) -> (PathBuf, Prepared) {
        let d = std::env::temp_dir().join(format!("usn-correction-{tag}-{}", std::process::id()));
        let _ = fs::remove_dir_all(&d);
        fs::create_dir_all(d.join("lib/song")).unwrap();
        fs::create_dir_all(d.join("store")).unwrap();
        fs::write(d.join("lib/song/tune.wav"), b"RIFFsong").unwrap();
        fs::write(d.join("store/song.txt"), STORED).unwrap();
        let p = Prepared {
            txt: d.join("store/song.txt"),
            flags: vec![],
            reason: None,
            duration_s: 1.0,
            fallback_separation: false,
            mono_source: false,
            unrecognised: false,
            lyrics_source: None,
            stems: vec![],
            contour: Some(d.join("store/contour.json")), hand_made: false,
        };
        (d, p)
    }

    #[test]
    fn export_writes_the_stem_named_file_once_and_never_over_a_file() {
        let (d, p) = scratch("once");
        let (root, audio) = (d.join("lib"), d.join("lib/song/tune.wav"));
        let file = export(&root, &audio, &p).unwrap();
        assert_eq!(file, d.join("lib/song/tune.txt"));
        let text = fs::read(&file).unwrap();
        assert!(header_value(&text, HEADER).is_some_and(|t| t.len() == 64));
        assert_eq!(header_value(&text, "AUDIO").as_deref(), Some("tune.wav"));
        assert!(!crate::folderwrite::ours(&text));
        assert_eq!(usn_codec::parse(&text).status(), usn_codec::Status::Ok);
        // a second export finds the file: refused, bytes untouched, no temporary file left
        fs::write(&file, b"mine").unwrap();
        assert_eq!(export(&root, &audio, &p), Err(EXISTS));
        assert_eq!(fs::read(&file).unwrap(), b"mine");
        assert_eq!(fs::read_dir(d.join("lib/song")).unwrap().count(), 2);
        // any other .txt in the folder counts the same
        fs::remove_file(&file).unwrap();
        fs::write(d.join("lib/song/other.txt"), b"x").unwrap();
        assert_eq!(export(&root, &audio, &p), Err(EXISTS));
        fs::remove_dir_all(&d).unwrap();
    }

    #[test]
    fn export_of_a_bare_video_names_the_video_and_is_still_a_correction_of_the_stored_song() {
        let (d, p) = scratch("video");
        let (root, audio) = (d.join("lib"), d.join("lib/song/tune.mp4"));
        fs::rename(d.join("lib/song/tune.wav"), &audio).unwrap();
        let file = export(&root, &audio, &p).unwrap();
        let text = fs::read(&file).unwrap();
        assert_eq!(header_value(&text, "VIDEO").as_deref(), Some("tune.mp4"));
        assert_eq!(header_value(&text, "VIDEOGAP").as_deref(), Some("0"));
        // the identity is what `classify` binds: with the video tags exactly when the text has them
        let base_v = base(&p, &audio, true).unwrap();
        let base_n = base(&p, &audio, false).unwrap();
        assert_ne!(base_v, base_n);
        let song = fs::read(&audio).unwrap();
        assert_eq!(usn_corrections::identity_tag(&base_v, &song).unwrap(), header_value(&text, HEADER).unwrap());
    }

    #[test]
    fn export_refuses_the_library_root_and_folders_of_other_media() {
        let (d, p) = scratch("shared");
        let root = d.join("lib");
        fs::write(root.join("loose.wav"), b"RIFF").unwrap();
        assert_eq!(export(&root, &root.join("loose.wav"), &p), Err(SHARED));
        fs::write(root.join("song/two.mp3"), b"x").unwrap();
        assert_eq!(export(&root, &root.join("song/tune.wav"), &p), Err(SHARED));
        assert!(!root.join("song/tune.txt").exists() && !root.join("loose.txt").exists());
        fs::remove_dir_all(&d).unwrap();
    }

    #[test]
    fn export_of_a_missing_model_is_refused() {
        let (d, p) = scratch("model");
        fs::write(&p.txt, b"not a song").unwrap();
        assert_eq!(export(&d.join("lib"), &d.join("lib/song/tune.wav"), &p), Err(NOT_PREPARED));
        assert!(!d.join("lib/song/tune.txt").exists());
        fs::remove_dir_all(&d).unwrap();
    }

    #[test]
    fn stems_go_beside_the_text_and_stay_referenced_only_when_all_are_kept() {
        let (d, mut p) = scratch("stems");
        let stored = String::from_utf8_lossy(STORED).replace("#BPM", "#INSTRUMENTAL:tune [INSTR].flac\n#VOCALS:tune [VOC].flac\n#BPM");
        fs::write(&p.txt, stored).unwrap();
        for n in ["tune [INSTR].flac", "tune [VOC].flac"] {
            fs::write(d.join("store").join(n), n).unwrap();
            p.stems.push(d.join("store").join(n));
        }
        let (root, audio) = (d.join("lib"), d.join("lib/song/tune.wav"));
        let file = export(&root, &audio, &p).unwrap();
        let text = fs::read(&file).unwrap();
        assert_eq!(header_value(&text, "INSTRUMENTAL").as_deref(), Some("tune [INSTR].flac"));
        assert!(root.join("song/tune [INSTR].flac").is_file() && root.join("song/tune [VOC].flac").is_file());
        // a stem name already taken by a file that is not ours: no stem is referenced
        fs::remove_file(&file).unwrap();
        fs::remove_file(root.join("song/tune [VOC].flac")).unwrap();
        fs::remove_file(root.join("song/tune [INSTR].flac")).unwrap();
        fs::write(root.join("song/tune [VOC].flac"), b"foreign").unwrap();
        let file = export(&root, &audio, &p).unwrap();
        assert!(header_value(&fs::read(&file).unwrap(), "INSTRUMENTAL").is_none());
        assert_eq!(fs::read(root.join("song/tune [VOC].flac")).unwrap(), b"foreign");
        fs::remove_dir_all(&d).unwrap();
    }
}
