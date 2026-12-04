---
id: video-playback
status: draft
---

# Song video playback (UID-V1, DR-TE04)

## Executive summary (Deutsch)

Godots eingebauter Videopfad spielt nur Ogg Theora und bietet kein Seeking. Für vorhandene Songvideos und ihre Synchronisation ist daher ein Decoder über GDExtension der aussichtsreichste Kandidat. Empfohlen wird ein begrenzter FFmpeg-LGPL-Integrationsversuch; Lizenzfreigabe, tatsächlicher Ressourcenbedarf und Synchronisationsqualität sind vor einer Produktentscheidung nachzuweisen. Das ist ein Vorschlag, keine ADR-Entscheidung.

## Method and distribution

VID-00: Read-only corpus scan on 2026-12-04 via `/var/home/critter/lokal/dev/ultrastar-nova-data/with-corpus`, using host `ffprobe 9.0.2`. Enumerate `.txt` files recursively; decode UTF-8 with BOM or CP1252, select the first case-insensitive `#VIDEO:` header, resolve its relative path (including a unique case-insensitive filename fallback) inside the corpus, then probe only the first video stream and format. No media or individual names are recorded. Counts are per text file/reference, not deduplicated video assets; a missing/ambiguous path, failed probe or extra streams are not classified. Host probe ability is not proof that any proposed product build can decode the files.

| Measure | Count |
|---|---:|
| Text files scanned | 525 |
| Files with `#VIDEO` | 493 |
| References resolved | 490 |
| Missing or ambiguous references | 3 |
| Probe failed | 1 |
| Successfully probed | 489 |
| MOV/MP4 family container, H.264 | 393 |
| MOV/MP4 family container, AV1 | 96 |

FFprobe reports the shared `mov,mp4,m4a,3gp,3g2,mj2` demuxer family, not a uniquely identified container subtype. The observed 489 successfully probed references contain no Ogg Theora, so VID-01 directly covers 0/489 of those references; coverage of the four unresolved/failed references is unknown. A suitably configured FFmpeg build could potentially cover both codecs and the family (489/489 observed), subject to profile and sample decoding validation; GStreamer's coverage cannot be quantified without a specific plugin set. Transcoding would require the same input coverage, with 0/489 directly playable before conversion.


| ID | Candidate and coverage | Licence and footprint | NUC-class CPU and sync |
|---|---|---|---|
| VID-01 | Godot 4 `VideoStreamPlayer`: Ogg Theora only, no general MP4/MKV/WebM support. [Godot video guide](https://docs.godotengine.org/en/4.4/tutorials/animation/playing_videos.html). | Already in engine; no new decoder package; verify actual export notices under [third-party](../../legal/third-party.md). | Theora software decode plus texture upload; high relative to hardware-assisted modern codecs. No seek: negative gap, resumption and drift correction cannot be implemented accurately through the documented built-in player. |
| VID-02 | FFmpeg decoder in a Godot native extension: demux and decode candidate corpus codecs using selected build; actual profile, colour format and broken-file coverage require testing. [FFmpeg format/codec support](https://ffmpeg.org/general.html); [Godot extension API](https://docs.godotengine.org/en/stable/classes/class_videostreamplayback.html). | LGPL build must exclude GPL and nonfree options and external dependencies that change terms; dynamically link, provide corresponding source, notices and replacement/relink rights per [FFmpeg legal](https://ffmpeg.org/legal.html). Actual library sizes and full dependency closure must be measured. Host ffprobe is evaluation-only and is non-redistributable as configured; do not ship it. | Software decode + pixel conversion/upload is moderate to high depending on resolution and codec; compatible hardware decode could lower CPU but is unproven here. Seek and decoded PTS allow clock-driven presentation; decoder integration must implement both. |
| VID-03 | GStreamer native extension, demux/decoder plugins + appsink: potentially broad, but actual coverage depends on installed and admitted plugins. [Appsink](https://gstreamer.freedesktop.org/documentation/app/appsink.html), [seeking](https://gstreamer.freedesktop.org/documentation/additional/design/seeking.html). | Core is LGPL; each plugin and external codec library must be screened, and patent exposure evaluated separately ([upstream licensing](https://gstreamer.freedesktop.org/documentation/frequently-asked-questions/licensing.html)). Plugin runtime, registry and dependencies add packaging footprint; installed vs bundled behavior is platform-dependent. | Comparable decode work to chosen codec backend; pipeline, copies and plugin overhead add unknown cost. Appsink queues must be bounded and stale frames dropped. Seek/PTS support is backend dependent. |
| VID-04 | Transcode on import to Ogg Theora: potentially covers any input supported by the admitted transcoder, then VID-01 playback. Fail unsupported/corrupt input visibly. | Requires separately admitted encoder and decoder plus notices; output is an additional per-song derivative under `USN_WORK_DIR`, never the corpus or repo. Storage and first-use delay scale with video length and bitrate; no measured size. | Expensive one-time encode, then software Theora playback. Seeking limitation remains, so transcoding alone does not solve negative offsets, start positions or recovery. |

These are qualitative engineering estimates, not measured NUC CPU percentages, decoder benchmarks or promises. Resolution, frame rate, pixel format, thread count, hardware acceleration and simultaneous rendering/audio dominate. Codec patent and distribution obligations depend on jurisdictions and exact build, and remain subject to project admission. No candidate is admitted by this comparison.

## Timing and failure policy

VID-05: [UltraStar format specification](https://github.com/UltraStar-Deluxe/format) defines `#VIDEOGAP` in seconds: positive delays video relative to audio; negative skips its beginning. Let `t` be audio-clock song seconds and `g` the signed gap. The desired video presentation timestamp is `t - g`. For negative values hide video until the target is nonnegative; for a positive target seek/decode from an appropriate keyframe and discard until the target. For example `g=+2` starts at song time 2 s; `g=-2` starts at video time 2 s. Apply the same mapping at nonzero song starts, resume, and clock discontinuities. Mute video audio; the Rust audio clock remains master (ADR-0028). Display the most recent suitable frame, drop late frames, bound buffering and avoid blocking audio or rendering. Correct drift with thresholded seek/recovery rather than seeking on every frame; thresholds and precision need measurement. On missing/unsupported/corrupt video, EOF or decode failure, keep audio and tracks running with the existing background; never write the source.

## Recommendation and implementation increment

VID-06 [PROPOSAL]: CTO evaluates an FFmpeg LGPL-build GDExtension first, with GStreamer as the fallback if integration, admission or target measurements fail. Do not select or distribute a particular build before ADR-0027 admission, version-specific SBOM/notices, patent review and the CTO's ADR. Build only after that decision. The first implementation increment should extend `product/core/crates/usn-core/src/song.rs` and its library/gdext boundary to expose the resolved video and signed gap; implement a bounded, seekable video-frame decoder in `product/core/crates/usn-core/src/` and connect it to `product/godot/main.tscn` and `product/godot/main.gd` beneath the highway. Confirm actual interfaces at implementation time; do not assume the filenames already expose the necessary fields. Add synthetic, redistributable fixtures and tests under `product/tests/`: positive/negative/zero offsets, nonzero start, pause/resume and seek, audio-master drift, missing/corrupt/unsupported input and video end. No copyrighted corpus material enters tests or git.

VID-07: Measure the actual candidate, build footprint and representative resolutions/frame rates with the combined audio, capture, scoring and rendering workload on the host using RC-SIM (ADR-0018); record CPU, RSS, frame drops, presentation error and audio xruns, including invalid runs. Hardware acceleration and actual NUC behaviour remain unverified; RC-SIM is not calibrated. Report distributions and sample selection without identifying songs. Follow release-gate hardware checks as required by project policy.
