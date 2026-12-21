// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Song wishes from phones (issue #833, PFS-57). The LAN helper `usn-wishd` is a process of its
//! own: the game process keeps no network API (PFS-53). It serves one static page and a small
//! JSON interface to guests on the same network:
//!
//! - `token`: the secret of one evening (60 random bits, compared in constant time),
//! - `limit`: token buckets per peer address and a lock-out after wrong tokens,
//! - `service`: the routes (page, search, cover, add) as a pure function of a request, the
//!   catalogue the game hands over and the wishes it gets back,
//! - `net`: the socket loop (bounded requests, deadlines, bounded connections).
//!
//! The helper reads the catalogue the game sends and answers with wishes; it never writes a
//! file, never opens a connection and never starts a process.

pub mod limit;
pub mod net;
pub mod service;
pub mod token;
