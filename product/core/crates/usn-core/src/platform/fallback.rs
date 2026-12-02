// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
use super::ProcessStats;
use std::path::PathBuf;

pub fn state_dir() -> PathBuf {
    std::env::temp_dir().join("usn")
}

pub fn config_dir() -> PathBuf {
    std::env::temp_dir().join("usn-config")
}

pub fn process_stats() -> Option<ProcessStats> {
    None
}
