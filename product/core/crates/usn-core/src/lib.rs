// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! UltraStar nova product core (ADR-0028). Pure Rust, no Godot dependency: the gdext crate
//! (`usn-gdext`) only exposes these types to the scene tree.
//!
//! OS-specific code lives only in [`platform`] (DR-IF16, DR-AP07).

pub mod app;
pub mod assign;
pub mod audio;
pub mod bleed;
pub mod calibration;
pub mod capture;
#[cfg(all(feature = "device", target_os = "linux"))]
mod pw_default;
pub mod cbtrace;
pub mod clock;
pub mod collections;
pub mod control;
pub mod correction;
pub mod cover;
pub mod decode;
pub mod devices;
pub mod eventlog;
pub mod evict;
pub mod folderwrite;
pub mod genres;
pub mod highscore;
pub mod keys;
pub mod measure;
pub mod platform;
pub mod party;
pub mod players;
pub mod prefs;
pub mod prepare;
pub mod preview;
pub mod preview_start;
pub mod queue;
pub mod record;
pub mod rounds;
pub mod playback;
pub mod score;
pub mod shift;
pub mod singalong;
pub mod song;
pub mod songlist;
pub mod stems;
pub mod tags;
pub mod usdbaccount;
pub mod voice;
pub mod voicefx;
pub mod wav;
pub mod wishes;
