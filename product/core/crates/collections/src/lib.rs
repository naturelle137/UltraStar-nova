// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Collections and singing-evening lists (ML-C8, DR-M23). Pure Rust, std only, no Godot
//! dependency (ADR-0028). CLI contract: tests/conformance/collections/README.md.

pub mod fold;
mod foldtab;
pub mod json;
pub mod store;

pub use store::{facet_value, Key, Kind, Reason, Scan, Store};

use json::Json;
use std::collections::HashMap;
use std::path::Path;

/// Runs a `{"ops": [...]}` request on the store at `path`; returns the `{"results": [...]}`
/// document. Err only for a request that is not a JSON object with an `ops` list. The alias
/// table lives for the request and survives `reopen`.
pub fn run_request(path: &Path, request: &str) -> Result<String, String> {
    let doc = json::parse(request)?;
    let Some(Json::Arr(ops)) = doc.get("ops") else {
        return Err("request needs an ops list".into());
    };
    let mut store = Store::open(path);
    let mut alias: HashMap<String, String> = HashMap::new();
    let results: Vec<String> = ops
        .iter()
        .map(|op| match run_op(&mut store, &mut alias, path, op) {
            Ok(v) => format!("{{\"ok\": {v}}}"),
            Err(r) => format!("{{\"error\": \"{}\"}}", r.name()),
        })
        .collect();
    Ok(format!("{{\"results\": [{}]}}", results.join(", ")))
}

fn str_of<'a>(op: &'a Json, key: &str) -> Option<&'a str> {
    match op.get(key) {
        Some(Json::Str(s)) => Some(s),
        _ => None,
    }
}

fn int_of(op: &Json, key: &str) -> Option<i64> {
    match op.get(key) {
        Some(Json::Num(n, true)) if n.abs() < 1e15 => Some(*n as i64),
        _ => None,
    }
}

fn strings(v: &[String]) -> String {
    format!("[{}]", v.iter().map(|s| json::quote(s)).collect::<Vec<_>>().join(", "))
}

fn key_json(k: &Option<Key>) -> String {
    match k {
        None => "null".into(),
        Some(Key::Text(s)) => json::quote(s),
        Some(Key::Decade(d)) => d.to_string(),
    }
}

fn run_op(
    store: &mut Store,
    alias: &mut HashMap<String, String>,
    path: &Path,
    op: &Json,
) -> Result<String, Reason> {
    let cid = |alias: &HashMap<String, String>| {
        str_of(op, "list").and_then(|a| alias.get(a)).cloned().ok_or(Reason::NoSuchList)
    };
    let song = str_of(op, "song").unwrap_or("\u{0}");
    let null = || Ok("null".to_string());
    match str_of(op, "op") {
        Some("reopen") => {
            *store = Store::open(path);
            null()
        }
        Some("rescan") => {
            let songs: &[Json] = match op.get("songs") {
                Some(Json::Arr(a)) => a,
                _ => &[],
            };
            store.rescan(songs).and_then(|()| null())
        }
        Some("create") => {
            let id = store.create(str_of(op, "kind"), str_of(op, "name").unwrap_or(""))?;
            if let Some(a) = str_of(op, "as") {
                alias.insert(a.to_string(), id);
            }
            null()
        }
        Some("rename") => {
            store.rename(&cid(alias)?, str_of(op, "name").unwrap_or("")).and_then(|()| null())
        }
        Some("delete") => store.delete(&cid(alias)?).and_then(|()| null()),
        Some("add") => {
            let has_pos = !matches!(op.get("pos"), None | Some(Json::Null));
            store.add(&cid(alias)?, song, int_of(op, "pos"), has_pos).and_then(|()| null())
        }
        Some("remove") => store.remove(&cid(alias)?, song).and_then(|()| null()),
        Some("remove_at") => store.remove_at(&cid(alias)?, int_of(op, "pos")).and_then(|()| null()),
        Some("reorder") => store
            .reorder(&cid(alias)?, int_of(op, "src"), int_of(op, "dst"))
            .and_then(|()| null()),
        Some("members") => {
            let m = store.members(&cid(alias)?)?;
            let items: Vec<String> = m
                .iter()
                .map(|(id, miss)| format!("{{\"id\": {}, \"missing\": {miss}}}", json::quote(id)))
                .collect();
            Ok(format!("[{}]", items.join(", ")))
        }
        Some("lists") => {
            let items: Vec<String> = store
                .lists()?
                .iter()
                .map(|(n, k, c)| {
                    format!("{{\"name\": {}, \"kind\": \"{}\", \"count\": {c}}}", json::quote(n), k.name())
                })
                .collect();
            Ok(format!("[{}]", items.join(", ")))
        }
        Some("filter") => {
            let facets: Vec<(String, Option<Key>)> = match op.get("facets") {
                Some(Json::Obj(o)) => o.iter().map(|(f, v)| (f.clone(), store::facet_value(f, v))).collect(),
                _ => Vec::new(),
            };
            Ok(strings(&store.filter(&facets)?))
        }
        Some("group") => {
            let groups = store.group(str_of(op, "by").unwrap_or(""))?;
            let items: Vec<String> = groups
                .iter()
                .map(|(k, ids)| format!("{{\"key\": {}, \"ids\": {}}}", key_json(k), strings(ids)))
                .collect();
            Ok(format!("[{}]", items.join(", ")))
        }
        _ => Err(Reason::UnknownOp),
    }
}
