// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Opt-in trace of the song's output and capture callbacks (`USN_AUDIO_TRACE=PATH`, diagnosis of TL-K5,
//! #749): one record per callback and per xrun or stream error, with the scheduling state of the
//! audio thread. The callback only writes into memory reserved before the stream starts and never
//! waits; the records are appended to `PATH` (JSON lines) when the stream is gone. Numbers only.

use crate::platform::{self, ThreadSched};
use std::io::Write;
use std::path::PathBuf;
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::Mutex;

/// Records kept: 85 s of 256-frame buffers, the opening of the stream and what follows it.
pub const CAPACITY: usize = 1 << 14;
/// Places of [`CAPACITY`] that plain callbacks leave free, so that xruns and errors of the whole
/// song are kept.
pub const RESERVED: usize = 1 << 10;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Kind {
    /// The stream was opened (`t_ns`: before the build, `end_ns`: after `play`).
    Open,
    /// One output callback.
    Callback,
    /// The callback came later than the stall limit (counted as an xrun).
    Gap,
    /// Capture: the buffer stamps showed lost or repeated samples (counted as an xrun).
    Stamp,
    /// The audio server or the backend reported an xrun.
    Server,
}

#[derive(Debug, Clone, Copy)]
pub struct Record {
    pub kind: Kind,
    /// Monotonic time at the start and end of what the record covers.
    pub t_ns: u64,
    pub end_ns: u64,
    pub cpu_ns: u64,
    pub frames: u32,
    /// Silent buffer before the song.
    pub lead: bool,
    /// Of the capture stream, not the song output.
    pub input: bool,
    pub sched: ThreadSched,
}

impl Record {
    /// A record of the calling thread, `t_ns` being when its work began.
    pub fn now(kind: Kind, t_ns: u64, frames: u32, lead: bool) -> Self {
        Self { kind, t_ns, end_ns: platform::monotonic_ns(), cpu_ns: platform::thread_cpu_ns(), frames, lead, input: false, sched: platform::thread_sched() }
    }

    fn line(&self) -> String {
        let kind = match self.kind {
            Kind::Open => "open",
            Kind::Callback => "callback",
            Kind::Gap => "gap",
            Kind::Stamp => "stamp",
            Kind::Server => "server",
        };
        let s = self.sched;
        format!(
            r#"{{"kind":"{kind}","t_ns":{},"end_ns":{},"cpu_ns":{},"frames":{},"lead":{},"input":{},"tid":{},"policy":{},"minflt":{},"majflt":{},"nivcsw":{}}}"#,
            self.t_ns, self.end_ns, self.cpu_ns, self.frames, self.lead, self.input, s.tid, s.policy, s.minor_faults, s.major_faults, s.preemptions
        )
    }
}

pub struct Trace {
    path: PathBuf,
    records: Mutex<Vec<Record>>,
    /// Records lost because the store was full or busy.
    dropped: AtomicU64,
}

impl Trace {
    pub fn new(path: PathBuf) -> Self {
        Self { path, records: Mutex::new(Vec::with_capacity(CAPACITY)), dropped: AtomicU64::new(0) }
    }

    /// The trace `USN_AUDIO_TRACE` asks for, if it does.
    pub fn from_env() -> Option<std::sync::Arc<Self>> {
        let path = std::env::var_os("USN_AUDIO_TRACE").filter(|p| !p.is_empty())?;
        Some(std::sync::Arc::new(Self::new(path.into())))
    }

    /// Keep `record`. No allocation, no waiting: safe in the audio callback.
    pub fn push(&self, record: Record) {
        let limit = if record.kind == Kind::Callback { CAPACITY - RESERVED } else { CAPACITY };
        match self.records.try_lock() {
            Ok(mut r) if r.len() < limit => r.push(record),
            _ => {
                self.dropped.fetch_add(1, Ordering::Relaxed);
            }
        }
    }

    fn write(&self) -> std::io::Result<()> {
        let records = self.records.lock().unwrap_or_else(|e| e.into_inner());
        let mut out = std::io::BufWriter::new(std::fs::OpenOptions::new().create(true).append(true).open(&self.path)?);
        for r in records.iter() {
            writeln!(out, "{}", r.line())?;
        }
        writeln!(out, r#"{{"kind":"end","dropped":{}}}"#, self.dropped.load(Ordering::Relaxed))?;
        out.flush()
    }
}

impl Drop for Trace {
    fn drop(&mut self) {
        if let Err(e) = self.write() {
            eprintln!("usn: USN_AUDIO_TRACE not written: {e}");
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn records_are_written_as_json_lines_when_the_trace_goes() {
        let path = std::env::temp_dir().join(format!("usn-cbtrace-{}.jsonl", std::process::id()));
        let _ = std::fs::remove_file(&path);
        let t = Trace::new(path.clone());
        t.push(Record::now(Kind::Callback, 1, 256, true));
        t.push(Record::now(Kind::Server, 2, 0, false));
        drop(t);
        let text = std::fs::read_to_string(&path).unwrap();
        let _ = std::fs::remove_file(&path);
        let rows: Vec<serde_json::Value> = text.lines().map(|l| serde_json::from_str(l).unwrap()).collect();
        assert_eq!(rows.iter().map(|r| r["kind"].as_str().unwrap()).collect::<Vec<_>>(), ["callback", "server", "end"]);
        assert_eq!((rows[0]["frames"].as_u64(), rows[0]["lead"].as_bool()), (Some(256), Some(true)));
        assert_eq!(rows[2]["dropped"], 0);
    }

    #[test]
    fn a_full_store_counts_what_it_drops_and_never_grows() {
        let t = Trace::new(std::env::temp_dir().join("usn-cbtrace-unused"));
        let r = Record::now(Kind::Callback, 0, 1, false);
        for _ in 0..CAPACITY - RESERVED + 3 {
            t.push(r);
        }
        assert_eq!(t.records.lock().unwrap().len(), CAPACITY - RESERVED);
        for _ in 0..RESERVED {
            t.push(Record { kind: Kind::Gap, ..r }); // still kept when callbacks no longer are
        }
        t.push(Record { kind: Kind::Server, ..r });
        assert_eq!(t.records.lock().unwrap().len(), CAPACITY);
        assert_eq!(t.records.lock().unwrap().capacity(), CAPACITY);
        assert_eq!(t.dropped.load(Ordering::Relaxed), 4);
        std::mem::forget(t); // nothing to write
    }
}
