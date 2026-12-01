// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
use usn_latcal::{estimate, parse_events};

fn periodic(off: f64) -> (Vec<f64>, Vec<f64>) {
    let c: Vec<f64> = (1..=10).map(f64::from).collect();
    let r = c.iter().map(|x| x + off).collect();
    (c, r)
}

#[test]
fn constant_offset_accepted() {
    let (c, r) = periodic(0.1);
    let rep = estimate(&c, &r);
    assert!(rep.accepted && rep.reason == "ok");
    assert!((rep.offset_ms.unwrap() - 100.0).abs() < 1e-5);
}

#[test]
fn ambiguous_offset_refused() {
    let (c, r) = periodic(0.45);
    assert_eq!(estimate(&c, &r).reason, "ambiguous_period");
}

#[test]
fn too_few_and_nonfinite_refused() {
    let (c, r) = periodic(0.1);
    assert_eq!(estimate(&c, &r[..7]).reason, "too_few");
    let mut bad = r.clone();
    bad[0] = f64::NAN;
    let rep = estimate(&c, &bad);
    assert!(!rep.accepted && rep.offset_ms.is_none());
    assert!(!estimate(&[], &[]).accepted);
    assert!(!estimate(&[1.0, 1.0, 1.0], &[1.0]).accepted);
}

#[test]
fn malformed_input_is_error_not_panic() {
    for bad in ["", "{", "[]", "{\"cues_s\": [1,]}", "{\"cues_s\": [01], \"responses_s\": []}",
        "{\"cues_s\": [1], \"responses_s\": [\"a\"]}", "{\"cues_s\": [1]}", "{} x", "\u{ff}",
        &"[".repeat(10_000)] {
        assert!(parse_events(bad.as_bytes()).is_err(), "{bad:?}");
    }
    let deep = format!("{{\"x\": {}, \"cues_s\": [], \"responses_s\": []}}", "[".repeat(10_000));
    assert!(parse_events(deep.as_bytes()).is_err());
    assert!(parse_events(b"{\"cues_s\": [1.5e0], \"responses_s\": [], \"k\": {\"a\": [null, true]}}").is_ok());
}

#[test]
fn json_report_shape() {
    let (c, r) = periodic(0.1);
    let j = estimate(&c, &r).to_json();
    assert!(j.contains("\"reason\": \"ok\"") && j.contains("\"accepted\": true"));
}
