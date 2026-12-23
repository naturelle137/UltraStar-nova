// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Song preparation (ADR-0032, DR-IF03): an audio file without a `.txt` becomes a playable song.
//!
//! One job runs on a worker thread ([`crate::queue`] orders them): decode with the product decoder (same start
//! alignment as playback) to a 44.1 kHz WAV in a job directory, run the separate `usn-prep`
//! worker process on it, read its `usn.prep-event/0` lines and move the result atomically into
//! the store `<store>/<key>/` (`song.txt`, `prep.json`). The song folder is never written. The
//! readiness machine of the song fences every event with its ticket; cancel ends the process and
//! removes the job directory. Holds no user-facing text: reasons are catalogue ids (DR-IF15).

use crate::decode;
use crate::wav;
use serde_json::Value;
use std::collections::HashSet;
use std::io::{BufRead, BufReader};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::mpsc::{channel, Receiver, Sender};
use std::sync::{Arc, Mutex, OnceLock};
use std::time::{Duration, Instant};
use usn_readiness::{Artefacts, Readiness, State, Ticket, View};

/// Pipeline version of the worker (`usn_prep.PIPELINE`); a stored result of another version is
/// not used (RDY-23).
pub const PIPELINE: &str = "usn-prep/8-contour";
/// Sample rate of the job WAV (the separation model's rate).
pub const RATE: u32 = 44_100;
/// Catalogue id: no worker command is installed.
pub const UNAVAILABLE: &str = "PREP_UNAVAILABLE";
/// Catalogue id: the worker ended without a verdict, or its result could not be stored.
pub const CRASH: &str = "STAGE_CRASH";
/// Catalogue id: the audio file cannot be decoded.
pub const UNDECODABLE: &str = "DECODE";
/// Worker output is missing or malformed.
pub const INCOMPLETE: &str = "INCOMPLETE";
/// Catalogue id: the worker exceeded its time budget and was ended.
pub const TIMEOUT: &str = "TIMEOUT";
/// Catalogue id: the system ended the worker, or it ran out of memory.
pub const OOM: &str = "WORKER_OOM";
/// A worker may take this many times the song's duration (SP-K8 F: RTF 15) ...
pub(crate) const TIMEOUT_RTF: f64 = 15.0;
/// ... and at least this long.
pub const TIMEOUT_FLOOR: Duration = Duration::from_secs(600);
/// Stage reported before the worker runs.
pub const DECODE_STAGE: &str = "decode";
/// Share of the overall progress taken by decoding.
pub(crate) const DECODE_SHARE: f64 = 0.05;

/// Flag of every song prepared from plain audio: it is scored in contour mode (ADR-0034, RDY-10).
pub const SCORING_CONTOUR: &str = "SCORING_CONTOUR";

/// A stored preparation result.
#[derive(Debug, Clone, PartialEq)]
pub struct Prepared {
    pub txt: PathBuf,
    pub flags: Vec<String>,
    pub reason: Option<String>,
    pub duration_s: f64,
    /// The separation model was not used: a simpler separation made this song.
    pub fallback_separation: bool,
    /// The source has one channel: no side signal, the lead-voice check is weaker (#589).
    pub mono_source: bool,
    /// No lyrics text and no usable recognition model: the notes carry `la`.
    pub unrecognised: bool,
    /// `stages.lyrics.source` of the stored record (PFS-53): `tag`, `lrc`, `online:<name>`, `asr`, `none`.
    pub lyrics_source: Option<String>,
    /// The kept stems (`[INSTR]`, `[VOC]` FLAC files) in the store, those the worker wrote (PFS-43).
    pub stems: Vec<PathBuf>,
    /// The reference contour of the scoring (`contour.json`, `usn.contour-ref/0`): the song is
    /// scored in contour mode against it, never against its note pitches (ADR-0034). None for a
    /// hand-made chart (`hand_made`): that song is scored by its notes.
    pub contour: Option<PathBuf>,
    /// The song is a hand-made chart the player saved beside the file, fitted to its audio by the
    /// worker (issue #826, PFS-53): a classic song of the player's own file, scored in notes mode.
    pub hand_made: bool,
}

/// Store key of an audio file: its absolute path, size and change time (a changed or replaced
/// file is a new song, RDY-22).
pub fn key(audio: &Path) -> Option<String> {
    let abs = audio.canonicalize().ok()?;
    let m = std::fs::metadata(&abs).ok()?;
    let mtime = m.modified().ok()?.duration_since(std::time::UNIX_EPOCH).ok()?.as_nanos();
    let text = format!("{}\0{}\0{}", abs.display(), m.len(), mtime);
    let h = text.bytes().fold(0xcbf29ce484222325u64, |h, b| (h ^ u64::from(b)).wrapping_mul(0x100000001b3));
    Some(format!("{h:016x}"))
}

fn artefacts(rec: &Value) -> Option<(Artefacts, f64)> {
    let duration_s = rec["duration_s"].as_f64()?;
    let flags = rec["flags"].as_array()?.iter().map(|f| f.as_str().map(String::from)).collect::<Option<Vec<_>>>()?;
    let reason = rec["reason"].as_str().map(String::from);
    let mut flags = flags;
    if !hand_made(rec) {
        flags.push(SCORING_CONTOUR.to_string()); // every generated result of this pipeline carries its contour
    }
    Some((Artefacts { duration_s, covered_s: duration_s, accompaniment_decodable: true, flags, reason }, duration_s))
}

/// The worker took a hand-made chart (`prep.json` `chart`, `usn_prep.chartfit`) instead of generating notes.
fn hand_made(rec: &Value) -> bool {
    rec["chart"].is_object()
}

/// The reference contour `rec` names in `dir`: a plain file name, a readable `usn.contour-ref/0`.
fn contour_file(rec: &Value, dir: &Path) -> Option<PathBuf> {
    let name = rec["contour"]["file"].as_str()?;
    if !Path::new(name).file_name().is_some_and(|f| f == name) { return None; }
    let path = dir.join(name);
    usn_scoring::load_contour(&std::fs::read_to_string(&path).ok()?).ok()?;
    Some(path)
}

/// Inspect a store entry, distinguishing an absent or obsolete entry from damage.
pub fn inspect(store: &Path, audio: &Path) -> (Option<Prepared>, bool) {
    let Some(key) = key(audio) else { return (None, false) };
    let dir = store.join(key);
    if !dir.exists() { return (None, false); }
    let read = || -> Option<Option<Prepared>> {
        let rec: Value = serde_json::from_slice(&std::fs::read(dir.join("prep.json")).ok()?).ok()?;
        let pipeline = rec["pipeline"].as_str()?;
        // stems of a song with its own `.txt` ([`crate::stems`]): no prepared song
        if pipeline != PIPELINE || rec["schema"] == crate::stems::SCHEMA { return Some(None); }
        let (a, duration_s) = artefacts(&rec)?;
        if !duration_s.is_finite() || duration_s <= 0.0 { return None; }
        let txt = dir.join("song.txt");
        let bytes = std::fs::read(&txt).ok()?;
        if usn_codec::parse::parse(&bytes).model_json.is_none() { return None; }
        if rec.get("stems").is_some_and(|s| !s.is_object()) { return None; }
        for k in ["instrumental", "vocals"] {
            if let Some(v) = rec.get("stems").and_then(|s| s.get(k)) {
                let n = v.as_str()?;
                if !Path::new(n).file_name().is_some_and(|f| f == n) || decode::probe(&dir.join(n), RATE).is_err() { return None; }
            }
        }
        let hand = hand_made(&rec);
        let contour = if hand { None } else { Some(contour_file(&rec, &dir)?) };
        Some(Some(Prepared { contour, hand_made: hand, stems: stems(&rec, &dir), txt, flags: a.flags, reason: a.reason, duration_s, fallback_separation: used_fallback(&rec), mono_source: is_mono_source(&rec), unrecognised: unrecognised(&rec), lyrics_source: lyrics_source(&rec) }))
    };
    match read() {
        Some(Some(p)) => (Some(p), false),
        Some(None) => (None, false),
        None => (None, true),
    }
}

/// The reference contour of the store entry `txt` belongs to: the song file of an entry of this
/// pipeline that names a valid contour. This is the origin of a prepared song, and it selects the
/// contour scoring mode (ADR-0034); a classic `.txt` anywhere else has none.
pub fn stored_contour(txt: &Path) -> Option<PathBuf> {
    let dir = txt.parent()?;
    if txt.file_name()? != "song.txt" { return None; }
    let rec: Value = serde_json::from_slice(&std::fs::read(dir.join("prep.json")).ok()?).ok()?;
    if rec["pipeline"].as_str()? != PIPELINE { return None; }
    contour_file(&rec, dir)
}

/// The validated stored result for `audio`, if one of this pipeline version exists.
pub fn lookup(store: &Path, audio: &Path) -> Option<Prepared> {
    inspect(store, audio).0
}

/// Replay a cache corruption as a checked readiness transition.
pub fn corrupt_view() -> View {
    let mut m = machine(None);
    if let Ok(Some(t)) = m.request(false) { m.fail(t, "CACHE_CORRUPT", Some(&[])); }
    m.view().expect("discovered").clone()
}

/// The stem files `prep.json` names that exist in `dir` (a plain file name each, never a path).
fn stems(rec: &Value, dir: &Path) -> Vec<PathBuf> {
    ["instrumental", "vocals"]
        .iter()
        .filter_map(|k| rec["stems"][k].as_str())
        .filter(|n| Path::new(n).file_name().is_some_and(|f| f == *n))
        .map(|n| dir.join(n))
        .filter(|p| p.is_file())
        .collect()
}

fn used_fallback(rec: &Value) -> bool {
    rec["stages"]["separate"]["fallback"].is_string()
}

fn is_mono_source(rec: &Value) -> bool {
    rec["stages"]["separate"]["mono_source"].as_bool() == Some(true)
}

fn lyrics_source(rec: &Value) -> Option<String> {
    rec["stages"]["lyrics"]["source"].as_str().map(String::from)
}

fn unrecognised(rec: &Value) -> bool {
    matches!(rec["stages"]["lyrics"]["fallback"].as_str(), Some("model_missing" | "model_hash_mismatch"))
}

/// Readiness of an audio file from the store: `not-prepared`, or the stored verdict replayed
/// through the machine (discovery, request, complete), so every state is a checked transition.
pub fn machine(prepared: Option<&Prepared>) -> Readiness {
    let mut m = Readiness::new(PIPELINE);
    m.discover_audio();
    if let Some(p) = prepared {
        if let Ok(Some(t)) = m.request(false) {
            let art = Artefacts {
                duration_s: p.duration_s,
                covered_s: p.duration_s,
                accompaniment_decodable: true,
                flags: p.flags.clone(),
                reason: p.reason.clone(),
            };
            if !m.complete(t, &art) {
                m = Readiness::new(PIPELINE);
                m.discover_audio();
            }
        }
    }
    m
}

pub fn view(prepared: Option<&Prepared>) -> View {
    machine(prepared).view().expect("discovered").clone()
}

enum Msg {
    /// Length of the decoded song: sets the worker's time budget.
    Decoded { duration_s: f64 },
    Progress { stage: String, progress: f64 },
    Done { art: Artefacts, prepared: Prepared },
    Failed(String),
}

/// What the job thread shares with its owner.
#[derive(Default)]
struct Shared {
    child: Mutex<Option<Child>>,
    cancelled: AtomicBool,
    /// Set while publishing, under this lock: a cancel comes either before the result or too late.
    published: Mutex<bool>,
}

impl Shared {
    fn stop(&self) {
        self.cancelled.store(true, Ordering::SeqCst);
        if let Some(c) = self.child.lock().ok().as_deref_mut().and_then(Option::as_mut) {
            let _ = c.kill();
        }
    }
}

/// TL-K5 (#749): while a song plays, the worker of a background preparation runs on one CPU.
/// The thread count of its inference is fixed when it starts, so the limit is the CPU mask of
/// its threads, set when the play starts and ended and for a worker that starts during play.
/// `USN_WORKER_PLAY_CPUS=all` switches the limit off (the uncapped arm of the measurement).
static PLAY_ACTIVE: AtomicBool = AtomicBool::new(false);
/// Running workers and the CPUs each was allowed at its start.
static WORKERS: Mutex<Vec<(u32, Vec<usize>)>> = Mutex::new(Vec::new());

fn limit_enabled() -> bool {
    std::env::var("USN_WORKER_PLAY_CPUS").map_or(true, |v| v != "all")
}

/// The CPUs a worker may use now: the last one of its allowed set while a song plays (low CPUs
/// carry the interrupts and the game's own threads first), else all it was given.
fn worker_cpus(allowed: &[usize], playing: bool) -> Vec<usize> {
    limited_cpus(allowed, playing, limit_enabled())
}

fn limited_cpus(allowed: &[usize], playing: bool, limit: bool) -> Vec<usize> {
    match playing && limit {
        true => allowed[allowed.len().saturating_sub(1)..].to_vec(),
        false => allowed.to_vec(),
    }
}

fn apply_worker_cpus(pid: u32, allowed: &[usize]) {
    let _ = crate::platform::set_cpus_of(pid, &worker_cpus(allowed, PLAY_ACTIVE.load(Ordering::SeqCst)));
}

/// The game tells whether a song is playing (call every frame; acts on a change only).
pub fn set_play_active(on: bool) {
    if PLAY_ACTIVE.swap(on, Ordering::SeqCst) == on {
        return;
    }
    for (pid, allowed) in WORKERS.lock().unwrap_or_else(|e| e.into_inner()).iter() {
        apply_worker_cpus(*pid, allowed);
    }
}

/// Registers a started worker; ends the registration when dropped.
struct WorkerReg(u32);

impl WorkerReg {
    fn new(pid: u32) -> Self {
        if let Some(allowed) = crate::platform::cpus_of(pid) {
            apply_worker_cpus(pid, &allowed);
            WORKERS.lock().unwrap_or_else(|e| e.into_inner()).push((pid, allowed));
        }
        Self(pid)
    }

    /// Threads the worker started since (model load) inherit their creator's mask; set it again.
    fn refresh(&self) {
        if PLAY_ACTIVE.load(Ordering::SeqCst) {
            let w = WORKERS.lock().unwrap_or_else(|e| e.into_inner());
            if let Some((pid, allowed)) = w.iter().find(|(p, _)| *p == self.0) {
                apply_worker_cpus(*pid, allowed);
            }
        }
    }
}

impl Drop for WorkerReg {
    fn drop(&mut self) {
        WORKERS.lock().unwrap_or_else(|e| e.into_inner()).retain(|(p, _)| *p != self.0);
    }
}

/// The running preparation of one song.
pub struct Job {
    /// The audio file (absolute).
    pub audio: PathBuf,
    pub(crate) key: Option<String>,
    machine: Readiness,
    ticket: Ticket,
    rx: Receiver<Msg>,
    shared: Arc<Shared>,
    started: Instant,
    floor: Duration,
    budget: Duration,
    /// The stored result once the job succeeded.
    pub prepared: Option<Prepared>,
}

impl std::fmt::Debug for Job {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("Job").field("audio", &self.audio).field("view", &self.machine.view()).finish()
    }
}

impl Job {
    /// Start preparing `audio` with the worker command `cmd`; `machine` is the song's readiness:
    /// queued (claimed here), preparing (a restarted attempt) or anything a request is allowed
    /// from. `None`: the machine refused. `floor`: least time the worker is given.
    pub fn start(audio: PathBuf, store: PathBuf, cmd: Option<Vec<String>>, mut machine: Readiness, floor: Duration) -> Option<Job> {
        let ticket = match machine.state() {
            Some(State::Queued) => machine.claim()?,
            Some(State::Preparing) => machine.live_ticket()?,
            _ => machine.request(false).ok()??,
        };
        let key = key(&audio);
        let (tx, rx) = channel();
        let shared = Arc::new(Shared::default());
        let (s, a, attempt_key) = (shared.clone(), audio.clone(), key.clone());
        std::thread::spawn(move || {
            // the decode runs in the game process: it must not compete with play (TL-K5, #749)
            crate::platform::lower_thread_priority();
            let msg = match cmd.filter(|c| !c.is_empty()) {
                None => Msg::Failed(UNAVAILABLE.into()),
                Some(cmd) => run(&a, &store, &cmd, &tx, &s, attempt_key),
            };
            let _ = tx.send(msg);
        });
        Some(Job { audio, key, machine, ticket, rx, shared, started: Instant::now(), floor, budget: floor, prepared: None })
    }

    pub fn view(&self) -> &View {
        self.machine.view().expect("requested")
    }

    pub fn machine(&self) -> &Readiness {
        &self.machine
    }

    /// Stage and overall progress while preparing.
    pub fn progress(&self) -> Option<(&str, f64)> {
        self.machine.progress()
    }

    /// The job has a verdict (playable, playable-reduced, failed or fallback-offered).
    pub fn finished(&self) -> bool {
        self.machine.live_ticket().is_none()
    }

    /// Take the worker's messages and end a worker over its budget; true when the view changed.
    pub fn poll(&mut self) -> bool {
        let mut changed = false;
        while let Ok(m) = self.rx.try_recv() {
            changed |= match m {
                Msg::Decoded { duration_s } => {
                    self.budget = self.floor.max(Duration::from_secs_f64((duration_s * TIMEOUT_RTF).clamp(0.0, 1e6)));
                    false
                }
                Msg::Progress { stage, progress } => self.machine.report_progress(self.ticket, &stage, progress),
                Msg::Done { art, prepared } => {
                    let ok = self.machine.complete(self.ticket, &art);
                    if ok && self.machine.state().is_some_and(|s| s.is_playable()) {
                        self.prepared = Some(prepared);
                    }
                    ok
                }
                Msg::Failed(reason) => self.machine.fail(self.ticket, &reason, Some(&[])),
            };
        }
        if !self.finished() && self.started.elapsed() > self.budget && !self.shared.published.lock().is_ok_and(|p| *p) {
            self.shared.stop();
            changed |= self.machine.fail(self.ticket, TIMEOUT, Some(&[]));
        }
        changed
    }

    /// End the worker process and drop the job directory; the song is `not-prepared` again.
    /// `Err` returns the job: its result is already stored, so there is nothing left to cancel.
    pub fn cancel(mut self) -> Result<Readiness, Box<Job>> {
        let shared = self.shared.clone();
        let published = shared.published.lock().unwrap_or_else(|e| e.into_inner());
        if *published {
            return Err(Box::new(self));
        }
        shared.stop();
        self.machine.cancel();
        Ok(std::mem::replace(&mut self.machine, Readiness::new(PIPELINE)))
    }
}

impl Drop for Job {
    fn drop(&mut self) {
        self.shared.stop();
    }
}

/// Removes the job directory however the job ends.
pub(crate) struct JobDir(pub(crate) PathBuf);

pub(crate) fn active_dirs() -> &'static Mutex<HashSet<PathBuf>> {
    static ACTIVE: OnceLock<Mutex<HashSet<PathBuf>>> = OnceLock::new();
    ACTIVE.get_or_init(|| Mutex::new(HashSet::new()))
}

pub(crate) fn sweep(store: &Path) {
    let active = active_dirs().lock().unwrap_or_else(|e| e.into_inner());
    for e in std::fs::read_dir(store).into_iter().flatten().flatten() {
        if e.file_name().to_string_lossy().starts_with(".job-") && !active.contains(&e.path()) {
            let _ = std::fs::remove_dir_all(e.path());
        }
    }
}

impl Drop for JobDir {
    fn drop(&mut self) {
        let mut active = active_dirs().lock().unwrap_or_else(|e| e.into_inner());
        let _ = std::fs::remove_dir_all(&self.0);
        active.remove(&self.0);
    }
}

/// Decode `audio` to a 16-bit WAV of at most two channels at [`RATE`]; returns its duration and
/// the rate of `audio`, which the kept stems get (PFS-43).
pub(crate) fn write_wav(audio: &Path, out: &Path) -> Result<(f64, u32), &'static str> {
    use std::io::{BufWriter, Seek, SeekFrom, Write};
    // Streamed through a small buffer: the whole song as f32 and again as i16 is a burst of page
    // faults and frees that the game's audio thread feels (TL-K5, #749).
    let mut w = BufWriter::with_capacity(1 << 16, std::fs::File::create(out).map_err(|_| CRASH)?);
    w.write_all(&[0u8; 44]).map_err(|_| CRASH)?;
    let (mut bytes, mut failed, mut block) = (0u64, false, Vec::<u8>::new());
    let (source_rate, ch) = decode::load_each(audio, RATE, &mut |pcm| {
        block.clear();
        block.extend(pcm.iter().flat_map(|s| ((s.clamp(-1.0, 1.0) * 32767.0).round() as i16).to_le_bytes()));
        failed |= w.write_all(&block).is_err();
        bytes += block.len() as u64;
    })?;
    let data_len = u32::try_from(bytes).map_err(|_| CRASH)?;
    if failed || w.seek(SeekFrom::Start(0)).is_err() || w.write_all(&wav::header(RATE, ch as u16, data_len)).is_err() || w.flush().is_err() {
        return Err(CRASH);
    }
    Ok((bytes as f64 / 2.0 / ch as f64 / f64::from(RATE), source_rate))
}

fn run(audio: &Path, store: &Path, cmd: &[String], tx: &Sender<Msg>, shared: &Shared, key: Option<String>) -> Msg {
    let (child, cancelled) = (&shared.child, &shared.cancelled);
    let Some(key) = key else { return Msg::Failed(UNDECODABLE.into()) };
    // unique per attempt: a cancelled attempt may still be decoding, and removes its own directory
    static ATTEMPT: AtomicU64 = AtomicU64::new(0);
    let attempt = ATTEMPT.fetch_add(1, Ordering::Relaxed);
    let job = JobDir(store.join(format!(".job-{key}-{}-{attempt}", std::process::id())));
    {
        let mut active = active_dirs().lock().unwrap_or_else(|e| e.into_inner());
        let _ = std::fs::remove_dir_all(&job.0);
        if std::fs::create_dir_all(&job.0).is_err() {
            return Msg::Failed(CRASH.into());
        }
        active.insert(job.0.clone());
    }
    let _ = tx.send(Msg::Progress { stage: DECODE_STAGE.into(), progress: 0.0 });
    let input = job.0.join("in.wav");
    let (decoded_duration, source_rate) = match write_wav(audio, &input) {
        Ok((duration_s, source_rate)) => {
            let _ = tx.send(Msg::Decoded { duration_s });
            (duration_s, source_rate)
        }
        Err(code) => return Msg::Failed(if code == CRASH { CRASH } else { UNDECODABLE }.into()),
    };
    let out = job.0.join("out");
    let cached_charts = store.join(&key).join("usdb-cache.json");
    let log = std::fs::File::create(job.0.join("worker.log")).ok();
    let tags = crate::tags::read(audio);
    let (artist, title) = usn_library::identity::resolve(audio, tags.artist.as_deref(), tags.title.as_deref());
    let mut command = Command::new(&cmd[0]);
    command.env("USN_LOOKUP_ARTIST", artist).env("USN_LOOKUP_TITLE", title);
    command
        .args(&cmd[1..])
        .arg("--wav")
        .arg(&input)
        .arg("--source-rate")
        .arg(source_rate.to_string())
        .arg("--source")
        .arg(audio)
        .arg("--out")
        .arg(&out)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(log.map_or_else(Stdio::null, Stdio::from));
    if cached_charts.is_file() { command.arg("--usdb-cache").arg(cached_charts); }
    // spawned under the lock `stop` takes: once `stop` returns, no worker is left to run
    let stdout = {
        let mut slot = child.lock().unwrap_or_else(|e| e.into_inner());
        if cancelled.load(Ordering::SeqCst) {
            return Msg::Failed(CRASH.into());
        }
        let mut spawned = match crate::platform::spawn_background(&mut command) {
            Ok(c) => c,
            Err(_) => return Msg::Failed(UNAVAILABLE.into()),
        };
        let stdout = spawned.stdout.take();
        let reg = WorkerReg::new(spawned.id());
        *slot = Some(spawned);
        (stdout, reg)
    };
    let (stdout, reg) = stdout;
    let mut verdict: Option<Value> = None;
    for line in stdout.map(|s| BufReader::new(s).lines()).into_iter().flatten().map_while(Result::ok) {
        let Ok(ev) = serde_json::from_str::<Value>(&line) else { continue };
        match ev["event"].as_str() {
            Some("progress") => {
                reg.refresh();
                let p = ev["progress"].as_f64().unwrap_or(0.0).clamp(0.0, 1.0);
                let stage = ev["stage"].as_str().unwrap_or_default().to_string();
                let _ = tx.send(Msg::Progress { stage, progress: DECODE_SHARE + (1.0 - DECODE_SHARE) * p });
            }
            Some("done" | "failed") => verdict = Some(ev),
            _ => {}
        }
    }
    drop(reg); // before the wait reaps the pid
    let status = child.lock().ok().and_then(|mut c| c.take()).and_then(|mut c| c.wait().ok());
    if cancelled.load(Ordering::SeqCst) {
        return Msg::Failed(CRASH.into());
    }
    let lost = if status.is_some_and(|s| crate::platform::killed(&s)) { OOM } else { CRASH };
    let Some(ev) = verdict else { return Msg::Failed(lost.into()) };
    if ev["event"] == "failed" || !status.is_some_and(|s| s.success()) {
        let reason = match ev["reason"].as_str() {
            Some("INPUT_INVALID" | "DECODE") => UNDECODABLE,
            Some("MISSING_LYRICS") => "MISSING_LYRICS",
            Some("LOW_CONFIDENCE") => "LOW_CONFIDENCE",
            Some("INCOMPLETE") => INCOMPLETE,
            Some("WORKER_OOM") => OOM,
            _ => lost,
        };
        return Msg::Failed(reason.into());
    }
    let mut published = shared.published.lock().unwrap_or_else(|e| e.into_inner());
    if cancelled.load(Ordering::SeqCst) {
        return Msg::Failed(CRASH.into());
    }
    let msg = publish(store, &key, &out, decoded_duration);
    *published = matches!(msg, Msg::Done { .. });
    msg
}

/// Every detected note must survive pairing and serialization, including after long pauses.
fn notes_covered(rec: &Value, song: &crate::song::Song, duration: f64) -> bool {
    let Some(expected) = rec["note_coverage"].as_array().filter(|v| !v.is_empty()) else { return false };
    let mut actual = song.note_spans.clone();
    actual.sort_by(|a, b| a.0.total_cmp(&b.0));
    expected.iter().all(|span| {
        let Some(pair) = span.as_array().filter(|v| v.len() == 2) else { return false };
        let (Some(a), Some(b)) = (pair[0].as_u64(), pair[1].as_u64()) else { return false };
        let (start, end) = (a as f64 * 0.05, b as f64 * 0.05);
        if a >= b || end > duration + 0.05 { return false }
        let mut covered = start;
        for &(x, y) in &actual {
            if x > covered + 0.001 { break }
            if y > covered { covered = y; }
            if covered + 0.001 >= end { return true }
        }
        false
    })
}

/// Move the worker's output into the store (rename within one file system: atomic per song).
fn publish(store: &Path, key: &str, out: &Path, decoded_duration: f64) -> Msg {
    let read = || -> Option<(Artefacts, f64, bool, Value)> {
        let rec: Value = serde_json::from_slice(&std::fs::read(out.join("prep.json")).ok()?).ok()?;
        (rec["pipeline"].as_str() == Some(PIPELINE) && out.join("song.txt").is_file()).then_some(())?;
        artefacts(&rec).map(|(a, d)| (a, d, used_fallback(&rec), rec))
    };
    let Some((art, duration_s, fallback_separation, rec)) = read() else { return Msg::Failed(INCOMPLETE.into()) };
    if !hand_made(&rec) && contour_file(&rec, out).is_none() {
        return Msg::Failed(INCOMPLETE.into());
    }
    // The worker rounds its duration to milliseconds; generated notes have a 50 ms grid.
    let song = std::fs::read(out.join("song.txt")).ok().and_then(|b| crate::song::Song::from_txt(&b).ok());
    if !decoded_duration.is_finite() || decoded_duration <= 0.0
        || !duration_s.is_finite() || (duration_s - decoded_duration).abs() > 0.001
        || song.as_ref().is_none_or(|s| s.end_s <= 0.0 || s.end_s > decoded_duration + 0.05 || !notes_covered(&rec, s, decoded_duration))
    {
        return Msg::Failed(INCOMPLETE.into());
    }
    for (index, kind) in ["instrumental", "vocals"].iter().enumerate() {
        if let Some(name) = rec["stems"][*kind].as_str() {
            if Path::new(name).file_name().is_none_or(|n| n != name)
                || song.as_ref().and_then(|s| s.stems[index].as_deref()) != Some(name)
            {
                return Msg::Failed(INCOMPLETE.into());
            }
            if !decode::probe(&out.join(name), RATE).is_ok_and(|p| p.channels > 0 && (p.frames as f64 / f64::from(RATE) - decoded_duration).abs() <= 0.05) {
                return Msg::Failed(INCOMPLETE.into());
            }
        } else if song.as_ref().is_some_and(|s| s.stems[index].is_some()) {
            return Msg::Failed(INCOMPLETE.into());
        }
    }
    let mut validation = machine(None);
    let Some(ticket) = validation.request(false).ok().flatten() else { return Msg::Failed(INCOMPLETE.into()) };
    if !validation.complete(ticket, &art) || !validation.state().is_some_and(|s| s.is_playable()) {
        return Msg::Failed(INCOMPLETE.into());
    }
    let dest = store.join(key);
    let _ = std::fs::remove_dir_all(&dest);
    if std::fs::rename(out, &dest).is_err() {
        return Msg::Failed(CRASH.into());
    }
    let unrecognised = unrecognised(&rec);
    let mono_source = is_mono_source(&rec);
    let hand = hand_made(&rec);
    let contour = (!hand).then(|| dest.join(rec["contour"]["file"].as_str().unwrap_or_default()));
    let prepared = Prepared { contour, hand_made: hand, stems: stems(&rec, &dest), txt: dest.join("song.txt"), flags: art.flags.clone(), reason: art.reason.clone(), duration_s, fallback_separation, mono_source, unrecognised, lyrics_source: lyrics_source(&rec) };
    Msg::Done { art, prepared }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn worker_cpus_is_one_cpu_while_playing() {
        assert_eq!(worker_cpus(&[0, 1, 2, 3], true), vec![3]);
        assert_eq!(worker_cpus(&[0, 1, 2, 3], false), vec![0, 1, 2, 3]);
        assert!(worker_cpus(&[], true).is_empty());
        // the switch `all` takes no CPU away
        assert_eq!(limited_cpus(&[2, 3, 4, 5], true, false), vec![2, 3, 4, 5]);
    }

    fn thread_cpus(pid: u32) -> Vec<Vec<usize>> {
        crate::platform::thread_cpus_of(pid)
    }

    /// A real child with several threads: play start limits all of them to one CPU, play end
    /// gives back what the worker had, and a worker started during play is limited at once.
    #[test]
    fn play_limits_every_thread_of_a_worker_to_one_cpu() {
        let spawn = || {
            let mut c = Command::new("python3");
            c.args(["-c", "import threading,time\nfor _ in range(3): threading.Thread(target=time.sleep,args=(30,),daemon=True).start()\nprint(1,flush=True)\ntime.sleep(30)"])
                .stdout(Stdio::piped());
            let mut child = c.spawn().unwrap();
            let mut line = String::new();
            BufReader::new(child.stdout.take().unwrap()).read_line(&mut line).unwrap(); // threads exist
            child
        };
        let Some(allowed) = crate::platform::cpus_of(std::process::id()).filter(|c| c.len() > 1) else { return };
        set_play_active(false);
        let mut a = spawn();
        let reg = WorkerReg::new(a.id());
        assert!(thread_cpus(a.id()).len() >= 4);
        assert!(thread_cpus(a.id()).iter().all(|c| *c == allowed));
        set_play_active(true);
        assert!(thread_cpus(a.id()).iter().all(|c| c.len() == 1), "{:?}", thread_cpus(a.id()));
        let mut b = spawn(); // starts during play
        let reg_b = WorkerReg::new(b.id());
        assert!(thread_cpus(b.id()).iter().all(|c| c.len() == 1));
        set_play_active(false);
        assert!(thread_cpus(a.id()).iter().all(|c| *c == allowed));
        assert!(thread_cpus(b.id()).iter().all(|c| *c == allowed));
        drop((reg, reg_b));
        set_play_active(true); // an ended registration is left alone
        assert!(thread_cpus(a.id()).iter().all(|c| *c == allowed));
        set_play_active(false);
        let _ = (a.kill(), b.kill(), a.wait(), b.wait());
    }

    /// A reference contour the stand-in workers write (`usn.contour-ref/0`).
    const CONTOUR: &str = r#"{"schema":"usn.contour-ref/0","frames":[[0.0,261.626,null],[0.2,null,null]]}"#;

    fn tmp(name: &str) -> PathBuf {
        let d = std::env::temp_dir().join(format!("usn-prepare-{}-{name}", std::process::id()));
        let _ = std::fs::remove_dir_all(&d);
        std::fs::create_dir_all(&d).unwrap();
        d
    }

    fn tone(path: &Path) {
        let samples: Vec<i16> = (0..RATE / 2).map(|i| ((i as f64 * 0.06).sin() * 8000.0) as i16).collect();
        std::fs::write(path, wav::encode(RATE, 1, &samples)).unwrap();
    }

    #[test]
    fn the_streamed_decode_writes_the_wav_of_the_whole_song_and_nothing_else() {
        let d = tmp("wav");
        let (src, out) = (d.join("in.wav"), d.join("out.wav"));
        // three seconds: many decoder packets, so the header is patched after the data
        let samples: Vec<i16> = (0..RATE * 3).map(|i| ((i as f64 * 0.01).sin() * 32000.0) as i16).collect();
        std::fs::write(&src, wav::encode(RATE, 1, &samples)).unwrap();
        let (duration_s, rate) = write_wav(&src, &out).unwrap();
        assert_eq!((duration_s, rate), (3.0, RATE));
        let written = std::fs::read(&out).unwrap();
        // the decoder scales by 32768, the file by 32767: one step at most
        assert_eq!(written.len(), 44 + samples.len() * 2);
        assert_eq!(written[..44], wav::header(RATE, 1, (samples.len() * 2) as u32));
        let got: Vec<i16> = written[44..].chunks_exact(2).map(|b| i16::from_le_bytes([b[0], b[1]])).collect();
        assert!(got.iter().zip(&samples).all(|(a, b)| (i32::from(*a) - i32::from(*b)).abs() <= 1));
        std::fs::write(d.join("bad.wav"), b"not audio").unwrap();
        assert!(write_wav(&d.join("bad.wav"), &d.join("bad-out.wav")).is_err());
        std::fs::remove_dir_all(d).unwrap();
    }

    #[test]
    fn chart_must_cover_detected_notes_even_with_instrumental_outro() {
        let chart = |body: &str| crate::song::Song::from_txt(format!("#TITLE:t\n#ARTIST:a\n#AUDIO:x.wav\n#BPM:300\n#GAP:0\n{body}E\n").as_bytes()).unwrap();
        let rec = serde_json::json!({"note_coverage": [[0, 4], [100, 104]]});
        assert!(!notes_covered(&rec, &chart(": 0 4 0 la \n"), 20.0));
        assert!(!notes_covered(&rec, &chart(": 0 4 0 la \n: 100 2 0 la \n"), 20.0));
        assert!(notes_covered(&rec, &chart(": 0 4 0 la \n: 100 2 0 la \n: 102 2 0 la \n"), 20.0));
        assert!(!notes_covered(&serde_json::json!({}), &chart(": 0 4 0 la \n"), 20.0));
    }

    #[test]
    fn invalid_worker_output_never_replaces_the_existing_result() {
        let d = tmp("invalid-output");
        let out = d.join("out");
        let dest = d.join("existing");
        std::fs::create_dir_all(&out).unwrap();
        std::fs::create_dir_all(&dest).unwrap();
        std::fs::write(dest.join("keep"), b"previous").unwrap();
        let chart = b"#TITLE:t\n#ARTIST:a\n#AUDIO:x.wav\n#BPM:300\n#GAP:0\n: 0 4 0 la \nE\n";
        let record = |duration, stems: &str| format!(r#"{{"pipeline":"{PIPELINE}","contour":{{"file":"contour.json"}},"duration_s":{duration},"note_coverage":[[0,4]],"flags":[],"stems":{stems}}}"#);
        for (duration, stems, txt) in [(0.1, "{}", true), (0.5, r#"{"instrumental":"broken.wav"}"#, true), (0.5, "{}", false)] {
            std::fs::write(out.join("prep.json"), record(duration, stems)).unwrap();
            std::fs::write(out.join("contour.json"), CONTOUR).unwrap();
            std::fs::write(out.join("broken.wav"), b"garbage").unwrap();
            if txt { std::fs::write(out.join("song.txt"), chart).unwrap(); } else { let _ = std::fs::remove_file(out.join("song.txt")); }
            assert!(matches!(publish(&d, "existing", &out, 0.5), Msg::Failed(reason) if reason == "INCOMPLETE"));
            assert_eq!(std::fs::read(dest.join("keep")).unwrap(), b"previous");
        }
        std::fs::remove_dir_all(d).unwrap();
    }

    #[test]
    fn declared_stems_must_decode_and_cover_the_source() {
        let d = tmp("stem-validation");
        let out = d.join("out");
        std::fs::create_dir_all(&out).unwrap();
        tone(&out.join("instrumental.wav"));
        tone(&out.join("vocals.wav"));
        std::fs::write(out.join("song.txt"), b"#TITLE:t\n#ARTIST:a\n#AUDIO:x.wav\n#INSTRUMENTAL:instrumental.wav\n#VOCALS:vocals.wav\n#BPM:300\n#GAP:0\n: 0 4 0 la \nE\n").unwrap();
        std::fs::write(out.join("prep.json"), format!(r#"{{"pipeline":"{PIPELINE}","contour":{{"file":"contour.json"}},"duration_s":0.5,"note_coverage":[[0,4]],"flags":[],"stems":{{"instrumental":"instrumental.wav","vocals":"vocals.wav"}}}}"#)).unwrap();
        std::fs::write(out.join("contour.json"), CONTOUR).unwrap();
        std::fs::write(out.join("instrumental.wav"), b"garbage").unwrap();
        assert!(matches!(publish(&d, "result", &out, 0.5), Msg::Failed(reason) if reason == "INCOMPLETE"));
        tone(&out.join("instrumental.wav"));
        assert!(matches!(publish(&d, "result", &out, 0.5), Msg::Done { .. }));
        std::fs::remove_dir_all(d).unwrap();
    }

    #[test]
    fn incomplete_worker_output_is_failed_with_recovery_offers() {
        let d = tmp("incomplete-worker");
        let audio = d.join("tune.wav");
        tone(&audio);
        let store = d.join("store");
        let cases = [
            GOOD.replace("\"duration_s\":0.5", "\"duration_s\":0.1"),
            GOOD.replace("[[0,4]]", "[[0,4],[6,8]]"),
            GOOD.replace("echo '{\"event\":\"done\"", "rm \"$out/song.txt\"\necho '{\"event\":\"done\""),
            GOOD.replace("echo '{\"event\":\"done\"", "printf garbage > \"$out/broken.wav\"\nsed -i 's/\"flags\"/\"stems\":{\"instrumental\":\"broken.wav\"},\"flags\"/' \"$out/prep.json\"\necho '{\"event\":\"done\""),
        ];
        for body in cases {
            let mut job = Job::start(audio.clone(), store.clone(), Some(fake_worker(&d, &body)), machine(None), TIMEOUT_FLOOR).unwrap();
            wait(&mut job);
            assert_eq!((job.view().state, job.view().reason.as_deref()), (State::Failed, Some("INCOMPLETE")));
            assert_eq!(job.view().offers, ["CLASSIC", "RETRY"]);
            assert!(lookup(&store, &audio).is_none());
        }
        std::fs::remove_dir_all(d).unwrap();
    }

    /// A stand-in worker: a shell script that writes what the real one writes.
    fn fake_worker(dir: &Path, body: &str) -> Vec<String> {
        let script = dir.join("worker.sh");
        std::fs::write(&script, format!("#!/bin/sh\n{body}\n")).unwrap();
        vec!["sh".into(), script.to_string_lossy().into_owned()]
    }

    const GOOD: &str = r#"while [ $# -gt 0 ]; do case "$1" in --out) out="$2"; shift;; esac; shift; done
echo '{"event":"progress","stage":"separate","progress":0.0}'
mkdir -p "$out"; printf '#TITLE:t\n#ARTIST:a\n#AUDIO:x.wav\n#BPM:300\n#GAP:0\n: 0 4 0 la \nE\n' > "$out/song.txt"
echo '{"schema":"usn.contour-ref/0","frames":[[0.0,261.626,null],[0.2,null,null]]}' > "$out/contour.json"
echo '{"pipeline":"usn-prep/8-contour","contour":{"file":"contour.json"},"duration_s":0.5,"note_coverage":[[0,4]],"flags":["lyrics-free"],"reason":"MISSING_LYRICS"}' > "$out/prep.json"
echo '{"event":"done","flags":["lyrics-free"],"reason":"MISSING_LYRICS"}'"#;

    fn wait(job: &mut Job) {
        let t = Instant::now();
        while !job.finished() {
            job.poll();
            assert!(t.elapsed() < Duration::from_secs(20), "job did not finish");
            std::thread::sleep(Duration::from_millis(5));
        }
    }

    #[test]
    fn worker_receives_clean_plain_file_identity() {
        let d = tmp("lookup-identity");
        let folder = d.join("Fixture Artist - Fixture Song");
        std::fs::create_dir_all(&folder).unwrap();
        let audio = folder.join("track.wav");
        tone(&audio);
        let script = format!("test \"$USN_LOOKUP_ARTIST\" = 'Fixture Artist' && test \"$USN_LOOKUP_TITLE\" = 'Fixture Song' || exit 1\n{GOOD}");
        let mut job = Job::start(audio, d.join("store"), Some(fake_worker(&d, &script)), machine(None), TIMEOUT_FLOOR).unwrap();
        wait(&mut job);
        assert!(job.prepared.is_some());
        std::fs::remove_dir_all(&d).unwrap();
    }

    #[test]
    fn worker_failures_preserve_known_reasons_and_reject_unknown_values() {
        let d = tmp("reasons");
        let audio = d.join("tune.wav");
        tone(&audio);
        let store = d.join("store");
        for (reported, expected) in [("MISSING_LYRICS", "MISSING_LYRICS"),
            ("LOW_CONFIDENCE", "LOW_CONFIDENCE"), ("INCOMPLETE", INCOMPLETE),
            ("INPUT_INVALID", UNDECODABLE), ("unknown", CRASH)] {
            let script = format!("echo '{{\"event\":\"failed\",\"reason\":\"{reported}\"}}'; exit 1");
            let mut job = Job::start(audio.clone(), store.clone(), Some(fake_worker(&d, &script)), machine(None), TIMEOUT_FLOOR).unwrap();
            wait(&mut job);
            assert_eq!(job.view().reason.as_deref(), Some(expected));
            assert_eq!(job.view().state, State::Failed);
            assert_eq!(job.view().offers, ["CLASSIC", "RETRY"]);
        }
        let script = r#"while [ $# -gt 0 ]; do case "$1" in --out) out="$2"; shift;; esac; shift; done
mkdir -p "$out"; echo '{"pipeline":"usn-prep/8-contour","duration_s":0.5,"flags":[]}' > "$out/prep.json"
echo '{"event":"done"}'"#;
        let mut job = Job::start(audio, store.clone(), Some(fake_worker(&d, script)), machine(None), TIMEOUT_FLOOR).unwrap();
        wait(&mut job);
        assert_eq!(job.view().reason.as_deref(), Some(INCOMPLETE));
        assert!(job.prepared.is_none());
        std::fs::remove_dir_all(&d).unwrap();
    }

    #[test]
    fn damaged_stored_entries_are_not_playable() {
        let dir = tmp("corrupt-store");
        let audio = dir.join("audio.wav");
        tone(&audio);
        let store = dir.join("store");
        let entry = store.join(key(&audio).unwrap());
        assert_eq!(inspect(&store, &audio), (None, false));
        std::fs::create_dir_all(&entry).unwrap();
        let record = format!(r#"{{"pipeline":"{PIPELINE}","contour":{{"file":"contour.json"}},"duration_s":0.5,"flags":[]}}"#);
        let song = b"#TITLE:t\n#ARTIST:a\n#AUDIO:x.wav\n#BPM:300\n#GAP:0\n: 0 4 0 la \nE\n";
        for (rec, txt) in [("{", Some(&song[..])), (record.as_str(), None), (record.as_str(), Some(&b""[..])), (record.as_str(), Some(&b"garbage"[..]))] {
            std::fs::write(entry.join("prep.json"), rec).unwrap();
            let _ = std::fs::remove_file(entry.join("song.txt"));
            if let Some(txt) = txt { std::fs::write(entry.join("song.txt"), txt).unwrap(); }
            assert_eq!(inspect(&store, &audio), (None, true));
            let v = corrupt_view();
            assert_eq!((v.state, v.reason.as_deref()), (State::FallbackOffered, Some("CACHE_CORRUPT")));
            assert_eq!(v.offers, ["CLASSIC", "RETRY"]);
        }
        std::fs::write(entry.join("song.txt"), song).unwrap();
        // no contour, or one that is not a contour: a damaged entry, never scored by note pitch
        assert_eq!(inspect(&store, &audio), (None, true));
        std::fs::write(entry.join("contour.json"), b"{}").unwrap();
        assert_eq!(inspect(&store, &audio), (None, true));
        std::fs::write(entry.join("contour.json"), CONTOUR).unwrap();
        assert!(lookup(&store, &audio).is_some());
        // the origin selects the scoring mode: the store entry's song file, nothing else
        assert_eq!(stored_contour(&entry.join("song.txt")), Some(entry.join("contour.json")));
        assert_eq!(stored_contour(&entry.join("other.txt")), None);
        let classic = tmp("classic-song");
        std::fs::write(classic.join("song.txt"), song).unwrap();
        assert_eq!(stored_contour(&classic.join("song.txt")), None);
        std::fs::copy(entry.join("prep.json"), classic.join("prep.json")).unwrap();
        assert_eq!(stored_contour(&classic.join("song.txt")), None, "named contour missing");
        let named = format!(r#"{{"pipeline":"{PIPELINE}","contour":{{"file":"contour.json"}},"duration_s":0.5,"flags":[],"stems":{{"instrumental":"stem.wav"}}}}"#);
        std::fs::write(entry.join("prep.json"), named).unwrap();
        assert_eq!(inspect(&store, &audio), (None, true));
        std::fs::write(entry.join("stem.wav"), b"not audio").unwrap();
        assert_eq!(inspect(&store, &audio), (None, true));
        tone(&entry.join("stem.wav"));
        assert!(lookup(&store, &audio).is_some());
        std::fs::write(entry.join("prep.json"), r#"{"pipeline":"older"}"#).unwrap();
        assert_eq!(inspect(&store, &audio), (None, false));
    }

    #[test]
    fn the_lyrics_source_is_read_from_the_lyrics_stamp_and_labelled_for_the_list() {
        let rec = |v: &str| serde_json::from_str::<Value>(v).unwrap();
        assert_eq!(lyrics_source(&rec(r#"{"stages":{"lyrics":{"source":"online:lrclib"}}}"#)).as_deref(), Some("online:lrclib"));
        assert_eq!(lyrics_source(&rec(r#"{}"#)), None);
        for (stamp, label) in [("tag", "tag"), ("lrc", "lrc"), ("online:lrclib", "online"), ("online:usdb", "online"), ("asr", "asr"), ("none", "none")] {
            assert_eq!(crate::songlist::lyrics_source_label(stamp), label);
        }
    }

    #[test]
    fn mono_source_is_read_from_the_separation_stamp() {
        let rec = |v: &str| serde_json::from_str::<Value>(v).unwrap();
        assert!(is_mono_source(&rec(r#"{"stages":{"separate":{"method":"spleeter-2stems-onnx","mono_source":true}}}"#)));
        assert!(!is_mono_source(&rec(r#"{"stages":{"separate":{"method":"spleeter-2stems-onnx"}}}"#)));
        assert!(!is_mono_source(&rec(r#"{}"#)));
    }

    #[test]
    fn a_finished_job_is_stored_and_found_again() {
        let d = tmp("ok");
        let audio = d.join("tune.wav");
        tone(&audio);
        let store = d.join("store");
        assert_eq!(view(lookup(&store, &audio).as_ref()).state, State::NotPrepared);
        let mut job = Job::start(audio.clone(), store.clone(), Some(fake_worker(&d, GOOD)), machine(None), TIMEOUT_FLOOR).unwrap();
        assert_eq!(job.view().state, State::Preparing);
        wait(&mut job);
        assert_eq!(job.view().state, State::PlayableReduced);
        assert_eq!(job.view().flags, ["lyrics-free", SCORING_CONTOUR]);
        let found = lookup(&store, &audio).expect("stored");
        assert_eq!(Some(&found), job.prepared.as_ref());
        assert_eq!(view(Some(&found)).state, State::PlayableReduced);
        // only the result is left in the store
        let names: Vec<String> = std::fs::read_dir(&store).unwrap().map(|e| e.unwrap().file_name().into_string().unwrap()).collect();
        assert_eq!(names, [key(&audio).unwrap()]);
        // a changed file is a new song
        std::thread::sleep(Duration::from_millis(20));
        tone(&audio);
        std::fs::write(&audio, [std::fs::read(&audio).unwrap(), vec![0, 0]].concat()).unwrap();
        assert!(lookup(&store, &audio).is_none());
        std::fs::remove_dir_all(&d).unwrap();
    }

    /// A worker whose chart beside the file fitted (`usn_prep.chartfit`): the chart is the song, no
    /// contour is written.
    const CHART: &str = r#"while [ $# -gt 0 ]; do case "$1" in --out) out="$2"; shift;; esac; shift; done
echo '{"event":"progress","stage":"pitch","progress":0.0}'
mkdir -p "$out"; printf '#TITLE:t\n#ARTIST:a\n#AUDIO:x.wav\n#BPM:300\n#GAP:0\n#PROVIDEDBY:https://usdb.animux.de/\n: 0 4 0 la \nE\n' > "$out/song.txt"
echo '{"pipeline":"usn-prep/8-contour","chart":{"file":"c.txt","accepted":true},"duration_s":0.5,"note_coverage":[[0,4]],"flags":[],"reason":null}' > "$out/prep.json"
echo '{"event":"done","flags":[],"reason":null}'"#;

    #[test]
    fn a_hand_made_chart_is_a_classic_song_without_contour() {
        let d = tmp("chart");
        let audio = d.join("tune.wav");
        tone(&audio);
        let store = d.join("store");
        let mut job = Job::start(audio.clone(), store.clone(), Some(fake_worker(&d, CHART)), machine(None), TIMEOUT_FLOOR).unwrap();
        wait(&mut job);
        // full note scoring: no contour flag, the song is playable
        assert_eq!((job.view().state, job.view().flags.clone()), (State::Playable, Vec::<String>::new()));
        let found = lookup(&store, &audio).expect("stored");
        assert!(found.hand_made && found.contour.is_none(), "{found:?}");
        assert_eq!(stored_contour(&found.txt), None);
        assert_eq!(view(Some(&found)).state, State::Playable);
        // a stored result of the generating worker without its contour is still damage
        let rec = store.join(key(&audio).unwrap()).join("prep.json");
        std::fs::write(&rec, std::fs::read_to_string(&rec).unwrap().replace(r#""chart":{"file":"c.txt","accepted":true},"#, "")).unwrap();
        assert_eq!(inspect(&store, &audio), (None, true));
        std::fs::remove_dir_all(&d).unwrap();
    }

    #[test]
    fn failures_end_in_a_catalogued_reason_and_leave_no_job_directory() {
        let d = tmp("fail");
        let audio = d.join("tune.wav");
        tone(&audio);
        let store = d.join("store");
        let cases = [
            (Some(fake_worker(&d, r#"echo '{"event":"failed","reason":"STAGE_CRASH"}'; exit 1"#)), CRASH),
            (Some(fake_worker(&d, "exit 0")), CRASH),
            (None, UNAVAILABLE),
            (Some(vec!["/nonexistent/usn-prep".into()]), UNAVAILABLE),
        ];
        for (cmd, reason) in cases {
            let mut job = Job::start(audio.clone(), store.clone(), cmd, machine(None), TIMEOUT_FLOOR).unwrap();
            wait(&mut job);
            assert_eq!((job.view().state, job.view().reason.as_deref()), (State::Failed, Some(reason)));
            assert_eq!(job.view().offers, ["CLASSIC", "RETRY"]);
            // retry is a new attempt from the failed state
            let again = Job::start(audio.clone(), store.clone(), None, job.machine().clone(), TIMEOUT_FLOOR);
            assert!(again.is_some());
        }
        let bad = d.join("bad.mp3");
        std::fs::write(&bad, b"not audio").unwrap();
        let mut job = Job::start(bad, store.clone(), Some(fake_worker(&d, GOOD)), machine(None), TIMEOUT_FLOOR).unwrap();
        wait(&mut job);
        assert_eq!(job.view().reason.as_deref(), Some(UNDECODABLE));
        std::thread::sleep(Duration::from_millis(50));
        assert_eq!(std::fs::read_dir(&store).map(|r| r.count()).unwrap_or(0), 0);
        std::fs::remove_dir_all(&d).unwrap();
    }

    #[test]
    fn a_restart_during_the_cancelled_decode_ends_playable() {
        let d = tmp("restart");
        let audio = d.join("tune.wav");
        // long and resampled, so the first decode is still running at the restart
        let samples: Vec<i16> = (0..48_000 * 240).map(|i| ((i as f64 * 0.06).sin() * 8000.0) as i16).collect();
        std::fs::write(&audio, wav::encode(48_000, 1, &samples)).unwrap();
        let store = d.join("store");
        let worker = fake_worker(&d, &GOOD.replace("\"duration_s\":0.5", "\"duration_s\":240.0"));
        let start = |m| Job::start(audio.clone(), store.clone(), Some(worker.clone()), m, TIMEOUT_FLOOR).unwrap();
        let mut first = start(machine(None));
        let t = Instant::now();
        while first.progress().is_none_or(|(s, _)| s != DECODE_STAGE) {
            first.poll();
            assert!(t.elapsed() < Duration::from_secs(20));
            std::thread::sleep(Duration::from_millis(1));
        }
        // the lead by which the cancelled decode returns before the new one
        std::thread::sleep(Duration::from_millis(50));
        let mut second = start(first.cancel().unwrap());
        wait(&mut second);
        assert_eq!((second.view().state, second.view().reason.as_deref()), (State::PlayableReduced, Some("MISSING_LYRICS")));
        assert!(lookup(&store, &audio).is_some());
        let t = Instant::now();
        while std::fs::read_dir(&store).unwrap().count() > 1 {
            assert!(t.elapsed() < Duration::from_secs(20), "job directory left behind");
            std::thread::sleep(Duration::from_millis(10));
        }
        std::fs::remove_dir_all(&d).unwrap();
    }

    /// VM-12 RDY-29, RDY-30: a hung worker times out; a killed one counts as out of memory.
    #[test]
    fn a_hung_worker_times_out_and_a_killed_one_is_out_of_memory() {
        let d = tmp("hang");
        let audio = d.join("tune.wav");
        tone(&audio);
        let store = d.join("store");
        for (body, floor, reason) in [
            // half a second of audio gives a 7.5 s budget
            ("exec sleep 60", Duration::from_millis(100), TIMEOUT),
            ("kill -9 $$", TIMEOUT_FLOOR, OOM),
            (r#"echo '{"event":"failed","reason":"WORKER_OOM"}'; exit 1"#, TIMEOUT_FLOOR, OOM),
        ] {
            let mut job = Job::start(audio.clone(), store.clone(), Some(fake_worker(&d, body)), machine(None), floor).unwrap();
            wait(&mut job);
            assert_eq!((job.view().state, job.view().reason.as_deref()), (State::Failed, Some(reason)));
            assert_eq!(job.view().offers, ["CLASSIC", "RETRY"]);
        }
        std::fs::remove_dir_all(&d).unwrap();
    }

    #[test]
    fn cancel_ends_the_worker_and_leaves_nothing() {
        let d = tmp("cancel");
        let audio = d.join("tune.wav");
        tone(&audio);
        let store = d.join("store");
        let slow = fake_worker(&d, r#"echo '{"event":"progress","stage":"separate","progress":0.1}'; exec sleep 30"#);
        let mut job = Job::start(audio.clone(), store.clone(), Some(slow), machine(None), TIMEOUT_FLOOR).unwrap();
        let t = Instant::now();
        while job.progress().is_none_or(|(s, _)| s != "separate") {
            job.poll();
            assert!(t.elapsed() < Duration::from_secs(20));
            std::thread::sleep(Duration::from_millis(5));
        }
        let m = job.cancel().unwrap();
        assert_eq!(m.state(), Some(State::NotPrepared));
        let t = Instant::now();
        while std::fs::read_dir(&store).map(|r| r.count()).unwrap_or(0) > 0 {
            assert!(t.elapsed() < Duration::from_secs(5), "job directory left behind");
            std::thread::sleep(Duration::from_millis(10));
        }
        assert!(lookup(&store, &audio).is_none());
        std::fs::remove_dir_all(&d).unwrap();
    }
}
