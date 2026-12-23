// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Persistent highscores of the app (DR-SUB09, DR-IF08, ML-C3, UID-S4): the top list of the sung
//! song and voice and the name entry after a song, usable with up, down, confirm and cancel only.
//! Storage is the `usn-highscores` store (`highscores.json`, atomic writes) in the settings data
//! directory. A damaged store file is reported, moved aside byte-identical and replaced by a new
//! one; when it cannot be moved the list is unavailable and the file stays untouched. Every entry
//! is sealed (PFS-31): an entry with a missing or wrong seal is dropped on load, one event
//! `highscores.entry-dropped` each, and an unsealed legacy file is sealed once. Everything
//! runs on the main thread. No user-facing text: only ids and the glyphs of names (DR-IF15).

use crate::score::{Score, RULE_VERSION as RULE};
use serde_json::{json, Value};
use std::fs;
use std::path::{Path, PathBuf};
use std::time::{SystemTime, UNIX_EPOCH};
use usn_highscores::json::{self, quote};
use usn_highscores::{Store, SubmitCode, KNOWN_RULES};

pub const FILE: &str = "highscores.json";
pub const TOP: usize = 10;
pub const NAME_MAX: usize = 12;
const CHARS: &str = "ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÜ0123456789 -";
/// Wheel ids after the characters.
const DELETE: &str = "del";
const DONE: &str = "done";
/// Wheel positions shown on each side of the chosen one.
const AROUND: usize = 3;

fn wheel_len() -> usize {
    CHARS.chars().count() + 2
}

fn wheel_id(i: usize) -> String {
    let n = CHARS.chars().count();
    match CHARS.chars().nth(i) {
        Some(c) => c.to_string(),
        None if i == n => DELETE.into(),
        None => DONE.into(),
    }
}

/// Stored for a top-list score of Open Mic whose name is left empty.
pub const OPEN_MIC: &str = "Open Mic";

/// The character wheel of every name entry (highscores and player setup).
#[derive(Debug, Clone)]
pub struct Wheel {
    pub name: String,
    choice: usize,
    max: usize,
}

impl Wheel {
    pub fn new(name: &str) -> Wheel {
        Wheel { name: name.to_string(), choice: 0, max: NAME_MAX }
    }

    /// A wheel for names of up to `max` characters, at wheel position `choice` (the UI that keeps
    /// the position hands it back; a position beyond the wheel wraps).
    pub fn at(name: &str, choice: usize, max: usize) -> Wheel {
        Wheel { name: name.to_string(), choice: choice % wheel_len(), max }
    }

    pub fn choice(&self) -> usize {
        self.choice
    }

    pub fn turn(&mut self, forward: bool) {
        let n = wheel_len();
        self.choice = (self.choice + if forward { 1 } else { n - 1 }) % n;
    }

    /// Confirm the chosen position: append or delete a character; true when "done" was chosen.
    pub fn confirm(&mut self) -> Result<bool, &'static str> {
        match wheel_id(self.choice).as_str() {
            DELETE => self.name.pop().map(|_| false).ok_or("name-empty"),
            DONE => Ok(true),
            c => {
                if self.name.chars().count() >= self.max {
                    Err("name-full")
                } else if c == " " && self.name.is_empty() {
                    Err("name-empty")
                } else {
                    self.name.push_str(c);
                    Ok(false)
                }
            }
        }
    }

    /// `{name, choice, wheel}`: the positions around the chosen one.
    pub fn view(&self) -> Value {
        let n = wheel_len();
        let wheel: Vec<String> = (0..=2 * AROUND).map(|k| wheel_id((self.choice + n + k - AROUND) % n)).collect();
        json!({"name": self.name, "choice": wheel_id(self.choice), "wheel": wheel})
    }
}

#[derive(Debug, Clone)]
struct Pending {
    song: String,
    points: u32,
    difficulty: &'static str,
    rank: usize,
    wheel: Wheel,
    /// Rule version of the scored song (`1`, or `1-contour` in contour mode): the list it ranks in.
    rule: &'static str,
}

pub struct Highscores {
    path: PathBuf,
    store: Store,
    pending: Option<Pending>,
    /// Rule version of the result on screen: the list `view` shows (ADR-0034, never mixed).
    rule: &'static str,
    /// Performance id of the entry stored for the result on screen.
    new_id: Option<String>,
    /// Problem to show: `replaced`, `unavailable` or `write-failed`.
    notice: Option<&'static str>,
    submitted: u64,
    /// Event ids (`highscores.*`), drained by the host.
    pub events: Vec<String>,
}

impl std::fmt::Debug for Highscores {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("Highscores").field("path", &self.path).field("pending", &self.pending).finish()
    }
}

fn load(path: &Path) -> Store {
    Store::open(path, &KNOWN_RULES.map(String::from))
}

fn damaged(store: &Store) -> bool {
    store.ranking("", RULE).is_none()
}

/// Move a damaged file to the first free `<name>.damaged[-N]`; earlier copies are kept.
fn set_aside(path: &Path) -> bool {
    (0..1000)
        .map(|n| {
            let mut p = path.as_os_str().to_owned();
            p.push(if n == 0 { ".damaged".to_string() } else { format!(".damaged-{n}") });
            PathBuf::from(p)
        })
        .find(|p| p.symlink_metadata().is_err())
        .is_some_and(|to| fs::rename(path, to).is_ok())
}

impl Highscores {
    /// Open the store in `dir`; nothing is written unless the file there is damaged.
    pub fn open(dir: &Path) -> Highscores {
        let path = dir.join(FILE);
        let mut store = load(&path);
        let (mut notice, mut events) = (None, Vec::new());
        if damaged(&store) {
            let replaced = set_aside(&path);
            if replaced {
                store = load(&path);
            }
            let what = if replaced { "replaced" } else { "unavailable" };
            notice = Some(what);
            events.push(format!("highscores.{what}"));
        }
        events.extend((0..store.dropped()).map(|_| "highscores.entry-dropped".to_string()));
        if store.seal_file().is_err() {
            events.push("highscores.write-failed".into()); // retried by the next load; the list stays usable
        }
        Highscores { path, store, pending: None, rule: RULE, new_id: None, notice, submitted: 0, events }
    }

    /// A song was scored: open the name entry when the score reaches the top list. A score of 0
    /// (nothing hit) never does.
    pub fn offer(&mut self, song: &str, score: &Score) {
        self.leave();
        self.rule = score.rule();
        let Some(list) = self.store.ranking(song, self.rule) else { return };
        // equal scores: the earlier entry stays ahead (store order)
        let rank = 1 + list.iter().take_while(|e| e.score >= score.points).count();
        if score.points > 0 && rank <= TOP {
            self.pending = Some(Pending { song: song.into(), points: score.points, difficulty: score.difficulty, rank, wheel: Wheel::new(""), rule: self.rule });
        }
    }

    /// The result screen is left: an unconfirmed entry is dropped, nothing stays highlighted.
    pub fn leave(&mut self) {
        self.pending = None;
        self.new_id = None;
        if self.notice == Some("write-failed") {
            self.notice = None;
        }
    }

    pub fn entering(&self) -> bool {
        self.pending.is_some()
    }

    /// Turn the character wheel.
    pub fn turn(&mut self, forward: bool) {
        if let Some(p) = self.pending.as_mut() {
            p.wheel.turn(forward);
        }
    }

    /// Confirm the chosen wheel position: append, delete or store the entry.
    pub fn confirm(&mut self) -> Result<(), &'static str> {
        let Some(p) = self.pending.as_mut() else { return Err("no-name-entry") };
        if p.wheel.confirm()? { self.store_pending() } else { Ok(()) }
    }

    /// Store the open entry under `name` without asking (player setup). A failed write keeps the
    /// entry open.
    pub fn submit_as(&mut self, name: &str) -> Result<(), &'static str> {
        if let Some(p) = self.pending.as_mut() {
            p.wheel.name = name.to_string();
        }
        self.store_pending()
    }

    fn store_pending(&mut self) -> Result<(), &'static str> {
        let Some(p) = self.pending.as_ref() else { return Err("no-name-entry") };
        let name = match p.wheel.name.trim() {
            "" => OPEN_MIC,
            n => n,
        };
        let now = SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default();
        self.submitted += 1;
        let id = format!("{:x}-{:x}-{}", now.as_nanos(), std::process::id(), self.submitted);
        let fields = format!(
            "{{\"performance_id\":{},\"song_hash\":{},\"player\":{},\"score\":{},\"rule_version\":{},\"difficulty\":{},\"excluded_share\":0,\"timestamp\":{}}}",
            quote(&id),
            quote(&p.song),
            quote(name),
            p.points,
            quote(p.rule),
            quote(p.difficulty),
            now.as_millis()
        );
        let fields = json::parse(&fields).map_err(|_| "highscore-invalid")?;
        let dir_ready = self.path.parent().is_none_or(|d| fs::create_dir_all(d).is_ok());
        let code = if dir_ready { self.store.submit(&fields, false) } else { SubmitCode::WriteFailed };
        if code != SubmitCode::Stored {
            // the entry stays open: the player can try again or skip
            self.notice = Some("write-failed");
            self.events.push("highscores.write-failed".into());
            return Err("highscore-write-failed");
        }
        if self.notice == Some("write-failed") {
            self.notice = None;
        }
        self.pending = None;
        self.new_id = Some(id);
        Ok(())
    }

    /// Top list of `song` under `rule`; rankings of different rule versions never mix.
    fn top(&self, song: &str, rule: &str) -> Vec<Value> {
        self.store
            .ranking(song, rule)
            .iter()
            .flatten()
            .take(TOP)
            .enumerate()
            .map(|(i, e)| {
                json!({"rank": i + 1, "name": e.player, "points": e.score, "difficulty": e.difficulty, "new": self.new_id.as_deref() == Some(e.performance_id.as_str())})
            })
            .collect()
    }

    /// Record holder and points (the list of the song's scoring mode) and the last time any of the
    /// song's keys was sung (ms since the epoch); `keys` are the song's highscore keys (one per duet voice).
    pub fn facts(&self, keys: &[String], contour: bool) -> (Option<(String, u32)>, Option<u64>) {
        let rule = if contour { crate::score::CONTOUR_RULE } else { RULE };
        let record = self.store.record(keys, rule).map(|e| (e.player.clone(), e.score));
        (record, self.store.last_sung(keys))
    }

    /// Top list of `song` and the open name entry, as reported by `state`. `older`: the lists
    /// stored under earlier rule versions, each labelled with its version, never ranked
    /// against the current one.
    pub fn view(&self, song: &str) -> Value {
        let list = self.store.ranking(song, self.rule);
        let top = self.top(song, self.rule);
        let older: Vec<Value> = KNOWN_RULES
            .iter()
            .filter(|&&r| r != self.rule)
            .map(|&r| json!({"rule": r, "top": self.top(song, r)}))
            .filter(|l| !l["top"].as_array().is_some_and(Vec::is_empty))
            .collect();
        let entry = self.pending.as_ref().filter(|p| p.song == song).map(|p| {
            let mut v = p.wheel.view();
            v["rank"] = p.rank.into();
            v["points"] = p.points.into();
            v["difficulty"] = p.difficulty.into();
            v
        });
        json!({
            "status": if list.is_some() { "ok" } else { "unavailable" },
            "rule": self.rule,
            "contour": self.rule.ends_with("-contour"),
            "notice": self.notice,
            "top": top,
            "older": older,
            "entry": entry,
        })
    }
}

#[cfg(test)]
mod tests {
    #[test]
    fn a_wheel_at_a_position_has_its_own_length_limit_and_wraps() {
        let mut w = Wheel::at("AB", 0, 3);
        assert_eq!(w.confirm(), Ok(false)); // "ABA"
        assert_eq!(w.confirm(), Err("name-full"));
        assert_eq!(Wheel::at("", 0, NAME_MAX).max, NAME_MAX);
        let n = wheel_len();
        assert_eq!(Wheel::at("", n + 2, 3).choice(), 2);
        let mut back = Wheel::at("", 0, 3);
        back.turn(false);
        assert_eq!(back.view()["choice"], DONE);
    }

    use super::*;

    fn scratch(tag: &str) -> PathBuf {
        let d = std::env::temp_dir().join(format!("usn-hsapp-{tag}-{}", std::process::id()));
        let _ = fs::remove_dir_all(&d);
        d
    }

    fn score(points: u32) -> Score {
        Score { points, notes: 1, ..Score::default() }
    }

    #[test]
    fn difficulty_survives_storage_and_reload() {
        let d = scratch("difficulty");
        let mut h = Highscores::open(&d);
        let s = Score { difficulty: "hard", ..score(4321) };
        h.offer(SONG, &s);
        assert_eq!(h.view(SONG)["entry"]["difficulty"], "hard");
        h.submit_as("SINGER").unwrap();
        drop(h);
        let h = Highscores::open(&d);
        assert_eq!(h.view(SONG)["top"][0]["difficulty"], "hard");
        assert_eq!(h.view(SONG)["rule"], "1");
        let _ = fs::remove_dir_all(d);
    }

    #[test]
    fn contour_scores_are_kept_apart_from_note_scores() {
        let d = scratch("contour");
        let mut h = Highscores::open(&d);
        let contour = |points| Score { contour: true, ..score(points) };
        h.offer(SONG, &score(900));
        h.submit_as("NOTES").unwrap();
        h.offer(SONG, &contour(9000));
        assert_eq!(h.view(SONG)["rule"], "1-contour");
        assert_eq!(h.view(SONG)["top"], json!([]), "a note score is not in the contour list");
        h.submit_as("AUTO").unwrap();
        let v = h.view(SONG);
        assert_eq!((v["rule"].as_str(), v["top"][0]["name"].as_str(), v["top"][0]["points"].as_u64()), (Some("1-contour"), Some("AUTO"), Some(9000)));
        assert_eq!(v["top"].as_array().unwrap().len(), 1);
        h.offer(SONG, &score(50));
        let v = h.view(SONG);
        assert_eq!((v["rule"].as_str(), v["top"][0]["name"].as_str()), (Some("1"), Some("NOTES")));
        assert_eq!(v["older"], json!([{"rule": "1-contour", "top": [{"rank": 1, "name": "AUTO", "points": 9000, "difficulty": "normal", "new": false}]}]));
        let stored = fs::read_to_string(d.join(FILE)).unwrap();
        assert!(stored.contains("\"rule_version\": \"1-contour\"") && stored.contains("\"rule_version\": \"1\""));
        fs::remove_dir_all(d).unwrap();
    }

    fn choose(h: &mut Highscores, id: &str) -> Result<(), &'static str> {
        for _ in 0..wheel_len() {
            if h.view(SONG)["entry"]["choice"] == id {
                return h.confirm();
            }
            h.turn(true);
        }
        panic!("{id} not on the wheel");
    }

    const SONG: &str = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";

    fn add(h: &mut Highscores, points: u32, letter: &str) {
        h.offer(SONG, &score(points));
        choose(h, letter).unwrap();
        choose(h, DONE).unwrap();
    }

    #[test]
    fn name_entry_edits_stores_and_survives_reopen() {
        let d = scratch("rt");
        let mut h = Highscores::open(&d);
        assert!(!d.exists(), "nothing is written before an entry");
        h.offer(SONG, &score(100));
        assert_eq!(choose(&mut h, " "), Err("name-empty"));
        h.turn(false); // wheel goes both ways
        for id in ["A", "B", DELETE, "Ö", " "] {
            choose(&mut h, id).unwrap();
        }
        assert_eq!(h.view(SONG)["entry"]["name"], "AÖ ");
        choose(&mut h, DONE).unwrap();
        let v = h.view(SONG);
        assert_eq!(v["top"], json!([{"rank": 1, "name": "AÖ", "points": 100, "difficulty": "normal", "new": true}]));
        assert!(v["entry"].is_null());
        let v = Highscores::open(&d).view(SONG);
        assert_eq!(v["rule"], RULE, "the list names its rule version");
        assert_eq!(v["rule"], "1");
        assert_eq!(v["top"], json!([{"rank": 1, "name": "AÖ", "points": 100, "difficulty": "normal", "new": false}]));
    }

    #[test]
    fn stored_v0_entries_stay_listed_under_their_version_and_never_rank_with_v1() {
        let d = scratch("v0");
        fs::create_dir_all(&d).unwrap();
        let old = format!(
            r#"{{"schema":"usn.highscores/0","entries":[{{"performance_id":"o1","song_hash":"{SONG}","player":"OLD","score":9000,"rule_version":"0","excluded_share":0,"timestamp":1}}]}}"#
        );
        fs::write(d.join(FILE), &old).unwrap();
        let mut h = Highscores::open(&d);
        assert!(h.events.is_empty() && h.view(SONG)["notice"].is_null());
        let v = h.view(SONG);
        assert_eq!(v["top"], json!([]));
        assert_eq!(v["older"], json!([{"rule": "0", "top": [{"rank": 1, "name": "OLD", "points": 9000, "difficulty": null, "new": false}]}]));
        add(&mut h, 100, "A"); // rank 1 of version 1 although 100 < 9000
        let v = h.view(SONG);
        assert_eq!(v["top"][0]["points"], 100);
        assert_eq!(v["older"][0]["top"][0]["name"], "OLD");
        assert!(fs::read_to_string(d.join(FILE)).unwrap().contains("\"rule_version\": \"0\""));
    }

    #[test]
    fn only_scores_that_reach_the_top_ten_open_the_entry() {
        let d = scratch("top");
        let mut h = Highscores::open(&d);
        h.offer(SONG, &score(0));
        assert!(!h.entering());
        for i in 1..=10 {
            add(&mut h, i * 100, "A");
        }
        for (points, open) in [(100, false), (99, false), (101, true), (2000, true)] {
            h.offer(SONG, &score(points));
            assert_eq!(h.entering(), open, "{points}");
        }
        add(&mut h, 1000, "Z"); // tie: behind the earlier entry
        let top = h.view(SONG)["top"].clone();
        assert_eq!(top.as_array().unwrap().len(), TOP);
        assert_eq!((&top[1]["name"], &top[1]["new"]), (&json!("Z"), &json!(true)));
        h.offer(&"b".repeat(64), &score(1));
        assert!(h.entering(), "lists are per song");
    }

    #[test]
    fn damaged_file_is_reported_kept_aside_and_replaced() {
        let d = scratch("dmg");
        fs::create_dir_all(&d).unwrap();
        for (bytes, copy) in [("garbage", "highscores.json.damaged"), ("{", "highscores.json.damaged-1")] {
            fs::write(d.join(FILE), bytes).unwrap();
            let mut h = Highscores::open(&d);
            assert_eq!(h.events, ["highscores.replaced"]);
            assert_eq!(h.view(SONG)["notice"], "replaced");
            assert_eq!(fs::read_to_string(d.join(copy)).unwrap(), bytes);
            add(&mut h, 5, "A");
            assert!(Highscores::open(&d).events.is_empty());
        }
        assert_eq!(fs::read_to_string(d.join("highscores.json.damaged")).unwrap(), "garbage");
    }

    #[test]
    fn edited_score_drops_that_entry_counts_it_and_keeps_the_others() {
        let d = scratch("seal");
        let mut h = Highscores::open(&d);
        add(&mut h, 100, "A");
        add(&mut h, 200, "B");
        add(&mut h, 300, "C");
        let text = fs::read_to_string(d.join(FILE)).unwrap();
        assert!(text.contains("usn.highscores/1") && text.matches("\"seal\"").count() == 3);
        fs::write(d.join(FILE), text.replace("\"score\": 200", "\"score\": 9999")).unwrap();
        let h = Highscores::open(&d);
        assert_eq!(h.events, ["highscores.entry-dropped"]);
        let names: Vec<_> = h.view(SONG)["top"].as_array().unwrap().iter().map(|e| e["name"].clone()).collect();
        assert_eq!(names, [json!("C"), json!("A")]);
        assert!(Highscores::open(&d).events.is_empty(), "counted once");
    }

    #[test]
    fn unsealed_legacy_file_is_sealed_once_on_first_load() {
        let d = scratch("legacy");
        fs::create_dir_all(&d).unwrap();
        let legacy = format!(
            "{{\"schema\":\"usn.highscores/0\",\"entries\":[{{\"performance_id\":\"o\",\"song_hash\":\"{SONG}\",\"player\":\"OLD\",\"score\":50,\"rule_version\":\"{RULE}\",\"excluded_share\":0,\"timestamp\":1}}]}}"
        );
        fs::write(d.join(FILE), legacy).unwrap();
        let h = Highscores::open(&d);
        assert!(h.events.is_empty());
        assert_eq!(h.view(SONG)["top"], json!([{"rank": 1, "name": "OLD", "points": 50, "difficulty": null, "new": false}]));
        let sealed = fs::read_to_string(d.join(FILE)).unwrap();
        assert!(sealed.contains("usn.highscores/1") && sealed.contains("\"seal\""));
        let again = Highscores::open(&d);
        assert!(again.events.is_empty());
        assert_eq!(fs::read_to_string(d.join(FILE)).unwrap(), sealed);
        assert_eq!(again.view(SONG)["top"][0]["name"], "OLD");
    }

    #[test]
    fn an_empty_name_stores_open_mic_and_a_given_name_is_stored_unasked() {
        let d = scratch("mic");
        let mut h = Highscores::open(&d);
        h.offer(SONG, &score(100));
        choose(&mut h, DONE).unwrap();
        h.offer(SONG, &score(50));
        h.submit_as("Spieler 2").unwrap();
        assert!(!h.entering());
        let top = h.view(SONG)["top"].clone();
        assert_eq!((&top[0]["name"], &top[1]["name"]), (&json!(OPEN_MIC), &json!("Spieler 2")));
    }

    #[test]
    fn failed_write_keeps_the_entry_open() {
        let d = scratch("ro");
        fs::create_dir_all(d.join(format!("{FILE}.tmp"))).unwrap();
        let mut h = Highscores::open(&d);
        h.offer(SONG, &score(5));
        choose(&mut h, "A").unwrap();
        assert_eq!(choose(&mut h, DONE), Err("highscore-write-failed"));
        assert!(h.entering());
        assert_eq!(h.view(SONG)["notice"], "write-failed");
        assert_eq!(h.events, ["highscores.write-failed"]);
        fs::remove_dir(d.join(format!("{FILE}.tmp"))).unwrap();
        h.confirm().unwrap();
        assert!(!h.entering() && h.view(SONG)["notice"].is_null());
    }
}
