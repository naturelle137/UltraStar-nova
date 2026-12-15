// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! `usn-scoring batch --song <song.json|.txt> --perf <pitch-track.json> [--voice ID] [--mode contour --contour REF]`: the
//! scoring conformance CLI contract (tests/conformance/scoring/SPEC.md). Exit 0 ok, 1 invalid
//! song/voice/track (stderr message, nothing on stdout), 2 usage/IO error.

use std::process::ExitCode;

const USAGE: &str = "usage: usn-scoring [--rules 0|1] batch --song <song.json|.txt> --perf <pitch-track.json> [--voice ID] [--mode notes|contour] [--contour <contour-ref.json>]";

fn fail(code: u8, msg: &str) -> ExitCode {
    eprintln!("usn-scoring: {msg}");
    ExitCode::from(code)
}

fn main() -> ExitCode {
    let mut args: Vec<String> = std::env::args().skip(1).collect();
    let mut rules = usn_scoring::RULE_VERSION.to_string();
    if args.first().map(String::as_str) == Some("--rules") {
        if args.len() < 2 {
            return fail(2, USAGE);
        }
        rules = args[1].clone();
        args.drain(..2);
    }
    if args.first().map(String::as_str) != Some("batch") {
        return fail(2, USAGE);
    }
    let (mut song, mut perf, mut voice, mut mode, mut contour) = (None, None, None, None, None);
    let mut it = args[1..].iter();
    while let Some(flag) = it.next() {
        let slot = match flag.as_str() {
            "--song" => &mut song,
            "--perf" => &mut perf,
            "--voice" => &mut voice,
            "--mode" => &mut mode,
            "--contour" => &mut contour,
            _ => return fail(2, USAGE),
        };
        match it.next() {
            Some(v) => *slot = Some(v.clone()),
            None => return fail(2, USAGE),
        }
    }
    let (Some(song), Some(perf)) = (song, perf) else { return fail(2, USAGE) };
    let (song_bytes, perf_bytes) = match (std::fs::read(&song), std::fs::read(&perf)) {
        (Ok(a), Ok(b)) => (a, b),
        (Err(e), _) | (_, Err(e)) => return fail(2, &e.to_string()),
    };
    let model_json = if song.to_lowercase().ends_with(".json") {
        match String::from_utf8(song_bytes) {
            Ok(s) => s,
            Err(_) => return fail(1, "song is not UTF-8"),
        }
    } else {
        match usn_codec::parse(&song_bytes) {
            r if r.status() == usn_codec::Status::Fatal => return fail(1, "cannot parse song"),
            r => match r.model_json {
                Some(m) => m,
                None => return fail(1, "cannot parse song"),
            },
        }
    };
    let reference = match (mode.as_deref().unwrap_or("notes"), contour) {
        ("notes", None) => None,
        ("contour", Some(path)) => match std::fs::read(&path) {
            Ok(b) => match String::from_utf8(b).map_err(|_| "contour is not UTF-8".to_string()).and_then(|t| usn_scoring::load_contour(&t)) {
                Ok(c) => Some(c),
                Err(e) => return fail(1, &e),
            },
            Err(e) => return fail(2, &e.to_string()),
        },
        ("contour", None) => return fail(1, "--mode contour needs --contour"),
        ("notes", Some(_)) => return fail(1, "--contour needs --mode contour"),
        _ => return fail(2, USAGE),
    };
    let result = String::from_utf8(perf_bytes)
        .map_err(|_| "pitch track is not UTF-8".to_string())
        .and_then(|p| usn_scoring::load_track(&p))
        .and_then(|t| usn_scoring::score_mode(&model_json, &t, voice.as_deref(), &rules, reference.as_ref()));
    match result {
        Ok(out) => {
            println!("{out}");
            ExitCode::SUCCESS
        }
        Err(e) => fail(1, &e),
    }
}
