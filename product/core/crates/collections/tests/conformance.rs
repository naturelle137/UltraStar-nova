// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Runs the language-neutral collections suite (tests/conformance/collections) against the
//! library, plus robustness checks: no panic on malformed input, damaged store never overwritten.

use std::fs;
use std::path::PathBuf;

use usn_collections::json::{self, Json};

fn scratch(tag: &str) -> PathBuf {
    let d = std::env::temp_dir().join(format!("usn-coll-{tag}-{}", std::process::id()));
    let _ = fs::remove_dir_all(&d);
    fs::create_dir_all(&d).unwrap();
    d
}

fn render(j: &Json) -> String {
    match j {
        Json::Null => "null".into(),
        Json::Bool(b) => b.to_string(),
        Json::Num(n, true) => format!("{}", *n as i64),
        Json::Num(n, false) => format!("{n:?}"),
        Json::Str(s) => json::quote(s),
        Json::Arr(a) => format!("[{}]", a.iter().map(render).collect::<Vec<_>>().join(",")),
        Json::Obj(o) => format!(
            "{{{}}}",
            o.iter().map(|(k, v)| format!("{}:{}", json::quote(k), render(v))).collect::<Vec<_>>().join(",")
        ),
    }
}

#[test]
fn every_case_matches_expectation() {
    let dir = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../../tests/conformance/collections/cases");
    let mut files: Vec<PathBuf> = fs::read_dir(dir).unwrap().map(|e| e.unwrap().path()).collect();
    files.sort();
    assert!(files.len() >= 30, "suite not found");
    for f in files {
        let case = json::parse(&fs::read_to_string(&f).unwrap()).unwrap();
        let name = f.file_name().unwrap().to_string_lossy().to_string();
        let Some(Json::Arr(ops)) = case.get("ops") else { panic!("{name}: ops") };
        let stripped: Vec<Json> = ops
            .iter()
            .map(|op| match op {
                Json::Obj(o) => Json::Obj(o.iter().filter(|(k, _)| k != "expect" && k != "error").cloned().collect()),
                other => other.clone(),
            })
            .collect();
        let work = scratch("case");
        let out = usn_collections::run_request(&work.join("store.json"), &format!("{{\"ops\": {}}}", render(&Json::Arr(stripped))))
            .unwrap();
        let got = json::parse(&out).unwrap();
        let Some(Json::Arr(g)) = got.get("results") else { panic!("{name}: shape") };
        assert_eq!(g.len(), ops.len(), "{name}");
        for (i, (op, r)) in ops.iter().zip(g).enumerate() {
            let want = match op.get("error") {
                Some(e) => Json::Obj(vec![("error".into(), e.clone())]),
                None => Json::Obj(vec![("ok".into(), op.get("expect").cloned().unwrap_or(Json::Null))]),
            };
            assert_eq!(&want, r, "{name} op {i}");
        }
        let _ = fs::remove_dir_all(&work);
    }
}

#[test]
fn malformed_requests_never_panic() {
    let work = scratch("bad");
    let store = work.join("store.json");
    for bad in ["", "{", "[]", "{\"ops\": 3}", "{\"ops\": [null, 1, {}, {\"op\": 5}]}"] {
        let _ = usn_collections::run_request(&store, bad);
    }
    let req = r#"{"ops":[{"op":"create"},{"op":"create","kind":5,"name":7},{"op":"add"},{"op":"filter","facets":[1]},
        {"op":"filter","facets":{"year":1}},{"op":"group"},{"op":"rescan","songs":[1,{"id":3},{"id":"S","year":1.5e30}]},
        {"op":"reorder","list":"x","src":"a"},{"op":"members"},{"op":"x"}]}"#;
    let out = usn_collections::run_request(&store, req).unwrap();
    assert!(out.contains("BAD_KIND") && out.contains("BAD_FACET") && out.contains("UNKNOWN_OP"), "{out}");
    let _ = fs::remove_dir_all(&work);
}

#[test]
fn damaged_store_is_reported_and_never_overwritten() {
    let work = scratch("damaged");
    let store = work.join("store.json");
    for junk in ["not json", "{}", "{\"schema\": \"usn.collections/0\", \"songs\": {}, \"lists\": {}, \"next\": -1}", ""] {
        fs::write(&store, junk).unwrap();
        let out = usn_collections::run_request(
            &store,
            r#"{"ops":[{"op":"create","kind":"collection","name":"A","as":"a"},{"op":"rescan","songs":[]},{"op":"lists"},{"op":"reopen"},{"op":"filter","facets":{}}]}"#,
        )
        .unwrap();
        assert_eq!(out.matches("STORE_DAMAGED").count(), 4, "{out}");
        assert_eq!(fs::read_to_string(&store).unwrap(), junk);
        assert!(!work.join("store.json.tmp").exists());
    }
    let _ = fs::remove_dir_all(&work);
}

#[test]
fn state_survives_a_restart_and_a_stale_temp_file_is_ignored() {
    let work = scratch("restart");
    let store = work.join("store.json");
    let first = r#"{"ops":[{"op":"rescan","songs":[{"id":"S1","artist":"Ä","year":1984}]},{"op":"create","kind":"evening","name":"E","as":"e"},{"op":"add","list":"e","song":"S1"}]}"#;
    usn_collections::run_request(&store, first).unwrap();
    fs::write(work.join("store.json.tmp"), "half writ").unwrap();
    let out = usn_collections::run_request(&store, r#"{"ops":[{"op":"lists"},{"op":"group","by":"decade"},{"op":"create","kind":"collection","name":"e","as":"x"}]}"#).unwrap();
    assert!(out.contains(r#""name": "E", "kind": "evening", "count": 1"#), "{out}");
    assert!(out.contains(r#""key": 1980"#) && out.contains("NAME_TAKEN"), "{out}");
    let _ = fs::remove_dir_all(&work);
}
