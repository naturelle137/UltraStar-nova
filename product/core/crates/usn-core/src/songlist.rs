// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Song list state on top of the library scan, the ranked library search, the browse list and the
//! readiness verdict per song (DR-N25, DR-M15, DR-IF03, DR-INT05, ML-C6, ML-C7). A worker thread reads the
//! persisted index, shows it, then rescans incrementally, so the frame loop never waits for the
//! disk; the host polls once per frame. While the host watches the folder, the same incremental
//! rescan repeats silently, so a song added while the game runs is listed by itself
//! (KPI-04.LIST). Search works on the scanned entries
//! in memory. Choosing a plain audio file queues its preparation (ADR-0032, [`crate::queue`]),
//! which goes on whatever the game does. Holds no user-facing text: reasons are catalogue ids
//! (DR-IF15).

use crate::control::{Dir, Search};
use crate::correction;
use crate::evict;
use crate::folderwrite;
use crate::moods;
use crate::prepare::{self, Prepared};
use crate::queue::Queue;
use crate::stems;
use serde_json::{json, Value};
use std::collections::{HashMap, HashSet};
use std::path::{Path, PathBuf};
use std::sync::mpsc::{channel, Receiver, Sender, TryRecvError};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};
use usn_browse::{Browse, Field, Group};
use usn_library::filter::{Facets, Filter};
use usn_library::genre::Source as GenreSource;
use usn_library::{index, Entry, Library};
use usn_readiness::{Readiness, State, View};

/// Rows per page: the size of the window shown and the step of page up/down.
pub const PAGE: usize = 10;
/// Catalogue id of the reason shown when the folder cannot be scanned.
pub const ROOT_MISSING: &str = "LIB-ROOT-MISSING";
/// Catalogue id shown when the index could not be saved; the list itself is complete.
pub const INDEX_UNSAVED: &str = "LIB-INDEX-WRITE-FAILED";
/// Catalogue id of the reason an audio file without a `.txt` cannot be sung yet.
pub const NOT_PREPARED: &str = "SONG_NOT_PREPARED";
/// Catalogue id of the reason a plain audio file cannot be sung while it is being prepared.
pub const PREPARING: &str = "SONG_PREPARING";
/// Catalogue id of the reason a plain audio file cannot be sung while it waits for the worker.
pub const QUEUED: &str = "SONG_QUEUED";
/// The separation model's file below the model directory (`usn_prep/models.toml`).
pub const SEPARATION_MODEL: &str = "spleeter-2stems-onnx/spleeter-2stems.onnx";
/// The lyrics recognition model's file below the model directory (same manifest).
pub const WORDS_MODEL: &str = "whisper-medium-ct2/08e178d48790749d25932bbc082711ddcfdfbc4f/model.bin";
/// The model of the mood embedding (same manifest).
pub const MOOD_MODEL: &str = "whisper-base-ct2/ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66/model.bin";
/// Longest search query in characters.
pub const QUERY_MAX: usize = 40;
/// Pause between the end of a scan and the next automatic one. Together with the scan itself it
/// stays within the provisional KPI-04.LIST value of 10 s.
pub const WATCH_EVERY: Duration = Duration::from_secs(5);
/// A slow disk or huge library: the pause is at least this many times the last scan's duration.
const WATCH_REST: u32 = 10;
/// On-screen keyboard, row by row of `KEY_COLUMNS`; the search folds case and diacritics.
pub const KEYS: [&str; 39] = [
    "a", "b", "c", "d", "e", "f", "g", "h", "i", "j", "k", "l", "m", "n", "o", "p", "q", "r", "s", "t",
    "u", "v", "w", "x", "y", "z", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", " ", "del", "done",
];
pub const KEY_COLUMNS: usize = 10;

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
    /// Folder path relative to the library root (the audio file of a prepared song).
    pub path: String,
    /// The prepared `.txt` of a plain audio file (outside the song folder).
    pub txt: Option<PathBuf>,
    /// The reference contour of a song the game prepared: it is scored in contour mode (ADR-0034).
    pub contour: Option<PathBuf>,
    /// The plain audio file is sung at once, unprepared: its own audio, lyric lines when there are
    /// line times, no notes and no score (the preparation is queued after the song).
    pub sing_along: bool,
}

/// The choice offered for a plain audio file that is not prepared: sing it now or prepare it.
#[derive(Debug, Clone, PartialEq, Eq)]
struct Choice {
    path: String,
    /// 0: sing now, 1: prepare.
    focus: usize,
}

/// Options of the choice, in their order: catalogue ids.
pub const CHOICE_OPTIONS: [&str; 2] = ["sing-now", "prepare"];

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

/// Readiness verdict of a song folder (DR-IF03): `classic-valid` or `classic-invalid` (RDY-15).
fn classic(valid: bool) -> View {
    // classic verdicts do not depend on a pipeline version (RDY-23)
    let mut m = Readiness::new("");
    m.discover_classic(valid);
    m.view().expect("discovery from nothing is an allowed transition").clone()
}

/// The lyrics source of a prepared song as the list shows it (PFS-53): `tag`, `lrc`, `online`, `asr`;
/// none for a song without words.
pub(crate) fn lyrics_source_label(s: &str) -> &'static str {
    match s {
        "tag" => "tag",
        "lrc" => "lrc",
        "asr" => "asr",
        s if s.starts_with("online") => "online",
        _ => "none",
    }
}

fn is_ready(v: &View) -> bool {
    v.state == State::ClassicValid || v.state.is_playable()
}

/// A scanned song with what the worker thread looked up on disk.
struct Found {
    entry: Entry,
    look: Look,
}

/// What the view shows of a song beyond its entry.
#[derive(PartialEq)]
struct Look {
    /// Time the song appeared in the library.
    added: Option<i64>,
    /// Cover file to show; `None` shows the placeholder.
    cover: Option<String>,
    /// Size and change time of the cover: a file still being copied must be loaded again.
    cover_state: Option<(u64, Option<SystemTime>)>,
    /// Stored preparation of a plain audio file.
    prepared: Option<Prepared>,
    corrupt: bool,
    /// The song has no words only because the recognition model was missing.
    wordless: bool,
    /// Title and artist of a plain audio file come from its tags, not from its file name.
    tagged: bool,
    /// The reference contour that scores the song (ADR-0034): its stored result for a plain audio
    /// file, or for the `.txt` this game wrote into the song folder while its notes are still the
    /// stored ones. A classic song, or one the player edited, has none and is scored by its notes.
    contour: Option<PathBuf>,
    /// The `.txt` of the folder is an export of a prepared song (WP-M4-08): a correction of its
    /// prepared model, or a classic import of a file that does not match its export identity.
    exported: Option<correction::Origin>,
    /// The genre of the song is derived (#861), not the song's own `#GENRE`; the song file is untouched.
    genre_derived: Option<GenreSource>,
}

/// Classic songs and prepared plain files: the songs that have moods (#865).
fn can_sing(entry: &Entry, look: &Look) -> bool {
    if entry.audio_only { look.prepared.is_some() } else { entry.valid }
}

/// A video file in a container the product cannot decode: listed, never prepared (PFS-30).
fn unsupported(e: &Entry) -> bool {
    e.audio_only && e.reasons.iter().any(|r| r == usn_library::VIDEO_UNSUPPORTED)
}

/// Songs and audio files of a library with what the view needs from disk.
fn found(root: &Path, library: &Library, store: Option<&Path>, index_dir: Option<&Path>) -> Vec<Found> {
    let mut adopt: Vec<(String, PathBuf)> = Vec::new();
    // a chart the player saved beside a plain file is no song of its own: the plain file is listed,
    // and its preparation fits the chart to its audio (issue #826)
    let listed: Vec<Entry> = library.songs.iter().map(|e| usn_library::chart_beside(root, e).unwrap_or_else(|| e.clone())).chain(library.audio.iter().cloned()).collect();
    let found: Vec<Found> = listed
        .iter()
        .map(|entry| {
            // cover rungs: #COVER, folder files, then the picture embedded in the media file (PFS-33)
            let cover = usn_library::cover_file(root, entry)
                .or_else(|| index_dir.zip(usn_library::media_file(root, entry)).and_then(|(d, m)| crate::cover::embedded(&m, d)))
                .and_then(|p| p.into_os_string().into_string().ok());
            let cover_state = cover.as_ref().and_then(|p| std::fs::metadata(p).ok()).map(|m| (m.len(), m.modified().ok()));
            let (prepared, corrupt) = store.filter(|_| entry.audio_only).map_or((None, false), |s| prepare::inspect(s, &root.join(&entry.path)));
            let (wordless, contour, exported) = match &prepared {
                Some(p) => (p.unrecognised, p.contour.clone(), None),
                None => store.filter(|_| !entry.audio_only).map_or((false, None, None), |s| folder_result(s, &root.join(&entry.path))),
            };
            if let Some(s) = store {
                let result = prepared.as_ref().map(|p| (p.txt.as_path(), root.join(&entry.path))).or_else(|| contour.as_deref().zip(generated(&root.join(&entry.path)).map(|(_, a)| a)));
                adopt.extend(result.and_then(|(file, audio)| Some((evict::key_of(s, file)?, std::path::absolute(audio).ok()?))));
            }
            let mut entry = entry.clone();
            let tagged = entry.audio_only && !unsupported(&entry) && { let file = root.join(&entry.path); identify(&mut entry, &file, prepared.as_ref()) };
            Found { look: Look { added: added(&root.join(&entry.path)), cover, cover_state, prepared, corrupt, wordless, tagged, contour, exported, genre_derived: None }, entry }
        })
        .collect();
    if let Some(s) = store.filter(|_| !adopt.is_empty()) {
        evict::adopt(s, &adopt);
    }
    found
}

/// Give a plain audio file the identity of a library item (WP-M4-07): title and artist from its
/// tags or a cleaned file/folder name, and the filter metadata (genre,
/// language, year, ...) of its stored preparation once there is one, read like a classic `.txt`.
/// Nothing here changes the path or the store key. True if a tag named the song.
fn identify(entry: &mut Entry, file: &Path, prepared: Option<&Prepared>) -> bool {
    let tags = crate::tags::read(file);
    let named = tags.title.is_some() || tags.artist.is_some();
    (entry.artist, entry.title) = usn_library::identity::resolve(file, tags.artist.as_deref(), tags.title.as_deref());
    if let Some(bytes) = prepared.and_then(|p| std::fs::read(&p.txt).ok()) {
        entry.meta = usn_library::txt::check(&bytes).meta;
    }
    named
}

/// The `.txt` this game wrote into the song folder `dir`, and the audio file it was made from.
pub(crate) fn generated(dir: &Path) -> Option<(Vec<u8>, PathBuf)> {
    let txt = std::fs::read(txt_in(dir)?).ok().filter(|t| folderwrite::ours(t))?;
    let name = folderwrite::header_value(&txt, "AUDIO").or_else(|| folderwrite::header_value(&txt, "MP3"))?;
    let audio = dir.join(Path::new(&name).file_name()?);
    Some((txt, audio))
}

/// For a song folder holding a `.txt` this game wrote: whether its stored result has no words only
/// because the model was missing, and the contour that still scores it (its notes are the stored
/// ones; an edited song is a classic song, ADR-0034).
fn folder_result(store: &Path, dir: &Path) -> (bool, Option<PathBuf>, Option<correction::Origin>) {
    let Some((txt, audio)) = generated(dir) else {
        // an exported song is a classic song (no contour), marked as a correction while it matches (WP-M4-08)
        let exported = txt_in(dir).and_then(|t| std::fs::read(t).ok()).and_then(|t| correction::classify(&t, dir, store));
        return (false, None, exported);
    };
    let Some(p) = prepare::lookup(store, &audio) else { return (false, None, None) };
    let same = std::fs::read(&p.txt).is_ok_and(|stored| same_notes(&txt, &stored));
    (p.unrecognised, p.contour.filter(|_| same), None)
}

/// Two song files hold the same voices (notes, lines, text): the header and file names may differ.
fn same_notes(a: &[u8], b: &[u8]) -> bool {
    let voices = |t: &[u8]| -> Option<Value> {
        let model: Value = serde_json::from_str(&usn_codec::parse(t).model_json?).ok()?;
        Some(model["voices"].clone())
    };
    voices(a).is_some_and(|v| v.is_array() && Some(v) == voices(b))
}

enum Message {
    /// The persisted index, before the rescan.
    Cached(Vec<Found>),
    Scanned(Result<Rescan, String>),
}

struct Rescan {
    found: Vec<Found>,
    /// `.txt` files read and parsed; the others came from the index.
    parsed: usize,
    saved: bool,
    took: Duration,
}

/// Worker: show the index of `root` (if asked), rescan against it and save the result.
fn work(root: &Path, index_dir: Option<&Path>, store: Option<&Path>, delay: Duration, show_cached: bool, tx: &Sender<Message>) {
    let key = root.canonicalize().ok();
    let stored = index_dir.zip(key.as_deref()).and_then(|(d, k)| index::load(d, k));
    if let Some(library) = stored.as_ref().filter(|_| show_cached) {
        let _ = tx.send(Message::Cached(found(root, library, store, index_dir)));
    }
    std::thread::sleep(delay);
    let started = Instant::now();
    let scanned = usn_library::rescan(root, stored.as_ref()).map(|(library, parsed)| {
        let saved = match index_dir.zip(key.as_deref()) {
            Some((d, k)) if stored.as_ref() != Some(&library) => index::save(d, k, &library).is_ok(),
            _ => true,
        };
        let found = found(root, &library, store, index_dir);
        Rescan { found, parsed, saved, took: started.elapsed() }
    });
    let _ = tx.send(Message::Scanned(scanned));
}

/// When the song folder appeared on this disk (creation time, else last change), in ns.
fn added(dir: &Path) -> Option<i64> {
    let m = std::fs::metadata(dir).ok()?;
    let t = m.created().or_else(|_| m.modified()).ok()?;
    i64::try_from(t.duration_since(UNIX_EPOCH).ok()?.as_nanos()).ok()
}

/// The collection the list shows: its present members, and how many members are not in the library.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Shown {
    pub id: String,
    pub name: String,
    pub members: HashSet<String>,
    pub missing: usize,
}

pub struct SongList {
    status: Status,
    /// Where the index is kept, outside the song folder; none: every scan starts from nothing.
    index_dir: Option<PathBuf>,
    /// Song folder of the running list.
    root: Option<String>,
    rx: Option<Receiver<Message>>,
    /// The running scan was started by [`SongList::watch`], not by opening the list or on request.
    automatic: bool,
    /// Earliest start of the next automatic scan; set when a scan ends.
    due: Option<Instant>,
    watch_every: Duration,
    /// `.txt` files parsed by the last finished scan.
    parsed: Option<usize>,
    /// The last scan could not save its index.
    unsaved: bool,
    /// A scan finished since the lists last took it over ([`SongList::take_scanned`]).
    scanned: bool,
    /// Scanned songs in path order (the input of the search).
    entries: Vec<Entry>,
    /// Path -> index into `entries`.
    rows: HashMap<String, usize>,
    /// Parallel to `entries`.
    looks: Vec<Look>,
    browse: Option<Browse>,
    field: Field,
    /// What the list is grouped by (WP-M5-04); kept across scans like the order.
    group: Option<Group>,
    /// The values of the filter facets in the library, built when a scan is taken over.
    facets: Facets,
    query: String,
    /// Genre, edition, tag, language and decade filter; combined with the query.
    filter: Filter,
    /// The collection shown (WP-M5-02): only its members are listed, together with query and filter.
    collection: Option<Shown>,
    /// Song path -> names of the collections it is in, for the chips of a row.
    memberships: HashMap<String, Vec<String>>,
    /// Cursor on the open on-screen keyboard.
    keyboard: Option<usize>,
    /// Path of the not-ready song the player just chose: its reason is on show.
    refused: Option<String>,
    /// The sing-now-or-prepare choice for the unprepared song that was chosen.
    choice: Option<Choice>,
    /// Result of the last export action (WP-M4-08): the written file name or the catalogue id of the
    /// reason; on show until the next command.
    export: Option<Result<String, &'static str>>,
    /// The surprise pick found no song to offer; on show until the next command.
    no_surprise: bool,
    /// Highscore keys of songs whose file was read for them: a key follows the file's bytes.
    keys: std::sync::Mutex<HashMap<String, Vec<String>>>,
    /// Number of scans started and lists taken: the view drops what it cached for an earlier one.
    scan: u64,
    /// Where prepared songs are stored; none: plain audio files cannot be prepared.
    store: Option<PathBuf>,
    /// `library.write_song_files`: a prepared song also gets its `.txt` in its song folder (PFS-45).
    write_song_files: bool,
    /// `library.online_lyrics` (#612): the worker looks lyrics up at LRCLIB.
    online_lyrics: bool,
    /// Online genre answers per folded artist (#861), kept beside the index.
    genre_cache: crate::genres::Cache,
    /// The running online genre lookup, and the earliest start of the next one.
    genre_lookup: Option<crate::genres::Lookup>,
    genre_retry: Option<Instant>,
    /// Artists still without any genre after the last derivation: (name, folded).
    genre_open: Vec<(String, String)>,
    /// Audio features and chosen moods (#865), and the background pass that fills them.
    moods: moods::Store,
    mood_run: moods::Background,
    /// Changes when the songs of the list change: the mood pass looks at them again.
    revision: u64,
    /// `library.storage_budget` (DR-HW08, ADR-0042): bytes the store may hold; none: no eviction.
    storage_budget: Option<u64>,
    /// Store key of the result stored last.
    last_stored: Option<String>,
    /// Songs waiting for the worker, the running one and the failed ones.
    queue: Queue,
    /// The separation model file, and whether the last look found it missing.
    model: Option<PathBuf>,
    model_missing: bool,
    words_model: Option<PathBuf>,
    words_model_missing: bool,
    /// Prepared again since the start: once each, so a song whose new result cannot replace the
    /// old one (read-only folder, broken model) stays playable.
    renewed: HashSet<PathBuf>,
}

impl Default for SongList {
    fn default() -> Self {
        Self {
            status: Status::Idle,
            index_dir: None,
            root: None,
            rx: None,
            automatic: false,
            due: None,
            watch_every: WATCH_EVERY,
            parsed: None,
            unsaved: false,
            scanned: false,
            entries: Vec::new(),
            rows: HashMap::new(),
            looks: Vec::new(),
            browse: None,
            field: Field::Artist,
            group: None,
            facets: Facets::default(),
            query: String::new(),
            filter: Filter::default(),
            collection: None,
            memberships: HashMap::new(),
            keyboard: None,
            refused: None,
            choice: None,
            export: None,
            no_surprise: false,
            keys: std::sync::Mutex::default(),
            scan: 0,
            store: None,
            write_song_files: true,
            online_lyrics: false,
            genre_cache: Default::default(),
            genre_lookup: None,
            genre_retry: None,
            genre_open: Vec::new(),
            moods: moods::Store::default(),
            mood_run: moods::Background::default(),
            revision: 0,
            storage_budget: None,
            last_stored: None,
            queue: Queue::default(),
            model: None,
            model_missing: false,
            words_model: None,
            words_model_missing: false,
            renewed: HashSet::new(),
        }
    }
}

impl std::fmt::Debug for SongList {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("SongList").field("status", &self.status).field("rows", &self.entries.len()).finish()
    }
}

fn nonempty(s: &str) -> Option<String> {
    Some(s.trim()).filter(|s| !s.is_empty()).map(String::from)
}

impl SongList {
    pub fn status(&self) -> &Status {
        &self.status
    }

    /// Keep the library index in `dir`.
    pub fn set_index_dir(&mut self, dir: PathBuf) {
        self.genre_cache = crate::genres::Cache::load(&dir);
        self.moods = moods::Store::load(&dir, dir.parent().unwrap_or(&dir));
        self.index_dir = Some(dir);
    }

    /// Store prepared songs in `store`, made by the worker command `cmd` (ADR-0032); what an
    /// earlier run left queued there is resumed. Without a worker command preparing fails with
    /// `PREP_UNAVAILABLE`.
    pub fn set_preparation(&mut self, store: PathBuf, cmd: Option<Vec<String>>) {
        self.queue = Queue::open(store.clone(), cmd);
        self.queue.set_online_lyrics(self.online_lyrics);
        evict::sweep(&store);
        self.store = Some(store);
    }

    /// `library.storage_budget` (DR-HW08): none means nothing is ever evicted.
    pub fn set_storage_budget(&mut self, bytes: Option<u64>) {
        self.storage_budget = bytes;
    }

    pub fn storage_budget(&self) -> Option<u64> {
        self.storage_budget
    }

    /// The songs the store must not lose that the queue and the caller know: queued or preparing,
    /// and in use (`busy`, store keys). Classic songs (a song folder holding the `.txt` the game
    /// wrote keeps its contour in the store) and entries without a record are told by the store.
    fn protection(&self, busy: &[String], listed: &[String]) -> Result<evict::Context, &'static str> {
        let mut owners = std::collections::HashMap::new();
        for audio in self.queue.songs() {
            if let (Some(key), Some(v)) = (prepare::key(audio), self.queue.view(audio)) {
                owners.insert(key, if v.state == State::Preparing { evict::Owner::Preparing } else { evict::Owner::Queued });
            }
        }
        for key in busy {
            owners.insert(key.clone(), evict::Owner::Preparing);
        }
        Ok(evict::Context { owners, wanted: self.store_keys_of(listed) })
    }

    /// The store keys of the songs `ids` (song paths of the list): the key of their audio file, which
    /// is the entry of their stems or of their preparation.
    pub fn store_keys_of(&self, ids: &[String]) -> HashSet<String> {
        let Some(root) = self.root.as_deref().map(Path::new) else { return HashSet::new() };
        ids.iter()
            .filter_map(|id| {
                let e = self.entry(id).filter(|e| e.valid)?;
                let audio = if e.audio_only { root.join(&e.path) } else { stems::chart(&root.join(&e.path))?.0 };
                prepare::key(&audio)
            })
            .collect()
    }

    /// Store key of the result a song of the list was chosen with (its contour lies in the entry).
    pub fn store_key(&self, chosen: &Chosen) -> Option<String> {
        let file = chosen.contour.as_deref().or(chosen.txt.as_deref())?;
        evict::key_of(self.store.as_deref()?, file)
    }

    /// Store key of the result stored last (a preparation that just finished).
    pub fn last_stored(&self) -> Option<String> {
        self.last_stored.clone()
    }

    /// The names of the songs of `plan`: the audio file name of their usage record, else the key.
    pub fn storage_names(&self, plan: &evict::Plan) -> Vec<String> {
        let usage = self.store.as_deref().map(evict::Usage::load).unwrap_or_default();
        plan.evict
            .iter()
            .map(|i| usage.get(&i.key).and_then(|r| r.audio.as_deref()).and_then(Path::file_stem).map_or_else(|| i.key.clone(), |n| n.to_string_lossy().into_owned()))
            .collect()
    }

    /// What eviction down to `budget` would remove now, without removing it.
    pub fn storage_plan(&self, budget: u64, busy: &[String], listed: &[String]) -> Result<evict::Plan, &'static str> {
        let store = self.store.as_deref().ok_or("no-store")?;
        Ok(evict::plan_store(store, &self.protection(busy, listed)?, budget))
    }

    /// Evict down to `budget` (a run that was interrupted is finished first). The list shows an
    /// evicted song as not prepared at once.
    pub fn storage_evict(&mut self, budget: u64, busy: &[String], listed: &[String]) -> Result<(evict::Plan, Vec<evict::Applied>), &'static str> {
        let store = self.store.clone().ok_or("no-store")?;
        let ctx = self.protection(busy, listed)?;
        let (plan, applied) = evict::apply_store(&store, &ctx, budget);
        let gone: Vec<&str> = applied.iter().filter(|a| matches!(a.status, "deleted" | "vanished")).map(|a| a.key.as_str()).collect();
        for look in &mut self.looks {
            if look.prepared.as_ref().and_then(|p| evict::key_of(&store, &p.txt)).is_some_and(|k| gone.contains(&k.as_str())) {
                look.prepared = None;
                look.contour = None;
                look.wordless = false;
            }
        }
        let evicted: Vec<String> = self.entries.iter().zip(&self.looks).filter(|(e, l)| e.audio_only && l.prepared.is_none() && !e.meta.mood.is_empty()).map(|(e, _)| e.path.clone()).collect();
        self.retag(&evicted);
        self.scan += 1;
        Ok((plan, applied))
    }

    /// An evicted result may belong to a song of the list that shows it as prepared: nothing to do
    /// for the entries the list holds, they are updated in [`SongList::storage_evict`].
    fn note_use(&self, key: Option<String>, audio: Option<PathBuf>) {
        if let (Some(store), Some(key)) = (self.store.as_deref(), key) {
            evict::touch(store, &key, audio.as_deref());
        }
    }

    /// `library.online_lyrics` (#612, PFS-53): from the next song on the worker may use LRCLIB.
    pub fn set_online_lyrics(&mut self, on: bool) {
        self.online_lyrics = on;
        self.queue.set_online_lyrics(on);
        // the same consent covers the genre lookup (#861): without it nothing is asked any more
        if !on {
            self.genre_lookup = None;
        }
    }

    /// Per frame (#861): take the answers of the online genre lookup, and start it when it is allowed:
    /// the player agreed, the songs are on show (`idle`, never during a song) and a helper exists.
    /// A song whose artist has no genre in the library gets the one MusicBrainz lists for the artist.
    pub fn pump_genres(&mut self, idle: bool) {
        let mut changed = false;
        if let Some(job) = &self.genre_lookup {
            if !idle {
                job.pause();
            }
            loop {
                match job.rx.try_recv() {
                    Ok((key, Some(genres))) => {
                        self.genre_cache.put(key, genres);
                        changed = true;
                    }
                    Ok((_, None)) => self.genre_retry = Some(Instant::now() + crate::genres::OFFLINE_PAUSE),
                    Err(TryRecvError::Empty) => break,
                    Err(TryRecvError::Disconnected) => {
                        self.genre_lookup = None;
                        break;
                    }
                }
            }
        }
        if changed {
            if let Some(d) = &self.index_dir {
                self.genre_cache.save(d);
            }
            self.rederive();
        }
        if !idle || !self.online_lyrics || self.genre_lookup.is_some() || self.genre_retry.is_some_and(|t| Instant::now() < t) {
            return;
        }
        let todo: Vec<(String, String)> = self.genre_open.iter().filter(|(_, k)| !self.genre_cache.fresh(k)).cloned().collect();
        let cmd = self.queue.cmd().map(crate::genres::helper).filter(|c| !c.is_empty());
        if let (false, Some(cmd)) = (todo.is_empty(), cmd) {
            self.genre_lookup = Some(crate::genres::Lookup::start(cmd, todo));
        }
    }

    /// Set the moods of the songs that can be sung: classic ones and prepared plain files (#865).
    fn tag_moods(&self, scanned: &mut [Found]) {
        for f in scanned {
            f.entry.meta.mood = if can_sing(&f.entry, &f.look) { self.moods.of(&f.entry.path, &f.entry.meta.genre) } else { Vec::new() };
        }
    }

    /// The moods of the songs `paths` changed: entries, facet values and a mood filter follow.
    fn retag(&mut self, paths: &[String]) {
        if paths.is_empty() {
            return;
        }
        for p in paths {
            let Some(&i) = self.rows.get(p) else { continue };
            self.entries[i].meta.mood = if can_sing(&self.entries[i], &self.looks[i]) { self.moods.of(p, &self.entries[i].meta.genre) } else { Vec::new() };
        }
        self.facets = Facets::of(&self.entries);
        if !self.filter.mood.is_empty() && self.browse.is_some() {
            let hits = self.visible(&self.query);
            self.with(|b| b.narrow(hits));
            self.unranked_without_query();
        }
    }

    /// The background pass may run: there is a worker and it is not switched off.
    fn mood_cmd(&self) -> Option<Vec<String>> {
        // `USN_MOOD_BACKGROUND=off`: headless product tests whose songs are test tones
        if std::env::var("USN_MOOD_BACKGROUND").is_ok_and(|v| v == "off") {
            return None;
        }
        Some(crate::genres::helper(self.queue.cmd()?)).filter(|c| !c.is_empty())
    }

    /// Per frame (#865): measure the songs without features, one at a time, only while `idle`.
    /// Returns how many songs got their result since the last call.
    pub fn pump_moods(&mut self, idle: bool) -> usize {
        let cmd = self.mood_cmd();
        // the embedding of the Whisper base model, when it is installed (#914)
        let models = self.queue.cmd().and_then(|c| c.iter().position(|a| a == "--model-dir").and_then(|i| c.get(i + 1))).map(PathBuf::from);
        let models = models.filter(|d| d.join(MOOD_MODEL).is_file());
        let root = self.root.as_deref().map(Path::new);
        let (entries, looks) = (&self.entries, &self.looks);
        let new = self.mood_run.poll(idle, cmd.as_deref(), models.as_deref(), self.revision, &mut self.moods, || {
            let Some(root) = root else { return Vec::new() };
            entries
                .iter()
                .zip(looks)
                .filter(|(e, l)| can_sing(e, l))
                .map(|(e, _)| moods::Candidate { path: e.path.clone(), file: root.join(&e.path), plain: e.audio_only })
                .collect()
        });
        self.retag(&new);
        if new.is_empty() && !self.mood_run.pending(self.revision) {
            self.moods.save();
        }
        new.len()
    }

    /// Write the mood features not saved yet (the game ends).
    pub fn save_moods(&mut self) {
        self.moods.save();
    }

    /// Songs still wait to be measured: other background work (stems) holds back.
    pub fn moods_pending(&self) -> bool {
        self.mood_cmd().is_some() && !self.entries.is_empty() && self.mood_run.pending(self.revision)
    }

    /// The player's moods of the song `path`; `None` goes back to the automatic ones.
    pub fn choose_mood(&mut self, path: &str, moods: Option<&[String]>) -> Result<(), &'static str> {
        if self.entry(path).is_none() {
            return Err("unknown-song");
        }
        self.moods.choose(path, moods)?;
        self.retag(&[path.to_string()]);
        self.scan += 1;
        Ok(())
    }

    /// The song `path`, its moods and whether the player chose them; none for a song that is not
    /// in the library or cannot be sung (it shows no moods).
    pub fn mood_of(&self, path: &str) -> Option<(&Entry, bool)> {
        let i = *self.rows.get(path)?;
        let e = self.entries.get(i)?;
        can_sing(e, self.looks.get(i)?).then(|| (e, self.moods.is_chosen(path)))
    }

    /// Apply the genres of the online answers to the songs still without one.
    fn rederive(&mut self) {
        if self.entries.is_empty() {
            return;
        }
        let found = std::mem::take(&mut self.entries).into_iter().zip(std::mem::take(&mut self.looks)).map(|(entry, look)| Found { entry, look }).collect();
        self.show(found);
    }

    /// `library.write_song_files` (PFS-45): off keeps every prepared song in the store only.
    pub fn set_write_song_files(&mut self, on: bool) {
        self.write_song_files = on;
    }

    /// The store and worker that make the stems of a song with its own `.txt` in the background
    /// ([`crate::stems::Background`], #859); none without a store or a worker, and none when
    /// `USN_SEPARATE_BACKGROUND=off` (headless product tests whose songs are test tones).
    pub fn separator(&self) -> Option<crate::stems::Separator> {
        if std::env::var("USN_SEPARATE_BACKGROUND").is_ok_and(|v| v == "off") {
            return None;
        }
        let cmd = self.queue.cmd()?.to_vec();
        Some(crate::stems::Separator { store: self.store.clone()?, cmd, floor: prepare::TIMEOUT_FLOOR })
    }

    /// The store of prepared songs and stems.
    pub fn store(&self) -> Option<&Path> {
        self.store.as_deref()
    }

    /// A preparation of the queue is running (the one CPU rule: no background separation then).
    pub fn preparing(&self) -> bool {
        self.queue.running().is_some()
    }

    /// The classic songs (own `.txt` in their folder) as `(path, folder)` under `root`, in list order.
    pub fn classic_folders(&self, root: &Path) -> Vec<(String, PathBuf)> {
        self.entries.iter().filter(|e| e.valid && !e.audio_only).map(|e| (e.path.clone(), root.join(&e.path))).collect()
    }

    /// Where the worker looks for its models: the list says when one is missing.
    pub fn set_model_dir(&mut self, dir: &Path) {
        self.model = Some(dir.join(SEPARATION_MODEL));
        self.words_model = Some(dir.join(WORDS_MODEL));
        self.look_for_model();
    }

    fn look_for_model(&mut self) {
        self.model_missing = self.model.as_ref().is_some_and(|m| !m.is_file());
        self.words_model_missing = self.words_model.as_ref().is_some_and(|m| !m.is_file());
    }

    /// List `root`: the persisted index first, then the result of an incremental rescan on a
    /// worker thread (after `delay`, a test hook for slow disks). A running scan is abandoned:
    /// its result is dropped.
    pub fn start(&mut self, root: Option<&str>, delay: Duration) {
        self.cancel();
        let Some(root) = root else {
            self.status = Status::NoFolder;
            return;
        };
        self.root = Some(root.to_string());
        self.spawn(delay, true);
    }

    /// Rescan on request; the list stays on screen. `Err` carries the command error code. A
    /// running automatic scan may have missed what the player just added: it is replaced.
    pub fn rescan(&mut self, delay: Duration) -> Result<(), &'static str> {
        if self.root.is_none() {
            return Err("no-folder");
        }
        if self.rx.is_some() && !self.automatic {
            return Err("already-scanning");
        }
        self.refused = None;
        self.spawn(delay, false);
        Ok(())
    }

    /// Call every frame while the list is on show: starts the next automatic rescan when due.
    /// It is silent: the view and the status change only if the scan finds a difference.
    pub fn watch(&mut self, delay: Duration) {
        if self.rx.is_none() && self.due.is_some_and(|t| Instant::now() >= t) {
            self.start_worker(delay, false);
            self.automatic = true;
        }
    }

    /// Drop the result of a running automatic scan: nothing changes the list during a song.
    pub fn unwatch(&mut self) {
        if self.automatic {
            self.rx = None;
            self.automatic = false;
        }
    }

    fn spawn(&mut self, delay: Duration, show_cached: bool) {
        if self.root.is_none() {
            return;
        }
        self.start_worker(delay, show_cached);
        self.automatic = false;
        self.scan += 1;
        if self.status != Status::Ready {
            self.status = Status::Scanning;
        }
    }

    fn start_worker(&mut self, delay: Duration, show_cached: bool) {
        self.look_for_model();
        let Some(root) = self.root.clone() else { return };
        let (index_dir, store) = (self.index_dir.clone(), self.store.clone());
        let (tx, rx) = channel();
        std::thread::spawn(move || work(Path::new(&root), index_dir.as_deref(), store.as_deref(), delay, show_cached, &tx));
        self.rx = Some(rx);
    }

    /// A scan that the list still waits for runs (a silent automatic rescan does not count).
    pub fn scanning(&self) -> bool {
        self.rx.is_some() && !self.automatic
    }

    /// The list holds what the last finished scan of the song folder found: not for a cancelled or
    /// failed scan, not for the cached index while the scan behind it still runs.
    pub fn complete(&self) -> bool {
        matches!(self.status, Status::Ready | Status::Empty) && !self.scanning()
    }

    /// Abandon a running scan and forget the list; the preparation queue goes on.
    pub fn cancel(&mut self) {
        let (field, scan, watch_every) = (self.field, self.scan, self.watch_every);
        let (index_dir, store, queue) = (self.index_dir.take(), self.store.take(), std::mem::take(&mut self.queue));
        let (model, model_missing) = (self.model.take(), self.model_missing);
        let (words_model, renewed) = (self.words_model.take(), std::mem::take(&mut self.renewed));
        let words_model_missing = self.words_model_missing;
        let (write_song_files, online_lyrics, storage_budget) = (self.write_song_files, self.online_lyrics, self.storage_budget);
        let genre_cache = std::mem::take(&mut self.genre_cache);
        self.moods.save();
        let (moods, revision) = (std::mem::take(&mut self.moods), self.revision);
        *self = Self { moods, revision, genre_cache, field, scan, watch_every, index_dir, store, queue, model, model_missing, words_model, words_model_missing, renewed, write_song_files, online_lyrics, storage_budget, ..Self::default() };
    }

    /// The audio file of a listed path, as the queue knows it.
    fn audio_file(&self, path: &str) -> Option<PathBuf> {
        std::path::absolute(Path::new(self.root.as_deref()?).join(path)).ok()
    }

    /// The listed entry of an audio file (itself, or the song folder holding it); `None` outside
    /// the listed folder.
    fn listed(&self, audio: &Path) -> Option<&Entry> {
        let root = std::path::absolute(self.root.as_deref()?).ok()?;
        let path = audio.strip_prefix(root).ok()?;
        self.entry(path.to_str()?).or_else(|| self.entry(path.parent()?.to_str()?).filter(|e| !e.audio_only))
    }

    /// The audio file of an entry the worker has or waits for: the plain file itself, or the one
    /// in a song folder that is being prepared again.
    fn working(&self, e: &Entry) -> Option<PathBuf> {
        let path = self.audio_file(&e.path)?;
        self.queue.songs().find(|a| *a == path || (!e.audio_only && a.parent() == Some(&path))).map(Path::to_path_buf)
    }

    /// The audio file of a ready song that choosing prepares again: its generated `.txt` is of
    /// another pipeline version, or it has no words only because the model was missing then.
    fn outdated(&self, e: &Entry) -> Option<PathBuf> {
        let words = self.words_model.as_ref().is_some_and(|m| m.is_file());
        let audio = if e.audio_only {
            self.prepared(&e.path).filter(|p| words && p.unrecognised)?;
            self.audio_file(&e.path)?
        } else {
            // only a `.txt` the new result may replace (PFS-45)
            let dir = self.audio_file(&e.path).filter(|_| self.write_song_files)?;
            let (txt, audio) = generated(&dir)?;
            let current = folderwrite::header_value(&txt, folderwrite::HEADER).is_some_and(|p| p == prepare::PIPELINE);
            let wordless = || words && self.store.as_ref().and_then(|s| prepare::lookup(s, &audio)).is_some_and(|p| p.unrecognised);
            if !audio.is_file() || (current && !wordless()) {
                return None;
            }
            audio
        };
        Some(audio).filter(|a| !self.renewed.contains(a))
    }

    /// Readiness of a listed song: queued, preparing or failed by the queue, else the stored
    /// result or discovery.
    fn view(&self, e: &Entry) -> View {
        // a failed new preparation leaves the earlier result playable
        let working = self.working(e).and_then(|a| self.queue.view(&a));
        if let Some(v) = working.filter(|v| matches!(v.state, State::Queued | State::Preparing)) {
            return v;
        }
        if !e.audio_only {
            return classic(e.valid);
        }
        if let Some(p) = self.prepared(&e.path) {
            return prepare::view(Some(p));
        }
        if let Some(v) = self.audio_file(&e.path).and_then(|a| self.queue.view(&a)) { return v; }
        if self.rows.get(&e.path).and_then(|i| self.looks.get(*i)).is_some_and(|l| l.corrupt) { return prepare::corrupt_view(); }
        prepare::view(None)
    }

    fn prepared(&self, path: &str) -> Option<&Prepared> {
        self.looks.get(*self.rows.get(path)?)?.prepared.as_ref()
    }

    /// Queue the focused plain audio file, or the outdated prepared song, for preparation; it
    /// starts at once when the worker is free. `Ok(false)`: the focused song needs none; `Err`
    /// carries the command error code.
    pub fn prepare(&mut self) -> Result<bool, &'static str> {
        let Some(path) = self.selected_entry().map(|e| e.path.clone()) else { return Ok(false) };
        self.prepare_path(&path)
    }

    /// [`SongList::prepare`] for the song at `path`, wherever the focus is.
    pub fn prepare_path(&mut self, path: &str) -> Result<bool, &'static str> {
        let Some(e) = self.entry(path) else { return Ok(false) };
        if self.working(e).is_some() {
            return Err("song-preparing");
        }
        let (audio_only, outdated) = (e.audio_only, self.outdated(e));
        if outdated.is_none() && (!audio_only || is_ready(&self.view(e))) {
            return Ok(false);
        }
        if unsupported(e) {
            self.refused = Some(e.path.clone());
            return Err("song-invalid");
        }
        let renew = outdated.is_some();
        let audio = match outdated {
            Some(a) => a,
            None => self.audio_file(&e.path).ok_or("no-store")?,
        };
        let words = self.words_model.as_ref().is_some_and(|m| m.is_file());
        // stored since the last scan (another game instance) or never copied: nothing to prepare
        let stored = self.store.as_ref().and_then(|s| prepare::lookup(s, &audio)).filter(|p| !(renew && words && p.unrecognised));
        match stored {
            Some(p) => {
                self.write_folder(&audio, &p);
                self.store_result(&audio, p);
                if renew {
                    self.renewed.insert(audio);
                    return Ok(false);
                }
            }
            None => {
                self.queue.add(&audio)?;
                if renew {
                    self.renewed.insert(audio);
                }
            }
        }
        self.refused = None;
        Ok(true)
    }

    /// Export the focused prepared song as a classic `.txt` beside its audio file (ML-A7, WP-M4-08):
    /// only on this explicit action, never over an existing file. The next scan lists the folder as the
    /// classic song it is, in place of the auto entry. `Err` carries the command error code; the
    /// catalogue id of the reason is shown by [`SongList::to_json`].
    pub fn export(&mut self) -> Result<(), &'static str> {
        let Some(e) = self.selected_entry() else { return Err("nothing-to-select") };
        let (path, audio_only) = (e.path.clone(), e.audio_only);
        let prepared = if audio_only { self.prepared(&path).cloned() } else { None };
        let (Some(p), Some(root)) = (prepared, self.root.as_deref().and_then(|r| std::path::absolute(r).ok())) else {
            self.export = Some(Err(correction::NOT_PREPARED));
            return Err("not-exportable");
        };
        let Some(audio) = self.audio_file(&path) else { return Err("not-exportable") };
        match correction::export(&root, &audio, &p) {
            Ok(file) => {
                self.export = Some(Ok(file.file_name().map(|n| n.to_string_lossy().into_owned()).unwrap_or_default()));
                self.due = Some(Instant::now());
                Ok(())
            }
            Err(reason) => {
                self.export = Some(Err(reason));
                Err("export-refused")
            }
        }
    }

    /// Write the prepared `.txt` into the song folder (PFS-45) and let the next scan list the folder
    /// as the classic song it now is. The event id of a name clash with a foreign file.
    fn write_folder(&mut self, audio: &Path, p: &Prepared) -> Option<&'static str> {
        // the folder already holds the player's own chart: a second `.txt` would hide it, and the
        // game never replaces a file it did not write
        if p.hand_made {
            return None;
        }
        let root = std::path::absolute(self.root.as_deref()?).ok().filter(|_| self.write_song_files)?;
        let txt = std::fs::read(&p.txt).ok()?;
        match folderwrite::write(&root, audio, &txt, prepare::PIPELINE, &p.stems) {
            folderwrite::Outcome::Written(_) => {
                self.due = Some(Instant::now());
                None
            }
            folderwrite::Outcome::Foreign => Some(folderwrite::FOREIGN),
            folderwrite::Outcome::ReadOnly | folderwrite::Outcome::Shared => None,
        }
    }

    fn store_result(&mut self, audio: &Path, p: Prepared) {
        self.last_stored = self.store.as_deref().and_then(|s| evict::key_of(s, &p.txt));
        self.note_use(self.last_stored.clone(), Some(audio.to_path_buf()));
        if let Some(i) = self.listed(audio).and_then(|e| self.rows.get(&e.path)).copied() {
            self.looks[i].wordless = p.unrecognised;
            // the filters find the new item at once, as after the next scan
            if let Some(bytes) = std::fs::read(&p.txt).ok().filter(|_| self.entries[i].audio_only) {
                self.entries[i].meta = usn_library::txt::check(&bytes).meta;
            }
            self.looks[i].contour = p.contour.clone();
            self.looks[i].prepared = Some(p);
            self.retag(&[self.entries[i].path.clone()]);
        }
        self.scan += 1;
        self.revision += 1;
    }

    /// Take the focused song out of the preparation queue; false when it is not in it.
    pub fn cancel_preparation(&mut self) -> bool {
        let audio = self.selected_entry().and_then(|e| self.working(e));
        audio.is_some_and(|a| self.queue.cancel(&a))
    }

    /// Per-frame poll of the preparation queue; the readiness state id when a song ended.
    pub fn poll_preparation(&mut self) -> Option<&'static str> {
        let done = self.queue.poll()?;
        match done.prepared {
            Some(p) => {
                let clash = self.write_folder(&done.audio, &p);
                self.store_result(&done.audio, p);
                clash.or(Some("songs.prepared"))
            }
            None => {
                self.scan += 1;
                Some("songs.prepare-failed")
            }
        }
    }

    /// Take what the worker has finished, if anything; returns the readiness state id when the
    /// list changed.
    pub fn poll(&mut self) -> Option<&'static str> {
        let message = match self.rx.as_ref()?.try_recv() {
            Err(TryRecvError::Empty) => return None,
            Err(TryRecvError::Disconnected) => Message::Scanned(Err(String::new())),
            Ok(m) => m,
        };
        match message {
            // an empty index says nothing yet: keep waiting for the scan
            Message::Cached(found) if found.is_empty() => None,
            Message::Cached(found) => {
                self.take(found);
                Some("songs.cached")
            }
            Message::Scanned(Ok(mut r)) => {
                // as they will be shown: derived values alone are no change
                self.derive_genres(&mut r.found);
                self.tag_moods(&mut r.found);
                let automatic = self.finish(r.took);
                self.scanned = true;
                if automatic && self.shows(&r) {
                    return None;
                }
                self.parsed = Some(r.parsed);
                self.unsaved = !r.saved;
                self.take(r.found);
                Some(match (&self.status, self.unsaved) {
                    (_, true) => "songs.index-unsaved",
                    (Status::Empty, _) => "songs.empty",
                    _ => "songs.ready",
                })
            }
            Message::Scanned(Err(_)) => {
                if self.finish(Duration::ZERO) && matches!(self.status, Status::Failed(_)) {
                    return None;
                }
                self.clear();
                self.status = Status::Failed(ROOT_MISSING);
                Some("songs.failed")
            }
        }
    }

    /// True once after a scan finished (not for the cached index before it, not for a failed
    /// scan): the list then holds what the song folder holds.
    pub fn take_scanned(&mut self) -> bool {
        std::mem::take(&mut self.scanned)
    }

    /// The scanned songs in path order.
    pub fn entries(&self) -> &[Entry] {
        &self.entries
    }

    /// The songs a guest may wish from a phone (#833): every song that can be sung or prepared,
    /// with its cover file. Not the unreadable songs and not a video the game cannot decode.
    pub fn wish_catalogue(&self) -> Vec<crate::wishes::WishSong> {
        self.entries
            .iter()
            .filter(|e| e.valid || (e.audio_only && e.reasons.is_empty()))
            .map(|e| crate::wishes::WishSong { id: e.path.clone(), artist: e.artist.clone(), title: e.title.clone(), cover: self.cover(&e.path).map(String::from) })
            .collect()
    }

    /// The running scan has ended: schedule the next automatic one. True if this one was automatic.
    fn finish(&mut self, took: Duration) -> bool {
        self.rx = None;
        self.due = Some(Instant::now() + self.watch_every.max(took * WATCH_REST));
        std::mem::take(&mut self.automatic)
    }

    /// The list on screen already is what the scan found.
    fn shows(&self, r: &Rescan) -> bool {
        matches!(self.status, Status::Ready | Status::Empty)
            && self.unsaved != r.saved
            && r.found.len() == self.entries.len()
            && r.found.iter().zip(self.entries.iter().zip(&self.looks)).all(|(f, (e, l))| f.entry == *e && f.look == *l)
    }

    /// Replace the list; query, order and focus stay.
    fn take(&mut self, found: Vec<Found>) {
        self.scan += 1;
        if found.is_empty() {
            self.clear();
            self.status = Status::Empty;
        } else {
            self.show(found);
            self.status = Status::Ready;
        }
    }

    fn clear(&mut self) {
        self.entries.clear();
        self.rows.clear();
        self.looks.clear();
        self.facets = Facets::default();
        self.browse = None;
        self.query.clear();
        self.filter = Filter::default();
        self.collection = None;
        self.memberships.clear();
        self.keyboard = None;
        self.refused = None;
    }

    /// Fill the genre of songs without `#GENRE` (#861): from the artist's other songs, then from the
    /// online answers on file. A derived genre is marked in the song's look; the file is not touched.
    fn derive_genres(&mut self, scanned: &mut [Found]) {
        let mut entries: Vec<Entry> = scanned
            .iter_mut()
            .map(|f| {
                // a genre derived earlier is derived again from scratch
                if f.look.genre_derived.take().is_some() {
                    f.entry.meta.genre.clear();
                }
                f.entry.clone()
            })
            .collect();
        let derived = usn_library::genre::derive(&mut entries, &self.genre_cache.found());
        self.genre_open = derived.unresolved.into_iter().map(|a| { let k = usn_library::fold::fold(&a); (a, k) }).collect();
        for ((f, e), source) in scanned.iter_mut().zip(entries).zip(derived.source) {
            (f.entry, f.look.genre_derived) = (e, source);
        }
    }

    fn show(&mut self, mut scanned: Vec<Found>) {
        self.derive_genres(&mut scanned);
        self.tag_moods(&mut scanned);
        self.revision += 1;
        // Browse sorts stably by one field: feed it in title order so equal keys fall back to title.
        let mut by_title: Vec<&Found> = scanned.iter().collect();
        by_title.sort_by_cached_key(|f| usn_browse::fold::fold(&f.entry.title));
        let list = by_title
            .into_iter()
            .map(|f| usn_browse::Entry {
                path: f.entry.path.clone(),
                title: nonempty(&f.entry.title),
                artist: nonempty(&f.entry.artist),
                year: f.entry.meta.year.map(i64::from),
                language: f.entry.meta.language.first().cloned(),
                genre: f.entry.meta.genre.first().cloned(),
                added: f.look.added,
            })
            .collect();
        let ranked = self.browse.as_ref().is_some_and(Browse::ranked);
        // a plain audio file that got its `.txt` is now the song of its folder: the focus follows it
        let was = self.selected_entry().filter(|e| e.audio_only).and_then(|e| e.path.rsplit_once('/')).map(|(d, _)| d.to_string());
        match &mut self.browse {
            Some(b) => {
                // paths are unique, so the update cannot be refused
                let _ = b.update(list);
                if let Some(folder) = was.filter(|d| scanned.iter().any(|f| !f.entry.audio_only && f.entry.path == *d)) {
                    b.select(&folder);
                }
            }
            None => {
                self.browse = Browse::new(list, self.field, newest_first(self.field), PAGE).ok();
                let group = self.group;
                self.with(|b| b.group_by(group));
            }
        }
        (self.entries, self.looks) = scanned.into_iter().map(|f| (f.entry, f.look)).unzip();
        self.keys.lock().unwrap_or_else(std::sync::PoisonError::into_inner).clear();
        self.facets = Facets::of(&self.entries);
        self.rows = self.entries.iter().enumerate().map(|(i, e)| (e.path.clone(), i)).collect();
        // a shown reason goes with its song: removed, or ready now
        if self.refused.as_deref().is_some_and(|p| self.entry(p).is_none_or(|e| is_ready(&self.view(e)))) {
            self.refused = None;
        }
        if !self.query.trim().is_empty() || self.narrowed() {
            let hits = self.visible(&self.query);
            let field = self.field;
            self.with(|b| {
                b.narrow(hits);
                if !ranked {
                    b.sort(field, newest_first(field));
                }
            });
        }
    }

    fn cover(&self, path: &str) -> Option<&str> {
        self.looks.get(*self.rows.get(path)?)?.cover.as_deref()
    }

    /// Seconds a song lasts: the end of its chart, or the stored duration of a prepared plain audio file.
    fn length_s(&self, e: &Entry) -> Option<u32> {
        if e.audio_only {
            let d = self.prepared(&e.path)?.duration_s;
            return (d.is_finite() && d > 0.0).then(|| d.round() as u32);
        }
        e.meta.length_s
    }

    /// Highscore keys of the song at `path`: its file's hash, and that of each duet voice. The file
    /// is read on the first ask only (cached until the next scan), never by the scan.
    pub fn highscore_keys(&self, path: &str) -> Vec<String> {
        let mut cache = self.keys.lock().unwrap_or_else(std::sync::PoisonError::into_inner);
        if let Some(k) = cache.get(path) {
            return k.clone();
        }
        let keys = self.read_keys(path);
        cache.insert(path.to_string(), keys.clone());
        keys
    }

    fn read_keys(&self, path: &str) -> Vec<String> {
        let Some(e) = self.entry(path) else { return Vec::new() };
        let file = if e.audio_only {
            self.prepared(path).map(|p| p.txt.clone())
        } else {
            self.audio_file(path).and_then(|d| txt_in(&d))
        };
        let Some(bytes) = file.and_then(|f| std::fs::read(f).ok()) else { return Vec::new() };
        let mut keys = vec![usn_loop::highscore_key(&bytes, None)];
        if e.meta.duet {
            keys.extend(["P1", "P2"].map(|v| usn_loop::highscore_key(&bytes, Some(v))));
        }
        keys
    }

    /// Whether the song at `path` is scored by its contour (the list its record is kept in).
    pub fn contour_scored(&self, path: &str) -> bool {
        self.contour(path).is_some()
    }

    /// Focus a random song of the list as it is shown (filter, search and collection applied) that
    /// can be sung and that is not the focused one. `seed` picks it; `skip` tells songs by their
    /// highscore keys that must not come up (sung lately). False, with a message on show, when no
    /// song is left.
    pub fn surprise(&mut self, seed: u64, skip: &dyn Fn(&[String]) -> bool) -> bool {
        let focus = self.browse.as_ref().and_then(Browse::selected).map(str::to_string);
        let mut pool: Vec<String> = self
            .browse
            .as_ref()
            .map(|b| b.view().into_iter().map(str::to_string).collect())
            .unwrap_or_default();
        pool.retain(|p| Some(p) != focus.as_ref() && self.entry(p).is_some_and(|e| is_ready(&self.view(e)) || (e.audio_only && !unsupported(e))));
        // a draw without putting back: the first candidate that is not skipped wins
        let mut state = seed | 1;
        while !pool.is_empty() {
            state ^= state << 13;
            state ^= state >> 7;
            state ^= state << 17;
            let pick = pool.swap_remove((state % pool.len() as u64) as usize);
            if !skip(&self.highscore_keys(&pick)) {
                self.no_surprise = false;
                self.refused = None;
                return self.with(|b| {
                    b.select(&pick);
                });
            }
        }
        self.no_surprise = true;
        false
    }

    #[cfg(test)]
    pub fn dispatch_focus_for_test(&mut self, path: &str) {
        self.with(|b| {
            b.select(path);
        });
    }

    /// The scanned song at `path`.
    pub fn find(&self, path: &str) -> Option<&Entry> {
        self.entry(path)
    }

    /// Path of the focused song.
    pub fn focused_path(&self) -> Option<&str> {
        self.selected_entry().map(|e| e.path.as_str())
    }

    fn entry(&self, path: &str) -> Option<&Entry> {
        self.entries.get(*self.rows.get(path)?)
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

    /// Page down; in a grouped list the jump to the first song of the next group (WP-M5-04).
    pub fn page_down(&mut self) -> bool {
        match self.group {
            Some(_) => self.jump_group(true),
            None => self.with(Browse::page_down),
        }
    }

    /// Page up; in a grouped list the jump to the first song of the previous group.
    pub fn page_up(&mut self) -> bool {
        match self.group {
            Some(_) => self.jump_group(false),
            None => self.with(Browse::page_up),
        }
    }

    /// Select the first song of the next or previous group; false without a list or a grouping.
    pub fn jump_group(&mut self, forward: bool) -> bool {
        self.browse.as_mut().is_some_and(|b| b.jump_group(forward))
    }

    /// Group the list by `group`, `None` for the plain order. The selection stays. False without a list.
    pub fn set_group(&mut self, group: Option<Group>) -> bool {
        self.group = group;
        self.with(|b| b.group_by(group))
    }

    /// The next grouping: none, artist, genre, language, decade, none.
    pub fn toggle_group(&mut self) -> bool {
        self.set_group(Group::next(self.group))
    }

    pub fn grouping(&self) -> Option<Group> {
        self.group
    }

    /// Switch to the next order: artist, title, recently added and, while searching, best match.
    /// The selection stays.
    pub fn toggle_sort(&mut self) -> bool {
        let ranked = self.browse.as_ref().is_some_and(Browse::ranked);
        if !ranked && self.field == Field::Added && !self.query.trim().is_empty() {
            return self.with(Browse::rank);
        }
        self.field = match self.field {
            _ if ranked => Field::Artist, // the order after best match
            Field::Artist => Field::Title,
            Field::Title => Field::Added,
            _ => Field::Artist,
        };
        let field = self.field;
        self.with(|b| b.sort(field, newest_first(field)))
    }

    pub fn query(&self) -> &str {
        &self.query
    }

    pub fn keyboard_open(&self) -> bool {
        self.keyboard.is_some()
    }

    /// Apply a search command; false when there is no list to search.
    pub fn search(&mut self, s: &Search) -> bool {
        if self.browse.is_none() {
            return false;
        }
        let mut q = self.query.clone();
        match s {
            Search::Query(new) => q = new.clone(),
            Search::Type(c) => q.push(*c),
            Search::Erase => {
                q.pop();
            }
            Search::Keyboard => {
                self.keyboard = if self.keyboard.is_some() { None } else { Some(0) };
                return true;
            }
        }
        self.set_query(&q);
        true
    }

    /// Narrow the list to the hits for `query`; a blank query shows all songs.
    fn set_query(&mut self, query: &str) {
        let q: String = query.chars().filter(|c| !c.is_control()).take(QUERY_MAX).collect();
        if q == self.query {
            return;
        }
        let hits = self.visible(&q);
        self.query = q;
        self.with(|b| b.narrow(hits));
        self.unranked_without_query();
    }

    /// Without a query the filtered list is shown in the chosen order, not as hits.
    fn unranked_without_query(&mut self) {
        let field = self.field;
        if self.query.trim().is_empty() && self.narrowed() {
            self.with(|b| b.sort(field, newest_first(field)));
        }
    }

    /// Show only the songs that pass `filter` (and match the query); an empty filter shows all.
    /// False when there is no list.
    pub fn filter(&mut self, filter: Filter) -> bool {
        if self.browse.is_none() {
            return false;
        }
        self.filter = filter;
        let hits = self.visible(&self.query);
        self.with(|b| b.narrow(hits));
        self.unranked_without_query();
        true
    }

    pub fn filter_in_use(&self) -> &Filter {
        &self.filter
    }

    /// A filter or a collection holds songs back.
    fn narrowed(&self) -> bool {
        !self.filter.is_empty() || self.collection.is_some()
    }

    /// Id of the collection shown, if any.
    pub fn collection_id(&self) -> Option<&str> {
        self.collection.as_ref().map(|c| c.id.as_str())
    }

    /// The lists tell the song list which collection holds which songs (`memberships`) and which
    /// one to show (`shown`; `None` shows all songs). The list is narrowed again only when the
    /// set of songs it shows can have changed.
    pub fn set_collections(&mut self, memberships: HashMap<String, Vec<String>>, shown: Option<Shown>) {
        self.memberships = memberships;
        if shown == self.collection {
            return;
        }
        self.collection = shown;
        if self.browse.is_some() {
            let hits = self.visible(&self.query);
            let field = self.field;
            let ranked = self.browse.as_ref().is_some_and(Browse::ranked);
            self.with(|b| {
                b.narrow(hits);
                if !ranked {
                    b.sort(field, newest_first(field));
                }
            });
            self.unranked_without_query();
        }
    }

    /// Paths to show for `q` and the filter: the ranked hits that pass it; `None` shows all.
    fn visible(&self, q: &str) -> Option<Vec<String>> {
        let hits = (!q.trim().is_empty()).then(|| self.hits(q));
        if !self.narrowed() {
            return hits;
        }
        let pass: HashSet<String> = self
            .filter
            .apply(&self.entries)
            .into_iter()
            .filter(|p| self.collection.as_ref().is_none_or(|c| c.members.contains(p)))
            .collect();
        Some(match hits {
            Some(h) => h.into_iter().filter(|p| pass.contains(p)).collect(),
            None => self.entries.iter().filter(|e| pass.contains(&e.path)).map(|e| e.path.clone()).collect(),
        })
    }

    /// The ranked library search, then every other song whose words start with the typed ones
    /// (a word in the middle of a title matches before it is complete; unusable songs included).
    fn hits(&self, q: &str) -> Vec<String> {
        let q = q.trim_start(); // a trailing space counts: "Paper " asks for the whole word
        let mut hits = usn_library::search::search(&self.entries, q);
        let ranked: HashSet<String> = hits.iter().cloned().collect();
        hits.extend(
            self.entries
                .iter()
                .filter(|e| !ranked.contains(&e.path) && usn_browse::word_prefix(q, &format!("{} {}", e.artist, e.title)))
                .map(|e| e.path.clone()),
        );
        hits
    }

    /// Move the keyboard cursor; rows and columns wrap.
    pub fn keyboard_move(&mut self, d: Dir) -> bool {
        let Some(i) = self.keyboard else { return false };
        let (n, w) = (KEYS.len(), KEY_COLUMNS);
        let (row, col, rows) = (i / w, i % w, n.div_ceil(w));
        let len = |r: usize| w.min(n - r * w);
        let at = |r: usize| r * w + col.min(len(r) - 1);
        self.keyboard = Some(match d {
            Dir::Left => row * w + (col + len(row) - 1) % len(row),
            Dir::Right => row * w + (col + 1) % len(row),
            Dir::Up => at((row + rows - 1) % rows),
            Dir::Down => at((row + 1) % rows),
        });
        true
    }

    /// Press the key under the cursor.
    pub fn keyboard_press(&mut self) -> bool {
        let Some(i) = self.keyboard else { return false };
        match KEYS[i] {
            "done" => {
                self.keyboard = None;
                true
            }
            "del" => self.search(&Search::Erase),
            k => k.chars().next().is_some_and(|c| self.search(&Search::Type(c))),
        }
    }

    /// Take the reason of a refused choice off the screen; false when none was shown.
    pub fn dismiss(&mut self) -> bool {
        self.export.take().is_some() | self.refused.take().is_some() | std::mem::take(&mut self.no_surprise)
    }

    /// Cancel one step: dismiss a shown reason, else close the keyboard, else clear the query. False
    /// when none was open, so the caller leaves the list (the preparation queue goes on).
    pub fn back(&mut self) -> bool {
        if self.close_choice() || self.dismiss() || self.keyboard.take().is_some() {
            return true;
        }
        if self.query.is_empty() {
            return false;
        }
        self.set_query("");
        true
    }

    fn selected_entry(&self) -> Option<&Entry> {
        self.entry(self.browse.as_ref()?.selected()?)
    }

    /// The focused song for the preview (issue #613): its path in the list and where its audio
    /// comes from. Reads nothing from disk (the preview worker does).
    pub fn focused_media(&self) -> Option<(String, crate::preview::Media)> {
        let e = self.selected_entry()?;
        let at = Path::new(self.root.as_deref()?).join(&e.path);
        let media = if e.audio_only {
            crate::preview::Media::File { audio: at, txt: self.prepared(&e.path).map(|p| p.txt.clone()) }
        } else {
            crate::preview::Media::Folder(at)
        };
        Some((e.path.clone(), media))
    }

    /// The focused song is a plain audio file that is not prepared and not being prepared: it can
    /// be sung at once or prepared. Opens the choice; false when the focused song is another kind.
    pub fn open_choice(&mut self) -> bool {
        let Some(e) = self.selected_entry() else { return false };
        let v = self.view(e);
        let offered = matches!(v.state, State::NotPrepared | State::Failed | State::FallbackOffered);
        if !e.audio_only || !offered || unsupported(e) || self.working(e).is_some() || self.audio_file(&e.path).is_none() {
            return false;
        }
        self.choice = Some(Choice { path: e.path.clone(), focus: 0 });
        self.refused = None;
        true
    }

    /// The choice is on show.
    pub fn choosing(&self) -> bool {
        self.choice.is_some()
    }

    /// Move the cursor of the choice; false when it did not move (or there is no choice).
    pub fn choice_move(&mut self, d: Dir) -> bool {
        let Some(c) = self.choice.as_mut() else { return false };
        let to = match d {
            Dir::Up | Dir::Left => 0,
            Dir::Down | Dir::Right => CHOICE_OPTIONS.len() - 1,
        };
        std::mem::replace(&mut c.focus, to) != to
    }

    /// Close the choice without taking an option; false when none was open.
    pub fn close_choice(&mut self) -> bool {
        self.choice.take().is_some()
    }

    /// Take the option under the cursor and close the choice: the song to sing along with, or
    /// `None` after the preparation was queued. `Err` carries the command error code.
    pub fn take_choice(&mut self) -> Result<Option<Chosen>, &'static str> {
        let c = self.choice.take().ok_or("nothing-to-select")?;
        let Some(e) = self.entry(&c.path).filter(|e| e.audio_only) else { return Err("nothing-to-select") };
        let path = e.path.clone();
        if c.focus != 0 {
            return self.prepare_path(&path).map(|_| None);
        }
        if self.audio_file(&path).is_none() {
            return Err("no-store");
        }
        let id = song_id(self.own_folder(&path).unwrap_or(&path));
        Ok(Some(Chosen { id, path, txt: None, contour: None, sing_along: true }))
    }

    /// Choose the focused song; `Err` carries the command error code. A song that is not ready is
    /// refused and its reason is shown until the next command.
    pub fn choose(&mut self) -> Result<Chosen, &'static str> {
        let path = self.selected_entry().ok_or("nothing-to-select")?.path.clone();
        self.choose_path(&path)
    }

    /// The song at `path` can be sung now (a classic song that is valid, or a prepared one).
    pub fn playable(&self, path: &str) -> bool {
        self.entry(path).is_some_and(|e| is_ready(&self.view(e)))
    }

    /// Choose the song at `path`, wherever the focus is (the singing evening, WP-M5-03); same
    /// refusals as [`SongList::choose`].
    pub fn choose_path(&mut self, path: &str) -> Result<Chosen, &'static str> {
        let e = self.entry(path).ok_or("nothing-to-select")?;
        let path = e.path.clone();
        if !is_ready(&self.view(e)) {
            self.refused = Some(path);
            return Err("song-invalid");
        }
        let txt = e.audio_only.then(|| self.prepared(&path).map(|p| p.txt.clone())).flatten();
        // the id of a song alone in its folder is the folder's: the same before and after its `.txt`
        // is written there (highscores)
        let id = song_id(self.own_folder(&path).unwrap_or(&path));
        let contour = self.contour(&path);
        let chosen = Chosen { id, path, txt, contour, sing_along: false };
        let audio = if self.entry(&chosen.path).is_some_and(|e| e.audio_only) { self.audio_file(&chosen.path) } else { self.audio_file(&chosen.path).and_then(|d| generated(&d)).map(|(_, a)| a) };
        self.note_use(self.store_key(&chosen), audio);
        Ok(chosen)
    }

    /// The reference contour that scores the song at `path`, if the game prepared it (ADR-0034).
    fn contour(&self, path: &str) -> Option<PathBuf> {
        self.looks.get(*self.rows.get(path)?)?.contour.clone()
    }

    /// The folder of a plain audio file that is the only song in it (not the library root).
    fn own_folder<'a>(&self, path: &'a str) -> Option<&'a str> {
        let (dir, _) = path.rsplit_once('/')?;
        let alone = self.entries.iter().filter(|e| e.audio_only && e.path.rsplit_once('/').is_some_and(|(d, _)| d == dir)).count() == 1;
        (self.entry(path)?.audio_only && alone).then_some(dir)
    }

    /// First fatal reason of a song that is not ready: the catalogue id shown to the player.
    fn reason<'a>(&self, e: &'a Entry, v: &'a View) -> Option<&'a str> {
        if is_ready(v) {
            None
        } else if let Some(r) = e.reasons.iter().find(|r| e.audio_only && *r == usn_library::VIDEO_UNSUPPORTED) {
            Some(r)
        } else if e.audio_only || matches!(v.state, State::Preparing | State::Queued) {
            Some(match v.state {
                State::Preparing => PREPARING,
                State::Queued => QUEUED,
                State::Failed | State::FallbackOffered => v.reason.as_deref().unwrap_or(prepare::CRASH),
                _ => NOT_PREPARED,
            })
        } else {
            e.reasons.iter().map(String::as_str).find(|r| usn_library::is_fatal(r))
        }
    }

    /// Stage and overall progress of a song being prepared.
    fn progress(&self, e: &Entry) -> Option<Value> {
        let audio = self.working(e)?;
        let (stage, progress) = self.queue.running().filter(|j| j.audio == audio)?.progress()?;
        Some(json!({"stage": stage, "progress": progress}))
    }

    /// 1-based place of a song waiting for the worker.
    fn queued(&self, e: &Entry) -> Option<usize> {
        self.queue.position(&self.working(e)?)
    }

    /// Id of the order in which the list is shown.
    fn order(&self) -> &'static str {
        match self.field {
            _ if self.browse.as_ref().is_some_and(Browse::ranked) => "relevance",
            Field::Title => "title",
            Field::Added => "recent",
            _ => "artist",
        }
    }

    /// How the genre of a listed song was derived (#861); `None`: its own `#GENRE`, or none.
    fn genre_source(&self, path: &str) -> Option<GenreSource> {
        self.looks.get(*self.rows.get(path)?)?.genre_derived
    }

    /// The facet values of the genre filter that list at least one derived song (#861), in facet spelling.
    fn derived_genres(&self) -> Vec<&str> {
        let derived: HashSet<String> = self.entries.iter().zip(&self.looks).filter(|(_, l)| l.genre_derived.is_some()).flat_map(|(e, _)| &e.meta.genre).map(|g| usn_library::fold::fold(g.trim())).collect();
        self.facets.genre.iter().filter(|g| derived.contains(&usn_library::fold::fold(g))).map(String::as_str).collect()
    }

    /// The grouping on show: what by, the group of the focused song with its position and size, and the
    /// number of groups; null without a grouping.
    fn group_json(&self, b: &Browse, focus: Option<usize>) -> Option<Value> {
        let g = b.grouping()?;
        let s = focus.and_then(|f| b.section_at(f));
        let section = s.map(|s| &b.sections()[s]);
        Some(json!({
            "by": g.id(), "groups": b.sections().len(), "index": s,
            "label": section.and_then(|s| s.label.as_ref()), "count": section.map(|s| s.count),
            "missing": section.map(|s| s.label.is_none()),
            "at": section.zip(focus).map(|(s, f)| f - s.start),
        }))
    }

    /// State for the presentation layer and the control interface: status, focus position, the
    /// readiness of the focused song, a refused choice and the page of rows around the focus (ids
    /// and catalogue ids only).
    pub fn to_json(&self, chosen: Option<&Chosen>) -> Value {
        let (mut total, mut focus, mut first, mut rows) = (0, None, 0, Vec::new());
        if let Some(b) = &self.browse {
            let view = b.view();
            total = view.len();
            focus = b.selected().and_then(|s| view.iter().position(|p| *p == s));
            first = focus.map_or(0, |f| f / PAGE * PAGE);
            for (i, p) in view.iter().enumerate().skip(first).take(PAGE) {
                let Some(e) = self.entry(p) else { continue };
                let v = self.view(e);
                rows.push(json!({
                    "path": e.path, "artist": e.artist, "title": e.title, "cover": self.cover(&e.path),
                    "valid": is_ready(&v), "reason": self.reason(e, &v), "focus": Some(i) == focus,
                    "reasons": e.reasons, "audio_only": e.audio_only,
                    "tagged": self.rows.get(&e.path).and_then(|i| self.looks.get(*i)).is_some_and(|l| l.tagged),
                    "genre": e.meta.genre.first(), "genre_derived": self.genre_source(&e.path).map(GenreSource::id),
                    "state": v.state.as_str(), "offers": v.offers,
                    "prepared": e.audio_only && is_ready(&v), "flags": v.flags, "preparation": self.progress(e),
                    "queued": self.queued(e), "simple_separation": e.audio_only && self.prepared(&e.path).is_some_and(|p| p.fallback_separation), "mono_source": e.audio_only && self.prepared(&e.path).is_some_and(|p| p.mono_source),
                    "lyrics_source": if e.audio_only { self.prepared(&e.path).and_then(|p| p.lyrics_source.as_deref().map(lyrics_source_label)) } else { None },
                    "wordless": self.rows.get(&e.path).and_then(|i| self.looks.get(*i)).is_some_and(|l| l.wordless),
                    "contour": is_ready(&v) && self.contour(&e.path).is_some(),
                    "hand_made": e.audio_only && is_ready(&v) && self.prepared(&e.path).is_some_and(|p| p.hand_made),
                    "duet": e.meta.duet, "length_s": self.length_s(e), "decade": e.meta.year.map(|y| y.div_euclid(10) * 10),
                    "language": e.meta.language.first(), "mood": e.meta.mood,
                    "group_start": b.section_at(i).map(|s| &b.sections()[s]).filter(|s| s.start == i).map(|s| json!({"label": s.label, "count": s.count})),
                    "collections": self.memberships.get(&e.path).map_or(&[][..], Vec::as_slice),
                    "exportable": e.audio_only && self.prepared(&e.path).is_some(),
                    "manual_intervention": self.rows.get(&e.path).and_then(|i| self.looks.get(*i)).and_then(|l| l.exported.as_ref()).is_some_and(correction::Origin::manual_intervention),
                    "correction": self.rows.get(&e.path).and_then(|i| self.looks.get(*i)).and_then(|l| l.exported.as_ref()).map(correction_json),
                }));
            }
        }
        let focused = self.selected_entry().map(|e| {
            let v = self.view(e);
            json!({"state": v.state.as_str(), "reason": v.reason, "offers": v.offers, "flags": v.flags,
                   "preparation": self.progress(e)})
        });
        let refused = self.refused.as_deref().and_then(|p| self.entry(p)).map(|e| {
            let v = self.view(e);
            json!({"path": e.path, "artist": e.artist, "title": e.title, "reason": self.reason(e, &v), "audio_only": e.audio_only})
        });
        let preparation = self.queue.running().map(|j| {
            let e = self.listed(&j.audio);
            // a song of another folder is named by its file
            let path = e.map(|e| e.path.clone()).or_else(|| j.audio.file_name().map(|n| n.to_string_lossy().into_owned()));
            json!({"path": path, "artist": e.map(|e| &e.artist), "title": e.map(|e| &e.title),
                   "state": j.view().state.as_str(), "stage": j.progress().map(|p| p.0), "progress": j.progress().map(|p| p.1),
                   "waiting": self.queue.waiting()})
        });
        let facets = &self.facets;
        let choice = self.choice.as_ref().and_then(|c| self.entry(&c.path).map(|e| (c, e)));
        json!({
            "choice": choice.map(|(c, e)| json!({"path": e.path, "artist": e.artist, "title": e.title, "audio_only": e.audio_only,
                "tagged": self.rows.get(&e.path).and_then(|i| self.looks.get(*i)).is_some_and(|l| l.tagged),
                "options": CHOICE_OPTIONS, "focus": c.focus})),
            "status": self.status.id(),
            "scan": self.scan,
            "rescanning": self.rx.is_some() && !self.automatic && self.status != Status::Scanning,
            "parsed": self.parsed,
            "index_error": self.unsaved.then_some(INDEX_UNSAVED),
            "reason": if let Status::Failed(r) = self.status { Some(r) } else { None },
            "sort": self.order(),
            "query": self.query,
            "filter": (!self.filter.is_empty()).then(|| json!({
                "artist": self.filter.artist, "genre": self.filter.genre, "edition": self.filter.edition, "tag": self.filter.tag,
                "language": self.filter.language, "decade": self.filter.decade, "mood": self.filter.mood,
            })),
            "collection": self.collection.as_ref().map(|c| json!({"id": c.id, "name": c.name, "missing": c.missing})),
            "group": self.browse.as_ref().and_then(|b| self.group_json(b, focus)),
            "facets": {
                "artist": facets.artist, "genre": facets.genre, "edition": facets.edition, "tag": facets.tag,
                "language": facets.language, "decade": facets.decade, "mood": facets.mood,
                "genre_derived": self.derived_genres(),
            },
            "keyboard": self.keyboard.map(|cursor| json!({"keys": KEYS.as_slice(), "columns": KEY_COLUMNS, "cursor": cursor})),
            "total": total, "focus": focus, "first": first, "rows": rows,
            "readiness": focused, "refused": refused, "preparation": preparation,
            "no_surprise": self.no_surprise,
            "export": self.export.as_ref().map(|r| match r {
                Ok(file) => json!({"ok": true, "file": file, "reason": null}),
                Err(reason) => json!({"ok": false, "file": null, "reason": reason}),
            }),
            "separation_model_missing": self.model_missing,
            "recognition_model_missing": self.words_model_missing,
            "chosen": chosen.and_then(|c| self.entry(&c.path).map(|e| json!({"id": c.id, "artist": e.artist, "title": e.title}))),
        })
    }
}

/// A song folder that holds an export of a prepared song: whether it still is a correction of the
/// prepared model (identity match, a manual intervention) or a classic import, and the change counts.
fn correction_json(o: &correction::Origin) -> Value {
    match o {
        correction::Origin::Correction(c) => json!({
            "identity": "match",
            "changes": c.map(|c| json!({"notes": c.notes, "syllables": c.syllables, "timing": c.timing})),
        }),
        correction::Origin::Imported => json!({"identity": "mismatch", "changes": null}),
    }
}

/// "Recently added" lists the newest first; the other orders ascend.
fn newest_first(field: Field) -> bool {
    field == Field::Added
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
        assert_eq!(l.to_json(None)["readiness"]["state"], "classic-valid");
        l.down();
        assert_eq!(l.to_json(None)["refused"], Value::Null);
        assert_eq!(l.choose(), Err("song-invalid"));
        let j = l.to_json(None);
        assert_eq!(
            j["readiness"],
            json!({"state": "classic-invalid", "reason": "INVALID_CLASSIC", "offers": ["CLASSIC"], "flags": [], "preparation": null})
        );
        assert_eq!((j["refused"]["path"].as_str(), j["refused"]["reason"].as_str()), (Some("s3"), Some("LIB-AUDIO-MISSING")));
        assert!(l.back() && l.to_json(None)["refused"].is_null() && !l.back());
        assert_eq!(j["rows"][1]["reason"], "LIB-AUDIO-MISSING");
        assert_eq!(j["rows"][0]["reason"], Value::Null);
        l.toggle_sort(); // title order; selection stays on s3
        assert_eq!(paths(&l), ["s3", "s2", "s1"]);
        assert_eq!(l.to_json(None)["focus"], 0);
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn a_collection_narrows_the_list_with_query_and_filter_and_rows_carry_their_collections() {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-coll", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        song(&dir, "s1", "Alpha", "One", true);
        song(&dir, "s2", "Beta", "Two", true);
        song(&dir, "s3", "Gamma", "Three", true);
        let mut l = SongList::default();
        assert_eq!(l.collection_id(), None);
        l.start(dir.to_str(), Duration::ZERO);
        wait(&mut l);
        let shown = |members: &[&str], missing| Shown {
            id: "L0001".into(),
            name: "Mine".into(),
            members: members.iter().map(|m| m.to_string()).collect(),
            missing,
        };
        let chips: HashMap<String, Vec<String>> = [("s1".to_string(), vec!["Mine".to_string()]), ("s3".into(), vec!["Mine".into(), "Other".into()])].into();
        l.set_collections(chips.clone(), Some(shown(&["s1", "s3"], 1)));
        assert_eq!(paths(&l), ["s1", "s3"]);
        let j = l.to_json(None);
        assert_eq!(j["collection"], json!({"id": "L0001", "name": "Mine", "missing": 1}));
        assert_eq!(j["filter"], Value::Null, "a collection is not a facet filter");
        assert_eq!((j["rows"][0]["collections"].clone(), j["rows"][1]["collections"].clone()), (json!(["Mine"]), json!(["Mine", "Other"])));
        // query, sort and the facet filter work inside the collection
        l.search(&Search::Type('g'));
        assert_eq!(paths(&l), ["s3"]);
        l.search(&Search::Erase);
        assert_eq!(l.to_json(None)["total"], 2);
        l.toggle_sort(); // title order: One, Three
        assert_eq!(paths(&l), ["s1", "s3"]);
        assert!(l.filter(Filter { genre: vec!["none".into()], ..Filter::default() }));
        assert_eq!(l.to_json(None)["total"], 0);
        assert!(l.filter(Filter::default()));
        // members that change keep the view in step; no collection shows everything again
        l.set_collections(chips.clone(), Some(shown(&["s1", "s2", "s3"], 0)));
        assert_eq!(l.to_json(None)["total"], 3);
        l.set_collections(chips, None);
        assert_eq!((l.to_json(None)["total"].clone(), l.to_json(None)["collection"].clone()), (json!(3), Value::Null));
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn rows_carry_the_facts_of_the_chart_and_the_surprise_pick_keeps_to_the_list_as_shown() {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-sp", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        for (d, artist, header) in [
            ("s1", "Alpha", "#GENRE:Pop\n#YEAR:1987\n#LANGUAGE:German"),
            ("s2", "Beta", "#GENRE:Rock\n#YEAR:1995"),
            ("s3", "Gamma", "#GENRE:Rock"),
            ("s4", "Delta", "#GENRE:Rock\n#YEAR:1999"),
        ] {
            song(&dir, d, artist, "T", true);
            let txt = dir.join(d).join("a.txt");
            let text = fs::read_to_string(&txt).unwrap();
            fs::write(&txt, format!("{header}\n{text}")).unwrap();
        }
        // s4 is a duet of 75 s: the other voice starts at beat 0, the last note ends at beat 600
        fs::write(dir.join("s4/a.txt"), "#TITLE:T\n#ARTIST:Delta\n#MP3:a.wav\n#BPM:120\n#GAP:0\nP1\n: 0 4 0 la\nP2\n: 596 4 0 la\nE\n").unwrap();
        let mut l = SongList::default();
        l.start(dir.to_str(), Duration::ZERO);
        wait(&mut l);
        let rows = l.to_json(None)["rows"].clone();
        let row = |p: &str| rows.as_array().unwrap().iter().find(|r| r["path"] == p).unwrap().clone();
        assert_eq!((row("s1")["duet"].clone(), row("s1")["length_s"].clone(), row("s1")["decade"].clone(), row("s1")["language"].clone()),
            (json!(false), json!(1), json!(1980), json!("German"))); // 4 beats of 0.125 s = 0.5 s, rounded up
        assert_eq!((row("s3")["decade"].clone(), row("s3")["language"].clone()), (Value::Null, Value::Null)); // missing: null, not "?"
        assert_eq!((row("s4")["duet"].clone(), row("s4")["length_s"].clone()), (json!(true), json!(75)));
        // no song sung lately: any other song of the list, never the focused one, and a second press moves on
        let focus = |l: &SongList| l.to_json(None)["rows"].as_array().unwrap().iter().find(|r| r["focus"] == true).unwrap()["path"].as_str().unwrap().to_string();
        let start = focus(&l);
        let mut seen = std::collections::HashSet::new();
        let mut last = start.clone();
        for seed in 1..40u64 {
            assert!(l.surprise(seed.wrapping_mul(0x9E37_79B9_7F4A_7C15), &|_| false));
            let now = focus(&l);
            assert_ne!(now, last, "pressing again gives another song");
            seen.insert(now.clone());
            last = now;
        }
        assert_eq!(seen.len(), 4, "every song can come up: {seen:?}");
        // the filter bounds the pick
        assert!(l.filter(Filter { genre: vec!["pop".into()], ..Filter::default() }));
        assert_eq!(focus(&l), "s1");
        assert!(!l.surprise(7, &|_| false), "the focused song is the only one left");
        assert_eq!(l.to_json(None)["no_surprise"], json!(true));
        assert!(l.dismiss(), "the message goes with the next command");
        assert!(l.filter(Filter { genre: vec!["rock".into()], ..Filter::default() }));
        // songs sung lately (told by their keys) are left out; none left: a message, the focus stays
        let keys_of = |p: &str| l.highscore_keys(p);
        let (s2, s3, s4) = (keys_of("s2"), keys_of("s3"), keys_of("s4"));
        assert_eq!((s2.len(), s4.len()), (1, 3), "one key per duet voice besides the file's");
        assert_ne!(s2, s3);
        let sung = |keys: &[String]| keys == s2.as_slice() || keys == s4.as_slice();
        for seed in 1..20u64 {
            assert!(l.surprise(seed, &|k| sung(k)));
            assert_eq!(focus(&l), "s3");
            l.with(|b| {
                b.select("s2");
            });
        }
        let before = focus(&l);
        assert!(!l.surprise(3, &|_| true));
        assert_eq!(focus(&l), before);
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn filter_narrows_the_list_with_the_query_and_the_sort_order() {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-fl", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        for (d, artist, header) in [
            ("s1", "Beta", "#GENRE:Pop\n#YEAR:1987\n#TAGS:Party, Café"),
            ("s2", "Alpha", "#GENRE:Rock\n#YEAR:1995\n#TAGS:cafe"),
            ("s3", "Gamma", "#GENRE:pop, Rock\n#YEAR:1991"),
        ] {
            song(&dir, d, artist, "T", true);
            let txt = dir.join(d).join("a.txt");
            let text = fs::read_to_string(&txt).unwrap();
            fs::write(&txt, format!("{header}\n{text}")).unwrap();
        }
        let mut l = SongList::default();
        assert!(!l.filter(Filter::default()), "no list yet");
        l.start(dir.to_str(), Duration::ZERO);
        wait(&mut l);
        assert_eq!(paths(&l), ["s2", "s1", "s3"]);
        fn by(l: &mut SongList, f: Filter) -> Vec<String> {
            assert!(l.filter(f));
            paths(l)
        }
        assert_eq!(by(&mut l, Filter { genre: vec!["POP".into()], ..Filter::default() }), ["s1", "s3"]); // artist order stays
        assert_eq!(by(&mut l, Filter { tag: vec!["café".into()], decade: vec![1990], ..Filter::default() }), ["s2"]);
        assert_eq!(l.to_json(None)["filter"]["decade"], json!([1990]));
        let f = &l.to_json(None)["facets"];
        assert_eq!((&f["genre"], &f["tag"], &f["decade"]), (&json!(["Pop", "Rock"]), &json!(["Café", "Party"]), &json!([1980, 1990])));
        assert_eq!(f["edition"], json!([]));
        assert_eq!(by(&mut l, Filter { genre: vec!["rock".into()], ..Filter::default() }), ["s2", "s3"]);
        l.search(&Search::Query("gamma".into()));
        assert_eq!(paths(&l), ["s3"]); // query and filter together
        l.search(&Search::Query(String::new()));
        assert_eq!(paths(&l), ["s2", "s3"]);
        l.toggle_sort(); // title order (equal titles: the artist order stays); the filter stays
        assert_eq!(paths(&l), ["s2", "s3"]);
        assert_eq!(by(&mut l, Filter::default()).len(), 3);
        assert!(l.to_json(None)["filter"].is_null());
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn a_song_without_genre_gets_one_from_its_artist_then_online_only_with_consent_and_never_in_the_file() {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-gd", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        let songs = dir.join("songs");
        for (d, artist, header) in [("s1", "Beta", "#GENRE:Pop"), ("s2", "BETA", ""), ("s3", "Gamma", ""), ("s4", "Delta", "#GENRE:Rock")] {
            song(&songs, d, artist, "T", true);
            let txt = songs.join(d).join("a.txt");
            let text = fs::read_to_string(&txt).unwrap();
            fs::write(&txt, format!("{header}\n{text}")).unwrap();
        }
        let before = fs::read(songs.join("s2/a.txt")).unwrap();
        let asked = dir.join("asked");
        let script = dir.join("helper.sh");
        fs::write(&script, format!("echo \"$@\" >> '{}'\necho '{{\"genres\":[\"Country\"],\"stamp\":{{\"source\":\"online:musicbrainz\"}}}}'\n", asked.display())).unwrap();
        let mut l = SongList::default();
        l.set_index_dir(dir.join("index"));
        l.set_preparation(dir.join("store"), Some(vec!["sh".into(), script.to_string_lossy().into_owned(), "--model-dir".into(), "m".into()]));
        l.start(songs.to_str(), Duration::ZERO);
        wait(&mut l);
        let row = |l: &SongList, p: &str| {
            let j = l.to_json(None);
            let r = row(&j, p);
            (r["genre"].clone(), r["genre_derived"].clone())
        };
        // from the artist, folded; the own genre wins; nothing asked without consent
        assert_eq!(row(&l, "s2"), (json!("Pop"), json!("artist")));
        assert_eq!(row(&l, "s1"), (json!("Pop"), json!(null)));
        assert_eq!(row(&l, "s3"), (json!(null), json!(null)));
        for _ in 0..5 {
            l.pump_genres(true);
            std::thread::sleep(Duration::from_millis(20));
        }
        assert!(!asked.exists(), "no consent, no lookup");
        assert_eq!(l.to_json(None)["facets"]["genre_derived"], json!(["Pop"]));
        assert!(l.filter(Filter { genre: vec!["pop".into()], ..Filter::default() }));
        assert_eq!(paths(&l), ["s1", "s2"], "the derived song is found by the genre filter");
        assert!(l.filter(Filter::default()));
        // consent, but a song is being sung: still nothing
        l.set_online_lyrics(true);
        l.pump_genres(false);
        std::thread::sleep(Duration::from_millis(200));
        assert!(!asked.exists(), "never during play");
        let t = Instant::now();
        while row(&l, "s3").0.is_null() {
            l.pump_genres(true);
            assert!(t.elapsed() < Duration::from_secs(20), "no online genre");
            std::thread::sleep(Duration::from_millis(20));
        }
        assert_eq!(row(&l, "s3"), (json!("Country"), json!("online")));
        assert_eq!(row(&l, "s2"), (json!("Pop"), json!("artist")));
        let asked_text = fs::read_to_string(&asked).unwrap();
        assert_eq!(asked_text.trim(), "genre-lookup --artist Gamma --timeout 10.0", "only the artist name, once");
        assert!(dir.join("index/genres.json").exists());
        assert_eq!(fs::read(songs.join("s2/a.txt")).unwrap(), before, "the song file is never written");
        // the answer is kept: a new list asks nobody
        let mut again = SongList::default();
        again.set_index_dir(dir.join("index"));
        again.set_preparation(dir.join("store"), Some(vec!["sh".into(), script.to_string_lossy().into_owned()]));
        again.set_online_lyrics(true);
        again.start(songs.to_str(), Duration::ZERO);
        wait(&mut again);
        again.pump_genres(true);
        assert_eq!(row(&again, "s3"), (json!("Country"), json!("online")));
        assert!(again.genre_lookup.is_none());
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn grouping_lists_every_song_once_jumps_between_groups_and_combines_with_the_artist_filter() {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-grp", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        for (d, artist, header) in [
            ("s1", "Beta", "#GENRE:Pop\n#YEAR:1987\n#LANGUAGE:English"),
            ("s2", "Alpha", "#GENRE:Rock\n#YEAR:1995\n#LANGUAGE:German"),
            ("s3", "beta", "#GENRE:pop, Rock\n#YEAR:1991"),
            ("s4", "Ärger", ""),
        ] {
            song(&dir, d, artist, "T", true);
            let txt = dir.join(d).join("a.txt");
            let text = fs::read_to_string(&txt).unwrap();
            fs::write(&txt, format!("{header}\n{text}")).unwrap();
        }
        let mut l = SongList::default();
        assert!(!l.set_group(Some(Group::Artist)), "no list yet");
        l.set_group(None);
        l.start(dir.to_str(), Duration::ZERO);
        wait(&mut l);
        assert!(l.to_json(None)["group"].is_null());
        let rows = |l: &SongList| -> Vec<(String, Option<(Value, i64)>)> {
            l.to_json(None)["rows"]
                .as_array()
                .unwrap()
                .iter()
                .map(|r| (r["path"].as_str().unwrap().into(), r["group_start"].as_object().map(|g| (g["label"].clone(), g["count"].as_i64().unwrap()))))
                .collect()
        };
        assert!(l.set_group(Some(Group::Artist)));
        assert_eq!(paths(&l), ["s2", "s4", "s1", "s3"]);
        let g = l.to_json(None)["group"].clone();
        assert_eq!((g["by"].as_str(), g["groups"].as_i64(), g["label"].as_str(), g["count"].as_i64()), (Some("artist"), Some(3), Some("Alpha"), Some(1)));
        assert_eq!(rows(&l)[2], ("s1".into(), Some((json!("Beta"), 2))));
        assert_eq!(rows(&l)[3].1, None, "only the first song of a group starts it");
        // every grouping lists every song once, the missing value last
        for (by, order) in [(Group::Genre, ["s1", "s3", "s2", "s4"]), (Group::Language, ["s1", "s2", "s4", "s3"]), (Group::Decade, ["s1", "s2", "s3", "s4"])] {
            l.set_group(Some(by));
            let mut p = paths(&l);
            assert_eq!(p, order, "{by:?}");
            p.sort();
            p.dedup();
            assert_eq!(p.len(), 4);
        }
        l.set_group(Some(Group::Artist));
        // the selection survives the regroup, page keys jump between groups
        assert_eq!(l.focused_path(), Some("s2"));
        l.toggle_sort();
        assert_eq!(l.focused_path(), Some("s2"));
        assert!(l.page_down());
        assert_eq!(l.focused_path(), Some("s4"));
        assert!(l.page_down() && l.page_down());
        assert_eq!(l.focused_path(), Some("s2"), "wraps");
        assert!(l.page_up());
        assert_eq!(l.focused_path(), Some("s1"));
        // the artist filter folds, combines with the query and the other facets
        assert!(l.filter(Filter { artist: vec!["BETA".into()], ..Filter::default() }));
        assert_eq!(paths(&l), ["s1", "s3"]);
        assert!(l.filter(Filter { artist: vec!["beta".into()], genre: vec!["rock".into()], ..Filter::default() }));
        assert_eq!(paths(&l), ["s3"]);
        assert!(l.filter(Filter { artist: vec!["beta".into(), "alpha".into()], ..Filter::default() }));
        l.search(&Search::Query("alpha".into()));
        assert_eq!(paths(&l), ["s2"]);
        let f = &l.to_json(None)["facets"];
        assert_eq!(f["artist"], json!(["Alpha", "Ärger", "Beta"]));
        assert_eq!(l.to_json(None)["filter"]["artist"], json!(["beta", "alpha"]));
        l.set_group(None);
        assert!(l.to_json(None)["group"].is_null());
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn rows_carry_the_cover_file_inside_the_song_folder() {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-f", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        let cases = [("s1", "c.png"), ("s2", "gone.png"), ("s3", "../s1/c.png"), ("s4", ""), ("s5", "e.png"), ("s6", ".")];
        for (d, cover) in cases {
            song(&dir, d, d, "T", true);
            let txt = dir.join(d).join("a.txt");
            let text = fs::read_to_string(&txt).unwrap();
            fs::write(&txt, format!("#COVER:{cover}\n{text}")).unwrap();
        }
        fs::write(dir.join("s1/c.png"), b"x").unwrap();
        fs::write(dir.join("s5/e.png"), b"").unwrap();
        let mut l = SongList::default();
        l.start(dir.to_str(), Duration::ZERO);
        wait(&mut l);
        let j = l.to_json(None);
        let rows = j["rows"].as_array().unwrap();
        assert_eq!(rows[0]["cover"].as_str(), dir.join("s1/c.png").to_str());
        assert!(rows[1..].iter().all(|r| r["cover"].is_null()), "{rows:?}");
        assert!(rows.iter().all(|r| r["valid"] == true), "a cover never changes readiness");
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn a_bare_video_shows_its_embedded_cover_and_a_folder_file_wins_over_it() {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-emb", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        let root = dir.join("songs");
        for d in ["v1", "v2", "v3"] {
            fs::create_dir_all(root.join(d)).unwrap();
        }
        let pic = dir.join("pic.png");
        let ff = |args: &[&str], out: &Path| {
            let ok = std::process::Command::new("ffmpeg").args(["-hide_banner", "-loglevel", "error", "-nostdin", "-y"]).args(args).arg(out).status().unwrap();
            assert!(ok.success());
        };
        ff(&["-f", "lavfi", "-i", "testsrc=size=16x16:rate=1", "-frames:v", "1"], &pic);
        let with = ["-f", "lavfi", "-i", "sine=duration=0.5", "-i", pic.to_str().unwrap(), "-map", "0:a", "-map", "1:v", "-c:a", "aac", "-c:v", "copy", "-disposition:v", "attached_pic"];
        ff(&with, &root.join("v1/clip.mp4"));
        ff(&with, &root.join("v2/clip.mp4"));
        fs::write(root.join("v2/clip [CO].jpg"), b"x").unwrap();
        ff(&["-f", "lavfi", "-i", "sine=duration=0.5", "-c:a", "aac"], &root.join("v3/clip.mp4"));
        let mut l = SongList::default();
        l.set_index_dir(dir.join("index"));
        l.start(root.to_str(), Duration::ZERO);
        wait(&mut l);
        let j = l.to_json(None);
        let rows = j["rows"].as_array().unwrap();
        let cover = |p: &str| rows.iter().find(|r| r["path"] == p).unwrap()["cover"].as_str().map(String::from);
        let got = cover("v1/clip.mp4").expect("embedded cover");
        assert!(Path::new(&got).starts_with(dir.join("index")), "{got}");
        assert_eq!(fs::read(&got).unwrap(), fs::read(&pic).unwrap());
        assert_eq!(cover("v2/clip.mp4"), root.join("v2/clip [CO].jpg").to_str().map(String::from));
        assert_eq!(cover("v3/clip.mp4"), None, "no picture: placeholder");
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
    fn index_is_shown_before_the_rescan_and_an_unchanged_library_is_not_parsed_again() {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-g", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        let root = dir.join("songs");
        song(&root, "s1", "Beta", "Zeta", true);
        song(&root, "s2", "Alpha", "Omega", true);
        fs::write(root.join("tune.mp3"), b"x").unwrap();
        let list = || {
            let mut l = SongList::default();
            l.set_index_dir(dir.join("index"));
            l.start(root.to_str(), Duration::from_millis(300));
            l
        };
        let mut first = list();
        assert_eq!(first.rescan(Duration::ZERO), Err("already-scanning"));
        assert_eq!(wait(&mut first), "songs.ready");
        assert_eq!(first.to_json(None)["parsed"], 2);
        let mut l = list();
        assert_eq!(wait(&mut l), "songs.cached");
        let j = l.to_json(None);
        assert_eq!((j["total"].as_u64(), j["rescanning"].as_bool(), j["parsed"].as_u64()), (Some(3), Some(true), None));
        // the player moves and searches while the rescan runs; both survive its result
        l.search(&Search::Query("a".into()));
        l.toggle_sort();
        l.down();
        let before = (paths(&l), l.to_json(None)["focus"].clone(), l.order());
        song(&root, "s3", "Gamma", "Aha", true);
        assert_eq!(wait(&mut l), "songs.ready");
        let j = l.to_json(None);
        assert_eq!((j["rescanning"].as_bool(), j["parsed"].as_u64()), (Some(false), Some(1)));
        assert_eq!((j["query"].as_str(), l.order()), (Some("a"), before.2));
        assert!(paths(&l).contains(&"s3".to_string()));
        l.search(&Search::Query(String::new()));
        // on request: nothing changed, nothing parsed, the list stays
        l.rescan(Duration::ZERO).unwrap();
        assert_eq!((l.status(), l.to_json(None)["total"].as_u64()), (&Status::Ready, Some(4)));
        assert_eq!(wait(&mut l), "songs.ready");
        assert_eq!(l.to_json(None)["parsed"], 0);
        // the folder vanishes: the stale list is not kept
        fs::remove_dir_all(&root).unwrap();
        l.rescan(Duration::ZERO).unwrap();
        assert_eq!(wait(&mut l), "songs.failed");
        assert_eq!(l.to_json(None)["total"], 0);
        fs::remove_dir_all(&dir).unwrap();
    }

    /// Watch until a scan changes the list; its readiness state id.
    fn watch(l: &mut SongList) -> &'static str {
        let t = Instant::now();
        loop {
            l.watch(Duration::ZERO);
            assert_eq!(l.to_json(None)["rescanning"], false, "an automatic scan is silent");
            if let Some(s) = l.poll() {
                return s;
            }
            assert!(t.elapsed() < Duration::from_secs(20), "the change was not seen");
            std::thread::sleep(Duration::from_millis(5));
        }
    }

    /// Watch through two whole automatic scans that must report nothing; none is left running.
    fn watch_unchanged(l: &mut SongList) {
        let t = Instant::now();
        for _ in 0..2 {
            while !l.automatic {
                l.watch(Duration::ZERO);
                assert!(t.elapsed() < Duration::from_secs(20), "no automatic scan ran");
                std::thread::sleep(Duration::from_millis(1));
            }
            while l.automatic {
                assert_eq!(l.poll(), None);
                assert!(t.elapsed() < Duration::from_secs(20), "the automatic scan did not finish");
                std::thread::sleep(Duration::from_millis(1));
            }
        }
    }

    #[test]
    fn an_automatic_scan_with_derived_genres_and_moods_changes_nothing() {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-derived", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        let root = dir.join("songs");
        song(&root, "s1", "Alpha", "One", true);
        song(&root, "s2", "Alpha", "Two", true);
        let txt = fs::read_to_string(root.join("s1/a.txt")).unwrap();
        fs::write(root.join("s1/a.txt"), format!("#GENRE:Pop\n{txt}")).unwrap();
        fs::create_dir_all(&dir).unwrap();
        fs::write(dir.join("moods.json"), r#"{"version":1,"songs":{"s2":["calm"]}}"#).unwrap();
        let mut l = SongList { watch_every: Duration::from_millis(20), ..SongList::default() };
        l.set_index_dir(dir.join("index"));
        l.start(root.to_str(), Duration::ZERO);
        assert_eq!(wait(&mut l), "songs.ready");
        let scan = l.scan;
        watch_unchanged(&mut l);
        let j = l.to_json(None);
        assert_eq!((l.scan, j["rows"][1]["genre_derived"].as_str(), j["rows"][1]["mood"][0].as_str()), (scan, Some("artist"), Some("calm")));
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn watching_lists_added_songs_without_a_request_and_is_silent_otherwise() {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-i", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        let root = dir.join("songs");
        fs::create_dir_all(&root).unwrap();
        let mut l = SongList { watch_every: Duration::from_millis(20), ..SongList::default() };
        l.set_index_dir(dir.join("index"));
        l.watch(Duration::ZERO);
        assert!(l.rx.is_none(), "no list, nothing to watch");
        l.start(root.to_str(), Duration::ZERO);
        assert_eq!(wait(&mut l), "songs.empty");
        watch_unchanged(&mut l);
        assert_eq!(l.status(), &Status::Empty, "an empty folder does not flicker to scanning");
        song(&root, "s2", "Beta", "Zeta", false);
        assert_eq!(watch(&mut l), "songs.ready");
        assert_eq!(l.choose(), Err("song-invalid"));
        let scan = l.scan;
        watch_unchanged(&mut l);
        let j = l.to_json(None);
        assert_eq!((l.scan, j["refused"]["path"].as_str(), j["parsed"].as_u64()), (scan, Some("s2"), Some(1)));
        // the missing audio arrives (the reason goes) and another song sorts before the focused one
        fs::write(root.join("s2/a.wav"), [0u8; 8]).unwrap();
        song(&root, "s1", "Alpha", "Omega", true);
        assert_eq!(watch(&mut l), "songs.ready");
        assert_eq!((paths(&l), l.to_json(None)["focus"].as_u64()), (vec!["s1".into(), "s2".into()], Some(1)));
        assert!(l.to_json(None)["refused"].is_null() && l.scan > scan);
        // a cover that grows under the same name is a change: the view loads it again
        let txt = fs::read_to_string(root.join("s1/a.txt")).unwrap();
        fs::write(root.join("s1/c.png"), b"x").unwrap();
        fs::write(root.join("s1/a.txt"), format!("#COVER:c.png\n{txt}")).unwrap();
        while l.to_json(None)["rows"][0]["cover"].is_null() {
            watch(&mut l);
        }
        fs::write(root.join("s1/c.png"), b"xy").unwrap();
        assert_eq!(watch(&mut l), "songs.ready");
        // a vanished folder fails once and the list returns with it
        fs::rename(&root, dir.join("away")).unwrap();
        assert_eq!(watch(&mut l), "songs.failed");
        watch_unchanged(&mut l);
        fs::rename(dir.join("away"), &root).unwrap();
        assert_eq!(watch(&mut l), "songs.ready");
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn a_request_replaces_an_automatic_scan_and_unwatching_drops_its_result() {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-j", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        song(&dir, "s1", "A", "B", true);
        let mut l = SongList { watch_every: Duration::ZERO, ..SongList::default() };
        l.start(dir.to_str(), Duration::ZERO);
        l.watch(Duration::ZERO);
        assert!(!l.automatic, "the first scan is still running");
        wait(&mut l);
        song(&dir, "s2", "C", "D", true);
        l.watch(Duration::from_millis(100));
        l.unwatch();
        std::thread::sleep(Duration::from_millis(200));
        assert_eq!((l.poll(), l.to_json(None)["total"].as_u64()), (None, Some(1)));
        l.watch(Duration::from_secs(60));
        l.rescan(Duration::ZERO).unwrap();
        l.unwatch(); // a requested scan is kept
        assert_eq!(l.rescan(Duration::ZERO), Err("already-scanning"));
        assert_eq!(l.to_json(None)["rescanning"], true);
        assert_eq!(wait(&mut l), "songs.ready");
        assert_eq!(l.to_json(None)["total"], 2);
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn the_pause_between_automatic_scans_grows_with_a_slow_scan() {
        let mut l = SongList::default();
        let t = Instant::now();
        l.finish(Duration::from_millis(100));
        assert!(l.due.unwrap() >= t + WATCH_EVERY && l.due.unwrap() < t + WATCH_EVERY * 2);
        l.finish(Duration::from_secs(3));
        assert!(l.due.unwrap() >= t + Duration::from_secs(30));
    }

    #[test]
    fn plain_audio_is_listed_not_prepared_and_cannot_be_chosen() {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-h", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).unwrap();
        fs::write(dir.join("tune.flac"), b"x").unwrap();
        let mut l = SongList::default();
        l.start(dir.to_str(), Duration::ZERO);
        assert_eq!(wait(&mut l), "songs.ready");
        assert_eq!(l.choose(), Err("song-invalid"));
        let j = l.to_json(None);
        assert_eq!(j["readiness"], json!({"state": "not-prepared", "reason": null, "offers": [], "flags": [], "preparation": null}));
        assert_eq!(j["rows"][0]["reason"], NOT_PREPARED);
        assert_eq!((j["rows"][0]["valid"].as_bool(), j["refused"]["audio_only"].as_bool()), (Some(false), Some(true)));
        // without a store nothing can be prepared
        assert_eq!(l.prepare(), Err("no-store"));
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn a_video_in_a_container_without_demuxer_shows_its_reason_and_is_never_prepared() {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-v", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).unwrap();
        fs::write(dir.join("clip.avi"), b"x").unwrap();
        let mut l = SongList::default();
        l.start(dir.to_str(), Duration::ZERO);
        assert_eq!(wait(&mut l), "songs.ready");
        assert_eq!(l.to_json(None)["rows"][0]["reason"], "LIB-VIDEO-UNSUPPORTED");
        assert_eq!(l.prepare(), Err("song-invalid"));
        assert!(!l.open_choice(), "a video without demuxer cannot be sung along either");
        assert_eq!(l.choose(), Err("song-invalid"));
        assert_eq!(l.to_json(None)["refused"]["reason"], "LIB-VIDEO-UNSUPPORTED");
        fs::remove_dir_all(&dir).unwrap();
    }

    fn wait_prepared(l: &mut SongList) -> &'static str {
        let t = Instant::now();
        loop {
            if let Some(s) = l.poll_preparation() {
                return s;
            }
            assert!(t.elapsed() < Duration::from_secs(20), "preparation did not finish");
            std::thread::sleep(Duration::from_millis(5));
        }
    }

    #[test]
    fn the_choice_is_offered_for_unprepared_plain_audio_only_and_names_two_options() {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-choice", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(dir.join("folder")).unwrap();
        fs::write(dir.join("a.flac"), b"x").unwrap();
        song(&dir, "folder", "Artist", "Title", false);
        let mut l = SongList::default();
        l.start(dir.to_str(), Duration::ZERO);
        wait(&mut l);
        let mut offered = Vec::new();
        for _ in 0..l.entries().len() {
            let focused = l.focused_path().map(String::from).unwrap();
            offered.push((focused, l.open_choice()));
            l.close_choice();
            l.down();
        }
        offered.sort();
        // a song folder has no choice
        assert_eq!(offered, vec![("a.flac".to_string(), true), ("folder".to_string(), false)]);
        while l.focused_path() != Some("a.flac") {
            l.down();
        }
        assert!(l.open_choice() && l.choosing());
        assert_eq!(l.to_json(None)["choice"]["focus"], 0);
        assert!(l.choice_move(Dir::Down) && !l.choice_move(Dir::Right) && l.choice_move(Dir::Up));
        let c = l.take_choice().unwrap().unwrap();
        assert_eq!((c.path.as_str(), c.sing_along, c.txt.is_none(), c.contour.is_none()), ("a.flac", true, true, true));
        assert!(!l.choosing() && l.to_json(None)["choice"].is_null() && l.to_json(None)["preparation"].is_null());
        // preparing without a store fails with its code, and the choice is gone
        assert!(l.open_choice());
        l.choice_move(Dir::Down);
        assert_eq!(l.take_choice(), Err("no-store"));
        assert!(!l.choosing());
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn a_chart_beside_a_plain_file_lists_the_file_and_a_fitted_chart_plays_in_notes_mode() {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-chart", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        let (root, store) = (dir.join("songs"), dir.join("store"));
        let folder = root.join("Artist - Tune");
        fs::create_dir_all(&folder).unwrap();
        let samples: Vec<i16> = (0..22_050).map(|i| ((f64::from(i) * 0.06).sin() * 8000.0) as i16).collect();
        fs::write(folder.join("mine.wav"), crate::wav::encode(44_100, 1, &samples)).unwrap();
        // a USDB chart: it names the audio file it was made on, not the player's file
        let chart = "#TITLE:Tune\n#ARTIST:Artist\n#MP3:Artist - Tune.mp3\n#BPM:300\n#GAP:0\n#PROVIDEDBY:https://usdb.animux.de/\n: 0 4 0 la \nE\n";
        fs::write(folder.join("Artist - Tune.txt"), chart).unwrap();
        let script = dir.join("worker.sh");
        fs::write(
            &script,
            r#"while [ $# -gt 0 ]; do case "$1" in --out) out="$2"; shift;; esac; shift; done
mkdir -p "$out"; printf '#TITLE:Tune\n#ARTIST:Artist\n#AUDIO:mine.wav\n#BPM:300\n#GAP:0\n#PROVIDEDBY:https://usdb.animux.de/\n: 0 4 0 la \nE\n' > "$out/song.txt"
echo '{"pipeline":"usn-prep/8-contour","chart":{"file":"Artist - Tune.txt"},"duration_s":0.5,"note_coverage":[[0,4]],"flags":[],"reason":null}' > "$out/prep.json"
echo '{"event":"done","flags":[],"reason":null}'"#,
        )
        .unwrap();
        let cmd = Some(vec!["sh".to_string(), script.to_string_lossy().into_owned()]);
        let mut l = SongList::default();
        l.set_preparation(store.clone(), cmd);
        l.start(root.to_str(), Duration::ZERO);
        wait(&mut l);
        // the plain file is the song, not the folder with the missing audio
        let j = l.to_json(None);
        assert_eq!((j["total"].as_i64(), j["rows"][0]["path"].as_str(), j["rows"][0]["audio_only"].as_bool()), (Some(1), Some("Artist - Tune/mine.wav"), Some(true)));
        assert_eq!(j["rows"][0]["hand_made"], false);
        assert_eq!(l.prepare(), Ok(true));
        assert_eq!(wait_prepared(&mut l), "songs.prepared");
        let j = l.to_json(None);
        assert_eq!(j["readiness"]["state"], "playable");
        assert_eq!(j["readiness"]["flags"], json!([]));
        assert_eq!((j["rows"][0]["hand_made"].as_bool(), j["rows"][0]["contour"].as_bool()), (Some(true), Some(false)));
        // the folder keeps the player's chart as it was: no second `.txt`, no event of a clash
        assert_eq!(fs::read_to_string(folder.join("Artist - Tune.txt")).unwrap(), chart);
        assert_eq!(fs::read_dir(&folder).unwrap().count(), 2);
        let c = l.choose().unwrap();
        assert!(c.txt.is_some() && c.contour.is_none());
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn a_chart_with_other_media_beside_it_stays_a_song_with_missing_audio() {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-chart2", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        let folder = dir.join("album");
        fs::create_dir_all(&folder).unwrap();
        fs::write(folder.join("a.wav"), b"x").unwrap();
        fs::write(folder.join("b.wav"), b"x").unwrap();
        fs::write(folder.join("c.txt"), "#TITLE:t\n#ARTIST:a\n#MP3:gone.mp3\n#BPM:300\n#GAP:0\n: 0 4 0 la \nE\n").unwrap();
        let mut l = SongList::default();
        l.start(dir.to_str(), Duration::ZERO);
        wait(&mut l);
        let j = l.to_json(None);
        assert_eq!((j["rows"][0]["path"].as_str(), j["rows"][0]["audio_only"].as_bool()), (Some("album"), Some(false)));
        assert_eq!(j["rows"][0]["reasons"], json!(["LIB-AUDIO-MISSING"]));
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn choosing_plain_audio_prepares_it_and_the_result_survives_a_new_list() {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-p", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        let (root, store) = (dir.join("songs"), dir.join("store"));
        fs::create_dir_all(&root).unwrap();
        let samples: Vec<i16> = (0..22_050).map(|i| ((f64::from(i) * 0.06).sin() * 8000.0) as i16).collect();
        fs::write(root.join("tune.wav"), crate::wav::encode(44_100, 1, &samples)).unwrap();
        let script = dir.join("worker.sh");
        fs::write(
            &script,
            r#"while [ $# -gt 0 ]; do case "$1" in --out) out="$2"; shift;; esac; shift; done
echo '{"event":"progress","stage":"pitch","progress":0.5}'
mkdir -p "$out"; printf '#TITLE:t\n#ARTIST:a\n#AUDIO:tune.wav\n#BPM:300\n#GAP:0\n: 0 4 0 la \nE\n' > "$out/song.txt"
echo '{"schema":"usn.contour-ref/0","frames":[]}' > "$out/contour.json"
echo '{"pipeline":"usn-prep/8-contour","contour":{"file":"contour.json"},"duration_s":0.5,"note_coverage":[[0,4]],"flags":[],"reason":null}' > "$out/prep.json"
echo '{"event":"done","flags":[],"reason":null}'"#,
        )
        .unwrap();
        let cmd = Some(vec!["sh".to_string(), script.to_string_lossy().into_owned()]);
        let mut l = SongList::default();
        l.set_preparation(store.clone(), cmd.clone());
        l.start(root.to_str(), Duration::ZERO);
        wait(&mut l);
        assert_eq!(l.prepare(), Ok(true));
        assert_eq!(l.prepare(), Err("song-preparing"));
        assert_eq!(l.to_json(None)["rows"][0]["reason"], PREPARING);
        assert_eq!(wait_prepared(&mut l), "songs.prepared");
        let j = l.to_json(None);
        assert_eq!(j["readiness"]["state"], "playable-reduced");
        assert_eq!((j["rows"][0]["valid"].as_bool(), j["rows"][0]["prepared"].as_bool()), (Some(true), Some(true)));
        assert_eq!(j["readiness"]["flags"], json!(["SCORING_CONTOUR"]));
        assert_eq!(l.prepare(), Ok(false));
        let c = l.choose().unwrap();
        assert_eq!((c.path.as_str(), c.txt.as_deref()), ("tune.wav", prepare::lookup(&store, &root.join("tune.wav")).map(|p| p.txt).as_deref()));
        // a new list (or a restart) finds the stored result
        let mut again = SongList::default();
        again.set_preparation(store.clone(), cmd);
        again.start(root.to_str(), Duration::ZERO);
        wait(&mut again);
        assert_eq!(again.to_json(None)["readiness"]["state"], "playable-reduced");
        assert!(again.choose().unwrap().txt.is_some());
        // a failed preparation shows its reason and can be retried
        let mut f = SongList::default();
        f.set_preparation(dir.join("store2"), None);
        f.start(root.to_str(), Duration::ZERO);
        wait(&mut f);
        assert_eq!(f.prepare(), Ok(true));
        assert_eq!(wait_prepared(&mut f), "songs.prepare-failed");
        let j = f.to_json(None);
        assert_eq!((j["readiness"]["state"].as_str(), j["rows"][0]["reason"].as_str()), (Some("failed"), Some(prepare::UNAVAILABLE)));
        assert_eq!(f.prepare(), Ok(true)); // retry
        assert!(f.cancel_preparation());
        assert_eq!(f.to_json(None)["readiness"]["state"], "not-prepared");
        fs::remove_dir_all(&dir).unwrap();
    }

    /// A library with one bare WAV in its own folder `song/`, and a worker that prepares it.
    fn folder_env(tag: &str) -> (PathBuf, PathBuf, SongList) {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-{tag}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        let (root, store) = (dir.join("songs"), dir.join("store"));
        fs::create_dir_all(root.join("song")).unwrap();
        let samples: Vec<i16> = (0..22_050).map(|i| ((f64::from(i) * 0.06).sin() * 8000.0) as i16).collect();
        fs::write(root.join("song/tune.wav"), crate::wav::encode(44_100, 1, &samples)).unwrap();
        let script = dir.join("worker.sh");
        fs::write(
            &script,
            r#"while [ $# -gt 0 ]; do case "$1" in --out) out="$2"; shift;; esac; shift; done
mkdir -p "$out"; printf '#VERSION:1.1.0\n#TITLE:Tune\n#ARTIST:Band\n#AUDIO:tune.wav\n#BPM:300\n#GAP:0\n: 0 4 0 la \nE\n' > "$out/song.txt"
echo '{"schema":"usn.contour-ref/0","frames":[]}' > "$out/contour.json"
echo '{"pipeline":"usn-prep/8-contour","contour":{"file":"contour.json"},"duration_s":0.5,"note_coverage":[[0,4]],"flags":[],"reason":null}' > "$out/prep.json"
echo '{"event":"done","flags":[],"reason":null}'"#,
        )
        .unwrap();
        let mut l = SongList::default();
        l.set_preparation(store, Some(vec!["sh".to_string(), script.to_string_lossy().into_owned()]));
        l.start(root.to_str(), Duration::ZERO);
        wait(&mut l);
        (dir, root, l)
    }

    #[test]
    fn a_prepared_song_gets_its_txt_and_the_rescan_lists_it_once() {
        let (dir, root, mut l) = folder_env("fw-w");
        assert_eq!(l.prepare(), Ok(true));
        assert_eq!(wait_prepared(&mut l), "songs.prepared");
        let before = l.choose().unwrap();
        assert_eq!((before.path.as_str(), before.id.as_str()), ("song/tune.wav", song_id("song").as_str()));
        assert!(before.contour.is_some(), "a prepared song is scored by its contour");
        assert_eq!(l.to_json(None)["rows"][0]["contour"], true);
        let written = root.join("song/Band - Tune.txt");
        let text = fs::read_to_string(&written).unwrap();
        assert!(text.starts_with("#VERSION:1.1.0\n#PROVIDEDBY:UltraStar nova\n#USNOVA-GENERATED:usn-prep/8-contour\n"));
        assert_eq!(l.rescan(Duration::ZERO), Ok(()));
        wait(&mut l);
        assert_eq!(paths(&l), vec!["song".to_string()]);
        let j = l.to_json(None);
        assert_eq!((j["rows"][0]["audio_only"].as_bool(), j["rows"][0]["valid"].as_bool()), (Some(false), Some(true)));
        let after = l.choose().unwrap();
        // the `.txt` in the folder is still the stored result: the origin keeps the scoring mode
        assert_eq!(after.contour, before.contour);
        assert_eq!(j["rows"][0]["contour"], true);
        assert_eq!((after.id, after.txt), (before.id, None));
        // the player edits a note: a classic song now, scored by its notes
        fs::write(&written, text.replace(": 0 4 0 la", ": 0 4 2 la")).unwrap();
        assert_eq!(l.rescan(Duration::ZERO), Ok(()));
        wait(&mut l);
        assert_eq!(l.to_json(None)["rows"][0]["contour"], false);
        assert_eq!(l.choose().unwrap().contour, None);
        // preparing again (a changed file) replaces our own file, never adds a second one
        assert_eq!(fs::read_dir(root.join("song")).unwrap().count(), 2);
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn a_foreign_txt_stays_untouched_and_the_store_copy_is_kept() {
        let (dir, root, mut l) = folder_env("fw-f");
        let foreign = root.join("song/Band - Tune.txt");
        fs::write(&foreign, "#TITLE:not ours\n").unwrap(); // appeared after the scan
        assert_eq!(l.prepare(), Ok(true));
        assert_eq!(wait_prepared(&mut l), folderwrite::FOREIGN);
        assert_eq!(fs::read_to_string(&foreign).unwrap(), "#TITLE:not ours\n");
        assert_eq!(fs::read_dir(root.join("song")).unwrap().count(), 2);
        assert!(prepare::lookup(&dir.join("store"), &root.join("song/tune.wav")).is_some());
        assert_eq!(l.to_json(None)["readiness"]["state"], "playable-reduced");
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn the_setting_off_writes_nothing_into_the_song_folder() {
        let (dir, root, mut l) = folder_env("fw-o");
        l.set_write_song_files(false);
        assert_eq!(l.prepare(), Ok(true));
        assert_eq!(wait_prepared(&mut l), "songs.prepared");
        assert_eq!(fs::read_dir(root.join("song")).unwrap().count(), 1);
        assert_eq!(l.choose().unwrap().path, "song/tune.wav");
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn queued_songs_wait_and_leaving_the_list_keeps_the_queue() {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-q", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        let root = dir.join("songs");
        fs::create_dir_all(&root).unwrap();
        for n in ["a.wav", "b.wav", "c.wav"] {
            fs::write(root.join(n), crate::wav::encode(prepare::RATE, 1, &[0; 4410])).unwrap();
        }
        let script = dir.join("worker.sh");
        fs::write(&script, "exec sleep 30\n").unwrap();
        let mut l = SongList::default();
        l.set_preparation(dir.join("store"), Some(vec!["sh".to_string(), script.display().to_string()]));
        l.set_model_dir(&dir.join("models"));
        l.start(root.to_str(), Duration::ZERO);
        wait(&mut l);
        assert_eq!(l.to_json(None)["separation_model_missing"], true);
        assert_eq!(l.prepare(), Ok(true));
        l.down();
        assert_eq!(l.prepare(), Ok(true));
        l.down();
        assert_eq!(l.prepare(), Ok(true));
        assert_eq!(l.prepare(), Err("song-preparing"));
        let check = |l: &SongList| {
            let j = l.to_json(None);
            let rows: Vec<_> = j["rows"].as_array().unwrap().iter().map(|r| (r["reason"].clone(), r["queued"].clone())).collect();
            assert_eq!(rows, [(json!(PREPARING), Value::Null), (json!(QUEUED), json!(1)), (json!(QUEUED), json!(2))]);
            assert_eq!((j["preparation"]["path"].as_str(), j["preparation"]["waiting"].as_u64()), (Some("a.wav"), Some(2)));
        };
        check(&l);
        assert!(!l.back(), "nothing to close: back leaves the list");
        l.cancel();
        // the model arrives while the game runs: the next scan sees it
        fs::create_dir_all(dir.join("models").join(SEPARATION_MODEL).parent().unwrap()).unwrap();
        fs::write(dir.join("models").join(SEPARATION_MODEL), b"x").unwrap();
        l.start(root.to_str(), Duration::ZERO);
        wait(&mut l);
        check(&l);
        assert_eq!(l.to_json(None)["separation_model_missing"], false);
        // the focused song leaves the queue
        l.down();
        assert!(l.cancel_preparation());
        assert!(!l.cancel_preparation());
        assert_eq!(l.to_json(None)["readiness"]["state"], "not-prepared");
        assert_eq!(l.to_json(None)["preparation"]["waiting"], 1);
        drop(l);
        fs::remove_dir_all(&dir).unwrap();
    }

    const OLD: &str = "#VERSION:1.1.0\n#PROVIDEDBY:UltraStar nova\n#USNOVA-GENERATED:usn-prep/1-thin\n#TITLE:Tune\n#ARTIST:Band\n#AUDIO:tune.wav\n#BPM:300\n#GAP:0\n: 0 4 0 old\nE\n";

    #[test]
    fn a_song_with_an_outdated_generated_txt_is_prepared_again() {
        let (dir, root, mut l) = folder_env("fw-old");
        let txt = root.join("song/Band - Tune.txt");
        fs::write(&txt, OLD).unwrap();
        for stem in ["tune [INSTR].flac", "tune [VOC].flac"] {
            fs::write(root.join("song").join(stem), b"old").unwrap();
        }
        // the worker also writes new stems
        let script = dir.join("worker.sh");
        let body = fs::read_to_string(&script).unwrap().replace(
            "--out) out=\"$2\"; shift;;", "--out) out=\"$2\"; shift;; --source) source=\"$2\"; shift;;",
        ).replace(
            "#BPM:300", "#INSTRUMENTAL:tune [INSTR].flac\\n#VOCALS:tune [VOC].flac\\n#BPM:300",
        ).replace(
            r#"echo '{"pipeline""#,
            "cp \"$source\" \"$out/tune [INSTR].flac\"; cp \"$source\" \"$out/tune [VOC].flac\"\necho '{\"stems\":{\"instrumental\":\"tune [INSTR].flac\",\"vocals\":\"tune [VOC].flac\"},\"pipeline\"",
        );
        fs::write(&script, body).unwrap();
        l.rescan(Duration::ZERO).unwrap();
        wait(&mut l);
        assert_eq!(paths(&l), ["song"]);
        assert_eq!(l.prepare(), Ok(true));
        let j = l.to_json(None);
        assert_eq!((j["rows"][0]["reason"].as_str(), j["preparation"]["path"].as_str()), (Some(PREPARING), Some("song")));
        assert_eq!(l.prepare(), Err("song-preparing"));
        assert_eq!(l.choose(), Err("song-invalid"));
        assert_eq!(wait_prepared(&mut l), "songs.prepared");
        let new = fs::read_to_string(&txt).unwrap();
        assert!(new.contains(&format!("#USNOVA-GENERATED:{}\n", prepare::PIPELINE)) && new.contains(": 0 4 0 la"), "{new}");
        assert_eq!(fs::read(root.join("song/tune [VOC].flac")).unwrap(), fs::read(root.join("song/tune.wav")).unwrap());
        assert_eq!((l.prepare(), l.choose().unwrap().path.as_str()), (Ok(false), "song"));
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn an_outdated_song_stays_playable_when_it_cannot_be_renewed_and_a_foreign_txt_is_left_alone() {
        let (dir, root, mut l) = folder_env("fw-keep");
        let txt = root.join("song/Band - Tune.txt");
        let list = |l: &mut SongList, text: &str| {
            fs::write(&txt, text).unwrap();
            l.rescan(Duration::ZERO).unwrap();
            wait(l);
        };
        // no `#USNOVA-GENERATED` header: not ours
        list(&mut l, &OLD.replace("#USNOVA-GENERATED:usn-prep/1-thin\n", ""));
        assert_eq!(l.prepare(), Ok(false));
        // song-folder writes off: the new result could not replace it
        list(&mut l, OLD);
        l.set_write_song_files(false);
        assert_eq!(l.prepare(), Ok(false));
        l.set_write_song_files(true);
        // a failed run keeps the old song playable, and it is not tried again
        fs::write(dir.join("worker.sh"), "exit 1\n").unwrap();
        assert_eq!(l.prepare(), Ok(true));
        assert_eq!(wait_prepared(&mut l), "songs.prepare-failed");
        assert_eq!(l.to_json(None)["rows"][0]["valid"], true);
        assert_eq!((l.prepare(), l.choose().is_ok()), (Ok(false), true));
        assert_eq!(fs::read_to_string(&txt).unwrap(), OLD);
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn a_song_made_without_the_words_model_is_prepared_again_once_it_is_there() {
        for (in_folder, stamp) in [(false, "model_missing"), (true, "model_missing"), (false, "model_hash_mismatch"), (true, "model_hash_mismatch")] {
            let (dir, root, mut l) = folder_env(&format!("words-{in_folder}-{stamp}"));
            let script = dir.join("worker.sh");
            let body = fs::read_to_string(&script).unwrap();
            let without = body.replace(r#""flags":[],"reason":null}' > "#, r#""flags":[],"reason":null,"stages":{"lyrics":{"fallback":"STAMP"}}}' > "#).replace("STAMP", stamp);
            assert_ne!(without, body);
            fs::write(&script, without).unwrap();
            l.set_write_song_files(in_folder);
            l.set_model_dir(&dir.join("models"));
            assert_eq!(l.prepare(), Ok(true));
            assert_eq!(wait_prepared(&mut l), "songs.prepared");
            if in_folder {
                l.rescan(Duration::ZERO).unwrap();
                wait(&mut l);
            }
            let shown = |l: &SongList| {
                let j = l.to_json(None);
                (j["rows"][0]["wordless"] == true, j["recognition_model_missing"] == true)
            };
            assert_eq!(shown(&l), (true, true), "{in_folder} {stamp}");
            assert_eq!(l.prepare(), Ok(false), "no model yet");
            let model = dir.join("models").join(WORDS_MODEL);
            fs::create_dir_all(model.parent().unwrap()).unwrap();
            fs::write(model, b"x").unwrap();
            fs::write(&script, body.replace("0 4 0 la", "0 4 0 word")).unwrap();
            assert_eq!(l.prepare(), Ok(true), "in folder: {in_folder}");
            assert_eq!(wait_prepared(&mut l), "songs.prepared");
            let txt = if in_folder { root.join("song/Band - Tune.txt") } else { l.choose().unwrap().txt.unwrap() };
            assert!(fs::read_to_string(txt).unwrap().contains("word"));
            l.rescan(Duration::ZERO).unwrap();
            wait(&mut l);
            assert_eq!(shown(&l), (false, false), "{in_folder} {stamp}");
            fs::remove_dir_all(&dir).unwrap();
        }
    }

    #[test]
    fn the_words_model_path_is_the_manifest_s() {
        let manifest = include_str!("../../../../prep/src/usn_prep/models.toml");
        assert!(manifest.contains(&format!("path = \"{WORDS_MODEL}\"")));
    }

    #[test]
    fn the_separation_model_path_is_the_manifest_s() {
        let manifest = include_str!("../../../../prep/src/usn_prep/models.toml");
        assert!(manifest.contains(&format!("path = \"{SEPARATION_MODEL}\"")));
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
    fn a_finished_scan_is_handed_over_once_a_failed_one_never() {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-scanned", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        song(&dir, "s1", "A", "B", true);
        let mut l = SongList::default();
        assert!(!l.take_scanned());
        l.start(dir.to_str(), Duration::ZERO);
        wait(&mut l);
        assert!(l.take_scanned() && !l.take_scanned());
        assert_eq!(l.entries().iter().map(|e| e.path.as_str()).collect::<Vec<_>>(), ["s1"]);
        fs::remove_dir_all(&dir).unwrap();
        l.rescan(Duration::ZERO).unwrap();
        wait(&mut l);
        assert_eq!(l.status(), &Status::Failed(ROOT_MISSING));
        assert!(!l.take_scanned(), "a scan that could not read the folder says nothing about the songs");
    }

    #[test]
    fn search_narrows_in_memory_and_sort_keeps_the_focused_song() {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-e", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        for (d, artist, title) in [("s1", "Beta", "Nacht"), ("s2", "Alpha", "Nachtlied"), ("s3", "Gamma", "Echo")] {
            song(&dir, d, artist, title, true);
            std::thread::sleep(Duration::from_millis(20)); // distinct creation times
        }
        let mut l = SongList::default();
        assert!(!l.search(&Search::Query("x".into())), "nothing to search before the scan");
        l.start(dir.to_str(), Duration::ZERO);
        wait(&mut l);
        fs::remove_dir_all(&dir).unwrap(); // from here on there is nothing left to read
        assert_eq!(paths(&l), ["s2", "s1", "s3"]);
        l.toggle_sort(); // title
        l.toggle_sort(); // recently added, newest first
        assert_eq!((paths(&l), l.order()), (vec!["s3".into(), "s2".into(), "s1".into()], "recent"));
        assert_eq!(l.choose().unwrap().path, "s2");
        for c in "nacht".chars() {
            assert!(l.search(&Search::Type(c)));
        }
        assert_eq!((paths(&l), l.order()), (vec!["s1".into(), "s2".into()], "relevance")); // exact first
        assert_eq!(l.choose().unwrap().path, "s2");
        let orders: Vec<_> = (0..4).map(|_| { l.toggle_sort(); assert_eq!(l.choose().unwrap().path, "s2"); l.order() }).collect();
        assert_eq!(orders, ["artist", "title", "recent", "relevance"]);
        l.search(&Search::Query("zzzz".into()));
        assert_eq!((paths(&l).len(), l.choose()), (0, Err("nothing-to-select")));
        assert!(l.back());
        assert_eq!((l.order(), l.choose().unwrap().path.as_str()), ("recent", "s2"));
        assert!(!l.back());
        l.search(&Search::Query("x".repeat(99)));
        assert_eq!(l.query().len(), QUERY_MAX);
    }

    #[test]
    fn keyboard_cursor_wraps_and_types() {
        let mut l = SongList::default();
        l.show(Vec::new());
        l.search(&Search::Keyboard);
        let at = |l: &SongList| KEYS[l.keyboard.unwrap()];
        l.keyboard_move(Dir::Left);
        assert_eq!(at(&l), "j");
        l.keyboard_move(Dir::Up); // last row is one key short
        assert_eq!(at(&l), "done");
        l.keyboard_move(Dir::Right);
        assert_eq!(at(&l), "4");
        l.keyboard_move(Dir::Down);
        l.keyboard_press();
        assert_eq!((at(&l), l.query()), ("a", "a"));
        l.keyboard_move(Dir::Up);
        l.keyboard_move(Dir::Left);
        l.keyboard_move(Dir::Left); // "del"
        l.keyboard_press();
        assert_eq!(l.query(), "");
        l.keyboard_move(Dir::Right);
        l.keyboard_press();
        assert!(!l.keyboard_open());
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

    /// A tagged FLAC (ffmpeg at test time) in `root`.
    fn tagged_flac(root: &Path, name: &str, title: &str, artist: &str) {
        let ok = std::process::Command::new("ffmpeg")
            .args(["-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-f", "lavfi", "-i", "sine=frequency=330:duration=0.5", "-c:a", "flac"])
            .args(["-metadata", &format!("title={title}"), "-metadata", &format!("artist={artist}")])
            .arg(root.join(name))
            .status()
            .expect("ffmpeg is required for the tag fixtures")
            .success();
        assert!(ok);
    }

    /// Fake preparation worker: counts its runs in `runs`, writes a song with `header` lines and the given flags.
    fn counting_worker(dir: &Path, header: &str, flags: &str) -> Option<Vec<String>> {
        let script = dir.join("worker.sh");
        let runs = dir.join("runs");
        fs::write(
            &script,
            format!(
                r#"while [ $# -gt 0 ]; do case "$1" in --out) out="$2"; shift;; esac; shift; done
echo run >> '{runs}'
mkdir -p "$out"; printf '#TITLE:t\n#ARTIST:a\n{header}#AUDIO:x.flac\n#BPM:300\n#GAP:0\n: 0 4 0 la \nE\n' > "$out/song.txt"
echo '{{"schema":"usn.contour-ref/0","frames":[[0.0,261.626,null],[0.2,null,null]]}}' > "$out/contour.json"
echo '{{"pipeline":"{PIPELINE}","contour":{{"file":"contour.json"}},"duration_s":0.5,"note_coverage":[[0,4]],"flags":{flags},"reason":null}}' > "$out/prep.json"
echo '{{"event":"done","flags":{flags},"reason":null}}'"#,
                runs = runs.display(),
                PIPELINE = prepare::PIPELINE,
            ),
        )
        .unwrap();
        Some(vec!["sh".to_string(), script.to_string_lossy().into_owned()])
    }

    fn runs(dir: &Path) -> usize {
        fs::read_to_string(dir.join("runs")).map_or(0, |t| t.lines().count())
    }

    fn row<'a>(j: &'a Value, path: &str) -> &'a Value {
        j["rows"].as_array().unwrap().iter().find(|r| r["path"] == path).unwrap_or_else(|| panic!("no row {path}"))
    }

    fn auto_list(dir: &Path, root: &Path, cmd: Option<Vec<String>>) -> SongList {
        let mut l = SongList::default();
        l.set_preparation(dir.join("store"), cmd);
        l.set_write_song_files(false);
        l.start(root.to_str(), Duration::ZERO);
        wait(&mut l);
        l
    }

    #[test]
    fn plain_junk_identity_is_searchable_and_classic_headers_are_untouched() {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-identity", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        let root = dir.join("songs");
        let folder = root.join("Fixture Artist - Fixture Song");
        fs::create_dir_all(&folder).unwrap();
        tagged_flac(&folder, "track.flac", "Fixture Artist - Fixture Song (Official Video)", "Uploader | Label");
        song(&root, "classic", "Uploader | Label", "Song (Official Video)", true);
        let before = fs::read(folder.join("track.flac")).unwrap();
        let mut list = auto_list(&dir, &root, None);
        let j = list.to_json(None);
        let plain = row(&j, "Fixture Artist - Fixture Song/track.flac");
        assert_eq!((plain["artist"].as_str(), plain["title"].as_str()), (Some("Fixture Artist"), Some("Fixture Song")));
        let classic = row(&j, "classic");
        assert_eq!((classic["artist"].as_str(), classic["title"].as_str()), (Some("Uploader | Label"), Some("Song (Official Video)")));
        assert!(list.search(&Search::Query("fixture artist song".into())));
        assert_eq!(paths(&list), ["Fixture Artist - Fixture Song/track.flac"]);
        assert_eq!(fs::read(folder.join("track.flac")).unwrap(), before);
        let _ = fs::remove_dir_all(dir);
    }

    #[test]
    fn an_auto_entry_is_found_like_a_classic_one_and_its_result_is_reused_without_a_rewrite() {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-auto", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        let root = dir.join("songs");
        fs::create_dir_all(&root).unwrap();
        tagged_flac(&root, "blue.flac", "Blue Moon", "The Fixtures");
        tagged_flac(&root, "plain.flac", "", "");
        song(&root, "classic", "Other Band", "Red Sun", true);
        let cmd = counting_worker(&dir, "#LANGUAGE:English\n#GENRE:Pop\n#YEAR:1999\n", "[]");
        let mut l = auto_list(&dir, &root, cmd.clone());

        // identity: tags where present, else the file name; the tag never changes the path
        let j = l.to_json(None);
        let blue = row(&j, "blue.flac");
        assert_eq!((blue["artist"].as_str(), blue["title"].as_str(), blue["tagged"].as_bool()), (Some("The Fixtures"), Some("Blue Moon"), Some(true)));
        let plain = row(&j, "plain.flac");
        assert_eq!((plain["artist"].as_str(), plain["title"].as_str(), plain["tagged"].as_bool()), (Some(""), Some("plain"), Some(false)));
        assert_eq!((blue["state"].as_str(), blue["valid"].as_bool()), (Some("not-prepared"), Some(false)));

        // search finds it before and after preparation: the one path of the classic entries
        let q = |l: &mut SongList, text: &str| {
            assert!(l.search(&Search::Query(text.into())));
            paths(l)
        };
        assert_eq!(q(&mut l, "fixtures moon"), ["blue.flac"]);
        assert_eq!(q(&mut l, "plain"), ["plain.flac"]);
        assert_eq!(q(&mut l, "").len(), 3);
        // no filter value yet: the unprepared file has no language
        assert!(l.filter(Filter { language: vec!["english".into()], ..Filter::default() }));
        assert!(paths(&l).is_empty());
        assert!(l.filter(Filter::default()));

        assert!(l.search(&Search::Query("moon".into())));
        assert_eq!(l.prepare(), Ok(true));
        assert_eq!(wait_prepared(&mut l), "songs.prepared");
        assert_eq!(runs(&dir), 1);
        let j = l.to_json(None);
        assert_eq!((row(&j, "blue.flac")["state"].as_str(), row(&j, "blue.flac")["valid"].as_bool()), (Some("playable-reduced"), Some(true)));

        // the filters of the library find it with the metadata of the stored song
        assert!(l.search(&Search::Query(String::new())));
        assert!(l.filter(Filter { language: vec!["English".into()], genre: vec!["pop".into()], decade: vec![1990], ..Filter::default() }));
        assert_eq!(paths(&l), ["blue.flac"]);
        assert!(l.search(&Search::Query("fixtures".into())));
        assert_eq!(paths(&l), ["blue.flac"]);
        assert!(l.search(&Search::Query("red sun".into())));
        assert!(paths(&l).is_empty(), "the filter still holds back the classic song");
        assert!(l.filter(Filter::default()));
        assert!(l.search(&Search::Query(String::new())));

        // the stored result as it is on disk
        let entries = |store: &Path| -> Vec<(String, Vec<u8>, SystemTime)> {
            let mut v: Vec<_> = fs::read_dir(store)
                .unwrap()
                .map(|e| e.unwrap().path())
                .filter(|p| p.join("prep.json").is_file())
                .map(|p| {
                    let f = p.join("prep.json");
                    (p.file_name().unwrap().to_string_lossy().into_owned(), fs::read(&f).unwrap(), fs::metadata(&f).unwrap().modified().unwrap())
                })
                .collect();
            v.sort();
            v
        };
        let before = entries(&dir.join("store"));
        assert_eq!(before.len(), 1);

        // a rescan and a restart keep state, verdict and result: no worker run, store untouched
        l.start(root.to_str(), Duration::ZERO);
        wait(&mut l);
        assert_eq!(row(&l.to_json(None), "blue.flac")["state"], "playable-reduced");
        let mut again = auto_list(&dir, &root, cmd.clone());
        let j = again.to_json(None);
        assert_eq!((row(&j, "blue.flac")["state"].as_str(), row(&j, "blue.flac")["valid"].as_bool()), (Some("playable-reduced"), Some(true)));
        assert_eq!(row(&j, "blue.flac")["title"], "Blue Moon");
        assert!(again.filter(Filter { language: vec!["english".into()], ..Filter::default() }));
        assert_eq!(paths(&again), ["blue.flac"]);
        assert_eq!(runs(&dir), 1, "a valid stored result is never prepared again");
        assert_eq!(entries(&dir.join("store")), before, "key, bytes and change time are unchanged");

        // a damaged entry: the readiness row of a failed cache, offers, no silent preparation
        let key_dir = fs::read_dir(dir.join("store")).unwrap().map(|e| e.unwrap().path()).find(|p| p.join("prep.json").is_file()).unwrap();
        fs::write(key_dir.join("prep.json"), b"{broken").unwrap();
        let mut hurt = auto_list(&dir, &root, cmd.clone());
        let j = hurt.to_json(None);
        let r = row(&j, "blue.flac");
        assert_eq!((r["state"].as_str(), r["valid"].as_bool(), r["reason"].as_str()), (Some("fallback-offered"), Some(false), Some("CACHE_CORRUPT")));
        assert!(r["offers"].as_array().unwrap().iter().any(|o| o == "RETRY"));
        assert!(hurt.search(&Search::Query("blue moon".into())));
        assert_eq!(hurt.choose(), Err("song-invalid"));
        assert_eq!(runs(&dir), 1, "no silent re-preparation of a damaged entry");

        // an entry of another pipeline version is not a result: not prepared, offered, not run
        fs::write(key_dir.join("prep.json"), br#"{"pipeline":"usn-prep/0-old","duration_s":0.5,"flags":[]}"#).unwrap();
        let old = auto_list(&dir, &root, cmd);
        let j = old.to_json(None);
        assert_eq!((row(&j, "blue.flac")["state"].as_str(), row(&j, "blue.flac")["valid"].as_bool()), (Some("not-prepared"), Some(false)));
        assert_eq!(runs(&dir), 1);
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn a_reduced_song_is_listed_with_verdict_and_flags_and_can_be_chosen_a_failed_one_offers_and_cannot() {
        let dir = std::env::temp_dir().join(format!("usn-songlist-{}-reduced", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        let root = dir.join("songs");
        fs::create_dir_all(&root).unwrap();
        tagged_flac(&root, "dull.flac", "Dull", "Quiet");
        let mut l = auto_list(&dir, &root, counting_worker(&dir, "", r#"["lyrics-free"]"#));
        assert_eq!(l.prepare(), Ok(true));
        assert_eq!(wait_prepared(&mut l), "songs.prepared");
        let j = l.to_json(None);
        let r = row(&j, "dull.flac");
        assert_eq!((r["state"].as_str(), r["valid"].as_bool(), r["prepared"].as_bool()), (Some("playable-reduced"), Some(true), Some(true)));
        assert_eq!(r["flags"], json!(["lyrics-free", "SCORING_CONTOUR"]));
        assert_eq!(j["readiness"]["state"], "playable-reduced");
        let c = l.choose().expect("a reduced song can be started");
        assert!(c.txt.is_some());
        // and after a restart
        let mut again = auto_list(&dir, &root, None);
        assert_eq!(row(&again.to_json(None), "dull.flac")["state"], "playable-reduced");
        assert!(again.choose().is_ok());

        // failed: reason, offers, no start
        let store2 = dir.join("store2");
        let mut f = SongList::default();
        f.set_preparation(store2, None);
        f.start(root.to_str(), Duration::ZERO);
        wait(&mut f);
        assert_eq!(f.prepare(), Ok(true));
        assert_eq!(wait_prepared(&mut f), "songs.prepare-failed");
        let j = f.to_json(None);
        let r = row(&j, "dull.flac");
        assert_eq!((r["state"].as_str(), r["valid"].as_bool(), r["reason"].as_str()), (Some("failed"), Some(false), Some(prepare::UNAVAILABLE)));
        assert!(!r["offers"].as_array().unwrap().is_empty());
        assert_eq!(f.choose(), Err("song-invalid"));
        fs::remove_dir_all(&dir).unwrap();
    }

    /// WP-M5-06 (DR-HW08, ADR-0042): eviction over a real store with the product's own queue and list.
    fn store_entries(dir: &Path) -> Vec<String> {
        let mut v: Vec<String> = fs::read_dir(dir.join("store")).unwrap().map(|e| e.unwrap().file_name().into_string().unwrap()).filter(|n| n.len() == 16).collect();
        v.sort();
        v
    }

    #[test]
    fn an_evicted_song_is_not_prepared_offers_preparing_again_and_plays_as_before() {
        let (dir, _root, mut l) = folder_env("ev-a");
        l.set_write_song_files(false);
        assert_eq!(l.prepare(), Ok(true));
        assert_eq!(wait_prepared(&mut l), "songs.prepared");
        let first = l.choose().unwrap();
        let (txt, contour) = (first.txt.clone().unwrap(), first.contour.clone().unwrap());
        let key = l.store_key(&first).unwrap();
        // the last use and the audio file are recorded in the store
        let rec = evict::Usage::load(&dir.join("store")).get(&key).cloned().unwrap();
        assert!(rec.last_use > 1.0e9 && rec.audio.unwrap().ends_with("song/tune.wav"));
        // no budget: nothing happens by itself; a budget of 0 would remove the one result
        let plan = l.storage_plan(0, &[], &[]).unwrap();
        assert_eq!((plan.evict.iter().map(|i| i.key.as_str()).collect::<Vec<_>>(), plan.attainable), (vec![key.as_str()], true));
        assert_eq!(l.storage_names(&plan), ["tune"]);
        assert_eq!(store_entries(&dir).len(), 1);
        let (_, applied) = l.storage_evict(0, &[], &[]).unwrap();
        assert_eq!(applied.iter().map(|a| a.status).collect::<Vec<_>>(), ["deleted"]);
        assert!(store_entries(&dir).is_empty() && !txt.exists() && !contour.exists());
        // the list shows it as not prepared, with the offer to prepare it again
        let j = l.to_json(None);
        assert_eq!(j["rows"][0]["readiness"]["state"].as_str().or(j["readiness"]["state"].as_str()), Some("not-prepared"));
        assert_eq!(l.choose().unwrap_err(), "song-invalid");
        assert_eq!(l.prepare(), Ok(true));
        assert_eq!(wait_prepared(&mut l), "songs.prepared");
        let again = l.choose().unwrap();
        assert_eq!((again.txt.is_some(), again.contour.is_some()), (true, true));
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn a_classic_song_a_queued_song_and_a_song_in_use_keep_their_results() {
        let (dir, _root, mut l) = folder_env("ev-b");
        // write-song-files on (default): the folder holds the game's .txt, the store entry is its contour
        assert_eq!(l.prepare(), Ok(true));
        assert_eq!(wait_prepared(&mut l), "songs.prepared");
        assert_eq!(l.rescan(Duration::ZERO), Ok(()));
        wait(&mut l);
        assert_eq!(l.to_json(None)["rows"][0]["audio_only"], false);
        let plan = l.storage_plan(0, &[], &[]).unwrap();
        assert!(plan.evict.is_empty() && !plan.attainable && plan.missing_bytes > 0, "{plan:?}");
        let (_, applied) = l.storage_evict(0, &[], &[]).unwrap();
        assert!(applied.is_empty());
        assert_eq!(store_entries(&dir).len(), 1);
        // the same entry named as in use is protected too, whatever else is known of it
        let key = store_entries(&dir).remove(0);
        assert!(l.storage_plan(0, &[key], &[]).unwrap().evict.is_empty());
        fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn entries_of_an_earlier_version_are_adopted_by_a_scan_and_stay_until_then() {
        let (dir, _root, mut l) = folder_env("ev-c");
        l.set_write_song_files(false);
        assert_eq!(l.prepare(), Ok(true));
        assert_eq!(wait_prepared(&mut l), "songs.prepared");
        let store = dir.join("store");
        // a store from before the record: the entry has none, whose it is is not known
        fs::remove_file(store.join(evict::USAGE)).unwrap();
        let plan = l.storage_plan(0, &[], &[]).unwrap();
        assert!(plan.evict.is_empty() && !plan.attainable);
        // the next scan finds the result for its song and records it, with the age of the result
        assert_eq!(l.rescan(Duration::ZERO), Ok(()));
        wait(&mut l);
        let key = store_entries(&dir).remove(0);
        let rec = evict::Usage::load(&store).get(&key).cloned().unwrap();
        assert!(rec.last_use > 1.0e9 && rec.audio.unwrap().ends_with("song/tune.wav"));
        assert_eq!(l.storage_plan(0, &[], &[]).unwrap().evict.len(), 1);
        // no store, no plan
        assert_eq!(SongList::default().storage_plan(0, &[], &[]).unwrap_err(), "no-store");
        assert_eq!(l.storage_budget(), None);
        l.set_storage_budget(Some(7));
        assert_eq!(l.storage_budget(), Some(7));
        fs::remove_dir_all(&dir).unwrap();
    }
}
