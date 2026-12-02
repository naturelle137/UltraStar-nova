// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Classic UltraStar `.txt` codec (DR-IF02): parser/validator and writer for song model v0.
//! Pure Rust, std only, no Godot dependency (ADR-0028). CLI contract:
//! tests/conformance/codec/README.md.

pub mod json;
pub mod model;
pub mod nfc;
pub mod parse;
mod tables;
pub mod write;

pub use parse::{parse, Reason, Report, Status};
pub use write::write;
