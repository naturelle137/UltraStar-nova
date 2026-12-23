// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Online genre of an artist (issue #861, PFS-53): the helper process `usn-prep genre-lookup` asks
//! MusicBrainz, the game process itself never opens a connection. Answers are kept in `genres.json`
//! beside the library index (never in the song folder). The lookup runs only on request of
//! [`Lookup::start`] with the player's consent, one artist at a time at the lowest CPU priority, and
//! stops asking while `allowed` is false (a song is being sung).

use serde_json::{json, Value};
use std::collections::BTreeMap;
use std::io::Read;
use std::path::Path;
use std::process::{Command, Stdio};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::mpsc::{channel, Receiver};
use std::sync::Arc;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

const FILE: &str = "genres.json";
/// An artist without an answer is asked again after this long.
const RETRY_AFTER_S: u64 = 30 * 24 * 3600;
/// MusicBrainz allows one request per second per client.
const GAP: Duration = Duration::from_millis(1100);
/// Helper calls per artist before the lookup pauses.
const TRIES: usize = 3;
/// Longest wait for one helper call.
const CALL_TIMEOUT: Duration = Duration::from_secs(12);
/// After an unreachable host the next try is this far away.
pub const OFFLINE_PAUSE: Duration = Duration::from_secs(600);

fn now_s() -> u64 {
    SystemTime::now().duration_since(UNIX_EPOCH).map_or(0, |d| d.as_secs())
}

/// Answers of the online lookup per folded artist: the genres (empty: asked, nothing found) and when.
#[derive(Debug, Default, Clone, PartialEq, Eq)]
pub struct Cache {
    pub artists: BTreeMap<String, (Vec<String>, u64)>,
}

impl Cache {
    pub fn load(dir: &Path) -> Cache {
        let parsed: Option<Value> = std::fs::read(dir.join(FILE)).ok().and_then(|b| serde_json::from_slice(&b).ok());
        let mut c = Cache::default();
        for (k, v) in parsed.as_ref().and_then(|p| p["artists"].as_object()).into_iter().flatten() {
            let genres = v["genres"].as_array().map(|a| a.iter().filter_map(|g| g.as_str().map(String::from)).collect()).unwrap_or_default();
            c.artists.insert(k.clone(), (genres, v["at"].as_u64().unwrap_or(0)));
        }
        c
    }

    pub fn save(&self, dir: &Path) {
        let artists: serde_json::Map<String, Value> = self.artists.iter().map(|(k, (g, at))| (k.clone(), json!({"genres": g, "at": at}))).collect();
        let tmp = dir.join(format!("{FILE}.tmp"));
        if std::fs::create_dir_all(dir).is_ok() && std::fs::write(&tmp, json!({"version": 1, "artists": artists}).to_string()).is_ok() {
            let _ = std::fs::rename(&tmp, dir.join(FILE));
        }
    }

    /// The genres found online, per folded artist (what [`usn_library::genre::derive`] takes).
    pub fn found(&self) -> BTreeMap<String, Vec<String>> {
        self.artists.iter().filter(|(_, (g, _))| !g.is_empty()).map(|(k, (g, _))| (k.clone(), g.clone())).collect()
    }

    /// An answer for the artist is on file and not old enough to ask again.
    pub fn fresh(&self, folded: &str) -> bool {
        self.artists.get(folded).is_some_and(|(g, at)| !g.is_empty() || now_s().saturating_sub(*at) < RETRY_AFTER_S)
    }

    pub fn put(&mut self, folded: String, genres: Vec<String>) {
        self.artists.insert(folded, (genres, now_s()));
    }
}

/// What one helper call answered: `Some(genres)` (possibly none) or `None` when the host was
/// unreachable or the helper failed.
pub type Answer = (String, Option<Vec<String>>);

/// A running lookup of several artists in the background.
pub struct Lookup {
    pub rx: Receiver<Answer>,
    allowed: Arc<AtomicBool>,
}

/// The helper command: the worker command up to its own options (`--model-dir` and the like).
pub fn helper(cmd: &[String]) -> Vec<String> {
    cmd.iter().take_while(|a| !a.starts_with("--")).cloned().collect()
}

/// One helper call; `None` on any failure.
pub fn ask(cmd: &[String], artist: &str, timeout: Duration) -> Option<Vec<String>> {
    let mut command = Command::new(cmd.first()?);
    command.args(&cmd[1..]).args(["genre-lookup", "--artist", artist, "--timeout", &format!("{:.1}", timeout.as_secs_f64() - 2.0)]);
    command.stdin(Stdio::null()).stdout(Stdio::piped()).stderr(Stdio::null());
    let mut child = crate::platform::spawn_background(&mut command).ok()?;
    let mut pipe = child.stdout.take()?;
    let reader = std::thread::spawn(move || {
        let mut out = String::new();
        let _ = pipe.by_ref().take(1 << 20).read_to_string(&mut out);
        out
    });
    let deadline = Instant::now() + timeout;
    loop {
        match child.try_wait() {
            Ok(Some(s)) if s.success() => break,
            Ok(Some(_)) | Err(_) => return None,
            Ok(None) if Instant::now() >= deadline => {
                let _ = child.kill();
                let _ = child.wait();
                return None;
            }
            Ok(None) => std::thread::sleep(Duration::from_millis(20)),
        }
    }
    let v: Value = serde_json::from_str(&reader.join().ok()?).ok()?;
    // an unreachable host is no answer: asking again later may work
    if v["stamp"]["fallback"] == "unreachable" {
        return None;
    }
    Some(v["genres"].as_array()?.iter().filter_map(|g| g.as_str().map(String::from)).collect())
}

impl Lookup {
    /// Ask `artists` (display name, folded key) one after the other with the helper `cmd`. The
    /// thread ends at the first unreachable answer or when `allowed` turns false.
    pub fn start(cmd: Vec<String>, artists: Vec<(String, String)>) -> Lookup {
        let (tx, rx) = channel();
        let allowed = Arc::new(AtomicBool::new(true));
        let flag = allowed.clone();
        std::thread::spawn(move || {
            crate::platform::lower_thread_priority();
            for (i, (name, key)) in artists.into_iter().enumerate() {
                if i > 0 {
                    std::thread::sleep(GAP);
                }
                if !flag.load(Ordering::Relaxed) {
                    return;
                }
                // the host answers "busy" now and then: a few tries before the lookup gives up for a while
                let mut answer = ask(&cmd, &name, CALL_TIMEOUT);
                for _ in 1..TRIES {
                    if answer.is_some() || !flag.load(Ordering::Relaxed) {
                        break;
                    }
                    std::thread::sleep(GAP * 3);
                    answer = ask(&cmd, &name, CALL_TIMEOUT);
                }
                let failed = answer.is_none();
                if tx.send((key, answer)).is_err() || failed {
                    return;
                }
            }
        });
        Lookup { rx, allowed }
    }

    /// Stop asking once the running call is through (a song is being sung, or the consent is gone).
    pub fn pause(&self) {
        self.allowed.store(false, Ordering::Relaxed);
    }
}

impl Drop for Lookup {
    fn drop(&mut self) {
        self.pause();
    }
}
