// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Runs the language-neutral scoring golden vectors (tests/conformance/scoring) against the
//! library; checks determinism and that malformed input errors instead of panicking.

use std::fs;
use std::path::PathBuf;

use usn_codec::json::{self, Json};

/// `cases` (rules v0) or `cases-v1`.
fn cases_in(sub: &str) -> Vec<PathBuf> {
    let dir = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../../tests/conformance/scoring").join(sub);
    let mut v: Vec<PathBuf> = fs::read_dir(dir).unwrap().map(|e| e.unwrap().path()).collect();
    v.sort();
    assert!(v.len() >= 20, "suite not found");
    v
}

fn cases() -> Vec<PathBuf> {
    cases_in("cases-v1")
}

fn approx(a: &Json, b: &Json) -> bool {
    match (a, b) {
        (Json::Num(x, _), Json::Num(y, _)) => (x - y).abs() <= 1e-6,
        (Json::Arr(x), Json::Arr(y)) => x.len() == y.len() && x.iter().zip(y).all(|(p, q)| approx(p, q)),
        (Json::Obj(x), Json::Obj(y)) => {
            x.len() == y.len() && x.iter().all(|(k, v)| y.iter().any(|(k2, v2)| k == k2 && approx(v, v2)))
        }
        _ => a == b,
    }
}

fn run(case: &PathBuf, rules: &str) -> String {
    let song = fs::read_to_string(case.join("song.json")).unwrap();
    let track = usn_scoring::load_track(&fs::read_to_string(case.join("pitch-track.json")).unwrap()).unwrap();
    usn_scoring::score_rules(&song, &track, None, rules).unwrap()
}

#[test]
fn every_vector_matches_and_is_deterministic() {
    for (sub, rules) in [("cases", "0"), ("cases-v1", "1")] {
        for case in cases_in(sub) {
            check(&case, rules);
        }
    }
    // rules v1 is the default of `score`
    let case = cases().remove(0);
    let song = fs::read_to_string(case.join("song.json")).unwrap();
    let track = usn_scoring::load_track(&fs::read_to_string(case.join("pitch-track.json")).unwrap()).unwrap();
    assert_eq!(usn_scoring::score(&song, &track, None).unwrap(), run(&case, "1"));
}

fn check(case: &PathBuf, rules: &str) {
    let name = case.file_name().unwrap().to_string_lossy().to_string();
    let out = run(case, rules);
    assert_eq!(out, run(case, rules), "{name}: not deterministic");
    let want = json::parse(&fs::read_to_string(case.join("expected-score.json")).unwrap()).unwrap();
    assert!(approx(&json::parse(&out).unwrap(), &want), "{name} (rules {rules}): differs\n{out}");
}

#[test]
fn malformed_input_errors_without_panic() {
    let case = cases().remove(0);
    let song = fs::read_to_string(case.join("song.json")).unwrap();
    let good = fs::read_to_string(case.join("pitch-track.json")).unwrap();
    let track = usn_scoring::load_track(&good).unwrap();
    for bad in [
        "",
        "{",
        "[]",
        r#"{"schema":"x","frames":[]}"#,
        r#"{"schema":"usn.pitch-track/0","frames":[[1.0,440.0]]}"#,
        r#"{"schema":"usn.pitch-track/0","frames":[[2.0,440.0,1],[1.0,440.0,1]]}"#,
        r#"{"schema":"usn.pitch-track/0","frames":[[1.0,-5.0,1]]}"#,
        r#"{"schema":"usn.pitch-track/0","frames":[[1.0,440.0,2]]}"#,
        r#"{"schema":"usn.pitch-track/0","frames":[["a",null,null]]}"#,
    ] {
        assert!(usn_scoring::load_track(bad).is_err(), "{bad:?}");
    }
    for cut in (0..song.len()).step_by(97) {
        if song.is_char_boundary(cut) {
            let _ = usn_scoring::score(&song[..cut], &track, None);
        }
    }
    assert!(usn_scoring::score(&song, &track, Some("nope")).is_err());
    assert!(usn_scoring::score("{}", &track, None).is_err());
    // empty track: everything unvoiced, still scorable
    let empty = usn_scoring::load_track(r#"{"schema":"usn.pitch-track/0","frames":[]}"#).unwrap();
    assert!(usn_scoring::score(&song, &empty, None).unwrap().contains("\"total\":0"));
}
