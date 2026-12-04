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

/// State of a file: a different value means the content may have changed.
#[cfg(unix)]
pub(crate) fn stamp(m: &fs::Metadata) -> String {
    use std::os::unix::fs::MetadataExt;
    format!("{}:{}.{}:{}.{}:{}:{}", m.len(), m.mtime(), m.mtime_nsec(), m.ctime(), m.ctime_nsec(), m.ino(), m.mode())
}

#[cfg(not(unix))]
pub(crate) fn stamp(m: &fs::Metadata) -> String {
    let t = m.modified().ok().and_then(|t| t.duration_since(std::time::UNIX_EPOCH).ok());
    format!("{}:{}", m.len(), t.map_or(0, |d| d.as_nanos()))
}
