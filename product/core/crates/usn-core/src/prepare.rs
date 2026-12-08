// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Song preparation (ADR-0032, DR-IF03): an audio file without a `.txt` becomes a playable song.
//!
//! One job at a time runs on a worker thread: decode with the product decoder (same start
//! alignment as playback) to a 44.1 kHz WAV in a job directory, run the separate `usn-prep`
//! worker process on it, read its `usn.prep-event/0` lines and move the result atomically into
//! the store `<store>/<key>/` (`song.txt`, `prep.json`). The song folder is never written. The
//! readiness machine of the song fences every event with its ticket; cancel ends the process and
//! removes the job directory. Holds no user-facing text: reasons are catalogue ids (DR-IF15).

use crate::decode;
use crate::wav;
use serde_json::Value;
use std::io::{BufRead, BufReader};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::mpsc::{channel, Receiver, Sender};
use std::sync::{Arc, Mutex};
use usn_readiness::{Artefacts, Readiness, Ticket, View};

/// Pipeline version of the worker (`usn_prep.PIPELINE`); a stored result of another version is
/// not used (RDY-23).
pub const PIPELINE: &str = "usn-prep/1-thin";
/// Sample rate of the job WAV (the separation model's rate).
pub const RATE: u32 = 44_100;
/// Catalogue id: no worker command is installed.
pub const UNAVAILABLE: &str = "PREP_UNAVAILABLE";
/// Catalogue id: the worker ended without a verdict, or its result could not be stored.
pub const CRASH: &str = "STAGE_CRASH";
/// Catalogue id: the audio file cannot be decoded.
pub const UNDECODABLE: &str = "INPUT_INVALID";
/// Stage reported before the worker runs.
pub const DECODE_STAGE: &str = "decode";
/// Share of the overall progress taken by decoding.
const DECODE_SHARE: f64 = 0.05;

/// A stored preparation result.
#[derive(Debug, Clone, PartialEq)]
pub struct Prepared {
    pub txt: PathBuf,
    pub flags: Vec<String>,
    pub reason: Option<String>,
    pub duration_s: f64,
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
    let flags = rec["flags"].as_array()?.iter().filter_map(|f| f.as_str().map(String::from)).collect();
    let reason = rec["reason"].as_str().map(String::from);
    Some((Artefacts { duration_s, covered_s: duration_s, accompaniment_decodable: true, flags, reason }, duration_s))
}

/// The stored result for `audio`, if one of this pipeline version exists.
pub fn lookup(store: &Path, audio: &Path) -> Option<Prepared> {
    let dir = store.join(key(audio)?);
    let rec: Value = serde_json::from_slice(&std::fs::read(dir.join("prep.json")).ok()?).ok()?;
    if rec["pipeline"].as_str() != Some(PIPELINE) {
        return None;
    }
    let txt = dir.join("song.txt");
    let (a, duration_s) = artefacts(&rec)?;
    txt.is_file().then_some(Prepared { txt, flags: a.flags, reason: a.reason, duration_s })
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
    Progress { stage: String, progress: f64 },
    Done { art: Artefacts, prepared: Prepared },
    Failed(String),
}

/// The running preparation of one song.
pub struct Job {
    /// Library path of the song (relative to the root).
    pub path: String,
    machine: Readiness,
    ticket: Ticket,
    rx: Receiver<Msg>,
    child: Arc<Mutex<Option<Child>>>,
    cancelled: Arc<AtomicBool>,
    /// The stored result once the job succeeded.
    pub prepared: Option<Prepared>,
}

impl std::fmt::Debug for Job {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("Job").field("path", &self.path).field("view", &self.machine.view()).finish()
    }
}

impl Job {
    /// Start preparing `audio` (library path `path`) with the worker command `cmd`; `machine` is
    /// the song's readiness (not-prepared, failed or a stored result). `None`: the machine refused
    /// the request (already preparing).
    pub fn start(path: &str, audio: PathBuf, store: PathBuf, cmd: Option<Vec<String>>, mut machine: Readiness) -> Option<Job> {
        let ticket = machine.request(false).ok()??;
        let (tx, rx) = channel();
        let child = Arc::new(Mutex::new(None));
        let cancelled = Arc::new(AtomicBool::new(false));
        let (c, k) = (child.clone(), cancelled.clone());
        std::thread::spawn(move || {
            let msg = match cmd.filter(|c| !c.is_empty()) {
                None => Msg::Failed(UNAVAILABLE.into()),
                Some(cmd) => run(&audio, &store, &cmd, &tx, &c, &k),
            };
            let _ = tx.send(msg);
        });
        Some(Job { path: path.to_string(), machine, ticket, rx, child, cancelled, prepared: None })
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

    /// Take the worker's messages; true when the view changed.
    pub fn poll(&mut self) -> bool {
        let mut changed = false;
        while let Ok(m) = self.rx.try_recv() {
            changed |= match m {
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
        changed
    }

    /// End the worker process and drop the job directory; the song is `not-prepared` again.
    pub fn cancel(mut self) -> Readiness {
        self.cancelled.store(true, Ordering::SeqCst);
        if let Some(c) = self.child.lock().ok().as_deref_mut().and_then(Option::as_mut) {
            let _ = c.kill();
        }
        self.machine.cancel();
        std::mem::replace(&mut self.machine, Readiness::new(PIPELINE))
    }
}

impl Drop for Job {
    fn drop(&mut self) {
        self.cancelled.store(true, Ordering::SeqCst);
        if let Some(c) = self.child.lock().ok().as_deref_mut().and_then(Option::as_mut) {
            let _ = c.kill();
        }
    }
}

/// Removes the job directory however the job ends.
struct JobDir(PathBuf);

impl Drop for JobDir {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

/// Decode `audio` to a 16-bit WAV of at most two channels at [`RATE`].
fn write_wav(audio: &Path, out: &Path) -> Result<f64, &'static str> {
    let pcm = decode::load(audio, RATE)?;
    let ch = pcm.channels.max(1);
    let keep = ch.min(2);
    let frames = pcm.samples.len() / ch;
    let mut samples = Vec::with_capacity(frames * keep);
    for f in pcm.samples.chunks_exact(ch) {
        for s in &f[..keep] {
            samples.push((s.clamp(-1.0, 1.0) * 32767.0).round() as i16);
        }
    }
    std::fs::write(out, wav::encode(RATE, keep as u16, &samples)).map_err(|_| CRASH)?;
    Ok(frames as f64 / f64::from(RATE))
}

fn run(audio: &Path, store: &Path, cmd: &[String], tx: &Sender<Msg>, child: &Mutex<Option<Child>>, cancelled: &AtomicBool) -> Msg {
    let Some(key) = key(audio) else { return Msg::Failed(UNDECODABLE.into()) };
    // unique per attempt: a cancelled attempt may still be decoding, and removes its own directory
    static ATTEMPT: AtomicU64 = AtomicU64::new(0);
    let attempt = ATTEMPT.fetch_add(1, Ordering::Relaxed);
    let job = JobDir(store.join(format!(".job-{key}-{}-{attempt}", std::process::id())));
    let _ = std::fs::remove_dir_all(&job.0);
    if std::fs::create_dir_all(&job.0).is_err() {
        return Msg::Failed(CRASH.into());
    }
    let _ = tx.send(Msg::Progress { stage: DECODE_STAGE.into(), progress: 0.0 });
    let input = job.0.join("in.wav");
    if let Err(code) = write_wav(audio, &input) {
        return Msg::Failed(if code == CRASH { CRASH } else { UNDECODABLE }.into());
    }
    if cancelled.load(Ordering::SeqCst) {
        return Msg::Failed(CRASH.into());
    }
    let out = job.0.join("out");
    let log = std::fs::File::create(job.0.join("worker.log")).ok();
    let mut command = Command::new(&cmd[0]);
    command
        .args(&cmd[1..])
        .arg("--wav")
        .arg(&input)
        .arg("--source")
        .arg(audio)
        .arg("--out")
        .arg(&out)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(log.map_or_else(Stdio::null, Stdio::from));
    let mut spawned = match crate::platform::spawn_background(&mut command) {
        Ok(c) => c,
        Err(_) => return Msg::Failed(UNAVAILABLE.into()),
    };
    let stdout = spawned.stdout.take();
    if let Ok(mut slot) = child.lock() {
        *slot = Some(spawned);
    }
    // a cancel between spawn and the store above found no child to end
    if cancelled.load(Ordering::SeqCst) {
        if let Some(c) = child.lock().ok().as_deref_mut().and_then(Option::as_mut) {
            let _ = c.kill();
        }
    }
    let mut verdict: Option<Value> = None;
    for line in stdout.map(|s| BufReader::new(s).lines()).into_iter().flatten().map_while(Result::ok) {
        let Ok(ev) = serde_json::from_str::<Value>(&line) else { continue };
        match ev["event"].as_str() {
            Some("progress") => {
                let p = ev["progress"].as_f64().unwrap_or(0.0).clamp(0.0, 1.0);
                let stage = ev["stage"].as_str().unwrap_or_default().to_string();
                let _ = tx.send(Msg::Progress { stage, progress: DECODE_SHARE + (1.0 - DECODE_SHARE) * p });
            }
            Some("done" | "failed") => verdict = Some(ev),
            _ => {}
        }
    }
    let status = child.lock().ok().and_then(|mut c| c.take()).and_then(|mut c| c.wait().ok());
    if cancelled.load(Ordering::SeqCst) {
        return Msg::Failed(CRASH.into());
    }
    let Some(ev) = verdict else { return Msg::Failed(CRASH.into()) };
    if ev["event"] == "failed" || !status.is_some_and(|s| s.success()) {
        let reason = ev["reason"].as_str().filter(|r| *r == UNDECODABLE).unwrap_or(CRASH);
        return Msg::Failed(reason.into());
    }
    publish(store, &key, &out)
}

/// Move the worker's output into the store (rename within one file system: atomic per song).
fn publish(store: &Path, key: &str, out: &Path) -> Msg {
    let read = || -> Option<(Artefacts, f64)> {
        let rec: Value = serde_json::from_slice(&std::fs::read(out.join("prep.json")).ok()?).ok()?;
        (rec["pipeline"].as_str() == Some(PIPELINE) && out.join("song.txt").is_file()).then_some(())?;
        artefacts(&rec)
    };
    let Some((art, duration_s)) = read() else { return Msg::Failed(CRASH.into()) };
    let dest = store.join(key);
    let _ = std::fs::remove_dir_all(&dest);
    if std::fs::rename(out, &dest).is_err() {
        return Msg::Failed(CRASH.into());
    }
    let prepared = Prepared { txt: dest.join("song.txt"), flags: art.flags.clone(), reason: art.reason.clone(), duration_s };
    Msg::Done { art, prepared }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::{Duration, Instant};
    use usn_readiness::State;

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

    /// A stand-in worker: a shell script that writes what the real one writes.
    fn fake_worker(dir: &Path, body: &str) -> Vec<String> {
        let script = dir.join("worker.sh");
        std::fs::write(&script, format!("#!/bin/sh\n{body}\n")).unwrap();
        vec!["sh".into(), script.to_string_lossy().into_owned()]
    }

    const GOOD: &str = r#"while [ $# -gt 0 ]; do case "$1" in --out) out="$2"; shift;; esac; shift; done
echo '{"event":"progress","stage":"separate","progress":0.0}'
mkdir -p "$out"; printf '#TITLE:t\n#ARTIST:a\n#AUDIO:x.wav\n#BPM:300\n#GAP:0\n: 0 4 0 la \nE\n' > "$out/song.txt"
echo '{"pipeline":"usn-prep/1-thin","duration_s":0.5,"flags":["lyrics-free"],"reason":"MISSING_LYRICS"}' > "$out/prep.json"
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
    fn a_finished_job_is_stored_and_found_again() {
        let d = tmp("ok");
        let audio = d.join("tune.wav");
        tone(&audio);
        let store = d.join("store");
        assert_eq!(view(lookup(&store, &audio).as_ref()).state, State::NotPrepared);
        let mut job = Job::start("tune.wav", audio.clone(), store.clone(), Some(fake_worker(&d, GOOD)), machine(None)).unwrap();
        assert_eq!(job.view().state, State::Preparing);
        wait(&mut job);
        assert_eq!(job.view().state, State::PlayableReduced);
        assert_eq!(job.view().flags, ["lyrics-free"]);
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
            let mut job = Job::start("tune.wav", audio.clone(), store.clone(), cmd, machine(None)).unwrap();
            wait(&mut job);
            assert_eq!((job.view().state, job.view().reason.as_deref()), (State::Failed, Some(reason)));
            assert_eq!(job.view().offers, ["CLASSIC", "RETRY"]);
            // retry is a new attempt from the failed state
            let again = Job::start("tune.wav", audio.clone(), store.clone(), None, job.machine().clone());
            assert!(again.is_some());
        }
        let bad = d.join("bad.mp3");
        std::fs::write(&bad, b"not audio").unwrap();
        let mut job = Job::start("bad.mp3", bad, store.clone(), Some(fake_worker(&d, GOOD)), machine(None)).unwrap();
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
        let worker = fake_worker(&d, GOOD);
        let start = |m| Job::start("tune.wav", audio.clone(), store.clone(), Some(worker.clone()), m).unwrap();
        let mut first = start(machine(None));
        let t = Instant::now();
        while first.progress().is_none_or(|(s, _)| s != DECODE_STAGE) {
            first.poll();
            assert!(t.elapsed() < Duration::from_secs(20));
            std::thread::sleep(Duration::from_millis(1));
        }
        // the lead by which the cancelled decode returns before the new one
        std::thread::sleep(Duration::from_millis(50));
        let mut second = start(first.cancel());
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

    #[test]
    fn cancel_ends_the_worker_and_leaves_nothing() {
        let d = tmp("cancel");
        let audio = d.join("tune.wav");
        tone(&audio);
        let store = d.join("store");
        let slow = fake_worker(&d, r#"echo '{"event":"progress","stage":"separate","progress":0.1}'; exec sleep 30"#);
        let mut job = Job::start("tune.wav", audio.clone(), store.clone(), Some(slow), machine(None)).unwrap();
        let t = Instant::now();
        while job.progress().is_none_or(|(s, _)| s != "separate") {
            job.poll();
            assert!(t.elapsed() < Duration::from_secs(20));
            std::thread::sleep(Duration::from_millis(5));
        }
        let m = job.cancel();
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
