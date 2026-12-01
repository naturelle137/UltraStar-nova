// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Song model v0 validity (DR-IF01): schema checks (tests/conformance/song-model/schema-v0.json)
//! and invariants INV-* evaluated independently, also on schema-invalid models. A check that
//! cannot run on an incomplete model is omitted. Pure Rust, no Godot dependency (ADR-0028).

mod invariants;
mod schema;

use usn_codec::json::{self, Json};

#[derive(Debug, PartialEq)]
pub struct Report {
    pub valid: bool,
    /// Violated invariant ids, in fixed order.
    pub invariants: Vec<&'static str>,
    /// Schema violations (informational; not compared by the suite).
    pub errors: Vec<String>,
}

impl Report {
    pub fn to_json(&self) -> String {
        let ids: Vec<String> = self.invariants.iter().map(|i| format!("\"{i}\"")).collect();
        format!("{{\"valid\":{},\"invariants\":[{}]}}", self.valid, ids.join(","))
    }
}

pub fn check(model: &Json) -> Report {
    let errors = schema::validate(model);
    let invariants = invariants::violated(model);
    Report { valid: errors.is_empty() && invariants.is_empty(), invariants, errors }
}

pub fn check_text(text: &str) -> Result<Report, String> {
    json::parse(text).map(|m| check(&m))
}
