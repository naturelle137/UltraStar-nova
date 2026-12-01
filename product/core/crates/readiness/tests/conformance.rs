// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Runs the language-neutral readiness suite (tests/conformance/readiness) against the library
//! contract, plus robustness checks: malformed input is an error, never a panic.

use std::fs;
use std::path::PathBuf;

use usn_readiness::contract::respond;
use usn_readiness::json::{self, Json};

fn cases() -> Vec<PathBuf> {
    let dir = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../../tests/conformance/readiness/cases");
    let mut v: Vec<PathBuf> = fs::read_dir(dir).unwrap().map(|e| e.unwrap().path()).collect();
    v.sort();
    assert!(v.len() >= 50, "suite not found");
    v
}

fn sorted_strs(v: &Json) -> Vec<String> {
    let Json::Arr(a) = v else { panic!("list expected") };
    let mut out: Vec<String> = a.iter().map(|x| if let Json::Str(s) = x { s.clone() } else { panic!() }).collect();
    out.sort();
    out
}

fn matches(key: &str, want: &Json, obs: &Json) -> bool {
    match key {
        "history_contains" => {
            let have = sorted_strs(obs.get("history").unwrap());
            sorted_strs(want).iter().all(|w| have.contains(w))
        }
        "offers" | "flags" => sorted_strs(want) == sorted_strs(obs.get(key).unwrap()),
        _ => want == obs.get(key).unwrap(),
    }
}

#[test]
fn every_case_matches_expectation() {
    for path in cases() {
        let case = json::parse(&fs::read_to_string(&path).unwrap()).unwrap();
        let Some(Json::Arr(events)) = case.get("events") else { panic!() };
        let stripped: Vec<String> = events.iter().map(|e| strip(e)).collect();
        let pipeline = match case.get("pipeline") {
            Some(Json::Str(s)) => s.as_str(),
            _ => "p1",
        };
        let req = format!("{{\"pipeline\":{},\"events\":[{}]}}", json::quote(pipeline), stripped.join(","));
        let resp = json::parse(&respond(&req).unwrap()).unwrap();
        let Some(Json::Arr(obs)) = resp.get("observations") else { panic!() };
        assert_eq!(obs.len(), events.len(), "{path:?}");
        for (i, (e, o)) in events.iter().zip(obs).enumerate() {
            if let Some(Json::Obj(exp)) = e.get("expect") {
                for (k, want) in exp {
                    // assumption cases are reported by the Python runner, not asserted here
                    if case.get("kind") == Some(&Json::Str("spec".into())) {
                        assert!(matches(k, want, o), "{path:?} event {i}: {k} expected {want:?}, got {o:?}");
                    }
                }
            }
        }
    }
}

/// Event without `expect`, re-serialised.
fn strip(e: &Json) -> String {
    fn ser(j: &Json) -> String {
        match j {
            Json::Null => "null".into(),
            Json::Bool(b) => b.to_string(),
            Json::Num(n, _) => json::float(*n),
            Json::Str(s) => json::quote(s),
            Json::Arr(a) => format!("[{}]", a.iter().map(ser).collect::<Vec<_>>().join(",")),
            Json::Obj(o) => format!(
                "{{{}}}",
                o.iter().filter(|(k, _)| k != "expect").map(|(k, v)| format!("{}:{}", json::quote(k), ser(v))).collect::<Vec<_>>().join(",")
            ),
        }
    }
    ser(e)
}

#[test]
fn malformed_requests_are_errors_not_panics() {
    for bad in [
        "", "{", "[]", "null", "{\"events\":1}", "{\"events\":[1]}", "{\"events\":[{\"op\":5}]}",
        "{\"events\":[{\"op\":\"nope\"}]}", "{\"events\":[{\"op\":\"discover_classic\"}]}",
        "{\"events\":[{\"op\":\"discover_audio\"},{\"op\":\"complete\",\"ticket\":\"t\"}]}",
        "{\"pipeline\":3,\"events\":[]}",
    ] {
        assert!(respond(bad).is_err(), "{bad:?}");
    }
    assert!(respond(&"[".repeat(100_000)).is_err());
}

#[test]
fn events_before_discovery_are_rejected_without_panic() {
    let ops = ["request", "claim", "cancel", "invalidate_source", "restart"];
    let req = format!("{{\"events\":[{}]}}", ops.map(|o| format!("{{\"op\":\"{o}\",\"ticket\":\"t\"}}")).join(","));
    let out = respond(&req).unwrap();
    assert!(out.contains("\"state\":null"), "{out}");
}
