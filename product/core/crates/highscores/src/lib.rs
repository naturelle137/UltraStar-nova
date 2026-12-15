// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Highscore and personal-best store with rule versions (DR-IF08, ML-C4). Pure Rust, std only,
//! no Godot dependency (ADR-0028). CLI contract: tests/conformance/highscores/README.md.

pub mod json;
mod seal;
pub mod store;

pub use store::{Entry, Store, SubmitCode};

use json::Json;

/// Rule versions the product accepts and keeps (ADR-0034). Rankings never mix them; `1-contour`
/// is rules v1 in contour mode (a song prepared from plain audio).
pub const KNOWN_RULES: [&str; 3] = ["0", "1", "1-contour"];
use std::path::Path;

/// Runs a `{"ops": [...]}` request on the store at `path`; returns the `{"results": [...]}`
/// document. Err only for a request that is not a JSON object with an `ops` list.
pub fn run_request(path: &Path, request: &str) -> Result<String, String> {
    let doc = json::parse(request)?;
    let Some(Json::Arr(ops)) = doc.get("ops") else {
        return Err("request needs an ops list".into());
    };
    let mut store = Store::open(path, &["0".to_string()]);
    let results: Vec<String> = ops.iter().map(|op| run_op(&mut store, path, op)).collect();
    Ok(format!("{{\"results\": [{}]}}", results.join(", ")))
}

fn str_of(op: &Json, key: &str) -> Option<String> {
    match op.get(key) {
        Some(Json::Str(s)) => Some(s.clone()),
        _ => None,
    }
}

fn run_op(store: &mut Store, path: &Path, op: &Json) -> String {
    let damaged = r#"{"error": "STORE_DAMAGED"}"#.to_string();
    match str_of(op, "op").as_deref() {
        Some("open") => {
            let rules = match op.get("known_rules") {
                Some(Json::Arr(a)) => a
                    .iter()
                    .filter_map(|r| if let Json::Str(s) = r { Some(s.clone()) } else { None })
                    .collect(),
                _ => vec!["0".to_string()],
            };
            *store = Store::open(path, &rules);
            r#"{"ok": true}"#.into()
        }
        Some("submit") => {
            let aborted = matches!(op.get("aborted"), Some(Json::Bool(true)));
            let empty = Json::Obj(Vec::new());
            let fields = op.get("fields").unwrap_or(&empty);
            let code = store.submit(fields, aborted);
            format!("{{\"ok\": {}, \"code\": \"{}\"}}", code.ok(), code.name())
        }
        Some("ranking") => {
            let (Some(song), Some(rule)) = (str_of(op, "song_hash"), str_of(op, "rule_version"))
            else {
                return r#"{"ranking": []}"#.into();
            };
            match store.ranking(&song, &rule) {
                None => damaged,
                Some(list) => {
                    let items: Vec<String> = list
                        .iter()
                        .map(|e| {
                            format!(
                                "{{\"performance_id\": {}, \"score\": {}, \"partial\": {}}}",
                                json::quote(&e.performance_id),
                                e.score,
                                e.partial()
                            )
                        })
                        .collect();
                    format!("{{\"ranking\": [{}]}}", items.join(", "))
                }
            }
        }
        Some("personal_best") => {
            let (Some(song), Some(player), Some(rule)) =
                (str_of(op, "song_hash"), str_of(op, "player"), str_of(op, "rule_version"))
            else {
                return r#"{"best": null}"#.into();
            };
            match store.personal_best(&song, &player, &rule) {
                None => damaged,
                Some(None) => r#"{"best": null}"#.into(),
                Some(Some(e)) => format!("{{\"best\": {}}}", json::quote(&e.performance_id)),
            }
        }
        _ => r#"{"error": "UNKNOWN_OP"}"#.into(),
    }
}
