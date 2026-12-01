// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Runs the language-neutral audio-trace suite (tests/conformance/audio-trace) against the
//! library, plus robustness checks: malformed input yields violations, never a panic.

use std::fs;
use std::path::PathBuf;

use usn_audiotrace::json::{self, Json};
use usn_audiotrace::{report, validate};

#[test]
fn every_case_matches_expectation() {
    let dir = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../../tests/conformance/audio-trace/cases");
    let mut n = 0;
    for entry in fs::read_dir(dir).unwrap() {
        let path = entry.unwrap().path();
        let trace = fs::read(path.join("trace.jsonl")).unwrap();
        let expect = json::parse(&fs::read_to_string(path.join("expect.json")).unwrap()).unwrap();
        let out = json::parse(&report(&String::from_utf8(trace).unwrap())).unwrap();
        assert_eq!(out.get("valid"), expect.get("valid"), "{path:?}");
        let pairs = |j: &Json| {
            let Some(Json::Arr(a)) = j.get("violations") else { panic!() };
            let mut v: Vec<(String, String)> = a
                .iter()
                .map(|x| {
                    let (Some(Json::Num(l, _)), Some(Json::Str(r))) = (x.get("line"), x.get("rule")) else { panic!() };
                    (l.to_string(), r.clone())
                })
                .collect();
            v.sort();
            v.dedup();
            v
        };
        assert_eq!(pairs(&out), pairs(&expect), "{path:?}");
        n += 1;
    }
    assert!(n >= 30, "suite not found");
}

#[test]
fn malformed_input_never_panics() {
    let junk = [
        "", "\n", "\r", "{", "[]\n", "null\n", "\u{0}\n", "\u{2028}\u{85}\n", "{\"kind\":\"start\"}",
        "{\"kind\":\"start\",\"version\":0,\"period_s\":1e999}\n",
        "{\"kind\":\"start\",\"version\":0,\"period_s\":0.01}\n{\"kind\":\"sample\",\"events\":[\"\\ud800\"]}\n",
        "{\"kind\":\"start\",\"version\":0,\"period_s\":NaN}\n",
        "{\"a\":[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[[1]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]}\n",
    ];
    for j in junk {
        assert!(!validate(j).is_empty(), "{j:?}");
    }
}
