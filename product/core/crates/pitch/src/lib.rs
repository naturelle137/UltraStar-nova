// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Live pitch detection for the DR-IF07 frame stream (tests/conformance/frames/).
//!
//! `Detector` is the streaming API (push samples, pull frames); `analyze` runs it over a whole
//! buffer. The method is plain YIN (de Cheveigné and Kawahara 2002, no postprocessing); both
//! paths share one implementation, so streaming and offline frames are identical. Std only.

pub mod detector;
pub mod json;
pub mod stream;
pub mod validate;
pub mod wav;

pub use detector::{analyze, Detector, Frame, DELAY_S, RATE_HZ};
