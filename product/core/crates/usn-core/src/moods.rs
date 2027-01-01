// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Moods of the songs (#865, #914, ADR-0865): the background pass that measures the audio, their
//! cache and the player's own choice. The product decodes a song and pipes it to
//! `usn-prep mood-features`; the rules that turn features into moods are [`usn_library::mood`]. One
//! song at a time, at the lowest priority, and only while the game is idle: a starting song ends the
//! running analysis. The features lie beside the library index, the player's choice beside the
//! settings; the song folder is never written.

use serde_json::{json, Map, Value};
use std::collections::{BTreeMap, HashMap, HashSet};
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::mpsc::{channel, Receiver, TryRecvError};
use std::sync::Arc;
use std::time::{Duration, Instant};
use usn_library::mood::{self, Features};

/// Version of the cached analysis: another one is analysed again.
const VERSION: u64 = 2;
/// The version of #865, without embedding and words: shown until the song is analysed again.
const OLD_VERSION: u64 = 1;
/// Sample rate of the PCM the analysis gets (`usn_prep.mood.RATE`).
const RATE: u32 = 22050;
/// Longest wait for one analysis after the audio is handed over.
const TIMEOUT: Duration = Duration::from_secs(300);
/// The cache is written after this many new results (and when the pass ends).
const SAVE_EVERY: usize = 20;
const FEATURES_FILE: &str = "mood-features.json";
const CHOICES_FILE: &str = "moods.json";

/// A song to look at: its library path and where it is (a song folder, or a plain audio file).
#[derive(Debug, Clone, PartialEq)]
pub struct Candidate {
    pub path: String,
    pub file: PathBuf,
    /// A plain audio file (with a stored preparation), else a song folder with its `.txt`.
    pub plain: bool,
}

/// What the analysis of one song found. `features` is none for audio with nothing to measure (silent,
/// not decodable): it is not analysed again until the file changes.
#[derive(Debug, Clone, PartialEq)]
pub struct Analysis {
    /// [`crate::prepare::key`] of the audio file.
    pub key: String,
    /// `#BPM` of the song's chart, when a person made it.
    pub bpm: Option<f64>,
    pub features: Option<Features>,
    /// [`mood::words`] of the song's chart.
    pub words: Option<[f64; mood::WORDS_LEN]>,
    /// The encoder embedding; none when the model was missing or did not run.
    pub embedding: Option<Vec<f32>>,
    /// The embedding model was there at the analysis: the song is not analysed again for it.
    pub with_model: bool,
}

/// Features per song (beside the library index) and the player's choices (beside the settings).
#[derive(Debug, Default)]
pub struct Store {
    features_dir: Option<PathBuf>,
    choices_dir: Option<PathBuf>,
    analysed: BTreeMap<String, Analysis>,
    chosen: BTreeMap<String, Vec<String>>,
    /// The choices file is there but unusable: it is kept as it is.
    damaged: bool,
    unsaved: usize,
}

fn read_json(path: PathBuf) -> Value {
    std::fs::read(path).ok().and_then(|b| serde_json::from_slice(&b).ok()).unwrap_or(Value::Null)
}

fn write_json(dir: &Path, name: &str, value: &Value) -> bool {
    let tmp = dir.join(format!("{name}.{}.tmp", std::process::id()));
    let done = std::fs::create_dir_all(dir).is_ok() && std::fs::write(&tmp, value.to_string()).is_ok() && std::fs::rename(&tmp, dir.join(name)).is_ok();
    if !done {
        let _ = std::fs::remove_file(&tmp);
    }
    done
}

/// A JSON array of finite numbers.
fn numbers(v: &Value) -> Option<Vec<f64>> {
    v.as_array()?.iter().map(|x| x.as_f64().filter(|x| x.is_finite())).collect()
}

fn features_of(v: &Value) -> Option<Features> {
    let f = |k: &str| v[k].as_f64().filter(|x| x.is_finite());
    Some(Features {
        loudness_db: f("loudness_db")?,
        dynamics_db: f("dynamics_db")?,
        centroid_hz: f("centroid_hz")?,
        high_share: f("high_share")?,
        onset_rate: f("onset_rate")?,
        flux: f("flux")?,
        mode: f("mode")?,
        tempo_bpm: f("tempo_bpm")?,
        pulse: f("pulse")?,
    })
}

fn features_json(f: &Features) -> Value {
    json!({"loudness_db": f.loudness_db, "dynamics_db": f.dynamics_db, "centroid_hz": f.centroid_hz, "high_share": f.high_share,
        "onset_rate": f.onset_rate, "flux": f.flux, "mode": f.mode, "tempo_bpm": f.tempo_bpm, "pulse": f.pulse})
}

impl Store {
    /// `features_dir`: beside the library index; `choices_dir`: where the settings are.
    pub fn load(features_dir: &Path, choices_dir: &Path) -> Store {
        let mut s = Store::default();
        (s.features_dir, s.choices_dir) = (Some(features_dir.to_path_buf()), Some(choices_dir.to_path_buf()));
        let cached = read_json(features_dir.join(FEATURES_FILE));
        let old = cached["version"] == OLD_VERSION;
        if old || cached["version"] == VERSION {
            for (path, v) in cached["songs"].as_object().into_iter().flatten() {
                if let Some(key) = v["key"].as_str() {
                    s.analysed.insert(
                        path.clone(),
                        Analysis {
                            // an old entry has no usable key: the pass takes the song again
                            key: if old { String::new() } else { key.to_string() },
                            bpm: v["bpm"].as_f64(),
                            features: features_of(&v["features"]),
                            words: numbers(&v["words"]).and_then(|w| w.try_into().ok()),
                            embedding: numbers(&v["embedding"]).map(|e| e.into_iter().map(|x| x as f32).collect()),
                            with_model: v["model"] == true,
                        },
                    );
                }
            }
        }
        let choices = read_json(choices_dir.join(CHOICES_FILE));
        s.damaged = choices_dir.join(CHOICES_FILE).exists() && !(choices["version"] == 1 && choices["songs"].is_object());
        for (path, v) in choices["songs"].as_object().filter(|_| !s.damaged).into_iter().flatten() {
            let moods = known(v.as_array().into_iter().flatten().filter_map(Value::as_str));
            if !moods.is_empty() {
                s.chosen.insert(path.clone(), moods);
            }
        }
        s
    }

    /// The moods of a song with the genres `genre`: the player's choice, else the detected ones.
    pub fn of(&self, path: &str, genre: &[String]) -> Vec<String> {
        if let Some(m) = self.chosen.get(path) {
            return m.clone();
        }
        let found = self.analysed.get(path).and_then(|a| {
            let features = a.features.as_ref()?;
            Some(mood::moods(&mood::Song { features, chart_bpm: a.bpm, genre, words: a.words.as_ref(), embedding: a.embedding.as_deref() }))
        });
        found.unwrap_or_default().into_iter().map(String::from).collect()
    }

    /// The player chose the moods of this song.
    pub fn is_chosen(&self, path: &str) -> bool {
        self.chosen.contains_key(path)
    }

    /// Set the player's moods of a song (one or two known ones), or go back to the automatic ones
    /// with `None`. Saved at once; `Err` carries the command error code.
    pub fn choose(&mut self, path: &str, moods: Option<&[String]>) -> Result<(), &'static str> {
        let next = match moods {
            None => None,
            Some(list) => {
                let k = known(list.iter().map(String::as_str));
                if k.len() != list.len() || k.is_empty() || k.len() > mood::MAX_PER_SONG {
                    return Err("invalid-mood");
                }
                Some(k)
            }
        };
        if self.damaged {
            return Err("mood-damaged");
        }
        let mut chosen = self.chosen.clone();
        match next {
            Some(m) => chosen.insert(path.to_string(), m),
            None => chosen.remove(path),
        };
        if let Some(dir) = &self.choices_dir {
            let songs: Map<String, Value> = chosen.iter().map(|(p, m)| (p.clone(), json!(m))).collect();
            if !write_json(dir, CHOICES_FILE, &json!({"version": 1, "songs": songs})) {
                return Err("write-failed");
            }
        }
        self.chosen = chosen;
        Ok(())
    }

    /// Paths and audio keys of what is analysed: the pass skips them. With `model`, songs analysed
    /// without the embedding model are not among them.
    pub fn keys(&self, model: bool) -> HashMap<String, String> {
        self.analysed.iter().filter(|(_, a)| !model || a.with_model || a.features.is_none()).map(|(p, a)| (p.clone(), a.key.clone())).collect()
    }

    pub fn put(&mut self, path: String, analysis: Analysis) {
        self.analysed.insert(path, analysis);
        self.unsaved += 1;
        if self.unsaved >= SAVE_EVERY {
            self.save();
        }
    }

    /// Write the features not saved yet.
    pub fn save(&mut self) {
        let Some(dir) = self.features_dir.as_ref().filter(|_| self.unsaved > 0) else { return };
        let songs: Map<String, Value> = self
            .analysed
            .iter()
            .map(|(p, a)| {
                let v = json!({"key": a.key, "bpm": a.bpm, "features": a.features.as_ref().map(features_json),
                    "words": a.words, "embedding": a.embedding, "model": a.with_model});
                (p.clone(), v)
            })
            .collect();
        if write_json(dir, FEATURES_FILE, &json!({"version": VERSION, "songs": songs})) {
            self.unsaved = 0;
        }
    }
}

impl Drop for Store {
    /// Results of a pass that the game ends before it was done are kept.
    fn drop(&mut self) {
        self.save();
    }
}

/// The known mood ids of `list`, each once, in the order given.
fn known<'a>(list: impl Iterator<Item = &'a str>) -> Vec<String> {
    let mut seen = HashSet::new();
    list.filter(|m| mood::MOODS.contains(m) && seen.insert(m.to_string())).map(String::from).collect()
}

/// What the song's files say, before anything is decoded.
#[derive(Debug, PartialEq)]
struct Source {
    audio: PathBuf,
    /// `#BPM` of a chart a person made.
    bpm: Option<f64>,
    words: Option<[f64; mood::WORDS_LEN]>,
}

fn source(c: &Candidate) -> Option<Source> {
    if c.plain {
        return Some(Source { audio: c.file.clone(), bpm: None, words: None });
    }
    // the audio, header and words as the library reads them: the notes do not matter here
    let txt = crate::songlist::txt_in(&c.file).and_then(|t| std::fs::read(t).ok())?;
    let name = usn_library::txt::check(&txt).audio;
    let audio = Some(c.file.join(name)).filter(|a| a.is_file())?;
    // a generated chart has the fixed beat of its model, not the tempo of the song
    let bpm = (!crate::folderwrite::ours(&txt)).then(|| crate::folderwrite::header_value(&txt, "BPM")).flatten();
    let bpm = bpm.and_then(|b| b.trim().replace(',', ".").parse().ok()).filter(|b: &f64| b.is_finite() && *b > 0.0);
    // old charts are Windows-1252: its letters are the Unicode ones of the same byte
    let text = std::str::from_utf8(&txt).map(str::to_string).unwrap_or_else(|_| txt.iter().map(|&b| char::from(b)).collect());
    Some(Source { audio, bpm, words: mood::words(&text) })
}

/// Why an analysis gave nothing.
#[derive(Debug, PartialEq, Eq)]
enum Fail {
    /// The helper does not run: the pass stops.
    Unavailable,
    /// The game is not idle any more.
    Cancelled,
    /// This song failed this time: not again in this run.
    Song,
}

/// Features and embedding of one song.
type Measured = (Option<Features>, Option<Vec<f32>>);

/// Decode `audio` to mono PCM into `usn-prep mood-features` and read its answer. No features: nothing
/// to measure.
fn analyse(cmd: &[String], audio: &Path, model_dir: Option<&Path>, cancel: &AtomicBool) -> Result<Measured, Fail> {
    let program = cmd.first().ok_or(Fail::Unavailable)?;
    // the channel count is known after the decode: keep the interleaved samples, then mix
    let mut pcm = Vec::<i16>::new();
    let channels = match crate::decode::load_each_while(audio, RATE, &|| !cancel.load(Ordering::SeqCst), &mut |block| {
        pcm.extend(block.iter().map(|s| (s.clamp(-1.0, 1.0) * 32767.0).round() as i16));
    }) {
        Ok((_, channels)) => channels.max(1),
        Err(crate::decode::STOPPED) => return Err(Fail::Cancelled),
        // not decodable: until the file changes there is nothing to measure
        Err(_) => return Ok((None, None)),
    };
    let mono: Vec<u8> = pcm
        .chunks(channels)
        .flat_map(|frame| ((frame.iter().map(|&s| i32::from(s)).sum::<i32>() / frame.len() as i32) as i16).to_le_bytes())
        .collect();
    drop(pcm);
    let mut command = Command::new(program);
    command.args(&cmd[1..]).args(["mood-features", "--rate", &RATE.to_string()]);
    if let Some(dir) = model_dir {
        command.arg("--model-dir").arg(dir);
    }
    // one core for the numeric libraries; the encoder sets its own two
    command.env("OMP_NUM_THREADS", "1").env("OPENBLAS_NUM_THREADS", "1").env("MKL_NUM_THREADS", "1");
    command.stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null());
    let mut child = crate::platform::spawn_background(&mut command).map_err(|_| Fail::Unavailable)?;
    let (Some(mut stdin), Some(mut stdout)) = (child.stdin.take(), child.stdout.take()) else { return Err(Fail::Unavailable) };
    let reader = std::thread::spawn(move || {
        let mut out = String::new();
        let _ = stdout.by_ref().take(1 << 18).read_to_string(&mut out);
        out
    });
    let broken = mono.chunks(1 << 16).any(|block| cancel.load(Ordering::SeqCst) || stdin.write_all(block).is_err());
    drop(stdin);
    let end = |mut child: std::process::Child, why: Fail| {
        let _ = child.kill();
        let _ = child.wait();
        Err(why)
    };
    if cancel.load(Ordering::SeqCst) {
        return end(child, Fail::Cancelled);
    }
    let deadline = Instant::now() + TIMEOUT;
    let status = loop {
        match child.try_wait() {
            Ok(Some(s)) => break s,
            Err(_) => return end(child, Fail::Song),
            Ok(None) if cancel.load(Ordering::SeqCst) => return end(child, Fail::Cancelled),
            Ok(None) if Instant::now() >= deadline => return end(child, Fail::Song),
            Ok(None) => std::thread::sleep(Duration::from_millis(10)),
        }
    };
    if !status.success() {
        return Err(Fail::Song);
    }
    let answer: Value = reader.join().ok().and_then(|o| serde_json::from_str(o.trim()).ok()).ok_or(Fail::Song)?;
    if answer["schema"] != "usn.mood-features/1" || broken {
        return Err(Fail::Song);
    }
    if answer["features"].is_null() {
        return Ok((None, None));
    }
    let embedding = numbers(&answer["embedding"]).filter(|e| e.len() == mood::EMBEDDING_LEN).map(|e| e.into_iter().map(|x| x as f32).collect());
    features_of(&answer["features"]).map(|f| (Some(f), embedding)).ok_or(Fail::Song)
}

enum Message {
    Done(String, Analysis),
    Failed(String),
    /// The helper does not run.
    Unavailable,
    /// Every candidate was looked at.
    End,
}

struct Run {
    cancel: Arc<AtomicBool>,
    rx: Receiver<Message>,
    revision: u64,
}

/// The background pass. [`Background::poll`] is called every frame.
#[derive(Default)]
pub struct Background {
    run: Option<Run>,
    failed: HashSet<String>,
    unavailable: bool,
    /// The list revision of which every song was looked at.
    seen: Option<u64>,
}

impl Background {
    /// Songs are still waiting: other background work holds back.
    pub fn pending(&self, revision: u64) -> bool {
        self.run.is_some() || (!self.unavailable && self.seen != Some(revision))
    }

    /// `idle`: nothing plays or loads and no preparation runs. `revision` changes when the songs of
    /// the list change; `candidates` is only called to start a pass. Results go into `store`; the
    /// paths that got one since the last call come back. `model_dir`: where the embedding model
    /// is, when it is installed.
    pub fn poll(&mut self, idle: bool, cmd: Option<&[String]>, model_dir: Option<&Path>, revision: u64, store: &mut Store, candidates: impl FnOnce() -> Vec<Candidate>) -> Vec<String> {
        let mut new = Vec::new();
        if let Some(run) = &self.run {
            if !idle {
                run.cancel.store(true, Ordering::SeqCst);
            }
            loop {
                match run.rx.try_recv() {
                    Ok(Message::Done(path, a)) => {
                        store.put(path.clone(), a);
                        new.push(path);
                    }
                    Ok(Message::Failed(path)) => {
                        self.failed.insert(path);
                    }
                    Ok(Message::Unavailable) => self.unavailable = true,
                    Ok(Message::End) => self.seen = Some(run.revision),
                    Err(TryRecvError::Empty) => break,
                    Err(TryRecvError::Disconnected) => {
                        store.save();
                        self.run = None;
                        break;
                    }
                }
            }
            return new;
        }
        let (true, false, Some(cmd)) = (idle, self.unavailable || self.seen == Some(revision), cmd) else { return new };
        let list: Vec<Candidate> = candidates().into_iter().filter(|c| !self.failed.contains(&c.path)).collect();
        if list.is_empty() {
            // nothing to do (no list yet, or every song left failed): a later change of the list
            // brings a new revision, and other background work must not wait for this one
            self.seen = Some(revision);
            return new;
        }
        let (cancel, (tx, rx)) = (Arc::new(AtomicBool::new(false)), channel());
        let model_dir = model_dir.map(Path::to_path_buf);
        let (cmd, flag, keys) = (cmd.to_vec(), Arc::clone(&cancel), store.keys(model_dir.is_some()));
        std::thread::spawn(move || {
            crate::platform::lower_thread_priority();
            for c in list {
                if flag.load(Ordering::SeqCst) {
                    return;
                }
                let Some(Source { audio, bpm, words }) = source(&c) else { continue };
                let Some(key) = crate::prepare::key(&audio) else { continue };
                if keys.get(&c.path) == Some(&key) {
                    continue;
                }
                let sent = match analyse(&cmd, &audio, model_dir.as_deref(), &flag) {
                    Ok((features, embedding)) => {
                        tx.send(Message::Done(c.path, Analysis { key, bpm, features, words, embedding, with_model: model_dir.is_some() }))
                    }
                    Err(Fail::Song) => tx.send(Message::Failed(c.path)),
                    Err(Fail::Cancelled) => return,
                    Err(Fail::Unavailable) => {
                        let _ = tx.send(Message::Unavailable);
                        return;
                    }
                };
                if sent.is_err() {
                    return;
                }
            }
            let _ = tx.send(Message::End);
        });
        self.run = Some(Run { cancel, rx, revision });
        new
    }
}

impl Drop for Background {
    fn drop(&mut self) {
        if let Some(run) = &self.run {
            run.cancel.store(true, Ordering::SeqCst);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn dir(name: &str) -> PathBuf {
        let d = std::env::temp_dir().join(format!("usn-moods-{}-{name}", std::process::id()));
        let _ = std::fs::remove_dir_all(&d);
        std::fs::create_dir_all(&d).unwrap();
        d
    }

    fn measured(key: &str, features: Option<Features>) -> Analysis {
        Analysis { key: key.into(), bpm: None, features, words: None, embedding: None, with_model: false }
    }

    #[test]
    fn audio_and_tempo_come_from_the_header_and_the_words_from_the_notes() {
        let d = dir("order");
        std::fs::write(d.join("a.txt"), "#TITLE:T\n#ARTIST:A\n#MP3:a.wav\n#BPM:200,5\n#GAP:0\n: 8 4 0 la\n: 0 4 0 la\nE\n").unwrap();
        std::fs::write(d.join("a.wav"), b"x").unwrap();
        let c = Candidate { path: "s".into(), file: d.clone(), plain: false };
        let words = mood::words("la\n");
        assert!(words.is_none(), "text outside the notes counts for nothing");
        assert_eq!(source(&c), Some(Source { audio: d.join("a.wav"), bpm: Some(200.5), words: mood::words(": 0 4 0 lala\n") }));
        // an old Windows-1252 chart: its umlauts are read
        std::fs::write(d.join("a.txt"), b"#TITLE:T\n#ARTIST:A\n#MP3:a.wav\n#BPM:100\n#GAP:0\n: 0 4 0 K\xfcsse\nE\n").unwrap();
        assert_eq!(source(&c).unwrap().words, mood::words(": 0 4 0 Küsse\n"));
        std::fs::remove_file(d.join("a.wav")).unwrap();
        assert_eq!(source(&c), None);
        std::fs::remove_dir_all(&d).unwrap();
    }

    #[test]
    fn a_pass_with_nothing_left_to_do_is_not_pending() {
        let d = dir("pending");
        let mut store = Store::load(&d.join("index"), &d.join("cfg"));
        let cmd = ["/nonexistent/usn-prep".to_string()];
        let mut b = Background::default();
        assert!(b.pending(1));
        b.failed.insert("s".into());
        let only_failed = || vec![Candidate { path: "s".into(), file: d.clone(), plain: true }];
        assert!(b.poll(true, Some(&cmd), None, 1, &mut store, only_failed).is_empty());
        assert!(!b.pending(1), "the stems would wait for ever");
        assert!(b.pending(2), "a changed list is looked at again");
        std::fs::remove_dir_all(&d).unwrap();
    }

    #[test]
    fn songs_without_the_model_and_of_the_old_cache_are_measured_again_and_keep_their_moods() {
        let d = dir("upgrade");
        let (features, choices) = (d.join("index"), d.join("cfg"));
        std::fs::create_dir_all(&features).unwrap();
        let v1 = r#"{"version":1,"songs":{"old":{"key":"k","bpm":null,"features":{"loudness_db":-16,"dynamics_db":12,"centroid_hz":2200,
            "high_share":0.1,"onset_rate":3.8,"flux":0.3,"mode":0,"tempo_bpm":120,"pulse":0.5}}}}"#;
        std::fs::write(features.join(FEATURES_FILE), v1).unwrap();
        let mut s = Store::load(&features, &choices);
        assert!(!s.of("old", &[]).is_empty(), "shown until the new analysis");
        assert_ne!(s.keys(false).get("old").map(String::as_str), Some("k"), "taken again");
        s.put("plain".into(), measured("k", s.analysed["old"].features));
        assert_eq!(s.keys(false).get("plain").map(String::as_str), Some("k"));
        assert!(!s.keys(true).contains_key("plain"), "the model was installed since");
        std::fs::remove_dir_all(&d).unwrap();
    }

    #[test]
    fn choices_and_features_survive_a_reload_and_bad_choices_change_nothing() {
        let d = dir("store");
        let (features, choices) = (d.join("index"), d.join("cfg"));
        let found = Features { loudness_db: -16.0, dynamics_db: 12.0, centroid_hz: 2200.0, high_share: 0.1, onset_rate: 3.8, flux: 0.3, mode: 0.0, tempo_bpm: 120.0, pulse: 0.5 };
        let full = Analysis { bpm: Some(96.0), words: Some([0.25; mood::WORDS_LEN]), embedding: Some(vec![0.5; mood::EMBEDDING_LEN]), with_model: true, ..measured("k", Some(found)) };
        {
            let mut s = Store::load(&features, &choices);
            s.put("a".into(), full.clone());
            s.put("silent".into(), measured("k2", None));
            s.choose("b", Some(&["calm".to_string()])).unwrap();
            for bad in [vec![], vec!["sad".to_string()], vec!["calm".to_string(), "calm".to_string()]] {
                assert_eq!(s.choose("b", Some(&bad)), Err("invalid-mood"), "{bad:?}");
            }
        } // dropped: what was not saved yet is written
        let mut s = Store::load(&features, &choices);
        assert_eq!((s.of("a", &[]).len() >= 1, s.of("silent", &[]).len(), s.of("b", &[])), (true, 0, vec!["calm".to_string()]));
        assert_eq!(s.analysed["a"], full);
        assert_eq!(s.keys(true).len(), 2, "silent audio is not taken again for the model");
        s.choose("b", None).unwrap();
        assert!(!Store::load(&features, &choices).is_chosen("b"));
        // a file the game cannot read is never replaced
        for bad in ["{", r#"{"version":2,"songs":{}}"#] {
            std::fs::write(choices.join(CHOICES_FILE), bad).unwrap();
            let mut s = Store::load(&features, &choices);
            assert_eq!(s.choose("b", Some(&["calm".to_string()])), Err("mood-damaged"), "{bad}");
            assert_eq!(std::fs::read_to_string(choices.join(CHOICES_FILE)).unwrap(), bad);
        }
        std::fs::remove_dir_all(&d).unwrap();
    }
}
