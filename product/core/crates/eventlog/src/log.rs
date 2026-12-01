// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Reader/validator (EL-MONOTONIC, EL-LOG-START, EL-NEWLINE, EL-NO-TEXT, EL-SCHEMA), sessions,
//! TL-K2 / TL-K2.raw and their aggregation (metrics.md TL-K2, KPI-G09).

use crate::event::{Entry, Event};
use crate::json;

pub const REASON_NO_T_PLAY: &str = "RC-EL-NO-T-PLAY";
pub const REASON_NO_LINE1: &str = "RC-EL-NO-LINE1";
const MIN_PERCENTILE_SAMPLES: usize = 20;

pub struct Read {
    /// Events of the valid lines.
    pub entries: Vec<Entry>,
    /// 1-based line numbers with a message; a line may appear more than once.
    pub violations: Vec<(usize, String)>,
}

impl Read {
    pub fn valid(&self) -> bool {
        self.violations.is_empty()
    }

    /// Sorted, distinct violating line numbers.
    pub fn lines(&self) -> Vec<usize> {
        let mut v: Vec<usize> = self.violations.iter().map(|(n, _)| *n).collect();
        v.sort_unstable();
        v.dedup();
        v
    }
}

/// Parse and validate a whole log. Never panics; events of invalid lines are skipped.
pub fn read(text: &str) -> Read {
    let mut r = Read { entries: Vec::new(), violations: Vec::new() };
    if text.is_empty() {
        r.violations.push((1, "empty log".into()));
        return r;
    }
    let complete = text.ends_with('\n');
    if !complete {
        let n = text.matches('\n').count() + 1;
        r.violations.push((n, "truncated (no final newline)".into()));
    }
    let body = if complete { &text[..text.len() - 1] } else { text };
    let mut last: Option<u64> = None;
    for (i, raw) in body.split('\n').enumerate() {
        let n = i + 1;
        let entry = match json::parse(raw).map_err(|e| format!("not valid JSON ({e})")).and_then(|j| Entry::from_json(&j)) {
            Ok(e) => e,
            Err(m) => {
                r.violations.push((n, m));
                continue;
            }
        };
        if n == 1 && entry.event != Event::LogStart {
            r.violations.push((n, "first event must be log_start".into()));
        }
        if last.is_some_and(|l| entry.t_ms < l) {
            r.violations.push((n, "clock not monotonic".into()));
        }
        last = Some(entry.t_ms);
        r.entries.push(entry);
    }
    r
}

/// Events from each `t_sel` up to the next one.
pub fn sessions(entries: &[Entry]) -> Vec<&[Entry]> {
    let starts: Vec<usize> = (0..entries.len()).filter(|&i| matches!(entries[i].event, Event::TSel { .. })).collect();
    starts.iter().enumerate().map(|(k, &s)| &entries[s..starts.get(k + 1).copied().unwrap_or(entries.len())]).collect()
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Session {
    pub song: String,
    pub rep: u64,
    pub tl_k2_ms: Option<i128>,
    pub tl_k2_raw_ms: Option<i128>,
    pub reason: Option<&'static str>,
}

/// TL-K2 and TL-K2.raw of one session (`session[0]` is its `t_sel`); undefined values are `None`.
pub fn tl_k2(session: &[Entry]) -> Session {
    let Event::TSel { song, rep } = &session[0].event else { unreachable!("session starts at t_sel") };
    let mut res = Session { song: song.clone(), rep: *rep, tl_k2_ms: None, tl_k2_raw_ms: None, reason: None };
    let Some(play) = session.iter().find(|e| e.event == Event::TPlay) else {
        res.reason = Some(REASON_NO_T_PLAY);
        return res;
    };
    let shown = session.iter().find_map(|e| match e.event {
        Event::LineShown { line: 1, first_note_ms } => Some((e.t_ms, first_note_ms)),
        _ => None,
    });
    let Some((shown_t, d_intro)) = shown else {
        res.reason = Some(REASON_NO_LINE1);
        return res;
    };
    // position reaches d_intro at t_play + d_intro; a later appearance of line 1 is the stall.
    let t_line1 = (play.t_ms as i128 + d_intro as i128).max(shown_t as i128);
    let raw = t_line1 - session[0].t_ms as i128;
    res.tl_k2_raw_ms = Some(raw);
    res.tl_k2_ms = Some(raw - d_intro as i128);
    res
}

#[derive(Debug, Clone, PartialEq)]
pub struct Stat {
    pub median_s: f64,
    pub p90_s: f64,
    pub p90_is_max: bool,
}

#[derive(Debug, Clone, PartialEq)]
pub struct Aggregate {
    pub n_sessions: usize,
    pub n_defined: usize,
    pub tl_k2: Option<Stat>,
    pub tl_k2_raw: Option<Stat>,
}

fn stat(ms: Vec<f64>) -> Option<Stat> {
    if ms.is_empty() {
        return None;
    }
    let mut s: Vec<f64> = ms.iter().map(|v| v / 1000.0).collect();
    s.sort_by(f64::total_cmp);
    let n = s.len();
    let median_s = if n % 2 == 1 { s[n / 2] } else { (s[n / 2 - 1] + s[n / 2]) / 2.0 };
    let p90_is_max = n < MIN_PERCENTILE_SAMPLES;
    let rank = if p90_is_max { n } else { ((0.9 * n as f64 - 1e-12).ceil() as usize).clamp(1, n) };
    Some(Stat { median_s, p90_s: s[rank - 1], p90_is_max })
}

/// Median and p90 (KPI-G09) over the defined values of `(tl_k2_ms, tl_k2_raw_ms)` pairs, in seconds.
pub fn aggregate(sessions: &[(Option<f64>, Option<f64>)]) -> Aggregate {
    Aggregate {
        n_sessions: sessions.len(),
        n_defined: sessions.iter().filter(|s| s.0.is_some()).count(),
        tl_k2: stat(sessions.iter().filter_map(|s| s.0).collect()),
        tl_k2_raw: stat(sessions.iter().filter_map(|s| s.1).collect()),
    }
}
