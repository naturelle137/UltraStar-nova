// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Runs the language-neutral codec suite (tests/conformance/codec) against the library, plus
//! robustness checks: no panic on truncated or corrupted input.

use std::fs;
use std::path::PathBuf;

use usn_codec::json::{self, Json};

fn cases() -> Vec<PathBuf> {
    let dir = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../../tests/conformance/codec/cases");
    let mut v: Vec<PathBuf> = fs::read_dir(dir).unwrap().map(|e| e.unwrap().path()).collect();
    v.sort();
    assert!(v.len() >= 31, "suite not found");
    v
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

fn parse_json(s: &str) -> Json {
    json::parse(s).unwrap()
}

#[test]
fn every_case_matches_expectation() {
    for case in cases() {
        let name = case.file_name().unwrap().to_string_lossy().to_string();
        let report = usn_codec::parse(&fs::read(case.join("input.txt")).unwrap());
        let out = parse_json(&report.to_json());
        let reasons_file = case.join("expected-reasons.json");
        if reasons_file.exists() {
            let want = parse_json(&fs::read_to_string(reasons_file).unwrap());
            assert_eq!(out.get("status"), want.get("status"), "{name}");
            let codes = |j: &Json, f: fn(&Json) -> Option<String>| -> Vec<String> {
                let Some(Json::Arr(a)) = j.get("reasons") else { panic!() };
                let mut v: Vec<String> = a.iter().filter_map(f).collect();
                v.sort();
                v.dedup();
                v
            };
            let got = codes(&out, |r| match r.get("code") {
                Some(Json::Str(s)) => Some(s.clone()),
                _ => None,
            });
            let exp = codes(&want, |r| match r {
                Json::Str(s) => Some(s.clone()),
                _ => None,
            });
            assert_eq!(got, exp, "{name}");
            if report.status() == usn_codec::Status::Fatal {
                assert_eq!(out.get("model"), Some(&Json::Null), "{name}");
            }
        } else {
            let want = parse_json(&fs::read_to_string(case.join("expected.json")).unwrap());
            assert_eq!(report.status(), usn_codec::Status::Ok, "{name}: {:?}", report.reasons);
            assert!(approx(out.get("model").unwrap(), &want), "{name}: model differs");
        }
    }
}

#[test]
fn round_trip_reaches_a_write_fixed_point() {
    for case in cases() {
        if case.join("expected-reasons.json").exists() {
            continue;
        }
        let name = case.file_name().unwrap().to_string_lossy().to_string();
        let m1 = usn_codec::parse(&fs::read(case.join("input.txt")).unwrap()).model_json.unwrap();
        let t1 = usn_codec::write(&m1).unwrap_or_else(|e| panic!("{name}: {e}"));
        let r2 = usn_codec::parse(&t1);
        assert_eq!(r2.status(), usn_codec::Status::Ok, "{name}: {:?}", r2.reasons);
        let m2 = r2.model_json.unwrap();
        assert_eq!(usn_codec::write(&m2).unwrap(), t1, "{name}: not idempotent");
        // the models agree apart from provenance.source, which the writer normalises
        let (a, b) = (parse_json(&m1), parse_json(&m2));
        for k in ["metadata", "media", "timing", "voices", "segments"] {
            assert!(approx(a.get(k).unwrap(), b.get(k).unwrap()), "{name}: {k}");
        }
    }
}

#[test]
fn invalid_models_are_refused_without_panic() {
    let good = fs::read_to_string(cases()[0].join("expected.json")).ok();
    let good = good.unwrap_or_else(|| {
        let r = usn_codec::parse(&fs::read(cases().iter().find(|c| c.join("expected.json").exists()).unwrap().join("input.txt")).unwrap());
        r.model_json.unwrap()
    });
    assert!(usn_codec::write(&good).is_ok());
    for bad in [
        "",
        "{}",
        "[]",
        "null",
        &good.replace("\"usn.song-model/0\"", "\"x\""),
        &good.replace("\"kind\":\"normal\"", "\"kind\":\"yodel\""),
        &good.replacen("\"duration_s\":", "\"duration_s\":-", 1),
        &good[..good.len() / 2],
    ] {
        assert!(usn_codec::write(bad).is_err(), "{}", &bad[..bad.len().min(60)]);
    }
}

#[test]
fn no_panic_on_truncated_or_corrupted_input() {
    for case in cases() {
        let data = fs::read(case.join("input.txt")).unwrap();
        for cut in (0..data.len()).step_by(7) {
            let _ = usn_codec::parse(&data[..cut]).to_json();
        }
        for i in (0..data.len()).step_by(11) {
            let mut d = data.clone();
            d[i] = d[i].wrapping_add(0x9b);
            let _ = usn_codec::parse(&d).to_json();
        }
    }
    for junk in [&b"\xff\xfe\x00"[..], b"#BPM:99999999999999999999\n: 99999999999999999999 1 1 a\nE", b"P99999999999999999999999\n", b"#BPM:1e999\n"] {
        let _ = usn_codec::parse(junk).to_json();
    }
}
