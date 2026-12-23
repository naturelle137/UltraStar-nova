// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! The operating-system specific part of the LAN helper (DR-IF16 / DR-AP07).

/// The kernel's IPv4 routing table as text (Linux; empty elsewhere): the directly attached networks
/// a local WLAN without default route consists of.
pub fn route_table() -> String {
    std::fs::read_to_string("/proc/net/route").unwrap_or_default()
}
