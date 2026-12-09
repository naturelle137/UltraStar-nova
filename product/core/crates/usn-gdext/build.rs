// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Keep the extension mapped for the life of the process. Godot unloads it while quitting; a thread
//! of ours still finishing (a preparation worker removing its job directory, a library scan) would
//! then run unmapped code and die with SIGSEGV.
fn main() {
    if std::env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("linux") {
        println!("cargo:rustc-cdylib-link-arg=-Wl,-z,nodelete");
    }
}
