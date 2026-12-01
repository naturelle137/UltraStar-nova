// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! OS-specific test code (DR-IF16 / DR-AP07): symlinks and file modes, Unix only.

#![cfg(unix)]
use super::{reasons, scratch, song, SONG};
use std::fs;
use std::path::Path;

fn symlink(target: &str, link: &Path) {
    std::os::unix::fs::symlink(target, link).unwrap();
}

fn set_mode(p: &Path, mode: u32) {
    use std::os::unix::fs::PermissionsExt;
    fs::set_permissions(p, fs::Permissions::from_mode(mode)).unwrap();
}

#[test]
fn symlinks_and_unreadable() {
    let root = scratch("links");
    song(&root, "loop-dir", SONG, Some(b"x"));
    symlink(".", &root.join("loop-dir/loop"));
    symlink("..", &root.join("loop-dir/up"));
    fs::create_dir_all(root.join("self")).unwrap();
    symlink("s.txt", &root.join("self/s.txt"));
    song(&root, "locked", SONG, Some(b"x"));
    set_mode(&root.join("locked/s.txt"), 0);
    assert_eq!(reasons(&root, "loop-dir"), (true, vec!["LIB-SYMLINK-LOOP-SKIPPED".to_string()]));
    assert_eq!(reasons(&root, "self"), (false, vec!["LIB-SYMLINK-LOOP".to_string()]));
    assert_eq!(reasons(&root, "locked"), (false, vec!["LIB-FILE-UNREADABLE".to_string()]));
    set_mode(&root.join("locked/s.txt"), 0o600);
}

