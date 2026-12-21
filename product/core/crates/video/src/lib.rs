// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Video decoding of the product (ADR-0038): FFmpeg (LGPL build, dynamically linked, dav1d for
//! AV1) behind the narrow C layer `csrc/usn_video.c`.
//!
//! - [`player::Player`]: one file played against an external clock on its own thread; reusable
//!   for the play screen's background video (PFS-42).
//! - [`stage::Stage`]: the song's video behind the play screen (issue #821).
//! - [`background::Background`]: the song selection's video preview (issue #614).

mod ffi;

pub mod ladder;

pub mod background;
pub mod player;
pub mod stage;

pub use background::{Background, Clock};
pub use stage::Stage;
pub use player::{live_decoders, Frame, Player, State, Stats};
