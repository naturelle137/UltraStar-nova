// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! JSON request/response of the session CLI: one request in, one answer out.
//!
//! Request: `{"model":"<song model JSON text>","frames":[[t_s,f0_hz|null,conf|null],..],
//! "steps":[{"advance":MS,"junk":N},{"command":"pause|resume|restart|abort|finish"},..]}`.
//! Response: replies per step, final state, times, counters, scores and the lyric-free log.

use crate::{Command, Frame, Session};
use usn_codec::json::{self, quote, Json};

fn int(v: &Json, what: &str) -> Result<i64, String> {
    match v {
        Json::Num(n, _) if n.is_finite() && n.fract() == 0.0 && n.abs() <= 1e15 => Ok(*n as i64),
        _ => Err(format!("{what} must be an integer")),
    }
}

fn frame(f: &Json) -> Result<Frame, String> {
    let Json::Arr(f) = f else { return Err("frame must be an array".into()) };
    let [t, f0, c] = f.as_slice() else { return Err("frame must have 3 entries".into()) };
    let num = |v: &Json| match v {
        Json::Num(n, _) => Ok(*n),
        _ => Err("frame entries must be numbers or null".to_string()),
    };
    let f0 = if *f0 == Json::Null { None } else { Some(num(f0)?) };
    let c = if *c == Json::Null { 1.0 } else { num(c)? };
    Ok((num(t)?, f0, c))
}

/// Answer for one request; Err on a malformed request or invalid song/take (never panics).
pub fn respond(request: &str) -> Result<String, String> {
    let req = json::parse(request)?;
    let Some(Json::Str(model)) = req.get("model") else { return Err("model must be a string".into()) };
    let Some(Json::Arr(fr)) = req.get("frames") else { return Err("frames must be a list".into()) };
    let Some(Json::Arr(steps)) = req.get("steps") else { return Err("steps must be a list".into()) };
    let frames = fr.iter().map(frame).collect::<Result<Vec<_>, _>>()?;
    let mut s = Session::new(model, frames)?;
    let mut replies = Vec::new();
    for step in steps {
        let r = match (step.get("advance"), step.get("command")) {
            (Some(ms), None) => {
                let junk = step.get("junk").map_or(Ok(0), |j| int(j, "junk"))?;
                s.advance(int(ms, "advance")?, usize::try_from(junk).map_err(|_| "junk must be >= 0")?)?
            }
            (None, Some(Json::Str(c))) => s.command(Command::parse(c).ok_or_else(|| format!("unknown command {c:?}"))?)?,
            _ => return Err("step needs exactly one of advance or command".into()),
        };
        replies.push(format!("{{\"ok\":{},\"code\":{},\"state\":{}}}", r.ok, quote(r.code), quote(r.state.name())));
    }
    let running = s.running_score()?;
    let score = s.result.map_or("null".into(), |(t, m)| format!("{{\"total\":{t},\"max_total\":{m}}}"));
    let log: Vec<String> = s
        .log
        .iter()
        .map(|e| format!("{{\"wall_ms\":{},\"song_ms\":{},\"kind\":{}}}", e.wall_ms, e.song_ms, quote(e.kind)))
        .collect();
    Ok(format!(
        "{{\"replies\":[{}],\"state\":{},\"song_ms\":{},\"wall_ms\":{},\"dropped\":{},\"frames\":{},\"running_score\":{running},\"score\":{score},\"log\":[{}]}}",
        replies.join(","),
        quote(s.state().name()),
        s.song_ms(),
        s.wall_ms(),
        s.dropped,
        s.frames(),
        log.join(",")
    ))
}
