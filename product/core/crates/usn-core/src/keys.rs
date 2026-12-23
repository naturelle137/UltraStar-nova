// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! The key a song is sung in (#862): a small store `song-keys.json` in the settings data
//! directory, beside `settings.json` and `highscores.json`. A song is identified by its library
//! entry key (folder path relative to the song folder). The song's `.txt` and folder are never
//! touched. Key 0 is not stored (a song without an entry is in its original key). A damaged file
//! is left as it is: the store is empty and writes nothing until the file is fixed or removed.
//! Written atomically. No user-facing text: only ids (DR-IF15).

use crate::shift::MAX_KEY;
use serde_json::{json, Value};
use std::collections::BTreeMap;
use std::path::{Path, PathBuf};

pub const FILE: &str = "song-keys.json";
const SCHEMA: &str = "usn.song-keys/0";

#[derive(Debug)]
pub struct SongKeys {
    path: PathBuf,
    keys: BTreeMap<String, i8>,
    damaged: bool,
    /// Event ids (`song-keys.*`), drained by the host.
    pub events: Vec<String>,
}

impl SongKeys {
    /// Open the store in `dir`. Nothing is written. A file that is no store, or holds a key
    /// outside -6..=6, is damaged: reported once as `song-keys.damaged` and never overwritten.
    pub fn open(dir: &Path) -> SongKeys {
        let path = dir.join(FILE);
        let mut s = SongKeys { path, keys: BTreeMap::new(), damaged: false, events: Vec::new() };
        let Ok(text) = std::fs::read_to_string(&s.path) else {
            s.damaged = s.path.exists();
            if s.damaged {
                s.events.push("song-keys.damaged".into());
            }
            return s;
        };
        match Self::parse(&text) {
            Some(keys) => s.keys = keys,
            None => {
                s.damaged = true;
                s.events.push("song-keys.damaged".into());
            }
        }
        s
    }

    fn parse(text: &str) -> Option<BTreeMap<String, i8>> {
        let v: Value = serde_json::from_str(text).ok()?;
        if v.get("schema")?.as_str()? != SCHEMA {
            return None;
        }
        v.get("keys")?
            .as_object()?
            .iter()
            .map(|(k, n)| {
                let n = i8::try_from(n.as_i64()?).ok().filter(|n| n.unsigned_abs() <= MAX_KEY as u8)?;
                Some((k.clone(), n))
            })
            .collect()
    }

    /// The key of the song `id` in semitones; 0 without an entry.
    pub fn get(&self, id: &str) -> i8 {
        self.keys.get(id).copied().unwrap_or(0)
    }

    /// Remember the key of `id`; 0 forgets it. `Err` carries the code: `key-out-of-range`,
    /// `store-damaged`, `write-failed` (the key then stays as it was).
    pub fn set(&mut self, id: &str, semitones: i8) -> Result<(), &'static str> {
        if semitones.unsigned_abs() > MAX_KEY as u8 {
            return Err("key-out-of-range");
        }
        if self.damaged {
            return Err("store-damaged");
        }
        if self.get(id) == semitones {
            return Ok(());
        }
        let before = self.keys.clone();
        if semitones == 0 {
            self.keys.remove(id);
        } else {
            self.keys.insert(id.to_string(), semitones);
        }
        if self.save().is_err() {
            self.keys = before;
            self.events.push("song-keys.write-failed".into());
            return Err("write-failed");
        }
        Ok(())
    }

    fn save(&self) -> std::io::Result<()> {
        let text = json!({"schema": SCHEMA, "keys": self.keys}).to_string();
        let tmp = self.path.with_extension("json.tmp");
        std::fs::write(&tmp, text)?;
        std::fs::rename(&tmp, &self.path)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn dir(name: &str) -> PathBuf {
        let d = std::env::temp_dir().join(format!("usn-keys-{}-{name}", std::process::id()));
        let _ = std::fs::remove_dir_all(&d);
        std::fs::create_dir_all(&d).unwrap();
        d
    }

    #[test]
    fn a_key_is_remembered_per_song_and_survives_a_reopen() {
        let d = dir("roundtrip");
        let mut k = SongKeys::open(&d);
        assert_eq!(k.get("a/b"), 0);
        assert!(!d.join(FILE).exists(), "opening writes nothing");
        k.set("a/b", -4).unwrap();
        k.set("c", 6).unwrap();
        assert_eq!(k.get("a/b"), -4);
        let again = SongKeys::open(&d);
        assert_eq!((again.get("a/b"), again.get("c"), again.get("other")), (-4, 6, 0));
        // key 0 forgets the song
        k.set("a/b", 0).unwrap();
        assert_eq!(SongKeys::open(&d).get("a/b"), 0);
        assert!(!std::fs::read_to_string(d.join(FILE)).unwrap().contains("a/b"));
    }

    #[test]
    fn keys_outside_the_range_are_refused() {
        let d = dir("range");
        let mut k = SongKeys::open(&d);
        assert_eq!((k.set("x", 7), k.set("x", -7)), (Err("key-out-of-range"), Err("key-out-of-range")));
        assert_eq!(k.get("x"), 0);
    }

    #[test]
    fn a_damaged_file_is_kept_and_nothing_is_written_over_it() {
        let d = dir("damaged");
        for bad in ["not json", r#"{"schema":"other","keys":{}}"#, r#"{"schema":"usn.song-keys/0","keys":{"a":9}}"#] {
            std::fs::write(d.join(FILE), bad).unwrap();
            let mut k = SongKeys::open(&d);
            assert_eq!(k.events, vec!["song-keys.damaged".to_string()], "{bad}");
            assert_eq!((k.get("a"), k.set("a", 2)), (0, Err("store-damaged")));
            assert_eq!(std::fs::read_to_string(d.join(FILE)).unwrap(), bad);
        }
    }

    #[test]
    fn an_unwritable_directory_keeps_the_old_key() {
        let mut k = SongKeys::open(&std::env::temp_dir().join("usn-keys-no-such-directory"));
        assert_eq!(k.set("a", 1), Err("write-failed"));
        assert_eq!(k.get("a"), 0);
        assert_eq!(k.events, vec!["song-keys.write-failed".to_string()]);
    }
}
