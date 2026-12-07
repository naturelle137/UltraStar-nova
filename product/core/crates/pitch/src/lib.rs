// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Live pitch detection for the DR-IF07 frame stream (tests/conformance/frames/).
//!
//! `Detector` is the streaming API (push samples, pull frames); `analyze` runs it over a whole
//! buffer. The detector is the native MPM of ADR-0031; streaming and offline share one
//! implementation, so replay and live capture measure the same detector.

pub mod mpm;
pub mod json;
pub mod stream;
pub mod validate;
pub mod wav;

pub use mpm::{analyze, Detector, Frame, DELAY_S, RATE_HZ};
