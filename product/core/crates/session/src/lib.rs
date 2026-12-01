// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Sing session state machine (ML-C4, DR-AP03, DR-N27): behaviour of the reference
//! `usn.pauseloop.Session`. Integer song time in ms, advanced in multiples of `STEP_MS`; pause
//! freezes song time and drops offered input (neutral to the score); restart resets to 0; abort
//! ends in LIST, finish (not while paused) ends in RESULT. Pure Rust, std only, no Godot
//! dependency (ADR-0028). Highscore submission is not part of this crate.

pub mod contract;

use usn_codec::json::{self, float, Json};

pub const STEP_MS: i64 = 10;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum State {
    Playing,
    Paused,
    List,
    Result,
}

impl State {
    pub fn name(self) -> &'static str {
        match self {
            State::Playing => "PLAYING",
            State::Paused => "PAUSED",
            State::List => "LIST",
            State::Result => "RESULT",
        }
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Command {
    Pause,
    Resume,
    Restart,
    Abort,
    Finish,
}

impl Command {
    pub fn parse(name: &str) -> Option<Command> {
        Some(match name {
            "pause" => Command::Pause,
            "resume" => Command::Resume,
            "restart" => Command::Restart,
            "abort" => Command::Abort,
            "finish" => Command::Finish,
            _ => return None,
        })
    }
    fn name(self) -> &'static str {
        match self {
            Command::Pause => "pause",
            Command::Resume => "resume",
            Command::Restart => "restart",
            Command::Abort => "abort",
            Command::Finish => "finish",
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Reply {
    pub ok: bool,
    pub code: &'static str,
    pub state: State,
}

/// One take frame: time (s), f0 (None = unvoiced), confidence.
pub type Frame = (f64, Option<f64>, f64);

pub struct Event {
    pub wall_ms: i64,
    pub song_ms: i64,
    pub kind: &'static str,
}

pub struct Session {
    model: String,
    take: Vec<Frame>,
    wall_ms: i64,
    song_ms: i64,
    state: State,
    /// Frames accepted so far: the sorted take is consumed as a prefix (song time never decreases
    /// except on restart, which clears it).
    accepted: Vec<Frame>,
    pub dropped: usize,
    pub result: Option<(i64, i64)>,
    pub log: Vec<Event>,
}

fn track_text(frames: &[Frame]) -> String {
    let rows: Vec<String> = frames
        .iter()
        .map(|&(t, f0, c)| format!("[{},{},{}]", float(t), f0.map_or("null".into(), float), float(c)))
        .collect();
    format!("{{\"schema\":\"usn.pitch-track/0\",\"frames\":[{}]}}", rows.join(","))
}

impl Session {
    /// `model` is the song model JSON text; `frames` the take (any order, validated here).
    pub fn new(model: &str, mut frames: Vec<Frame>) -> Result<Session, String> {
        frames.sort_by(|a, b| a.0.partial_cmp(&b.0).unwrap_or(std::cmp::Ordering::Equal));
        usn_scoring::load_track(&track_text(&frames))?;
        let mut s = Session {
            model: model.to_string(),
            take: frames,
            wall_ms: 0,
            song_ms: 0,
            state: State::Playing,
            accepted: vec![],
            dropped: 0,
            result: None,
            log: vec![],
        };
        s.score()?; // invalid song model: refuse the session up front
        s.emit("start");
        Ok(s)
    }

    pub fn state(&self) -> State {
        self.state
    }
    pub fn song_ms(&self) -> i64 {
        self.song_ms
    }
    pub fn wall_ms(&self) -> i64 {
        self.wall_ms
    }
    pub fn frames(&self) -> usize {
        self.accepted.len()
    }

    fn emit(&mut self, kind: &'static str) {
        self.log.push(Event { wall_ms: self.wall_ms, song_ms: self.song_ms, kind });
    }

    fn closed(&self) -> Option<Reply> {
        let code = match self.state {
            State::List => "SESSION_ABORTED",
            State::Result => "SESSION_FINISHED",
            _ => return None,
        };
        Some(Reply { ok: false, code, state: self.state })
    }

    fn reply(&self, ok: bool, code: &'static str) -> Reply {
        Reply { ok, code, state: self.state }
    }

    /// Let `ms` of wall time pass; `junk` frames are offered input (dropped while paused).
    pub fn advance(&mut self, ms: i64, junk: usize) -> Result<Reply, String> {
        if let Some(r) = self.closed() {
            return Ok(r);
        }
        if ms < 0 || ms % STEP_MS != 0 {
            return Ok(self.reply(false, "INVALID_STEP"));
        }
        self.wall_ms = self.wall_ms.checked_add(ms).ok_or("wall time overflow")?;
        if self.state == State::Paused {
            self.dropped = self.dropped.saturating_add(junk);
            return Ok(self.reply(true, "OK"));
        }
        let upto = |ms: i64, take: &[Frame]| take.partition_point(|f| f.0 <= ms as f64 / 1000.0);
        let lo = upto(self.song_ms, &self.take);
        self.song_ms = self.song_ms.checked_add(ms).ok_or("song time overflow")?;
        let hi = upto(self.song_ms, &self.take);
        self.accepted.extend_from_slice(&self.take[lo..hi]);
        Ok(self.reply(true, "OK"))
    }

    fn score(&self) -> Result<(i64, i64), String> {
        let track = usn_scoring::load_track(&track_text(&self.accepted))?;
        let out = usn_scoring::score(&self.model, &track, None)?;
        let j = json::parse(&out)?;
        let g = |k: &str| match j.get(k) {
            Some(Json::Num(n, _)) => Ok(*n as i64),
            _ => Err(format!("score result lacks {k}")),
        };
        Ok((g("total")?, g("max_total")?))
    }

    /// Total of the frames accepted so far (0 without frames, 0 after restart).
    pub fn running_score(&self) -> Result<i64, String> {
        Ok(self.score()?.0)
    }

    pub fn command(&mut self, cmd: Command) -> Result<Reply, String> {
        if let Some(r) = self.closed() {
            return Ok(r);
        }
        match cmd {
            Command::Pause if self.state == State::Paused => return Ok(self.reply(false, "ALREADY_PAUSED")),
            Command::Pause => self.state = State::Paused,
            Command::Resume if self.state != State::Paused => return Ok(self.reply(false, "NOT_PAUSED")),
            Command::Resume => self.state = State::Playing,
            Command::Restart => {
                self.state = State::Playing;
                self.song_ms = 0;
                self.accepted.clear();
                self.dropped = 0;
            }
            Command::Abort => self.state = State::List,
            Command::Finish if self.state == State::Paused => return Ok(self.reply(false, "PAUSED_NO_FINISH")),
            Command::Finish => {
                self.result = Some(self.score()?);
                self.state = State::Result;
            }
        }
        self.emit(cmd.name());
        Ok(self.reply(true, "OK"))
    }
}
