// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! The readiness conformance CLI contract (tests/conformance/readiness/README.md): one request in,
//! one response out. Ticket labels are case-local names for attempts; no I/O here.

use std::collections::HashMap;

use crate::json::{self, Json};
use crate::{Artefacts, Readiness, Ticket};

fn str_of<'a>(e: &'a Json, key: &str) -> Result<&'a str, String> {
    match e.get(key) {
        Some(Json::Str(s)) => Ok(s),
        _ => Err(format!("field `{key}` must be a string")),
    }
}

fn num_of(e: &Json, key: &str) -> Result<f64, String> {
    match e.get(key) {
        Some(Json::Num(n, _)) => Ok(*n),
        _ => Err(format!("field `{key}` must be a number")),
    }
}

/// Optional boolean: absent or null = `default`.
fn bool_of(e: &Json, key: &str, default: bool) -> Result<bool, String> {
    match e.get(key) {
        None | Some(Json::Null) => Ok(default),
        Some(Json::Bool(b)) => Ok(*b),
        _ => Err(format!("field `{key}` must be a boolean")),
    }
}

fn strings_of(e: &Json, key: &str) -> Result<Option<Vec<String>>, String> {
    match e.get(key) {
        None | Some(Json::Null) => Ok(None),
        Some(Json::Arr(a)) => a
            .iter()
            .map(|x| match x {
                Json::Str(s) => Ok(s.clone()),
                _ => Err(format!("field `{key}` must hold strings")),
            })
            .collect::<Result<_, _>>()
            .map(Some),
        _ => Err(format!("field `{key}` must be a list")),
    }
}

struct Session {
    m: Readiness,
    tickets: HashMap<String, Ticket>,
}

impl Session {
    fn label(e: &Json) -> Option<&str> {
        match e.get("ticket") {
            Some(Json::Str(s)) if !s.is_empty() => Some(s),
            _ => None,
        }
    }

    fn lookup(&self, e: &Json) -> Option<Ticket> {
        Self::label(e).and_then(|l| self.tickets.get(l)).copied()
    }

    fn bind(&mut self, e: &Json, t: Option<Ticket>) {
        if let (Some(l), Some(t)) = (Self::label(e), t) {
            self.tickets.insert(l.to_string(), t);
        }
    }

    fn step(&mut self, e: &Json) -> Result<bool, String> {
        let op = str_of(e, "op")?;
        Ok(match op {
            "discover_classic" => match e.get("valid") {
                Some(Json::Bool(v)) => self.m.discover_classic(*v),
                _ => return Err("field `valid` must be a boolean".into()),
            },
            "discover_audio" => self.m.discover_audio(),
            "request" | "select_offer" => {
                let background = bool_of(e, "background", false)?;
                let r = if op == "request" {
                    self.m.request(background)
                } else {
                    self.m.select_offer(str_of(e, "offer")?, background)
                };
                r.map(|t| self.bind(e, t)).is_ok()
            }
            "claim" => {
                let t = self.m.claim();
                self.bind(e, t);
                t.is_some()
            }
            "progress" => {
                let (stage, fraction) = (str_of(e, "stage")?, num_of(e, "fraction")?);
                self.lookup(e).is_some_and(|t| self.m.report_progress(t, stage, fraction))
            }
            "complete" => {
                let art = Artefacts {
                    duration_s: num_of(e, "duration_s")?,
                    covered_s: num_of(e, "covered_s")?,
                    accompaniment_decodable: bool_of(e, "accompaniment_decodable", true)?,
                    flags: strings_of(e, "flags")?.unwrap_or_default(),
                    reason: match e.get("reason") {
                        None | Some(Json::Null) => None,
                        Some(Json::Str(s)) => Some(s.clone()),
                        _ => return Err("field `reason` must be a string".into()),
                    },
                };
                self.lookup(e).is_some_and(|t| self.m.complete(t, &art))
            }
            "fail" => {
                let reason = str_of(e, "reason")?;
                let applicable = strings_of(e, "applicable")?;
                self.lookup(e).is_some_and(|t| self.m.fail(t, reason, applicable.as_deref()))
            }
            "cancel" => self.m.cancel(),
            "set_pipeline" => {
                self.m.set_pipeline(str_of(e, "version")?);
                true
            }
            "invalidate_source" => self.m.invalidate_source(),
            "restart" => {
                let pipeline = match e.get("pipeline") {
                    None | Some(Json::Null) => None,
                    Some(Json::Str(s)) => Some(s.as_str()),
                    _ => return Err("field `pipeline` must be a string".into()),
                };
                let resume = bool_of(e, "resume", true)?;
                let current = self.m.pipeline().to_string();
                self.m.restart(resume, pipeline.unwrap_or(&current));
                // The resumed worker owns the attempt it now runs.
                let t = self.m.live_ticket();
                self.bind(e, t);
                true
            }
            _ => return Err(format!("unknown op `{op}`")),
        })
    }

    fn observe(&self, accepted: bool) -> String {
        let q = |v: &[String]| format!("[{}]", v.iter().map(|s| json::quote(s)).collect::<Vec<_>>().join(","));
        let opt = |s: Option<&str>| s.map_or("null".to_string(), json::quote);
        let (state, reason, offers, flags, playable) = match self.m.view() {
            Some(v) => (Some(v.state.as_str()), v.reason.as_deref(), v.offers.as_slice(), v.flags.as_slice(), v.state.is_playable()),
            None => (None, None, &[][..], &[][..], false),
        };
        format!(
            "{{\"accepted\":{accepted},\"state\":{},\"reason\":{},\"offers\":{},\"flags\":{},\"playable\":{playable},\"history\":{}}}",
            opt(state),
            opt(reason),
            q(offers),
            q(flags),
            q(self.m.history())
        )
    }
}

/// Handle one request text; `Err` = malformed request (the CLI exits 2).
pub fn respond(input: &str) -> Result<String, String> {
    let req = json::parse(input)?;
    let pipeline = match req.get("pipeline") {
        None | Some(Json::Null) => "p1",
        Some(Json::Str(s)) => s,
        _ => return Err("field `pipeline` must be a string".into()),
    };
    let Some(Json::Arr(events)) = req.get("events") else {
        return Err("field `events` must be a list".into());
    };
    let mut s = Session { m: Readiness::new(pipeline), tickets: HashMap::new() };
    let mut obs = Vec::with_capacity(events.len());
    for e in events {
        let accepted = s.step(e)?;
        obs.push(s.observe(accepted));
    }
    Ok(format!("{{\"schema\":\"usn.readyconf/0\",\"observations\":[{}]}}", obs.join(",")))
}
