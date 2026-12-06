// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Live pitch detection for the DR-IF07 frame stream (tests/conformance/frames/).
//!
//! `Detector` is the streaming API (push samples, pull frames); `analyze` runs it over a whole
//! buffer. The walking-skeleton API uses plain YIN; `mpm` supplies the product detector with
//! ADR-0031 prototype parameters. Each method shares its streaming and offline implementation.

pub mod detector;
pub mod mpm;
pub mod json;
pub mod stream;
pub mod validate;
pub mod wav;

pub use detector::{analyze, Detector, Frame, DELAY_S, RATE_HZ};
