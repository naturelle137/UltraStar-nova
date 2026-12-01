// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! OS-specific code (DR-IF16 / DR-AP07).

use std::fs;

#[cfg(unix)]
pub(crate) fn no_read_bits(m: &fs::Metadata) -> bool {
    use std::os::unix::fs::PermissionsExt;
    m.permissions().mode() & 0o444 == 0 // the mode defines the case, also as root
}

#[cfg(not(unix))]
pub(crate) fn no_read_bits(_: &fs::Metadata) -> bool {
    false
}
