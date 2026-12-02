// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Song list state on top of the library scan and the browse list (DR-N25, DR-INT05, ML-C6,
//! ML-C7). The scan runs on a worker thread so the frame loop never waits for the disk; the
//! host polls once per frame. Holds no user-facing text: reasons are catalogue ids (DR-IF15).

use serde_json::{json, Value};
use std::collections::HashMap;
use std::path::Path;
use std::sync::mpsc::{channel, Receiver, TryRecvError};
use std::time::Duration;
use usn_browse::{Browse, Field};
use usn_library::Entry;

/// Rows per page: the size of the window shown and the step of page up/down.
pub const PAGE: usize = 10;
/// Catalogue id of the reason shown when the folder cannot be scanned.
pub const ROOT_MISSING: &str = "LIB-ROOT-MISSING";

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Status {
    /// No scan started yet.
    Idle,
    /// No song folder chosen.
    NoFolder,
    Scanning,
    Ready,
    /// The scan succeeded but found no song.
    Empty,
    /// The scan failed; the catalogue id of the reason.
    Failed(&'static str),
}

impl Status {
    pub fn id(&self) -> &'static str {
        match self {
            Status::Idle => "idle",
            Status::NoFolder => "no-folder",
            Status::Scanning => "scanning",
            Status::Ready => "ready",
            Status::Empty => "empty",
            Status::Failed(_) => "failed",
        }
    }
}

/// The song the player chose; `id` is path-derived and free of titles (event log, DR-IF10).
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Chosen {
    pub id: String,
    /// Folder path relative to the library root.
    pub path: String,
}

/// The `.txt` of a song folder: the first by name, as the library scan picks it.
pub fn txt_in(dir: &Path) -> Option<std::path::PathBuf> {
    let mut names: Vec<String> = std::fs::read_dir(dir)
        .ok()?
        .filter_map(|e| e.ok()?.file_name().into_string().ok())
        .filter(|n| n.len() > 4 && n.get(n.len() - 4..).is_some_and(|e| e.eq_ignore_ascii_case(".txt")))
        .collect();
    names.sort();
    names.first().map(|n| dir.join(n))
}

/// Event-log id of a song folder: hash of its relative path.
pub fn song_id(path: &str) -> String {
    let h = path.bytes().fold(0xcbf29ce484222325u64, |h, b| (h ^ u64::from(b)).wrapping_mul(0x100000001b3));
    format!("song-{h:016x}")
}

pub struct SongList {
    status: Status,
    rx: Option<Receiver<Result<Vec<Entry>, String>>>,
    rows: HashMap<String, Entry>,
    browse: Option<Browse>,
    field: Field,
}

impl Default for SongList {
    fn default() -> Self {
        Self { status: Status::Idle, rx: None, rows: HashMap::new(), browse: None, field: Field::Artist }
    }
}

impl std::fmt::Debug for SongList {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("SongList").field("status", &self.status).field("rows", &self.rows.len()).finish()
    }
}

fn nonempty(s: &str) -> Option<String> {
    Some(s.trim()).filter(|s| !s.is_empty()).map(String::from)
}

impl SongList {
    pub fn status(&self) -> &Status {
        &self.status
    }

    /// Scan `root` on a worker thread (after `delay`, a test hook for slow disks). A running scan
    /// is abandoned: its result is dropped.
    pub fn start(&mut self, root: Option<&str>, delay: Duration) {
        self.cancel();
        let Some(root) = root.map(String::from) else {
            self.status = Status::NoFolder;
            return;
        };
        let (tx, rx) = channel();
        std::thread::spawn(move || {
            std::thread::sleep(delay);
            let _ = tx.send(usn_library::scan(Path::new(&root)));
        });
        self.rx = Some(rx);
        self.status = Status::Scanning;
    }

    /// Abandon a running scan and forget the list.
    pub fn cancel(&mut self) {
        *self = Self { field: self.field, ..Self::default() };
    }

    /// Take a finished scan, if any; returns the readiness state id when the status changed.
    pub fn poll(&mut self) -> Option<&'static str> {
        let res = match self.rx.as_ref()?.try_recv() {
            Err(TryRecvError::Empty) => return None,
            Err(TryRecvError::Disconnected) => Err(String::new()),
            Ok(r) => r,
        };
        self.rx = None;
        match res {
            Ok(entries) if entries.is_empty() => self.status = Status::Empty,
            Ok(entries) => {
                self.show(entries);
                self.status = Status::Ready;
            }
            Err(_) => self.status = Status::Failed(ROOT_MISSING),
        }
        Some(match self.status {
            Status::Ready => "songs.ready",
            Status::Empty => "songs.empty",
            _ => "songs.failed",
        })
    }

    fn show(&mut self, mut entries: Vec<Entry>) {
        // Browse sorts stably by one field: feed it in title order so artist ties fall back to title.
        entries.sort_by_cached_key(|e| usn_browse::fold::fold(&e.title));
        let list = entries
            .iter()
            .map(|e| usn_browse::Entry {
                path: e.path.clone(),
                title: nonempty(&e.title),
                artist: nonempty(&e.artist),
                year: None,
                language: None,
            })
            .collect();
        self.browse = Browse::new(list, self.field, false, PAGE).ok();
        self.rows = entries.into_iter().map(|e| (e.path.clone(), e)).collect();
    }

    fn with(&mut self, f: impl FnOnce(&mut Browse)) -> bool {
        self.browse.as_mut().map(f).is_some()
    }

    pub fn down(&mut self) -> bool {
        self.with(Browse::down)
    }

    pub fn up(&mut self) -> bool {
        self.with(Browse::up)
    }

    pub fn page_down(&mut self) -> bool {
        self.with(Browse::page_down)
    }

    pub fn page_up(&mut self) -> bool {
        self.with(Browse::page_up)
    }

    /// Switch between artist and title order; the selection stays.
    pub fn toggle_sort(&mut self) -> bool {
        self.field = if self.field == Field::Artist { Field::Title } else { Field::Artist };
        let field = self.field;
        self.with(|b| b.sort(field, false))
    }

    fn selected_entry(&self) -> Option<&Entry> {
        self.rows.get(self.browse.as_ref()?.selected()?)
    }

    /// Choose the focused song; `Err` carries the command error code.
    pub fn choose(&self) -> Result<Chosen, &'static str> {
        let e = self.selected_entry().ok_or("nothing-to-select")?;
        if !e.valid {
            return Err("song-invalid");
        }
        Ok(Chosen { id: song_id(&e.path), path: e.path.clone() })
    }

    /// First fatal reason of an unusable song: the catalogue id shown to the player.
    fn reason(e: &Entry) -> Option<&str> {
        if e.valid { None } else { e.reasons.iter().map(String::as_str).find(|r| usn_library::is_fatal(r)) }
    }

    /// State for the presentation layer and the control interface: status, focus position and
    /// the page of rows around the focus (ids and catalogue ids only).
    pub fn to_json(&self, chosen: Option<&Chosen>) -> Value {
        let (mut total, mut focus, mut first, mut rows) = (0, None, 0, Vec::new());
        if let Some(b) = &self.browse {
            let view = b.view();
            total = view.len();
            focus = b.selected().and_then(|s| view.iter().position(|p| *p == s));
            first = focus.map_or(0, |f| f / PAGE * PAGE);
            for (i, p) in view.iter().enumerate().skip(first).take(PAGE) {
                let Some(e) = self.rows.get(*p) else { continue };
                rows.push(json!({
                    "path": e.path, "artist": e.artist, "title": e.title,
                    "valid": e.valid, "reason": Self::reason(e), "focus": Some(i) == focus,
                }));
            }
        }
        json!({
            "status": self.status.id(),
            "reason": if let Status::Failed(r) = self.status { Some(r) } else { None },
            "sort": if self.field == Field::Artist { "artist" } else { "title" },
            "total": total, "focus": focus, "first": first, "rows": rows,
            "chosen": chosen.and_then(|c| self.rows.get(&c.path).map(|e| json!({"id": c.id, "artist": e.artist, "title": e.title}))),
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;
    use std::time::Instant;

    fn song(root: &Path, dir: &str, artist: &str, title: &str, audio: bool) {
        let d = root.join(dir);
        fs::create_dir_all(&d).unwrap();
        let txt = format!("#TITLE:{title}\n#ARTIST:{artist}\n#MP3:a.wav\n#BPM:120\n#GAP:0\n: 0 4 0 la\nE\n");
        fs::write(d.join("a.txt"), txt).unwrap();
        if audio {
            fs::write(d.join("a.wav"), [0u8; 8]).unwrap();
        }
    }

    fn wait(l: &mut SongList) -> &'static str {
        let t = Instant::now();
        loop {
            if let Some(s) = l.poll() {
                return s;
            }
            assert!(t.elapsed() < Duration::from_secs(20), "scan did not finish");
            std::thread::sleep(Duration::from_millis(5));
        }
    }

    fn paths(l: &SongList) -> Vec<String> {
        l.to_json(None)["rows"].as_array().unwrap().iter().map(|r| r["path"].as_str().unwrap().into()).collect()
    }

    #[test]
    fn lists_by_artist_then_title_and_marks_unusable_songs() {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-a", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        song(&dir, "s1", "Beta", "Zeta", true);
        song(&dir, "s2", "Alpha", "Omega", true);
        song(&dir, "s3", "Beta", "Alpha", false);
        let mut l = SongList::default();
        l.start(dir.to_str(), Duration::ZERO);
        assert_eq!(l.status(), &Status::Scanning);
        assert_eq!(wait(&mut l), "songs.ready");
        assert_eq!(paths(&l), ["s2", "s3", "s1"]); // artist, then title
        assert_eq!(l.choose().unwrap().path, "s2");
        l.down();
        assert_eq!(l.choose(), Err("song-invalid"));
        let j = l.to_json(None);
        assert_eq!(j["rows"][1]["reason"], "LIB-AUDIO-MISSING");
        assert_eq!(j["rows"][0]["reason"], Value::Null);
        l.toggle_sort(); // title order; selection stays on s3
        assert_eq!(paths(&l), ["s3", "s2", "s1"]);
        assert_eq!(l.to_json(None)["focus"], 0);
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn no_folder_missing_folder_and_empty_folder_have_their_own_status() {
        let mut l = SongList::default();
        l.start(None, Duration::ZERO);
        assert_eq!(l.poll(), None);
        assert_eq!(l.status(), &Status::NoFolder);
        l.start(Some("/nonexistent/usn-songlist"), Duration::ZERO);
        assert_eq!(wait(&mut l), "songs.failed");
        assert_eq!(l.status(), &Status::Failed(ROOT_MISSING));
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-b", std::process::id()));
        fs::create_dir_all(&dir).unwrap();
        l.start(dir.to_str(), Duration::ZERO);
        assert_eq!(wait(&mut l), "songs.empty");
        assert_eq!(l.choose(), Err("nothing-to-select"));
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn scan_runs_off_the_caller_and_cancel_drops_its_result() {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-c", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        song(&dir, "s1", "A", "B", true);
        let mut l = SongList::default();
        l.start(dir.to_str(), Duration::from_millis(200));
        assert_eq!(l.poll(), None); // returns at once while the worker still sleeps
        l.cancel();
        std::thread::sleep(Duration::from_millis(300));
        assert_eq!(l.poll(), None);
        assert_eq!(l.status(), &Status::Idle);
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn paging_clamps_and_window_follows_the_focus() {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-d", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        for i in 0..25 {
            song(&dir, &format!("s{i:02}"), &format!("A{i:02}"), "T", true);
        }
        let mut l = SongList::default();
        l.start(dir.to_str(), Duration::ZERO);
        wait(&mut l);
        l.page_down();
        l.page_down();
        l.page_down();
        let j = l.to_json(None);
        assert_eq!((j["total"].clone(), j["focus"].clone(), j["first"].clone()), (25.into(), 24.into(), 20.into()));
        assert_eq!(j["rows"].as_array().unwrap().len(), 5);
        l.page_up();
        assert_eq!(l.to_json(None)["focus"], 14);
        l.up();
        l.down();
        assert_eq!(l.to_json(None)["first"], 10);
        fs::remove_dir_all(&dir).unwrap();
    }
}
