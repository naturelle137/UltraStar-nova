// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
//! Builds (or reuses) the FFmpeg LGPL libraries through `product/video/build-ffmpeg.sh`, compiles
//! the C layer against them and links them dynamically (ADR-0037).
//! `USN_FFMPEG_DIR` names an existing prefix instead (include/, lib/).
use std::path::PathBuf;
use std::process::Command;

fn main() {
    let manifest = PathBuf::from(std::env::var("CARGO_MANIFEST_DIR").unwrap());
    let script = manifest.join("../../../video/build-ffmpeg.sh");
    println!("cargo:rerun-if-changed=csrc/usn_video.c");
    println!("cargo:rerun-if-changed={}", script.display());
    println!("cargo:rerun-if-env-changed=USN_FFMPEG_DIR");
    let prefix = match std::env::var("USN_FFMPEG_DIR") {
        Ok(p) => PathBuf::from(p),
        Err(_) => {
            let out = Command::new(&script).output().unwrap_or_else(|e| panic!("{}: {e}", script.display()));
            if !out.status.success() {
                panic!("{} failed:\n{}", script.display(), String::from_utf8_lossy(&out.stderr));
            }
            let stdout = String::from_utf8_lossy(&out.stdout);
            PathBuf::from(stdout.lines().last().expect("build-ffmpeg.sh printed no prefix").trim())
        }
    };
    let lib = prefix.join("lib");
    cc::Build::new().file("csrc/usn_video.c").include(prefix.join("include")).warnings(true).compile("usn_video");
    println!("cargo:rustc-link-search=native={}", lib.display());
    for l in ["avformat", "avcodec", "swscale", "avutil"] {
        println!("cargo:rustc-link-lib=dylib={l}");
    }
    // own binaries (unit tests) load the libraries from the prefix
    println!("cargo:rustc-link-arg=-Wl,-rpath,{}", lib.display());
    println!("cargo:prefix={}", prefix.display());
}
