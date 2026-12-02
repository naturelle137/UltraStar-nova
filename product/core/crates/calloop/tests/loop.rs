// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Boundary, rejection and malformed-input checks against the scoring conformance song.

use std::fs;
use std::path::PathBuf;
use usn_codec::json::{self, Json};

fn song() -> String {
    let dir = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../../tests/conformance/scoring/cases");
    let mut v: Vec<PathBuf> = fs::read_dir(dir).unwrap().map(|e| e.unwrap().path()).collect();
    v.sort();
    fs::read_to_string(v[0].join("song.json")).unwrap()
}

fn events(offset: f64, n: usize) -> String {
    let cues: Vec<String> = (0..n).map(|i| format!("{}", i as f64)).collect();
    let resp: Vec<String> = (0..n).map(|i| format!("{}", i as f64 + offset)).collect();
    format!("{{\"cues_s\":[{}],\"responses_s\":[{}]}}", cues.join(","), resp.join(","))
}

#[test]
fn accepted_rejected_and_boundary() {
    let track = r#"{"schema":"usn.pitch-track/0","frames":[[0.1,440.0,1.0],[0.3,null,null],[2.0,440.0,1.0]]}"#;
    let out = usn_calloop::run(&song(), track, events(0.1, 12).as_bytes(), 2.0, None).unwrap();
    let rec = json::parse(&out).unwrap();
    assert_eq!(rec.get("applied_offset_ms"), Some(&Json::Num(100.0, false)));
    assert!(rec.get("compensated").is_some() && rec.get("uncompensated").is_some());
    // rejected calibration: offset 0, reason kept
    let out = usn_calloop::run(&song(), track, events(0.1, 3).as_bytes(), 2.0, None).unwrap();
    let rec = json::parse(&out).unwrap();
    assert_eq!(rec.get("applied_offset_ms"), Some(&Json::Num(0.0, false)));
    assert_eq!(rec.get("calibration").and_then(|c| c.get("reason")), Some(&Json::Str("too_few".into())));
}

#[test]
fn invalid_input_errors_without_panic() {
    let track = r#"{"schema":"usn.pitch-track/0","frames":[]}"#;
    let ev = events(0.0, 10);
    for d in [0.0, -1.0, f64::NAN, f64::INFINITY] {
        assert!(usn_calloop::run(&song(), track, ev.as_bytes(), d, None).is_err());
    }
    for bad in ["", "{", "[]", "{\"cues_s\":[1]}"] {
        assert!(usn_calloop::run(&song(), track, bad.as_bytes(), 1.0, None).is_err());
        assert!(usn_calloop::run(&song(), bad, ev.as_bytes(), 1.0, None).is_err());
        assert!(usn_calloop::run(bad, track, ev.as_bytes(), 1.0, None).is_err());
    }
    assert!(usn_calloop::run(&song(), track, ev.as_bytes(), 1.0, Some("NOPE")).is_err());
}
