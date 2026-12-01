// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Append-only writer: `log_start` first, monotonic `t_ms`, one `write_all` per line.

use std::io::{self, Write};

use crate::event::{Entry, Event};

#[derive(Debug)]
pub enum WriteError {
    /// The event would make the log invalid; nothing was written.
    Invalid(String),
    Io(io::Error),
}

impl From<io::Error> for WriteError {
    fn from(e: io::Error) -> Self {
        WriteError::Io(e)
    }
}

impl std::fmt::Display for WriteError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            WriteError::Invalid(m) => write!(f, "invalid event: {m}"),
            WriteError::Io(e) => write!(f, "{e}"),
        }
    }
}

pub struct EventLog<W: Write> {
    out: W,
    last_ms: u64,
}

impl<W: Write> EventLog<W> {
    /// Starts a new log: writes the `log_start` line at `t_ms`.
    pub fn start(out: W, t_ms: u64) -> Result<Self, WriteError> {
        let mut log = EventLog { out, last_ms: t_ms };
        log.put(&Entry { t_ms, event: Event::LogStart })?;
        Ok(log)
    }

    /// Appends one event; rejects a decreasing clock, a second `log_start` or an out-of-schema
    /// field value without writing anything.
    pub fn append(&mut self, t_ms: u64, event: Event) -> Result<(), WriteError> {
        if event == Event::LogStart {
            return Err(WriteError::Invalid("log_start only as first event".into()));
        }
        if t_ms < self.last_ms {
            return Err(WriteError::Invalid(format!("clock not monotonic ({t_ms} < {})", self.last_ms)));
        }
        self.put(&Entry { t_ms, event })?;
        self.last_ms = t_ms;
        Ok(())
    }

    fn put(&mut self, e: &Entry) -> Result<(), WriteError> {
        e.event.check().map_err(WriteError::Invalid)?;
        if e.t_ms as f64 >= 9_007_199_254_740_992.0 {
            return Err(WriteError::Invalid("t_ms: out of range".into()));
        }
        let mut line = e.to_line();
        line.push('\n');
        self.out.write_all(line.as_bytes())?;
        self.out.flush()?;
        Ok(())
    }

    pub fn into_inner(self) -> W {
        self.out
    }
}
