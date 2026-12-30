---
id: ADR-0038
title: Video decoder DR-TE04 (video part): FFmpeg LGPL build with dav1d in an own Rust/C layer
status: accepted
date: 2026-12-11
authority: cto
reversibility: medium
traces: [DR-TE04, UID-S3, UID-V1, PFS-12, PFS-30, PFS-42, VID-00, VID-02, VID-05, VID-06, VID-07, ADR-0001, ADR-0021, ADR-0027, ADR-0028, R-36, R-38]
---

## Context
- Owner request (issue #614): the focused song's video plays behind the song selection (UID-S3). Godot's built-in player is Ogg Theora only and cannot seek (VID-01); the corpus videos are H.264 (393) and AV1 (96) in MP4/MOV, no Theora (VID-00).
- The cto decision recorded in issue #614 (GOV-DR10/DR11) selects VID-06: an FFmpeg LGPL build (no GPL, no nonfree parts, dynamically linked) with dav1d for software AV1; GStreamer is the fallback if integration or admission fails. This ADR records it and how it is built.

## Decision
[DECISION] Video is decoded by FFmpeg 9.1 (libavformat, libavcodec, libavutil, libswscale) built as LGPL from the pinned, checksummed upstream source by `product/video/build-ffmpeg.sh`, with dav1d 1.5.5 (BSD-2-Clause) linked statically into libavcodec.
- Configuration: `--disable-gpl --disable-nonfree --disable-version3 --disable-autodetect --disable-everything`, then only the `file` protocol, the `mov` demuxer (MP4/M4V/MOV), the `h264` and `libdav1d` decoders, their parsers and swscale. No encoders, network, devices, filters, programs or hardware APIs. `.avi/.mkv/.webm` are not decoded (optional in #614; MPEG-4 Part 2 and VP8/VP9 add codec surface without a corpus need).
- Linking: the four FFmpeg libraries are shared objects, dynamically linked by the extension (`usn-video` crate, runpath `$ORIGIN`) and installed beside it (`product/build.sh` → `product/godot/bin/`), so users can replace them (LGPL-2.1 §6).
- Code: own narrow C layer `product/core/crates/video/csrc/usn_video.c` (open, seek to keyframe, decode, scale to RGB24) under a Rust crate `usn-video` (EUPL-1.2): `Player` decodes on its own thread against an external clock with a bounded buffer, drops late frames and seeks only when the clock leaves the decoded span; `Background` is the song selection use. `usn-core` does not link FFmpeg.
- Build: reproducible on the dev PC (toolbox `usn-dev`, packages `nasm meson samurai` in `scripts/dev/setup-distrobox.sh`) and in CI (apt `nasm meson ninja-build`, cache keyed by the script hash). Built into `${XDG_CACHE_HOME:-~/.cache}/usn-ffmpeg/<script hash>/`; no host-level install (ADR-0021). The cargo build of `usn-video` runs the script (idempotent) unless `USN_FFMPEG_DIR` names a prefix.
- Timing: video time = `#VIDEOGAP` + song time of the audio (UltraStar Deluxe semantics, VID-05); the audio is the master clock, the video's own audio is never decoded.

## Alternatives considered
| Option | Why not |
|---|---|
| Godot `VideoStreamPlayer` (VID-01) | Theora only (0/489 corpus videos), no seek |
| GStreamer with appsink (VID-03) | Plugin-set admission per codec, registry and dependency footprint; kept as fallback |
| Transcoding to Theora on import (VID-04) | Encoder admission, per-song derivatives, first-use delay; still no seek |
| Rust bindings crate (`ffmpeg-next`/`ffmpeg-sys-next`) | bindgen and FFmpeg's struct layout in our build; the C layer needs five functions |
| Distribution FFmpeg (system or toolbox package) | Build options and codec set vary per distribution, not reproducible in CI, may be GPL-configured |
| dav1d as a shared library | One more library to bundle; static linking of a BSD-2-Clause library into an LGPL one keeps relinking of FFmpeg possible |

## Consequences
- Register: rows FFmpeg (LGPL-2.1-or-later) and dav1d (BSD-2-Clause) in [third-party](../legal/third-party.md); patent status of H.264 and AV1 decoding: R-38. The decoders ship in the public GitHub releases, unscreened; R-38 stays open and holds no release (GOV-RG4).
- Distribution duties once distributed (#606 packaging, #610 notices): bundle the four `lib*.so.<major>` from `godot/bin/`, `COPYING.LGPLv2.1`, FFmpeg `LICENSE.md`, `COPYING.dav1d` and `BUILDINFO` from the build prefix; offer the corresponding source (the two pinned tarballs plus `build-ffmpeg.sh`); keep the libraries replaceable (no static FFmpeg, no stripped soname links). The debug runpath to the build prefix is not in release builds.
- Play screen video (PFS-42, issue #821): `usn_video::Stage` wraps `usn_video::Player` with the song clock.
- Measured: song selection with the preview video on the dev PC (evidence in the #614 PR); NUC behaviour and hardware decoding stay unmeasured (VID-07).
- Revisit when the decoder fails admission, a release needs other codecs (HEVC, VP9), or the patent review (R-38) excludes a codec.
