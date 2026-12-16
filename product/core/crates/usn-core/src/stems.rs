// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Stems of a song that has its own `.txt` (PFS-44, #760): the player-voice slider fades the
//! original vocals out, which needs the `[VOC]` stem. A song folder without stems gets them from a
//! separation-only run of the `usn-prep` worker (`--separate-only`), before the song plays.
//!
//! The result lies in the store like a prepared song, under the store key of the song's audio file
//! (`<store>/<key>/`: both stems and a `prep.json` of schema [`SCHEMA`]); the song folder is never
//! written (ADR-0032). An entry that holds a prepared song is never replaced: its own stems serve.
//! The run is synchronous on the caller's (loader) thread; it can be cancelled and has the time
//! budget of a preparation. Every failure leaves the song playing as before, from its audio file.

use crate::prepare::{self, JobDir, PIPELINE, RATE};
use crate::{decode, evict};
use serde_json::Value;
use std::io::{BufRead, BufReader};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::mpsc::{channel, RecvTimeoutError};
use std::time::{Duration, Instant};

/// Schema of the `prep.json` of a stems-only entry.
pub const SCHEMA: &str = "usn.prep-stems/0";
/// Stage the worker reports while separating.
pub const STAGE: &str = "separate";
/// The store entry of the audio file holds a prepared song: it is not replaced.
pub const HELD: &str = "stems-held";
/// The separation left a silent instrumental: nothing is stored, the song plays as before.
pub const SILENT: &str = "stems-silent";
/// The caller gave up waiting (another song was chosen, or the choice was left).
pub const CANCELLED: &str = "CANCELLED";

/// Where stems are stored and the worker command that makes them.
#[derive(Debug, Clone, PartialEq)]
pub struct Separator {
    pub store: PathBuf,
    pub cmd: Vec<String>,
    /// Least time the worker is given ([`prepare::TIMEOUT_FLOOR`] in the game).
    pub floor: Duration,
}

/// The stored `[instrumental, vocals]` stems of `audio` (a stems-only entry, or the stems of a
/// prepared song of this pipeline version), if both files are there.
pub fn stored(store: &Path, audio: &Path) -> Option<[PathBuf; 2]> {
    let dir = store.join(prepare::key(audio)?);
    let rec: Value = serde_json::from_slice(&std::fs::read(dir.join("prep.json")).ok()?).ok()?;
    if rec["pipeline"].as_str()? != PIPELINE {
        return None;
    }
    let file = |k: &str| {
        let n = rec["stems"][k].as_str()?;
        Path::new(n).file_name().is_some_and(|f| f == n).then(|| dir.join(n)).filter(|p| p.is_file())
    };
    Some([file("instrumental")?, file("vocals")?])
}

/// The stems a song plays from: its own (`own`, beside the `.txt`) when both are files, else the
/// stored ones of `audio`, else - with a `separator` - the ones a separation makes now. `progress`
/// gets the stage and overall progress while separating. The reason a separation failed comes back
/// for the log; the song then keeps `own`.
pub fn resolve(
    own: [Option<PathBuf>; 2],
    audio: &Path,
    separator: Option<&Separator>,
    progress: &mut dyn FnMut(&str, f64),
    cancel: &AtomicBool,
) -> ([Option<PathBuf>; 2], Option<&'static str>) {
    if own.iter().all(|s| s.as_deref().is_some_and(Path::is_file)) {
        return (own, None);
    }
    let Some(sep) = separator else { return (own, None) };
    if let Some([i, v]) = stored(&sep.store, audio) {
        evict::touch(&sep.store, &prepare::key(audio).unwrap_or_default(), std::path::absolute(audio).ok().as_deref());
        return ([Some(i), Some(v)], None);
    }
    // a separation that failed in this run is not tried again on every start (only a cancel is)
    static FAILED: std::sync::Mutex<Vec<PathBuf>> = std::sync::Mutex::new(Vec::new());
    if FAILED.lock().unwrap_or_else(|e| e.into_inner()).iter().any(|p| p == audio) {
        return (own, Some("failed-before"));
    }
    match separate(audio, sep, progress, cancel) {
        Ok([i, v]) => ([Some(i), Some(v)], None),
        Err(why) => {
            if why != CANCELLED {
                FAILED.lock().unwrap_or_else(|e| e.into_inner()).push(audio.to_path_buf());
            }
            (own, Some(why))
        }
    }
}

/// Separate `audio` with the worker and store its stems; returns `[instrumental, vocals]`.
pub fn separate(audio: &Path, sep: &Separator, progress: &mut dyn FnMut(&str, f64), cancel: &AtomicBool) -> Result<[PathBuf; 2], &'static str> {
    let key = prepare::key(audio).ok_or(prepare::UNDECODABLE)?;
    if sep.cmd.is_empty() {
        return Err(prepare::UNAVAILABLE);
    }
    if sep.store.join(&key).join("song.txt").exists() {
        return Err(HELD);
    }
    static ATTEMPT: AtomicU64 = AtomicU64::new(0);
    let attempt = ATTEMPT.fetch_add(1, Ordering::Relaxed);
    // `.job-` like a preparation: a directory a crash left behind is swept at the next start
    let job = JobDir(sep.store.join(format!(".job-{key}-stems-{}-{attempt}", std::process::id())));
    {
        let mut active = prepare::active_dirs().lock().unwrap_or_else(|e| e.into_inner());
        let _ = std::fs::remove_dir_all(&job.0);
        std::fs::create_dir_all(&job.0).map_err(|_| prepare::CRASH)?;
        active.insert(job.0.clone());
    }
    progress(prepare::DECODE_STAGE, 0.0);
    let input = job.0.join("in.wav");
    let (duration, source_rate) = prepare::write_wav(audio, &input).map_err(|c| if c == prepare::CRASH { prepare::CRASH } else { prepare::UNDECODABLE })?;
    if cancel.load(Ordering::SeqCst) {
        return Err(CANCELLED);
    }
    let out = job.0.join("out");
    let log = std::fs::File::create(job.0.join("worker.log")).ok();
    let mut command = Command::new(&sep.cmd[0]);
    command
        .args(&sep.cmd[1..])
        .arg("--separate-only")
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
    let mut child = crate::platform::spawn_background(&mut command).map_err(|_| prepare::UNAVAILABLE)?;
    let (tx, rx) = channel();
    if let Some(stdout) = child.stdout.take() {
        std::thread::spawn(move || {
            for line in BufReader::new(stdout).lines().map_while(Result::ok) {
                if tx.send(line).is_err() {
                    break;
                }
            }
        });
    }
    let budget = sep.floor.max(Duration::from_secs_f64((duration * prepare::TIMEOUT_RTF).clamp(0.0, 1e6)));
    let started = Instant::now();
    let mut verdict: Option<Value> = None;
    let mut ended: Option<&'static str> = None;
    loop {
        match rx.recv_timeout(Duration::from_millis(50)) {
            Ok(line) => {
                let Ok(ev) = serde_json::from_str::<Value>(&line) else { continue };
                match ev["event"].as_str() {
                    Some("progress") => {
                        let p = ev["progress"].as_f64().unwrap_or(0.0).clamp(0.0, 1.0);
                        progress(ev["stage"].as_str().unwrap_or(STAGE), prepare::DECODE_SHARE + (1.0 - prepare::DECODE_SHARE) * p);
                    }
                    Some("done" | "failed") => verdict = Some(ev),
                    _ => {}
                }
            }
            Err(RecvTimeoutError::Disconnected) => break,
            Err(RecvTimeoutError::Timeout) => {}
        }
        let over = started.elapsed() > budget;
        if cancel.load(Ordering::SeqCst) || over {
            ended = Some(if over { prepare::TIMEOUT } else { CANCELLED });
            let _ = child.kill();
            break; // a grandchild may still hold the pipe: nothing it says counts now
        }
    }
    let status = child.wait().ok();
    if let Some(why) = ended {
        return Err(why);
    }
    match verdict {
        Some(ev) if ev["event"] == "done" && status.is_some_and(|s| s.success()) => {}
        Some(ev) if ev["reason"] == "WORKER_OOM" => return Err(prepare::OOM),
        Some(ev) if matches!(ev["reason"].as_str(), Some("DECODE" | "INPUT_INVALID")) => return Err(prepare::UNDECODABLE),
        _ if status.is_some_and(|s| crate::platform::killed(&s)) => return Err(prepare::OOM),
        _ => return Err(prepare::CRASH),
    }
    let stems = publish(&sep.store, &key, &out, duration)?;
    evict::touch(&sep.store, &key, std::path::absolute(audio).ok().as_deref());
    Ok(stems)
}

/// Check the worker's output and move it into the store as the entry `key`.
fn publish(store: &Path, key: &str, out: &Path, duration: f64) -> Result<[PathBuf; 2], &'static str> {
    let rec: Value = std::fs::read(out.join("prep.json")).ok().and_then(|b| serde_json::from_slice(&b).ok()).ok_or(prepare::INCOMPLETE)?;
    if rec["schema"] != SCHEMA || rec["pipeline"] != PIPELINE {
        return Err(prepare::INCOMPLETE);
    }
    let name = |k: &str| -> Result<String, &'static str> {
        let n = rec["stems"][k].as_str().filter(|n| Path::new(n).file_name().is_some_and(|f| f == *n)).ok_or(prepare::INCOMPLETE)?;
        let covers = decode::probe(&out.join(n), RATE).is_ok_and(|p| p.channels > 0 && (p.frames as f64 / f64::from(RATE) - duration).abs() <= 0.05);
        covers.then(|| n.to_string()).ok_or(prepare::INCOMPLETE)
    };
    let (i, v) = (name("instrumental")?, name("vocals")?);
    // a silent instrumental (the fallback separation of a mono source) cannot fade the vocals out
    if decode::load(&out.join(&i), RATE).map_or(true, |p| p.samples.iter().all(|x| x.abs() <= 2.0 / 32768.0)) {
        return Err(SILENT);
    }
    let dest = store.join(key);
    if dest.join("song.txt").exists() {
        return Err(HELD);
    }
    let _ = std::fs::remove_dir_all(&dest);
    std::fs::rename(out, &dest).map_err(|_| prepare::CRASH)?;
    Ok([dest.join(i), dest.join(v)])
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::wav;

    fn tmp(name: &str) -> PathBuf {
        let d = std::env::temp_dir().join(format!("usn-stems-{}-{name}", std::process::id()));
        let _ = std::fs::remove_dir_all(&d);
        std::fs::create_dir_all(&d).unwrap();
        d
    }

    fn tone(path: &Path) {
        let samples: Vec<i16> = (0..RATE / 2).map(|i| ((i as f64 * 0.06).sin() * 8000.0) as i16).collect();
        std::fs::write(path, wav::encode(RATE, 1, &samples)).unwrap();
    }

    /// A stand-in worker: writes what `usn-prep --separate-only` writes (WAV stems for speed), and
    /// notes its arguments in `args`.
    fn worker(dir: &Path, body: &str) -> Separator {
        let script = dir.join("worker.sh");
        std::fs::write(&script, format!("#!/bin/sh\necho \"$@\" > '{}/args'\n{body}\n", dir.display())).unwrap();
        Separator { store: dir.join("store"), cmd: vec!["sh".into(), script.display().to_string()], floor: prepare::TIMEOUT_FLOOR }
    }

    const GOOD: &str = r#"while [ $# -gt 0 ]; do case "$1" in --out) out="$2"; shift;; --wav) wav="$2"; shift;; esac; shift; done
echo '{"event":"progress","stage":"separate","progress":0.5}'
mkdir -p "$out"; cp "$wav" "$out/s [INSTR].wav"; cp "$wav" "$out/s [VOC].wav"
echo '{"schema":"usn.prep-stems/0","pipeline":"usn-prep/8-contour","duration_s":0.5,"stems":{"instrumental":"s [INSTR].wav","vocals":"s [VOC].wav"}}' > "$out/prep.json"
echo '{"event":"done","flags":[],"reason":null}'"#;

    fn never(_: &str, _: f64) {}

    #[test]
    fn a_song_without_stems_gets_them_from_a_separation_and_finds_them_again() {
        let d = tmp("ok");
        let audio = d.join("tune.wav");
        tone(&audio);
        let sep = worker(&d, GOOD);
        let mut seen = Vec::new();
        let (stems, why) = resolve([None, None], &audio, Some(&sep), &mut |s, p| seen.push((s.to_string(), p)), &AtomicBool::new(false));
        assert_eq!(why, None);
        let entry = sep.store.join(prepare::key(&audio).unwrap());
        assert_eq!(stems, [Some(entry.join("s [INSTR].wav")), Some(entry.join("s [VOC].wav"))]);
        assert!(std::fs::read_to_string(d.join("args")).unwrap().starts_with("--separate-only "));
        assert_eq!(seen.first().map(|s| s.0.as_str()), Some(prepare::DECODE_STAGE));
        assert!(seen.iter().any(|(s, p)| s == STAGE && (p - (prepare::DECODE_SHARE + 0.95 * 0.5)).abs() < 1e-9));
        // only the entry is left; it is no prepared song and no damage, and it has a usage record
        let names: Vec<String> = std::fs::read_dir(&sep.store).unwrap().map(|e| e.unwrap().file_name().into_string().unwrap()).filter(|n| n != evict::USAGE).collect();
        assert_eq!(names, [prepare::key(&audio).unwrap()]);
        assert_eq!(prepare::inspect(&sep.store, &audio), (None, false));
        assert!(evict::Usage::load(&sep.store).get(&prepare::key(&audio).unwrap()).is_some());
        // the next start takes the stored stems without a worker
        std::fs::write(d.join("worker.sh"), "exit 1").unwrap();
        assert_eq!(resolve([None, None], &audio, Some(&sep), &mut never, &AtomicBool::new(false)).0, stems);
        std::fs::remove_dir_all(&d).unwrap();
    }

    #[test]
    fn own_stems_or_no_separator_never_start_a_worker() {
        let d = tmp("own");
        let audio = d.join("tune.wav");
        tone(&audio);
        let (i, v) = (d.join("i.wav"), d.join("v.wav"));
        tone(&i);
        tone(&v);
        let sep = worker(&d, GOOD);
        let own = [Some(i), Some(v)];
        assert_eq!(resolve(own.clone(), &audio, Some(&sep), &mut never, &AtomicBool::new(false)), (own, None));
        let half = [Some(d.join("i.wav")), Some(d.join("missing.wav"))];
        assert_eq!(resolve(half.clone(), &audio, None, &mut never, &AtomicBool::new(false)), (half, None));
        assert!(!d.join("args").exists());
        std::fs::remove_dir_all(&d).unwrap();
    }

    #[test]
    fn a_failed_separation_keeps_the_song_as_it_was_and_leaves_nothing() {
        let d = tmp("fail");
        let audio = d.join("tune.wav");
        tone(&audio);
        let bad_stem = GOOD.replace("cp \"$wav\" \"$out/s [VOC].wav\"", "printf x > \"$out/s [VOC].wav\"");
        for (body, why) in [
            (r#"echo '{"event":"failed","reason":"STAGE_CRASH"}'; exit 1"#, prepare::CRASH),
            ("exit 0", prepare::CRASH),
            (r#"echo '{"event":"failed","reason":"WORKER_OOM"}'; exit 1"#, prepare::OOM),
            (bad_stem.as_str(), prepare::INCOMPLETE),
            (&GOOD.replace("usn.prep-stems/0", "usn.prep/0"), prepare::INCOMPLETE),
        ] {
            let sep = worker(&d, body);
            assert_eq!(separate(&audio, &sep, &mut never, &AtomicBool::new(false)).err(), Some(why), "{body}");
            assert_eq!(std::fs::read_dir(&sep.store).unwrap().count(), 0, "{body}");
        }
        // the song keeps its own files, and a failed separation is not run again in this run
        let sep = worker(&d, "exit 0");
        let own = [None, Some(d.join("v.wav"))];
        assert_eq!(resolve(own.clone(), &audio, Some(&sep), &mut never, &AtomicBool::new(false)), (own.clone(), Some(prepare::CRASH)));
        assert_eq!(resolve(own.clone(), &audio, Some(&worker(&d, GOOD)), &mut never, &AtomicBool::new(false)), (own, Some("failed-before")));
        let sep = Separator { cmd: vec!["/nonexistent/usn-prep".into()], ..worker(&d, GOOD) };
        assert_eq!(separate(&audio, &sep, &mut never, &AtomicBool::new(false)), Err(prepare::UNAVAILABLE));
        std::fs::remove_dir_all(&d).unwrap();
    }

    #[test]
    fn an_entry_holding_a_prepared_song_is_never_replaced_and_its_stems_serve() {
        let d = tmp("held");
        let audio = d.join("tune.wav");
        tone(&audio);
        let sep = worker(&d, GOOD);
        let entry = sep.store.join(prepare::key(&audio).unwrap());
        std::fs::create_dir_all(&entry).unwrap();
        std::fs::write(entry.join("song.txt"), b"kept").unwrap();
        std::fs::write(entry.join("prep.json"), format!(r#"{{"pipeline":"{PIPELINE}"}}"#)).unwrap();
        assert_eq!(separate(&audio, &sep, &mut never, &AtomicBool::new(false)), Err(HELD));
        assert_eq!(std::fs::read(entry.join("song.txt")).unwrap(), b"kept");
        tone(&entry.join("a [INSTR].flac"));
        tone(&entry.join("a [VOC].flac"));
        std::fs::write(entry.join("prep.json"), format!(r#"{{"pipeline":"{PIPELINE}","stems":{{"instrumental":"a [INSTR].flac","vocals":"a [VOC].flac"}}}}"#)).unwrap();
        assert_eq!(stored(&sep.store, &audio), Some([entry.join("a [INSTR].flac"), entry.join("a [VOC].flac")]));
        // another pipeline version is not used
        std::fs::write(entry.join("prep.json"), r#"{"pipeline":"older","stems":{"instrumental":"a [INSTR].flac","vocals":"a [VOC].flac"}}"#).unwrap();
        assert_eq!(stored(&sep.store, &audio), None);
        std::fs::remove_dir_all(&d).unwrap();
    }

    #[test]
    fn a_cancelled_or_hung_separation_ends_the_worker() {
        let d = tmp("cancel");
        let audio = d.join("tune.wav");
        tone(&audio);
        let slow = r#"echo '{"event":"progress","stage":"separate","progress":0.1}'; exec sleep 30"#;
        let sep = worker(&d, slow);
        let cancel = AtomicBool::new(false);
        let t = Instant::now();
        let got = separate(&audio, &sep, &mut |s, _| if s == STAGE { cancel.store(true, Ordering::SeqCst) }, &cancel);
        assert_eq!(got, Err(CANCELLED));
        // half a second of audio: a 7.5 s budget over a floor of 100 ms
        let hung = Separator { floor: Duration::from_millis(100), ..worker(&d, "exec sleep 30") };
        assert_eq!(separate(&audio, &hung, &mut never, &AtomicBool::new(false)), Err(prepare::TIMEOUT));
        assert!(t.elapsed() < Duration::from_secs(20));
        assert_eq!(std::fs::read_dir(&sep.store).unwrap().count(), 0);
        std::fs::remove_dir_all(&d).unwrap();
    }
}
