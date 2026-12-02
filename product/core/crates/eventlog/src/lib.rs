// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Product event log v0 (DR-IF10 (a)): append-only writer, validator and TL-K2 / TL-K2.raw
//! aggregation. Pure Rust, std only, no Godot dependency (ADR-0028). Format:
//! tests/conformance/eventlog/; CLI contract: tests/conformance/eventlog-cases/README.md.
//! Integers above 2^53 are rejected as violations (JSON numbers are read as f64).

pub mod event;
pub mod json;
pub mod log;
pub mod writer;

pub use event::{Entry, Event, Source};
pub use log::{aggregate, read, sessions, tl_k2, Aggregate, Read, Session, Stat};
pub use writer::{EventLog, WriteError};
