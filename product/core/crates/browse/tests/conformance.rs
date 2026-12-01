// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Runs the language-neutral browse suite (tests/conformance/browse) against the contract and
//! checks that malformed input is an error, never a panic.

use std::fs;
use std::path::PathBuf;

use usn_browse::contract::respond;
use usn_browse::json::{self, Json};

#[test]
fn every_case_matches_expectation() {
    let dir = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../../tests/conformance/browse/cases");
    let files: Vec<_> = fs::read_dir(dir).unwrap().map(|e| e.unwrap().path()).collect();
    assert!(files.len() >= 40, "suite not found");
    for path in files {
        let case = json::parse(&fs::read_to_string(&path).unwrap()).unwrap();
        // Rebuild the request text from the parsed `input` value.
        let req = write(case.get("input").unwrap());
        let resp = json::parse(&respond(&req).unwrap()).unwrap();
        let (Some(Json::Arr(got)), Some(Json::Arr(want))) = (resp.get("states"), case.get("expected")) else {
            panic!()
        };
        assert_eq!(got.len(), want.len(), "{path:?}");
        for (g, w) in got.iter().zip(want) {
            for k in ["view", "selected"] {
                if let Some(wv) = w.get(k) {
                    assert_eq!(wv, g.get(k).unwrap(), "{path:?} {k}");
                }
            }
        }
    }
}

fn write(v: &Json) -> String {
    match v {
        Json::Null => "null".into(),
        Json::Bool(b) => b.to_string(),
        Json::Num(n, true) => format!("{}", *n as i64),
        Json::Num(n, false) => json::float(*n),
        Json::Str(s) => json::quote(s),
        Json::Arr(a) => format!("[{}]", a.iter().map(write).collect::<Vec<_>>().join(",")),
        Json::Obj(o) => format!(
            "{{{}}}",
            o.iter().map(|(k, v)| format!("{}:{}", json::quote(k), write(v))).collect::<Vec<_>>().join(",")
        ),
    }
}

#[test]
fn malformed_requests_are_errors() {
    for bad in [
        "", "[]", "{", "{\"entries\":1}", "{\"entries\":[{}]}", "{\"entries\":[],\"field\":\"x\"}",
        "{\"entries\":[],\"page\":0}", "{\"entries\":[],\"ops\":[{\"op\":\"fly\"}]}",
        "{\"entries\":[],\"ops\":[{\"op\":\"jump\"}]}", "{\"entries\":[],\"ops\":[{\"op\":\"jump\",\"letter\":\"\"}]}",
        "{\"entries\":[{\"path\":\"a\"},{\"path\":\"a\"}]}", "{\"entries\":[{\"path\":\"a\",\"title\":3}]}",
    ] {
        assert!(respond(bad).is_err(), "{bad:?}");
    }
    assert!(respond("{\"entries\":[{\"path\":\"a\",\"year\":1.5,\"title\":null}]}").is_ok());
}
