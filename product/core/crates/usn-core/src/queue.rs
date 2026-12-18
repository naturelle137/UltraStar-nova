// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Background preparation queue (DR-AD11 MD2, RDY-18, RDY-24): requested songs wait as `queued`
//! and are claimed one at a time, in request order, whatever the game is doing.
//!
//! Queue order, the running attempt and failed verdicts persist in `<store>/queue.json`, written
//! atomically at every state change; a restart repeats an interrupted attempt from the beginning.
//! One process owns the file (a lock beside it); a second instance keeps its queue in memory.
//! Scenarios follow the reference `usn.prepqueue` (KPI-07, VM-12); it has an on-demand priority
//! that the product does not need, since an idle queue starts a request at once.

use crate::prepare::{self, Job, Prepared, PIPELINE};
use serde_json::{json, Value};
use std::collections::BTreeMap;
use std::fs::File;
use std::path::{Path, PathBuf};
use std::time::Duration;
use usn_readiness::{Readiness, State, View};

/// Catalogue id: the game ended during the attempt and it cannot be repeated.
pub const INTERRUPTED: &str = "INTERRUPTED";
const SCHEMA: &str = "usn.prepqueue-store/0";
const FILE: &str = "queue.json";

#[derive(Debug, Default)]
pub struct Queue {
    store: Option<PathBuf>,
    cmd: Option<Vec<String>>,
    job: Option<Job>,
    /// Waiting songs in run order; a restarted attempt is already `preparing`.
    waiting: Vec<(PathBuf, Readiness)>,
    failed: BTreeMap<PathBuf, (Readiness, Option<String>)>,
    /// Held: this process reads and writes `queue.json`.
    lock: Option<File>,
    /// The lock was asked for; it is asked once.
    asked: bool,
    floor: Option<Duration>,
    /// `library.online_lyrics` (#612): the worker may look the lyrics up at LRCLIB.
    online_lyrics: bool,
}

/// Take the lock, waiting a moment: a child forked by another thread holds a copy of the
/// descriptor until it execs, and a game just quit may still be ending.
fn locked(f: &File) -> bool {
    (0..50).any(|i| {
        if i > 0 {
            std::thread::sleep(Duration::from_millis(10));
        }
        f.try_lock().is_ok()
    })
}

/// A job that ended; `prepared` is its stored result, `None` after a failure.
pub struct Finished {
    pub audio: PathBuf,
    pub prepared: Option<Prepared>,
}

impl Queue {
    /// The queue of `store`, with what an earlier run left in it. Nothing runs before the first
    /// [`Queue::poll`], and nothing is created before the first [`Queue::add`].
    pub fn open(store: PathBuf, cmd: Option<Vec<String>>) -> Queue {
        let exists = store.is_dir();
        let mut q = Queue { store: Some(store), cmd, ..Queue::default() };
        if exists {
            q.own();
        }
        q
    }

    /// Become the owner of the stored queue, unless another instance is.
    fn own(&mut self) {
        let Some(store) = self.store.as_ref().filter(|_| !self.asked) else { return };
        self.asked = true;
        self.lock = std::fs::create_dir_all(store)
            .and_then(|()| File::options().create(true).append(true).open(store.join("queue.lock")))
            .ok()
            .filter(locked);
        if self.lock.is_some() {
            self.restore();
        }
    }

    fn restore(&mut self) {
        let Some(store) = self.store.clone() else { return };
        prepare::sweep(&store);
        let Some(file) = std::fs::read(store.join(FILE)).ok().and_then(|b| serde_json::from_slice::<Value>(&b).ok()) else { return };
        if file["schema"] != SCHEMA {
            return;
        }
        for song in file["songs"].as_array().into_iter().flatten() {
            let (Some(audio), Some(state), Some(pipeline)) =
                (song["audio"].as_str().map(PathBuf::from), song["state"].as_str(), song["pipeline"].as_str())
            else {
                continue;
            };
            // published before the run ended: done, never prepared twice
            if prepare::lookup(&store, &audio).is_some() {
                continue;
            }
            let key = prepare::key(&audio);
            let same = key.as_deref() == song["key"].as_str();
            let mut m = Readiness::new(pipeline);
            m.discover_audio();
            if state == State::Failed.as_str() {
                // a changed file or pipeline makes the song not-prepared again (RDY-22, RDY-23)
                if same && pipeline == PIPELINE {
                    if let Ok(Some(t)) = m.request(false) {
                        m.fail(t, song["reason"].as_str().unwrap_or(prepare::CRASH), Some(&[]));
                        self.failed.insert(audio, (m, key.clone()));
                    }
                }
                continue;
            }
            if m.request(true).is_err() {
                continue;
            }
            let interrupted = state == State::Preparing.as_str();
            if interrupted {
                m.claim();
            }
            if key.is_none() {
                // the file is gone: the restart cannot proceed (RDY-21)
                m.restart(false, PIPELINE);
                self.failed.insert(audio, (m, key.clone()));
                continue;
            }
            if !same {
                m.invalidate_source();
            } else if interrupted || pipeline != PIPELINE {
                m.restart(self.cmd.is_some(), PIPELINE);
            }
            // invalidated: the request stands, for the new file or pipeline
            if m.state() == Some(State::NotPrepared) && m.request(true).is_err() {
                continue;
            }
            match m.state() {
                Some(State::Queued | State::Preparing) => self.waiting.push((audio, m)),
                _ => drop(self.failed.insert(audio, (m, key.clone()))),
            }
        }
        self.save();
    }

    /// Write the state; a failed write keeps the queue running (it only loses the restart).
    fn save(&self) {
        let Some(store) = self.store.as_ref().filter(|_| self.lock.is_some()) else { return };
        let entry = |audio: &Path, m: &Readiness, key: Option<String>| {
            json!({"audio": audio, "key": key, "pipeline": m.pipeline(),
                   "state": m.state().map(State::as_str), "reason": m.view().and_then(|v| v.reason.as_deref())})
        };
        let songs: Vec<Value> = self
            .job
            .iter()
            .map(|j| entry(&j.audio, j.machine(), j.key.clone()))
            .chain(self.waiting.iter().map(|(a, m)| entry(a, m, prepare::key(a))))
            .chain(self.failed.iter().filter(|(_, (m, _))| m.state() == Some(State::Failed)).map(|(a, (m, key))| entry(a, m, key.clone())))
            .collect();
        let tmp = store.join(".queue.json.tmp");
        let text = json!({"schema": SCHEMA, "songs": songs}).to_string();
        if std::fs::write(&tmp, text).is_ok() {
            let _ = std::fs::rename(&tmp, store.join(FILE));
        }
    }

    /// The worker command (with its model folder); none: nothing can be prepared.
    pub fn cmd(&self) -> Option<&[String]> {
        self.cmd.as_deref().filter(|c| !c.is_empty())
    }

    /// Opt-in (#612): the next worker is started with `--online-lyrics`.
    pub fn set_online_lyrics(&mut self, on: bool) {
        self.online_lyrics = on;
    }

    /// Give the worker the next song when it is free.
    fn claim(&mut self) -> bool {
        let Some(store) = self.store.clone() else { return false };
        if self.job.is_some() || self.waiting.is_empty() || prepare::queue_held() {
            return false;
        }
        let (audio, m) = self.waiting.remove(0);
        let floor = self.floor.unwrap_or(prepare::TIMEOUT_FLOOR);
        let mut cmd = self.cmd.clone();
        if let Some(c) = cmd.as_mut().filter(|_| self.online_lyrics) {
            c.push("--online-lyrics".to_string());
        }
        self.job = Job::start(audio, store, cmd, m, floor);
        true
    }

    /// Queue `audio`; it starts at once when the worker is free. `Err` carries the command error
    /// code.
    pub fn add(&mut self, audio: &Path) -> Result<(), &'static str> {
        if self.store.is_none() {
            return Err("no-store");
        }
        self.own();
        if self.active(audio) {
            return Err("song-preparing");
        }
        let mut m = self.failed.remove(audio).map(|(m, _)| m).unwrap_or_else(|| prepare::machine(None));
        if m.request(true).is_err() {
            return Err("song-preparing");
        }
        self.waiting.push((audio.to_path_buf(), m));
        self.claim();
        self.save();
        Ok(())
    }

    fn active(&self, audio: &Path) -> bool {
        self.job.as_ref().is_some_and(|j| j.audio == audio) || self.waiting.iter().any(|(a, _)| a == audio)
    }

    /// Take a queued or running song out of the queue (RDY-22); false when it is in neither.
    pub fn cancel(&mut self, audio: &Path) -> bool {
        if let Some(i) = self.waiting.iter().position(|(a, _)| a == audio) {
            let (a, mut m) = self.waiting.remove(i);
            m.cancel();
            self.keep_cancelled(a, m);
        } else if self.job.as_ref().is_some_and(|j| j.audio == audio) {
            match self.job.take().map(Job::cancel) {
                Some(Err(done)) => {
                    self.job = Some(*done);
                    return false;
                }
                Some(Ok(m)) => self.keep_cancelled(audio.to_path_buf(), m),
                None => {}
            }
            self.claim();
        } else {
            return false;
        }
        self.save();
        true
    }

    /// RDY-22, RDY-33: the cancelled machine (`CANCELLED`, offers) stays the song's readiness until
    /// the next request. It is not persisted: a restart does not bring the song back.
    fn keep_cancelled(&mut self, audio: PathBuf, m: Readiness) {
        let key = prepare::key(&audio);
        self.failed.insert(audio, (m, key));
    }

    /// Per-frame poll: take the worker's progress, start the next song; the job that ended.
    pub fn poll(&mut self) -> Option<Finished> {
        if let Some(j) = self.job.as_mut() {
            j.poll();
        }
        if !self.job.as_ref().is_some_and(Job::finished) {
            if self.claim() {
                self.save();
            }
            return None;
        }
        let job = self.job.take()?;
        let finished = Finished { audio: job.audio.clone(), prepared: job.prepared.clone() };
        if finished.prepared.is_none() {
            self.failed.insert(job.audio.clone(), (job.machine().clone(), job.key.clone()));
        }
        self.claim();
        self.save();
        Some(finished)
    }

    /// Readiness of a song the queue knows: running, waiting or failed.
    pub fn view(&self, audio: &Path) -> Option<View> {
        let m = match self.job.as_ref().filter(|j| j.audio == audio) {
            Some(j) => j.machine(),
            None => self.waiting.iter().find(|(a, _)| a == audio).map(|(_, m)| m).or_else(|| self.failed.get(audio).filter(|(_, key)| *key == prepare::key(audio)).map(|(m, _)| m))?,
        };
        m.view().cloned()
    }

    /// The running and the waiting songs.
    pub fn songs(&self) -> impl Iterator<Item = &Path> {
        self.job.iter().map(|j| j.audio.as_path()).chain(self.waiting.iter().map(|(a, _)| a.as_path()))
    }

    /// The running job.
    pub fn running(&self) -> Option<&Job> {
        self.job.as_ref()
    }

    /// Number of songs waiting behind the running one.
    pub fn waiting(&self) -> usize {
        self.waiting.len()
    }

    /// 1-based place of a waiting song.
    pub fn position(&self, audio: &Path) -> Option<usize> {
        self.waiting.iter().position(|(a, _)| a == audio).map(|i| i + 1)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::wav;
    use std::time::Instant;

    /// A directory with songs `a`..`d`, a stub worker and its switches: `hold` makes the worker
    /// wait, `runs` records the songs it prepared.
    struct Env(PathBuf);

    impl Env {
        fn new(name: &str) -> Env {
            let d = std::env::temp_dir().join(format!("usn-queue-{}-{name}", std::process::id()));
            let _ = std::fs::remove_dir_all(&d);
            std::fs::create_dir_all(&d).unwrap();
            for n in ["a", "b", "c", "d"] {
                let tone: Vec<i16> = (0..4410).map(|i| ((i as f64 * 0.06).sin() * 8000.0) as i16).collect();
                std::fs::write(d.join(n), wav::encode(prepare::RATE, 1, &tone)).unwrap();
            }
            let body = format!(
                r#"#!/bin/sh
while [ $# -gt 0 ]; do case "$1" in --out) out="$2"; shift;; --source) src="$2"; shift;; --online-lyrics) on=1;; esac; shift; done
[ -n "$on" ] && echo "$src" >> '{dir}/online'
echo '{{"event":"progress","stage":"separate","progress":0.1}}'
while [ -e '{dir}/hold' ]; do sleep 0.02; done
case "$src" in *crash) exit 1;; esac
basename "$src" >> '{dir}/runs'
mkdir -p "$out"; printf '#TITLE:t\n#ARTIST:a\n#AUDIO:x.wav\n#BPM:300\n#GAP:0\n: 0 2 0 la \nE\n' > "$out/song.txt"
echo '{{"schema":"usn.contour-ref/0","frames":[]}}' > "$out/contour.json"
echo '{{"pipeline":"{PIPELINE}","contour":{{"file":"contour.json"}},"duration_s":0.1,"note_coverage":[[0,2]],"flags":[],"reason":null}}' > "$out/prep.json"
echo '{{"event":"done","flags":[],"reason":null}}'
"#,
                dir = d.display()
            );
            std::fs::write(d.join("worker.sh"), body).unwrap();
            Env(d)
        }

        fn audio(&self, n: &str) -> PathBuf {
            self.0.join(n)
        }

        fn store(&self) -> PathBuf {
            self.0.join("store")
        }

        fn open(&self) -> Queue {
            let cmd = vec!["sh".to_string(), self.0.join("worker.sh").display().to_string()];
            Queue::open(self.store(), Some(cmd))
        }

        fn hold(&self, on: bool) {
            if on {
                std::fs::write(self.0.join("hold"), "").unwrap();
            } else {
                let _ = std::fs::remove_file(self.0.join("hold"));
            }
        }

        fn runs(&self) -> Vec<String> {
            std::fs::read_to_string(self.0.join("runs")).unwrap_or_default().lines().map(String::from).collect()
        }

        /// The persisted `(song, state, reason)` rows.
        fn saved(&self) -> Vec<(String, String, Option<String>)> {
            let v: Value = serde_json::from_slice(&std::fs::read(self.store().join(FILE)).unwrap()).unwrap();
            v["songs"]
                .as_array()
                .unwrap()
                .iter()
                .map(|s| {
                    let name = Path::new(s["audio"].as_str().unwrap()).file_name().unwrap().to_str().unwrap();
                    (name.into(), s["state"].as_str().unwrap().into(), s["reason"].as_str().map(String::from))
                })
                .collect()
        }

        /// Edit the persisted entries as an earlier version or a kill would have left them.
        fn rewrite(&self, f: impl Fn(&mut Value)) {
            let path = self.store().join(FILE);
            let mut v: Value = serde_json::from_slice(&std::fs::read(&path).unwrap()).unwrap();
            v["songs"].as_array_mut().unwrap().iter_mut().for_each(f);
            std::fs::write(path, v.to_string()).unwrap();
        }
    }

    impl Drop for Env {
        fn drop(&mut self) {
            let _ = std::fs::remove_dir_all(&self.0);
        }
    }

    fn row(n: &str, state: &str, reason: Option<&str>) -> (String, String, Option<String>) {
        (n.into(), state.into(), reason.map(String::from))
    }

    fn drain(q: &mut Queue) -> Vec<(String, bool)> {
        let (t, mut done) = (Instant::now(), Vec::new());
        while q.running().is_some() || q.waiting() > 0 {
            if let Some(f) = q.poll() {
                done.push((f.audio.file_name().unwrap().to_str().unwrap().to_string(), f.prepared.is_some()));
            }
            assert!(t.elapsed() < Duration::from_secs(20), "queue did not drain");
            std::thread::sleep(Duration::from_millis(5));
        }
        done
    }

    fn state(q: &Queue, env: &Env, n: &str) -> Option<State> {
        q.view(&env.audio(n)).map(|v| v.state)
    }

    #[test]
    fn songs_wait_in_order_and_one_is_worked_at_a_time() {
        let env = Env::new("order");
        env.hold(true);
        let mut q = env.open();
        for n in ["a", "b", "c"] {
            q.add(&env.audio(n)).unwrap();
        }
        assert_eq!(q.add(&env.audio("a")), Err("song-preparing"));
        assert_eq!(q.add(&env.audio("c")), Err("song-preparing"));
        let states: Vec<_> = ["a", "b", "c"].map(|n| state(&q, &env, n).unwrap()).into();
        assert_eq!(states, [State::Preparing, State::Queued, State::Queued]);
        assert_eq!((q.position(&env.audio("c")), q.waiting()), (Some(2), 2));
        assert_eq!(env.saved(), [row("a", "preparing", None), row("b", "queued", None), row("c", "queued", None)]);
        env.hold(false);
        assert_eq!(drain(&mut q), [("a".into(), true), ("b".into(), true), ("c".into(), true)]);
        assert_eq!(env.runs(), ["a", "b", "c"]);
        assert_eq!(env.saved(), []);
    }

    /// RDY-24, RDY-34: the interrupted attempt is repeated first, nothing is lost or done twice.
    #[test]
    fn a_restart_repeats_the_interrupted_song_and_keeps_the_queue() {
        let env = Env::new("restart");
        env.hold(true);
        let mut q = env.open();
        for n in ["a", "b"] {
            q.add(&env.audio(n)).unwrap();
        }
        // a job directory as a kill leaves it
        std::fs::create_dir_all(env.store().join(".job-left-1-0/out")).unwrap();
        for _ in 0..2 {
            drop(q);
            q = env.open();
            assert!(!env.store().join(".job-left-1-0").exists());
            assert_eq!(q.view(&env.audio("a")).unwrap().reason.as_deref(), Some(INTERRUPTED));
            assert_eq!(state(&q, &env, "a"), Some(State::Preparing));
            assert_eq!(state(&q, &env, "b"), Some(State::Queued));
            assert_eq!(env.saved(), [row("a", "preparing", Some(INTERRUPTED)), row("b", "queued", None)]);
            assert!(q.running().is_none(), "nothing runs before the first poll");
            q.poll();
            assert!(q.running().unwrap().machine().history().contains(&INTERRUPTED.to_string()));
        }
        env.hold(false);
        assert_eq!(drain(&mut q), [("a".into(), true), ("b".into(), true)]);
        assert_eq!(env.runs(), ["a", "b"]);
    }

    #[test]
    fn sweep_removes_stale_directories_but_keeps_live_attempts() {
        let env = Env::new("sweep-live");
        env.hold(true);
        let mut q = env.open();
        q.add(&env.audio("a")).unwrap();
        let deadline = Instant::now() + Duration::from_secs(10);
        let live = loop {
            if let Some(path) = std::fs::read_dir(env.store()).unwrap().flatten()
                .map(|e| e.path()).find(|p| p.file_name().unwrap().to_string_lossy().starts_with(".job-")) {
                break path;
            }
            assert!(Instant::now() < deadline);
            std::thread::sleep(Duration::from_millis(5));
        };
        let stale = env.store().join(".job-stale");
        std::fs::create_dir(&stale).unwrap();
        prepare::sweep(&env.store());
        assert!(!stale.exists());
        assert!(live.exists());
        env.hold(false);
        drain(&mut q);
    }

    /// #612: the worker gets `--online-lyrics` only while the setting is on, for the next song on.
    #[test]
    fn the_worker_gets_the_online_lyrics_flag_only_while_it_is_on() {
        let env = Env::new("online");
        let online = || std::fs::read_to_string(env.0.join("online")).unwrap_or_default().lines().map(String::from).collect::<Vec<_>>();
        let mut q = env.open();
        q.add(&env.audio("a")).unwrap();
        drain(&mut q);
        assert!(online().is_empty(), "off by default");
        q.set_online_lyrics(true);
        q.add(&env.audio("b")).unwrap();
        drain(&mut q);
        q.set_online_lyrics(false);
        q.add(&env.audio("c")).unwrap();
        drain(&mut q);
        assert_eq!(online().len(), 1);
        assert!(online()[0].ends_with("/b"));
    }

    /// A kill between publication and the queue write must not prepare the song again.
    #[test]
    fn a_result_published_before_the_kill_is_not_prepared_twice() {
        let env = Env::new("published");
        let mut q = env.open();
        q.add(&env.audio("a")).unwrap();
        let before = std::fs::read(env.store().join(FILE)).unwrap();
        drain(&mut q);
        drop(q);
        std::fs::write(env.store().join(FILE), before).unwrap();
        let mut q = env.open();
        q.poll();
        assert!(q.running().is_none() && state(&q, &env, "a").is_none());
        assert_eq!(env.runs(), ["a"]);
    }

    /// RDY-33: cancel wins, also across a restart.
    #[test]
    fn cancelled_songs_stay_cancelled() {
        let env = Env::new("cancel");
        env.hold(true);
        let mut q = env.open();
        for n in ["a", "b", "c"] {
            q.add(&env.audio(n)).unwrap();
        }
        assert!(q.cancel(&env.audio("b")), "a waiting song");
        assert!(q.cancel(&env.audio("a")), "the running song; the next one starts");
        assert!(!q.cancel(&env.audio("a")) && !q.cancel(&env.audio("d")));
        assert_eq!(state(&q, &env, "c"), Some(State::Preparing));
        // RDY-22, RDY-33: the verdict is CANCELLED with the offers, for a waiting and a running song
        for n in ["a", "b"] {
            let v = q.view(&env.audio(n)).unwrap();
            assert_eq!((v.state, v.reason.as_deref()), (State::NotPrepared, Some("CANCELLED")), "{n}");
            assert_eq!(v.offers, ["CLASSIC", "RETRY"], "{n}");
        }
        drop(q);
        env.hold(false);
        let mut q = env.open();
        assert_eq!(drain(&mut q), [("c".into(), true)]);
        assert_eq!(env.runs(), ["c"]);
        assert!(prepare::lookup(&env.store(), &env.audio("a")).is_none());
    }

    /// A failure never blocks the queue; its verdict survives a restart and can be retried.
    #[test]
    fn a_failed_song_keeps_its_verdict_and_the_queue_goes_on() {
        let env = Env::new("fail");
        std::fs::copy(env.audio("a"), env.audio("crash")).unwrap();
        let mut q = env.open();
        q.add(&env.audio("crash")).unwrap();
        q.add(&env.audio("b")).unwrap();
        assert_eq!(drain(&mut q), [("crash".into(), false), ("b".into(), true)]);
        drop(q);
        let mut q = env.open();
        let v = q.view(&env.audio("crash")).unwrap();
        assert_eq!((v.state, v.reason.as_deref()), (State::Failed, Some(prepare::CRASH)));
        assert_eq!(v.offers, ["CLASSIC", "RETRY"]);
        q.add(&env.audio("crash")).unwrap();
        assert_eq!(state(&q, &env, "crash"), Some(State::Preparing));
        drain(&mut q);
    }

    #[test]
    fn replacement_after_failure_does_not_inherit_the_verdict() {
        let env = Env::new("replace-failed");
        std::fs::copy(env.audio("a"), env.audio("crash")).unwrap();
        let mut q = env.open();
        q.add(&env.audio("crash")).unwrap();
        drain(&mut q);
        std::fs::write(env.audio("crash"), b"replacement with a different size").unwrap();
        q.add(&env.audio("b")).unwrap(); // another state change saves the queue
        drop(q);
        let q = env.open();
        assert!(q.view(&env.audio("crash")).is_none());
    }

    /// RDY-21: the restart cannot proceed without the file or the worker.
    #[test]
    fn a_restart_that_cannot_proceed_fails_as_interrupted() {
        let env = Env::new("lost");
        env.hold(true);
        let mut q = env.open();
        q.add(&env.audio("a")).unwrap();
        q.add(&env.audio("b")).unwrap();
        drop(q);
        std::fs::remove_file(env.audio("a")).unwrap();
        let q = env.open();
        let v = q.view(&env.audio("a")).unwrap();
        assert_eq!((v.state, v.reason.as_deref()), (State::Failed, Some(INTERRUPTED)));
        assert_eq!(state(&q, &env, "b"), Some(State::Queued));
        drop(q);
        env.rewrite(|s| s["state"] = if s["state"] == "queued" { json!("preparing") } else { s["state"].clone() });
        let q = Queue::open(env.store(), None);
        assert_eq!(q.view(&env.audio("b")).unwrap().reason.as_deref(), Some(INTERRUPTED));
        assert_eq!(state(&q, &env, "b"), Some(State::Failed));
    }

    /// RDY-22, RDY-23, RDY-37: a new pipeline version or a changed file queues the request anew
    /// and drops old failure verdicts.
    #[test]
    fn a_changed_pipeline_or_file_invalidates_but_keeps_the_request() {
        let env = Env::new("stale");
        env.hold(true);
        let mut q = env.open();
        q.add(&env.audio("a")).unwrap();
        q.add(&env.audio("b")).unwrap();
        drop(q);
        env.rewrite(|s| {
            if s["audio"].as_str().unwrap().ends_with('a') {
                s["pipeline"] = json!("usn-prep/0");
            } else {
                s["key"] = json!("0000000000000000");
            }
        });
        let q = env.open();
        // the request stands as a new attempt: the song of the old version is claimed again by the
        // free worker (history `INVALIDATED`), the song with the changed file waits behind it
        for (n, want) in [("a", State::Preparing), ("b", State::Queued)] {
            let v = q.view(&env.audio(n)).unwrap();
            assert_eq!((n, v.state, v.reason), (n, want, None));
        }
        drop(q);
        env.rewrite(|s| {
            s["state"] = json!("failed");
            s["pipeline"] = json!("usn-prep/0");
        });
        let q = env.open();
        assert!(state(&q, &env, "a").is_none() && state(&q, &env, "b").is_none());
    }

    /// The reference `usn.prepqueue` kills at every commit point; here: restart from every state
    /// the file passes through and require the same end result.
    #[test]
    fn a_restart_from_every_persisted_state_ends_with_every_song_prepared() {
        let env = Env::new("commits");
        env.hold(true);
        let mut q = env.open();
        let file = || std::fs::read(env.store().join(FILE)).unwrap();
        let mut snapshots = Vec::new();
        for n in ["a", "b", "c"] {
            q.add(&env.audio(n)).unwrap();
            snapshots.push((file(), snapshots.len() + 1));
        }
        env.hold(false);
        let t = Instant::now();
        while q.running().is_some() {
            if q.poll().is_some() {
                snapshots.push((file(), 3));
            }
            assert!(t.elapsed() < Duration::from_secs(20));
            std::thread::sleep(Duration::from_millis(5));
        }
        drop(q);
        assert_eq!(snapshots.len(), 6);
        for (snapshot, requested) in snapshots {
            for n in ["a", "b", "c"] {
                if let Some(k) = prepare::key(&env.audio(n)) {
                    let _ = std::fs::remove_dir_all(env.store().join(k));
                }
            }
            std::fs::write(env.store().join(FILE), snapshot.clone()).unwrap();
            let listed = serde_json::from_slice::<Value>(&snapshot).unwrap()["songs"].as_array().unwrap().len();
            let mut q = env.open();
            let done = drain(&mut q);
            assert_eq!(done.len(), listed, "{requested} requested");
            assert!(done.iter().all(|d| d.1));
            assert_eq!(env.saved(), []);
        }
    }

    #[test]
    fn a_hung_worker_does_not_block_the_queue() {
        let env = Env::new("hung");
        env.hold(true);
        let mut q = env.open();
        q.floor = Some(Duration::from_millis(50));
        q.add(&env.audio("a")).unwrap();
        q.add(&env.audio("b")).unwrap();
        // 0.1 s of audio gives a budget of 1.5 s
        let t = Instant::now();
        let first = loop {
            if let Some(f) = q.poll() {
                break f;
            }
            assert!(t.elapsed() < Duration::from_secs(20));
            std::thread::sleep(Duration::from_millis(10));
        };
        assert!(first.prepared.is_none() && q.view(&env.audio("a")).unwrap().reason.as_deref() == Some(prepare::TIMEOUT));
        assert_eq!(state(&q, &env, "b"), Some(State::Preparing));
    }

    #[test]
    fn an_unused_queue_creates_nothing() {
        let env = Env::new("unused");
        let mut q = env.open();
        assert!(q.poll().is_none() && !env.store().exists());
    }

    #[test]
    fn a_second_instance_leaves_the_stored_queue_alone() {
        let env = Env::new("second");
        env.hold(true);
        let mut first = env.open();
        first.add(&env.audio("a")).unwrap();
        let mut second = env.open();
        assert!(second.view(&env.audio("a")).is_none());
        second.add(&env.audio("b")).unwrap();
        assert_eq!(env.saved(), [row("a", "preparing", None)]);
    }
}
