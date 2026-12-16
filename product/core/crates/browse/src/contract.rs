// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Browse suite command contract (tests/conformance/browse/README.md): one JSON request in,
//! one JSON response out. Malformed input is an `Err`, never a panic.

use crate::json::{self, Json};
use crate::{Browse, Entry, Field};

fn opt_str(v: Option<&Json>) -> Result<Option<String>, String> {
    match v {
        None | Some(Json::Null) => Ok(None),
        Some(Json::Str(s)) => Ok(Some(s.clone())),
        _ => Err("text field must be a string or null".into()),
    }
}

fn entries(v: Option<&Json>) -> Result<Vec<Entry>, String> {
    let Some(Json::Arr(items)) = v else { return Err("entries must be a list".into()) };
    items
        .iter()
        .map(|it| {
            let Some(Json::Str(path)) = it.get("path") else { return Err("entry without path".to_string()) };
            // A non-integer year counts as missing, like the reference.
            let year = match it.get("year") {
                Some(Json::Num(n, true)) if n.abs() < 9e15 => Some(*n as i64),
                _ => None,
            };
            Ok(Entry {
                path: path.clone(),
                title: opt_str(it.get("title"))?,
                artist: opt_str(it.get("artist"))?,
                year,
                language: opt_str(it.get("language"))?,
                genre: None,
                added: None,
            })
        })
        .collect()
}

fn field(v: Option<&Json>) -> Result<Field, String> {
    match v {
        Some(Json::Str(s)) => Field::parse(s).ok_or_else(|| format!("unknown sort field: {s}")),
        _ => Err("field must be a string".into()),
    }
}

fn flag(v: Option<&Json>) -> Result<bool, String> {
    match v {
        None | Some(Json::Null) => Ok(false),
        Some(Json::Bool(b)) => Ok(*b),
        _ => Err("desc must be a boolean".into()),
    }
}

fn state(b: &Browse) -> String {
    let view: Vec<String> = b.view().into_iter().map(json::quote).collect();
    let sel = b.selected().map_or("null".to_string(), json::quote);
    format!("{{\"view\":[{}],\"selected\":{sel}}}", view.join(","))
}

pub fn respond(request: &str) -> Result<String, String> {
    let req = json::parse(request)?;
    let (f, desc) = match req.get("field") {
        None | Some(Json::Null) => (Field::Title, false),
        v => (field(v)?, flag(req.get("desc"))?),
    };
    let page = match req.get("page") {
        None | Some(Json::Null) => 10,
        Some(Json::Num(n, true)) if *n >= 1.0 && *n < 1e9 => *n as usize,
        _ => return Err("page must be an integer >= 1".into()),
    };
    let mut b = Browse::new(entries(req.get("entries"))?, f, desc, page)?;
    let mut states = vec![state(&b)];
    let ops = match req.get("ops") {
        None | Some(Json::Null) => &[][..],
        Some(Json::Arr(a)) => a,
        _ => return Err("ops must be a list".into()),
    };
    for op in ops {
        let Some(Json::Str(name)) = op.get("op") else { return Err("op without name".into()) };
        match name.as_str() {
            "up" => b.up(),
            "down" => b.down(),
            "page_up" => b.page_up(),
            "page_down" => b.page_down(),
            "jump" => match op.get("letter") {
                Some(Json::Str(s)) => b.jump(s.chars().next().ok_or("empty letter")?),
                _ => return Err("jump needs a letter".into()),
            },
            "sort" => b.sort(field(op.get("field"))?, flag(op.get("desc"))?),
            "update" => b.update(entries(op.get("entries"))?)?,
            other => return Err(format!("unknown op: {other}")),
        }
        states.push(state(&b));
    }
    Ok(format!("{{\"states\":[{}]}}", states.join(",")))
}
