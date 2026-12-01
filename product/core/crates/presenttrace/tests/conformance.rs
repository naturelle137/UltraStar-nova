// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Runs the language-neutral present-trace suite (tests/conformance/present-trace) against the
//! library contract, plus robustness checks: malformed input is an error or a violation, never a panic.

use std::collections::BTreeSet;
use std::fs;
use std::path::PathBuf;

use usn_presenttrace::contract::respond;
use usn_presenttrace::json::{self, Json};

fn cases() -> Vec<PathBuf> {
    let dir = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../../tests/conformance/present-trace/cases");
    let mut v: Vec<PathBuf> = fs::read_dir(dir).unwrap().map(|e| e.unwrap().path()).collect();
    v.sort();
    assert!(v.len() >= 50, "suite not found");
    v
}

fn pairs(v: &Json) -> BTreeSet<(i64, String)> {
    let Some(Json::Arr(a)) = v.get("violations") else { panic!("violations expected") };
    a.iter()
        .map(|r| match (r.get("line"), r.get("code")) {
            (Some(Json::Num(l, _)), Some(Json::Str(c))) => (*l as i64, c.clone()),
            _ => panic!(),
        })
        .collect()
}

fn nums(v: &Json) -> Vec<f64> {
    let Json::Arr(a) = v else { panic!("list expected") };
    a.iter().map(|x| if let Json::Num(n, _) = x { *n } else { panic!() }).collect()
}

fn same(got: &Json, want: &Json) -> bool {
    match (got, want) {
        (Json::Null, Json::Null) => true,
        (Json::Num(a, _), Json::Num(b, _)) => (a - b).abs() <= 0.01,
        _ => false,
    }
}

fn trace(case: &Json) -> String {
    let Some(Json::Arr(lines)) = case.get("trace_lines") else { panic!() };
    let rows: Vec<String> = lines
        .iter()
        .map(|l| match l {
            Json::Str(s) => s.clone(),
            other => ser(other),
        })
        .collect();
    let nl = case.get("final_newline") != Some(&Json::Bool(false));
    rows.join("\n") + if nl { "\n" } else { "" }
}

fn ser(j: &Json) -> String {
    match j {
        Json::Null => "null".into(),
        Json::Bool(b) => b.to_string(),
        Json::Num(n, true) => format!("{}", *n as i64),
        Json::Num(n, false) => json::float(*n),
        Json::Str(s) => json::quote(s),
        Json::Arr(a) => format!("[{}]", a.iter().map(ser).collect::<Vec<_>>().join(",")),
        Json::Obj(o) => format!("{{{}}}", o.iter().map(|(k, v)| format!("{}:{}", json::quote(k), ser(v))).collect::<Vec<_>>().join(",")),
    }
}

#[test]
fn every_case_matches_expectation() {
    for path in cases() {
        let case = json::parse(&fs::read_to_string(&path).unwrap()).unwrap();
        let mut req = vec![("op".to_string(), case.get("op").unwrap().clone()), ("trace".into(), Json::Str(trace(&case)))];
        for k in ["tolerance_ms", "audio_onsets_s", "level"] {
            if let Some(v) = case.get(k) {
                req.push((k.into(), v.clone()));
            }
        }
        let got = json::parse(&respond(&ser(&Json::Obj(req))).unwrap()).unwrap();
        let want = case.get("expect").unwrap();
        let ctx = format!("{path:?}: got {got:?}, expected {want:?}");
        if case.get("op") == Some(&Json::Str("validate".into())) {
            assert_eq!(got.get("valid"), want.get("valid"), "{ctx}");
            assert_eq!(pairs(&got), pairs(want), "{ctx}");
            continue;
        }
        assert_eq!(got.get("verdict"), want.get("verdict"), "{ctx}");
        if want.get("verdict") == Some(&Json::Str("invalid".into())) {
            assert_eq!(pairs(&got), pairs(want), "{ctx}");
            continue;
        }
        let Json::Obj(exp) = want else { panic!() };
        for (k, w) in exp.iter().filter(|(k, _)| k != "verdict") {
            let g = got.get(k).unwrap();
            let ok = match k.as_str() {
                "offsets_ms" => {
                    let (a, b) = (nums(g), nums(w));
                    a.len() == b.len() && a.iter().zip(&b).all(|(x, y)| (x - y).abs() <= 0.01)
                }
                "missing" => nums(g) == nums(w),
                _ => same(g, w),
            };
            assert!(ok, "{k}: {ctx}");
        }
    }
}

#[test]
fn malformed_requests_are_errors_not_panics() {
    for bad in [
        "", "{", "[]", "null", "{\"op\":\"validate\"}", "{\"op\":\"validate\",\"trace\":1}",
        "{\"op\":\"nope\",\"trace\":\"\"}", "{\"op\":\"validate\",\"trace\":\"\",\"tolerance_ms\":\"x\"}",
        "{\"op\":\"tl_k7\",\"trace\":\"\",\"audio_onsets_s\":[\"a\"]}", "{\"op\":\"tl_k7\",\"trace\":\"\",\"level\":\"Z\"}",
    ] {
        assert!(respond(bad).is_err(), "{bad:?}");
    }
    assert!(respond(&"[".repeat(100_000)).is_err());
}

#[test]
fn malformed_traces_are_violations_not_panics() {
    for t in ["", "\n", "{", "[[[", "null\n", "{\"kind\":\"header\"}\n", "\u{0}\u{1}", "{\"kind\":\"end\",\"t_ms\":1e999}\n"] {
        let req = format!("{{\"op\":\"validate\",\"trace\":{}}}", json::quote(t));
        assert!(respond(&req).unwrap().contains("\"valid\":false"), "{t:?}");
    }
    // huge declared counts must not allocate or loop per index
    let h = "{\"kind\":\"header\",\"version\":0,\"clock\":\"monotonic_ms\",\"frame_period_ms\":16.667,\"frame_origin_ms\":0.0,\"song_origin_ms\":0.0,\"notes\":1000000000000,\"lines\":0}\n{\"kind\":\"end\",\"t_ms\":0}\n";
    let req = format!("{{\"op\":\"tl_k7\",\"trace\":{}}}", json::quote(h));
    assert!(respond(&req).unwrap().contains("PC-NOTE-MISSING"));
}
