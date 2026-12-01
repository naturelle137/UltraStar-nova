// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Event log conformance CLI (tests/conformance/eventlog-cases/README.md): one request object on
//! stdin (`validate`, `tl_k2`, `aggregate`), one JSON answer on stdout. Exit 0 answered, 2 on a
//! malformed request or I/O error.

use std::io::{Read, Write};
use std::process::ExitCode;

use usn_eventlog::json::{self, float, Json};
use usn_eventlog::{aggregate, read, sessions, tl_k2, Aggregate, Session, Stat};

fn opt(v: Option<i128>) -> String {
    v.map_or("null".into(), |v| v.to_string())
}

fn stat(s: &Option<Stat>) -> String {
    s.as_ref().map_or("null".into(), |s| {
        format!("{{\"median_s\":{},\"p90_s\":{},\"p90_is_max\":{}}}", float(s.median_s), float(s.p90_s), s.p90_is_max)
    })
}

fn agg(a: &Aggregate) -> String {
    format!("\"n_sessions\":{},\"n_defined\":{},\"tl_k2\":{},\"tl_k2_raw\":{}", a.n_sessions, a.n_defined, stat(&a.tl_k2), stat(&a.tl_k2_raw))
}

fn session(s: &Session) -> String {
    let reason = s.reason.map_or("null".into(), json::quote);
    format!(
        "{{\"song\":{},\"rep\":{},\"tl_k2_ms\":{},\"tl_k2_raw_ms\":{},\"reason\":{}}}",
        json::quote(&s.song),
        s.rep,
        opt(s.tl_k2_ms),
        opt(s.tl_k2_raw_ms),
        reason
    )
}

fn ms(v: Option<&Json>) -> Result<Option<f64>, String> {
    match v {
        None | Some(Json::Null) => Ok(None),
        Some(Json::Num(x, _)) => Ok(Some(*x)),
        Some(_) => Err("session value is neither number nor null".into()),
    }
}

fn answer(request: &str) -> Result<String, String> {
    let req = json::parse(request)?;
    let Some(Json::Str(op)) = req.get("op") else { return Err("missing op".into()) };
    if op == "aggregate" {
        let Some(Json::Arr(items)) = req.get("sessions") else { return Err("missing sessions".into()) };
        let pairs = items.iter().map(|s| Ok((ms(s.get("tl_k2_ms"))?, ms(s.get("tl_k2_raw_ms"))?))).collect::<Result<Vec<_>, String>>()?;
        return Ok(format!("{{{}}}", agg(&aggregate(&pairs))));
    }
    let Some(Json::Str(log)) = req.get("log") else { return Err("missing log".into()) };
    let r = read(log);
    match op.as_str() {
        "validate" => {
            let lines: Vec<String> = r.lines().iter().map(|n| n.to_string()).collect();
            Ok(format!("{{\"valid\":{},\"lines\":[{}]}}", r.valid(), lines.join(",")))
        }
        "tl_k2" if !r.valid() => Ok("{\"valid\":false}".into()),
        "tl_k2" => {
            let results: Vec<Session> = sessions(&r.entries).into_iter().map(tl_k2).collect();
            let pairs: Vec<_> = results.iter().map(|s| (s.tl_k2_ms.map(|v| v as f64), s.tl_k2_raw_ms.map(|v| v as f64))).collect();
            let rows: Vec<String> = results.iter().map(session).collect();
            Ok(format!("{{\"valid\":true,\"sessions\":[{}],{}}}", rows.join(","), agg(&aggregate(&pairs))))
        }
        _ => Err(format!("unknown op {op:?}")),
    }
}

fn main() -> ExitCode {
    let mut buf = Vec::new();
    let out = std::io::stdin()
        .read_to_end(&mut buf)
        .map_err(|e| e.to_string())
        .and_then(|_| String::from_utf8(buf).map_err(|e| e.to_string()))
        .and_then(|s| answer(&s));
    match out {
        Ok(text) => match writeln!(std::io::stdout(), "{text}") {
            Ok(()) => ExitCode::SUCCESS,
            Err(e) => {
                eprintln!("usn-eventlog: {e}");
                ExitCode::from(2)
            }
        },
        Err(e) => {
            eprintln!("usn-eventlog: bad request: {e}");
            ExitCode::from(2)
        }
    }
}
