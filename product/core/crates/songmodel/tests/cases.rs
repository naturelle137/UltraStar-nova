// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Runs tests/conformance/song-model-cases/cases.json in-process, plus malformed-input checks.

use usn_codec::json::{self, Json};
use usn_songmodel::{check, check_text};

#[test]
fn conformance_cases() {
    let path = concat!(env!("CARGO_MANIFEST_DIR"), "/../../../../tests/conformance/song-model-cases/cases.json");
    let Json::Arr(cases) = json::parse(&std::fs::read_to_string(path).unwrap()).unwrap() else { panic!("not an array") };
    assert!(!cases.is_empty());
    for c in &cases {
        let Some(Json::Str(id)) = c.get("id") else { panic!("id") };
        let r = check(c.get("model").unwrap());
        let exp = c.get("expected").unwrap();
        assert_eq!(Some(&Json::Bool(r.valid)), exp.get("valid"), "{id}: valid");
        let Some(Json::Arr(want)) = exp.get("invariants") else { panic!("invariants") };
        let mut want: Vec<&str> = want.iter().map(|w| if let Json::Str(s) = w { s.as_str() } else { "" }).collect();
        let mut got = r.invariants.clone();
        want.sort();
        got.sort();
        assert_eq!(want, got, "{id}: invariants");
    }
}

#[test]
fn malformed_input_does_not_panic() {
    for text in ["", "{", "[]", "null", "42", "\"x\"", "{\"voices\":5}", "{\"voices\":[1,[],{\"lines\":3}]}",
        "{\"voices\":[{\"id\":[],\"lines\":[{\"notes\":[{}]}]}],\"metadata\":7,\"provenance\":[]}"] {
        if let Ok(r) = check_text(text) {
            assert!(!r.valid, "{text}");
        }
    }
    let deep = "[".repeat(100_000);
    assert!(check_text(&deep).is_err());
}
