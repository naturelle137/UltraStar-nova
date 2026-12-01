// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Session behaviour over the lyric-free scoring conformance case `confidence-at-threshold`.

use usn_codec::json::{self, Json};
use usn_session::contract::respond;

fn case(file: &str) -> String {
    let p = format!("{}/../../../../tests/conformance/scoring/cases/confidence-at-threshold/{file}", env!("CARGO_MANIFEST_DIR"));
    std::fs::read_to_string(p).unwrap()
}

fn run(steps: &str) -> Json {
    let song = json::quote(&case("song.json"));
    let frames = match json::parse(&case("pitch-track.json")).unwrap().get("frames") {
        Some(Json::Arr(_)) => case("pitch-track.json"),
        _ => panic!("no frames"),
    };
    let frames = &frames[frames.find("\"frames\"").unwrap() + 8..];
    let frames = &frames[frames.find('[').unwrap()..frames.rfind(']').unwrap() + 1];
    let req = format!("{{\"model\":{song},\"frames\":{frames},\"steps\":{steps}}}");
    json::parse(&respond(&req).unwrap()).unwrap()
}

fn s<'a>(j: &'a Json, k: &str) -> &'a str {
    match j.get(k) {
        Some(Json::Str(v)) => v,
        _ => panic!("{k}"),
    }
}

fn n(j: &Json, k: &str) -> f64 {
    match j.get(k) {
        Some(Json::Num(v, _)) => *v,
        _ => panic!("{k}"),
    }
}

fn sing_all(extra: &str) -> String {
    let ticks: Vec<String> = (0..600).map(|_| r#"{"advance":10}"#.to_string()).collect();
    format!("[{}{extra}]", ticks.join(","))
}

#[test]
fn invalid_step_changes_nothing() {
    let r = run(r#"[{"advance":5},{"advance":-10},{"command":"pause"},{"command":"pause"},{"command":"resume"},{"command":"resume"}]"#);
    assert_eq!(n(&r, "song_ms"), 0.0);
    assert_eq!(n(&r, "wall_ms"), 0.0);
    assert_eq!(s(&r, "state"), "PLAYING");
}

#[test]
fn finish_scores_the_whole_take() {
    let r = run(&sing_all(r#",{"command":"finish"}"#));
    assert_eq!(s(&r, "state"), "RESULT");
    assert_eq!(n(&r, "song_ms"), 6000.0);
    let total = n(r.get("score").unwrap(), "total");
    assert!(total > 9000.0 && total <= 10000.0, "{total}");
    assert_eq!(n(&r, "running_score"), total);
}

#[test]
fn pause_is_neutral_and_freezes_song_time() {
    let plain = run(&sing_all(r#",{"command":"finish"}"#));
    let pause = r#"{"advance":10},{"command":"pause"},{"advance":30,"junk":3},{"command":"resume"}"#;
    let paused = run(&sing_all(r#",{"command":"finish"}"#).replacen(r#"{"advance":10}"#, pause, 1));
    assert_eq!(n(&paused, "dropped"), 3.0);
    assert_eq!(n(&paused, "wall_ms"), n(&plain, "wall_ms") + 30.0);
    assert_eq!(n(&paused, "song_ms"), n(&plain, "song_ms"));
    assert_eq!(n(paused.get("score").unwrap(), "total"), n(plain.get("score").unwrap(), "total"));
}

#[test]
fn abort_and_closed_session_codes() {
    let r = run(r#"[{"advance":100},{"command":"pause"},{"command":"abort"},{"advance":10},{"command":"finish"}]"#);
    assert_eq!(s(&r, "state"), "LIST");
    let Some(Json::Arr(rep)) = r.get("replies") else { panic!() };
    assert_eq!(s(&rep[3], "code"), "SESSION_ABORTED");
    assert_eq!(s(&rep[4], "code"), "SESSION_ABORTED");
    assert!(matches!(r.get("score"), Some(Json::Null)));
}

#[test]
fn paused_cannot_finish_but_restart_resets() {
    let r = run(r#"[{"advance":1000},{"command":"pause"},{"command":"finish"},{"command":"restart"}]"#);
    let Some(Json::Arr(rep)) = r.get("replies") else { panic!() };
    assert_eq!(s(&rep[2], "code"), "PAUSED_NO_FINISH");
    assert_eq!(s(&r, "state"), "PLAYING");
    assert_eq!(n(&r, "song_ms"), 0.0);
    assert_eq!(n(&r, "frames"), 0.0);
    assert_eq!(n(&r, "running_score"), 0.0);
}

#[test]
fn malformed_requests_are_errors_not_panics() {
    for req in ["", "[]", "{}", r#"{"model":"x","frames":[],"steps":[]}"#, r#"{"model":"{}","frames":[[1]],"steps":[]}"#] {
        assert!(respond(req).is_err(), "{req}");
    }
    let song = json::quote(&case("song.json"));
    for steps in [r#"[{"command":"jump"}]"#, r#"[{"advance":1.5}]"#, r#"[{}]"#, r#"[{"advance":10,"junk":-1}]"#] {
        assert!(respond(&format!("{{\"model\":{song},\"frames\":[],\"steps\":{steps}}}")).is_err(), "{steps}");
    }
}
