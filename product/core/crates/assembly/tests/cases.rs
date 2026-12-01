// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Runs tests/conformance/assembly/cases.json in-process, plus malformed-input checks.

use usn_assembly::{assemble_text, Outcome};
use usn_codec::json::{self, Json};

/// Structural equality; numbers compare by value (3 == 3.0), like the suite runner.
fn same(a: &Json, b: &Json) -> bool {
    match (a, b) {
        (Json::Num(x, _), Json::Num(y, _)) => x == y,
        (Json::Arr(x), Json::Arr(y)) => x.len() == y.len() && x.iter().zip(y).all(|(p, q)| same(p, q)),
        (Json::Obj(x), Json::Obj(y)) => {
            x.len() == y.len() && x.iter().all(|(k, v)| b.get(k).is_some_and(|w| same(v, w)))
        }
        _ => a == b,
    }
}

fn dump(i: &Json) -> String {
    usn_assembly::write(i)
}

#[test]
fn conformance_cases() {
    let path = concat!(env!("CARGO_MANIFEST_DIR"), "/../../../../tests/conformance/assembly/cases.json");
    let Json::Arr(cases) = json::parse(&std::fs::read_to_string(path).unwrap()).unwrap() else { panic!("not an array") };
    assert!(!cases.is_empty());
    for c in &cases {
        let Some(Json::Str(id)) = c.get("id") else { panic!("id") };
        let out = assemble_text(&dump(c.get("input").unwrap()));
        let got = json::parse(&out.to_json()).unwrap();
        assert!(same(&got, c.get("expected").unwrap()), "{id}: {}", out.to_json());
    }
}

#[test]
fn malformed_input_gives_input_invalid_without_panic() {
    for text in ["", "{", "[]", "null", "42", "\"x\"", "{\"schema\":\"usn.strands/0\",\"notes\":5}",
        "{\"schema\":\"usn.strands/0\",\"beat_grid\":{\"bpm\":1e999},\"notes\":[[]],\"syllables\":[{}]}",
        "{\"schema\":\"usn.strands/0\",\"metadata\":7,\"audio\":3,\"beat_grid\":[],\"notes\":[{}],\"syllables\":[{}]}"] {
        let Outcome { model, txt, reasons } = assemble_text(text);
        assert!(model.is_none() && txt.is_none() && !reasons.is_empty(), "{text}");
    }
}
