// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! - Keep the extension mapped for the life of the process. Godot unloads it while quitting; a
//!   thread of ours still finishing (a preparation worker removing its job directory, a library
//!   scan, a video decoder) would then run unmapped code and die with SIGSEGV.
//! - Runpath (ADR-0038): the FFmpeg libraries lie beside the extension (`product/build.sh` copies
//!   them to `godot/bin/`). Debug builds also find them in the build prefix, for the unit test
//!   binary (cargo has no link argument for library unit tests only); release builds do not carry
//!   that path.
fn main() {
    if std::env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("linux") {
        println!("cargo:rustc-cdylib-link-arg=-Wl,-z,nodelete");
    }
    println!("cargo:rustc-link-arg=-Wl,-rpath,$ORIGIN");
    println!("cargo:rerun-if-env-changed=DEP_USN_FFMPEG_PREFIX");
    if let (Ok(prefix), Ok("debug")) = (std::env::var("DEP_USN_FFMPEG_PREFIX"), std::env::var("PROFILE").as_deref()) {
        println!("cargo:rustc-link-arg=-Wl,-rpath,{prefix}/lib");
    }
}
