// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Runs the language-neutral highscore suite (tests/conformance/highscores) against the library,
//! plus robustness checks: no panic on malformed requests.

use std::fs;
use std::path::PathBuf;

use usn_highscores::json::{self, Json};

fn subset(want: &Json, got: &Json) -> bool {
    match (want, got) {
        (Json::Obj(w), Json::Obj(_)) => w.iter().all(|(k, v)| got.get(k).is_some_and(|g| subset(v, g))),
        (Json::Arr(w), Json::Arr(g)) => w.len() == g.len() && w.iter().zip(g).all(|(a, b)| subset(a, b)),
        _ => want == got,
    }
}

fn scratch(tag: &str) -> PathBuf {
    let d = std::env::temp_dir().join(format!("usn-hs-{tag}-{}", std::process::id()));
    let _ = fs::remove_dir_all(&d);
    fs::create_dir_all(&d).unwrap();
    d
}

#[test]
fn every_case_matches_expectation() {
    let dir = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../../tests/conformance/highscores/cases");
    let mut files: Vec<PathBuf> = fs::read_dir(dir).unwrap().map(|e| e.unwrap().path()).collect();
    files.sort();
    assert!(files.len() >= 30, "suite not found");
    for f in files {
        let case = json::parse(&fs::read_to_string(&f).unwrap()).unwrap();
        let name = f.file_name().unwrap().to_string_lossy().to_string();
        let work = scratch("case");
        let store = work.join("store.json");
        let tmp = work.join("store.json.tmp");
        let mut before = None;
        if let Some(setup) = case.get("setup") {
            if let Some(Json::Str(s)) = setup.get("store_file") {
                fs::write(&store, s).unwrap();
                before = Some(s.clone().into_bytes());
            }
            if let Some(Json::Str(s)) = setup.get("tmp_file") {
                fs::write(&tmp, s).unwrap();
            }
            if setup.get("tmp_blocked") == Some(&Json::Bool(true)) {
                fs::create_dir(&tmp).unwrap();
            }
        }
        let ops = case.get("ops").unwrap();
        let request = format!("{{\"ops\": {}}}", render(ops));
        let out = usn_highscores::run_request(&store, &request).unwrap();
        let got = json::parse(&out).unwrap();
        let (Some(Json::Arr(g)), Some(Json::Arr(w))) = (got.get("results"), case.get("expect")) else {
            panic!("{name}: shape")
        };
        assert_eq!(g.len(), w.len(), "{name}");
        for (i, (a, b)) in w.iter().zip(g).enumerate() {
            assert!(subset(a, b), "{name} op {i}: want {a:?} got {b:?}");
        }
        match case.get("file_after") {
            Some(Json::Str(s)) if s == "absent" => assert!(!store.exists(), "{name}: store file exists"),
            Some(Json::Null) => {}
            _ => {
                if let Some(b) = before {
                    assert_eq!(fs::read(&store).unwrap(), b, "{name}: store file changed");
                }
            }
        }
        let _ = fs::remove_dir_all(&work);
    }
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
fn malformed_requests_never_panic() {
    let work = scratch("bad");
    let store = work.join("store.json");
    for bad in ["", "{", "[]", "{\"ops\": 3}", "{\"ops\": [null, 1, {}, {\"op\": 5}]}"] {
        let _ = usn_highscores::run_request(&store, bad);
    }
    let out = usn_highscores::run_request(&store, r#"{"ops":[{"op":"submit"},{"op":"submit","fields":[]},{"op":"ranking"},{"op":"x"}]}"#).unwrap();
    assert!(out.contains("INVALID_FIELD") && out.contains("UNKNOWN_OP"), "{out}");
    assert!(!store.exists());
    let _ = fs::remove_dir_all(&work);
}
