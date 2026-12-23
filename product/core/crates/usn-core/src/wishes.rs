// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Song wishes from phones (issue #833, PFS-57): the game's side of the LAN helper `usn-wishd`.
//! The helper is a process of its own and the only one that listens; the game process opens no
//! port and keeps no network API (PFS-53). The two talk over the helper's standard input and
//! output, JSON lines (the protocol is in `product/core/crates/wish/src/main.rs`):
//!
//! - the game sends the songs a guest may wish (`catalogue`) when the helper is ready and after
//!   every library scan,
//! - the helper reports `ready` with the address, an `error`, or a `wish`.
//!
//! Turning the setting off, or ending the game, ends the helper and with it the port. Nothing
//! here blocks the frame loop: lines to the helper go through a writer thread, lines from it are
//! read by another one.

use serde_json::{json, Value};
use std::io::{BufRead, BufReader, Write};
use std::process::{Child, Command, Stdio};
use std::sync::mpsc::{channel, Receiver, Sender};

/// A song as the guests see it.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct WishSong {
    pub id: String,
    pub artist: String,
    pub title: String,
    /// Absolute path of the cover picture.
    pub cover: Option<String>,
}

/// A guest wants this song.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Wish {
    pub song: String,
    pub name: String,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Status {
    Off,
    /// Started, the address is not known yet.
    Starting,
    /// Serving: the address to type on the phone (`http://<lan-ip>:<port>/?k=<token>`).
    Ready { url: String },
    /// The helper could not serve: `helper-missing`, `no-lan`, `bind-failed`, `exited`, ...
    Failed(String),
}

impl Status {
    pub fn id(&self) -> &'static str {
        match self {
            Status::Off => "off",
            Status::Starting => "starting",
            Status::Ready { .. } => "ready",
            Status::Failed(_) => "failed",
        }
    }
}

/// The QR code of an address as rows of dark modules (error correction medium, smallest version
/// that holds it); none when the text is too long for any version. Drawn by the host with a quiet
/// zone of four modules (#834).
pub fn qr_modules(text: &str) -> Option<Vec<Vec<bool>>> {
    use qrcodegen::{QrCode, QrCodeEcc};
    let code = QrCode::encode_text(text, QrCodeEcc::Medium).ok()?;
    Some((0..code.size()).map(|y| (0..code.size()).map(|x| code.get_module(x, y)).collect()).collect())
}

enum Event {
    Ready(String),
    Error(String),
    Wish(Wish),
    Closed,
}

#[derive(Debug)]
pub struct Wishes {
    /// The helper's command line (program first); empty when the build has no helper.
    command: Vec<String>,
    child: Option<Child>,
    lines: Option<Sender<String>>,
    events: Option<Receiver<Event>>,
    status: Status,
    /// The last queue line handed to the helper: an unchanged queue is not sent again.
    last_queue: Option<String>,
}

impl Default for Wishes {
    fn default() -> Self {
        Wishes { command: Vec::new(), child: None, lines: None, events: None, status: Status::Off, last_queue: None }
    }
}

impl Drop for Wishes {
    fn drop(&mut self) {
        self.stop();
    }
}

fn parse_event(line: &str) -> Option<Event> {
    let v: Value = serde_json::from_str(line).ok()?;
    if let Some(r) = v.get("ready") {
        return Some(Event::Ready(r.get("url")?.as_str()?.to_string()));
    }
    if let Some(e) = v.get("error").and_then(Value::as_str) {
        return Some(Event::Error(e.to_string()));
    }
    let w = v.get("wish")?;
    Some(Event::Wish(Wish { song: w.get("song")?.as_str()?.to_string(), name: w.get("name").and_then(Value::as_str).unwrap_or("").to_string() }))
}

/// The helper's catalogue line for these songs.
pub fn catalogue_line(songs: &[WishSong]) -> String {
    let list: Vec<Value> = songs.iter().map(|s| json!({"id": s.id, "artist": s.artist, "title": s.title, "cover": s.cover})).collect();
    json!({"catalogue": list}).to_string()
}

impl Wishes {
    /// The helper to start: program and arguments. Empty: this build has none.
    pub fn set_command(&mut self, command: Vec<String>) {
        self.command = command;
    }

    pub fn status(&self) -> &Status {
        &self.status
    }

    pub fn running(&self) -> bool {
        self.child.is_some()
    }

    /// Start the helper (nothing happens when it runs already).
    pub fn start(&mut self) {
        if self.child.is_some() {
            return;
        }
        let Some((program, args)) = self.command.split_first() else {
            self.status = Status::Failed("helper-missing".into());
            return;
        };
        let spawned = crate::platform::spawn_background(Command::new(program).args(args).stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null()));
        let mut child = match spawned {
            Ok(c) => c,
            Err(_) => {
                self.status = Status::Failed("helper-missing".into());
                return;
            }
        };
        let (Some(mut stdin), Some(stdout)) = (child.stdin.take(), child.stdout.take()) else {
            let _ = child.kill();
            let _ = child.wait();
            self.status = Status::Failed("helper-missing".into());
            return;
        };
        let (events_tx, events) = channel();
        let (lines, lines_rx) = channel::<String>();
        std::thread::spawn(move || {
            for line in BufReader::new(stdout).lines().map_while(Result::ok) {
                if let Some(ev) = parse_event(&line) {
                    if events_tx.send(ev).is_err() {
                        return;
                    }
                }
            }
            let _ = events_tx.send(Event::Closed);
        });
        std::thread::spawn(move || {
            for line in lines_rx {
                if writeln!(stdin, "{line}").and_then(|()| stdin.flush()).is_err() {
                    return;
                }
            }
            // the sender is gone: stdin closes with this thread, and the helper ends
        });
        self.child = Some(child);
        self.lines = Some(lines);
        self.events = Some(events);
        self.status = Status::Starting;
    }

    /// End the helper now; its port is closed when this returns.
    pub fn stop(&mut self) {
        self.lines = None;
        self.events = None;
        self.last_queue = None;
        if let Some(mut c) = self.child.take() {
            let _ = c.kill();
            let _ = c.wait();
        }
        self.status = Status::Off;
    }

    /// Hand the helper the songs guests may wish. Dropped while it does not run.
    pub fn send_catalogue(&self, songs: &[WishSong]) {
        if let Some(tx) = &self.lines {
            let _ = tx.send(catalogue_line(songs));
        }
    }

    /// Hand the helper what is sung now and next (`{"now","next","total"}`); the same queue twice
    /// is sent once, and a helper that became ready gets it again.
    pub fn send_queue(&mut self, queue: &Value) {
        let line = json!({"queue": queue}).to_string();
        if let (Some(tx), true) = (&self.lines, self.last_queue.as_deref() != Some(line.as_str())) {
            if tx.send(line.clone()).is_ok() {
                self.last_queue = Some(line);
            }
        }
    }

    /// Take what the helper reported since the last call: the wishes, and whether it became ready
    /// now (the game then sends the catalogue).
    pub fn poll(&mut self) -> (Vec<Wish>, bool) {
        let (mut wishes, mut became_ready) = (Vec::new(), false);
        let mut ended = None;
        if let Some(rx) = &self.events {
            for ev in rx.try_iter() {
                match ev {
                    Event::Ready(url) => {
                        became_ready = true;
                        self.last_queue = None;
                        self.status = Status::Ready { url };
                    }
                    Event::Error(code) => ended = Some(code),
                    Event::Wish(w) => wishes.push(w),
                    Event::Closed => ended = ended.or_else(|| Some("exited".into())),
                }
            }
        }
        if let Some(code) = ended {
            // reap the helper; the setting stays on and the Settings row shows why it does not serve
            self.stop();
            self.status = Status::Failed(code);
        }
        (wishes, became_ready)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::{Duration, Instant};

    fn song(id: &str) -> WishSong {
        WishSong { id: id.into(), artist: "A".into(), title: "T".into(), cover: None }
    }

    fn scratch(tag: &str) -> std::path::PathBuf {
        let d = std::env::temp_dir().join(format!("usn-wishes-{tag}-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&d);
        std::fs::create_dir_all(&d).unwrap();
        d
    }

    fn script(dir: &std::path::Path, body: &str) -> Vec<String> {
        let p = dir.join("helper.sh");
        std::fs::write(&p, format!("#!/bin/sh\n{body}\n")).unwrap();
        vec!["/bin/sh".into(), p.to_string_lossy().into_owned()]
    }

    fn wait_for(w: &mut Wishes, mut done: impl FnMut(&Wishes, &[Wish]) -> bool) -> Vec<Wish> {
        let t = Instant::now();
        let mut all = Vec::new();
        while t.elapsed() < Duration::from_secs(5) {
            let (got, _) = w.poll();
            all.extend(got);
            if done(w, &all) {
                return all;
            }
            std::thread::sleep(Duration::from_millis(10));
        }
        panic!("timeout, status {:?}", w.status());
    }

    #[test]
    fn events_are_parsed_and_the_catalogue_line_carries_the_songs() {
        assert!(matches!(parse_event(r#"{"ready":{"url":"http://1.2.3.4:5/?k=x","port":5}}"#), Some(Event::Ready(u)) if u == "http://1.2.3.4:5/?k=x"));
        assert!(matches!(parse_event(r#"{"error":"no-lan"}"#), Some(Event::Error(c)) if c == "no-lan"));
        assert!(matches!(parse_event(r#"{"wish":{"song":"a/b","name":"Eva"}}"#), Some(Event::Wish(w)) if w == Wish { song: "a/b".into(), name: "Eva".into() }));
        assert!(parse_event("garbage").is_none() && parse_event(r#"{"other":1}"#).is_none() && parse_event(r#"{"wish":{}}"#).is_none());
        let line = catalogue_line(&[WishSong { cover: Some("/x/c.jpg".into()), ..song("a/b") }, song("c")]);
        let v: Value = serde_json::from_str(&line).unwrap();
        assert_eq!(v["catalogue"][0], json!({"id": "a/b", "artist": "A", "title": "T", "cover": "/x/c.jpg"}));
        assert_eq!(v["catalogue"][1]["cover"], Value::Null);
    }

    #[test]
    fn the_qr_code_of_the_address_decodes_to_the_address() {
        let url = "http://192.168.178.23:8765/?k=abcdefghjkmn";
        let modules = qr_modules(url).unwrap();
        let n = modules.len();
        assert!((21..=45).contains(&n) && modules.iter().all(|r| r.len() == n), "a square of version 1 to 6: {n}");
        // the picture a phone sees: four modules of quiet zone, 6 pixels per module, dark on light
        let (quiet, scale) = (4, 6);
        let side = (n + 2 * quiet) * scale;
        let img = |x: usize, y: usize| {
            let (mx, my) = (x / scale, y / scale);
            let dark = mx >= quiet && my >= quiet && mx < n + quiet && my < n + quiet && modules[my - quiet][mx - quiet];
            if dark { 0u8 } else { 255 }
        };
        let mut prepared = rqrr::PreparedImage::prepare_from_greyscale(side, side, img);
        let grids = prepared.detect_grids();
        assert_eq!(grids.len(), 1);
        let (_, content) = grids[0].decode().unwrap();
        assert_eq!(content, url);
    }

    #[test]
    fn a_text_no_code_can_hold_has_no_picture() {
        assert!(qr_modules(&"x".repeat(4000)).is_none());
        assert!(qr_modules("").is_some_and(|m| !m.is_empty()));
    }

    #[test]
    fn the_queue_goes_to_the_helper_once_and_again_after_it_became_ready() {
        let d = scratch("queue");
        let got = d.join("got.txt");
        let cmd = script(&d, &format!("echo '{{\"ready\":{{\"url\":\"http://10.0.0.2:1/?k=t\",\"port\":1}}}}'\ncat >> '{}'", got.display()));
        let mut w = Wishes::default();
        w.set_command(cmd);
        w.send_queue(&json!({"now": null, "next": []}));
        assert!(w.last_queue.is_none(), "nothing is sent while no helper runs");
        w.start();
        wait_for(&mut w, |w, _| matches!(w.status(), Status::Ready { .. }));
        let q = json!({"now": {"artist": "A", "title": "T", "ready": true}, "next": [], "total": 0});
        w.send_queue(&q);
        w.send_queue(&q);
        w.send_queue(&json!({"now": null, "next": [], "total": 0}));
        let t = Instant::now();
        let text = loop {
            let text = std::fs::read_to_string(&got).unwrap_or_default();
            if text.lines().count() >= 2 || t.elapsed() > Duration::from_secs(5) {
                break text;
            }
            std::thread::sleep(Duration::from_millis(10));
        };
        assert_eq!(text.lines().count(), 2, "the repeated queue was sent once: {text}");
        assert!(text.lines().next().unwrap().contains(r#""queue""#));
        w.stop();
        std::fs::remove_dir_all(d).unwrap();
    }

    #[test]
    fn nothing_runs_until_started_and_a_missing_helper_is_a_status() {
        let mut w = Wishes::default();
        assert_eq!((w.status().clone(), w.running()), (Status::Off, false));
        w.start();
        assert_eq!(w.status(), &Status::Failed("helper-missing".into()));
        w.set_command(vec!["/nonexistent/usn-wishd".into()]);
        w.start();
        assert_eq!(w.status(), &Status::Failed("helper-missing".into()));
        w.stop();
        assert_eq!(w.status(), &Status::Off);
    }

    #[test]
    fn a_helper_reports_ready_and_wishes_receives_the_catalogue_and_ends_on_stop() {
        let d = scratch("proto");
        let got = d.join("got.txt");
        // answers with ready, copies the first input line, and wishes once it has it
        let cmd = script(
            &d,
            &format!("echo '{{\"ready\":{{\"url\":\"http://10.0.0.2:8765/?k=tok\",\"port\":8765}}}}'\nread line\necho \"$line\" > '{}'\necho '{{\"wish\":{{\"song\":\"s1\",\"name\":\"Eva\"}}}}'\ncat >/dev/null", got.display()),
        );
        let mut w = Wishes::default();
        w.set_command(cmd);
        w.start();
        assert_eq!(w.status(), &Status::Starting);
        let mut ready = false;
        wait_for(&mut w, |w, _| {
            ready = matches!(w.status(), Status::Ready { .. });
            ready
        });
        assert_eq!(w.status(), &Status::Ready { url: "http://10.0.0.2:8765/?k=tok".into() });
        w.send_catalogue(&[song("s1")]);
        let wishes = wait_for(&mut w, |_, all| !all.is_empty());
        assert_eq!(wishes, vec![Wish { song: "s1".into(), name: "Eva".into() }]);
        assert!(std::fs::read_to_string(&got).unwrap().contains(r#""id":"s1""#));
        let pid = w.child.as_ref().unwrap().id();
        w.stop();
        assert_eq!((w.status(), w.running()), (&Status::Off, false));
        let alive = Command::new("kill").args(["-0", &pid.to_string()]).stderr(Stdio::null()).status().unwrap().success();
        assert!(!alive, "the helper is gone, its port with it");
        std::fs::remove_dir_all(d).unwrap();
    }

    #[test]
    fn a_helper_error_or_exit_is_a_failed_status_and_a_start_after_it_runs_again() {
        let d = scratch("fail");
        let mut w = Wishes::default();
        w.set_command(script(&d, "echo '{\"error\":\"no-lan\"}'\nexit 1"));
        w.start();
        wait_for(&mut w, |w, _| matches!(w.status(), Status::Failed(_)));
        assert_eq!((w.status(), w.running()), (&Status::Failed("no-lan".into()), false));
        w.set_command(script(&d, "exit 0"));
        w.start();
        wait_for(&mut w, |w, _| matches!(w.status(), Status::Failed(_)));
        assert_eq!(w.status(), &Status::Failed("exited".into()));
        std::fs::remove_dir_all(d).unwrap();
    }
}
