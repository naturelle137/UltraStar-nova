// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Runs every tests/conformance/corrections case in-process through the CLI contract, plus
//! exact-undo and malformed-input checks.

use usn_codec::json::{self, Json};
use usn_corrections::{apply, create, session, undo};

const DIR: &str = concat!(env!("CARGO_MANIFEST_DIR"), "/../../../../tests/conformance/corrections");

fn read(path: &str) -> String {
    std::fs::read_to_string(format!("{DIR}/{path}")).unwrap()
}

fn base() -> String {
    read("models/base.json")
}

#[test]
fn every_case_yields_one_result_per_op() {
    let mut n = 0;
    for entry in std::fs::read_dir(format!("{DIR}/cases")).unwrap() {
        let case = json::parse(&std::fs::read_to_string(entry.unwrap().path()).unwrap()).unwrap();
        let Some(Json::Arr(ops)) = case.get("ops") else { panic!("ops") };
        let Some(Json::Str(model)) = case.get("model") else { panic!("model") };
        let req = format!(
            "{{\"model\":{},\"song\":\"s\",\"ops\":{}}}",
            json::quote(&read(&format!("models/{model}.json"))),
            usn_corrections::ser::to_text(&Json::Arr(ops.clone()))
        );
        let out = json::parse(&session::run(&req).unwrap()).unwrap();
        let Some(Json::Arr(results)) = out.get("results") else { panic!("results") };
        assert_eq!(results.len(), ops.len());
        n += 1;
    }
    assert!(n > 40);
}

#[test]
fn undo_returns_the_original_bytes() {
    let (model, song) = (base(), b"song");
    for (op, v) in [("offset", 0.25), ("gap", 2.0), ("tempo", 1.5)] {
        let c = create(model.as_bytes(), song, op, Some(&Json::Num(v, false)), None).unwrap();
        assert!(c.manual_intervention);
        assert!(apply(model.as_bytes(), song, &c).is_ok());
        assert_eq!(undo(model.as_bytes(), song, &c).unwrap(), model.as_bytes());
        assert_eq!(apply(model.as_bytes(), b"other", &c), Err("RC-COR-IDENTITY"));
    }
}

#[test]
fn malformed_input_does_not_panic() {
    for req in ["", "{", "[]", "null", "{\"model\":1,\"song\":2,\"ops\":3}", "{\"model\":\"\",\"song\":\"\",\"ops\":[1,null,{},{\"op\":5}]}"] {
        let _ = session::run(req);
    }
    let junk = r#"{"model":"{\"voices\":5}","song":"","ops":[{"op":"create","operation":"import","as":"c","edited":"\u0000"},{"op":"export"},{"op":"apply","correction":"c"}]}"#;
    let out = session::run(junk).unwrap();
    assert!(out.contains("RC-COR-MODEL"), "{out}");
    assert!(session::run(&format!("{{\"model\":\"\",\"song\":\"\",\"ops\":{}}}", "[".repeat(100_000))).is_err());
}

#[test]
fn identity_tag_binds_song_model_and_stamp() {
    let (model, song) = (base(), b"song");
    let tag = usn_corrections::identity_tag(model.as_bytes(), song).unwrap();
    assert_eq!(tag.len(), 64);
    assert!(tag.bytes().all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase()));
    assert_eq!(usn_corrections::identity_tag(model.as_bytes(), song).unwrap(), tag);
    assert_ne!(usn_corrections::identity_tag(model.as_bytes(), b"other").unwrap(), tag);
    let restamped = model.replace("\"stamp\": \"", "\"stamp\": \"x");
    assert_ne!(restamped, model);
    assert_ne!(usn_corrections::identity_tag(restamped.as_bytes(), song).unwrap(), tag);
    assert_eq!(usn_corrections::identity_tag(read("models/no-stamp.json").as_bytes(), song), Err("RC-COR-STAMP"));
}
