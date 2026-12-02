// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! JSON request/response of the present-trace conformance contract
//! (tests/conformance/present-trace/README.md): one request in, one answer out.

use crate::json::{self, Json};
use crate::{tl_k7, validate, Tlk7, Violation, FRAME_TOL_MS};

fn violations(v: &[Violation]) -> String {
    let mut v = v.to_vec();
    v.sort_by_key(|(c, l)| (*l, *c));
    v.dedup();
    let rows: Vec<String> = v.iter().map(|(c, l)| format!("{{\"line\":{l},\"code\":{}}}", json::quote(c))).collect();
    format!("[{}]", rows.join(","))
}

fn opt(v: Option<f64>) -> String {
    v.map_or("null".into(), json::float)
}

/// Answer for one request; Err on a malformed request (never panics).
pub fn respond(request: &str) -> Result<String, String> {
    let req = json::parse(request)?;
    let Some(Json::Str(trace)) = req.get("trace") else { return Err("trace must be a string".into()) };
    let tol = match req.get("tolerance_ms") {
        None => FRAME_TOL_MS,
        Some(Json::Num(n, _)) => *n,
        _ => return Err("tolerance_ms must be a number".into()),
    };
    match req.get("op") {
        Some(Json::Str(op)) if op == "validate" => {
            let v = validate(trace, tol);
            Ok(format!("{{\"valid\":{},\"violations\":{}}}", v.is_empty(), violations(&v)))
        }
        Some(Json::Str(op)) if op == "tl_k7" => {
            let audio = match req.get("audio_onsets_s") {
                None => Vec::new(),
                Some(Json::Arr(a)) => a
                    .iter()
                    .map(|x| if let Json::Num(n, _) = x { Ok(*n) } else { Err("audio_onsets_s must be numbers".to_string()) })
                    .collect::<Result<_, _>>()?,
                _ => return Err("audio_onsets_s must be a list".into()),
            };
            let level = match req.get("level") {
                None => "F",
                Some(Json::Str(l)) => l.as_str(),
                _ => return Err("level must be a string".into()),
            };
            Ok(match tl_k7(trace, &audio, level, tol)? {
                Tlk7::Invalid(v) => format!("{{\"verdict\":\"invalid\",\"violations\":{}}}", violations(&v)),
                Tlk7::Result { verdict, offsets_ms, missing, max_abs_offset_ms, slope_ms_per_min, accumulated_drift_ms, uncertainty_ms } => {
                    let offs: Vec<String> = offsets_ms.into_iter().map(json::float).collect();
                    let miss: Vec<String> = missing.iter().map(usize::to_string).collect();
                    format!(
                        "{{\"verdict\":\"{verdict}\",\"offsets_ms\":[{}],\"missing\":[{}],\"max_abs_offset_ms\":{},\"slope_ms_per_min\":{},\"accumulated_drift_ms\":{},\"uncertainty_ms\":{}}}",
                        offs.join(","),
                        miss.join(","),
                        opt(max_abs_offset_ms),
                        opt(slope_ms_per_min),
                        opt(accumulated_drift_ms),
                        json::float(uncertainty_ms)
                    )
                }
            })
        }
        _ => Err("op must be validate or tl_k7".into()),
    }
}
