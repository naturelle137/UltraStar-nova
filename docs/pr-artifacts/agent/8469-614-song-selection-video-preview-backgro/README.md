# Evidence #614 song selection video preview

- `row{0,1,2}-{1920x1080,1280x800}.png`: `product/tests/measure_preview_video.py --no-rcsim --shots` (probe `preview_video_probe.gd`) under `gamescope --backend headless` at the window size, `--usn-audio=null`. Synthetic library generated with FFmpeg filters (no third-party media): `Cell Garden` (AV1, `#VIDEOGAP:1.5`, Game of Life pattern), `Colour Bars` (H.264, `testsrc2`), `Nebula Drive` (H.264, Mandelbrot zoom), `No Video Here` (no video: the blurred cover/placeholder stays). Each shot is taken once the video has faded in (opacity 1). The video is drawn at 34 % brightness under the scrim; title, chips and hints stay legible over the brightest pattern (Mandelbrot).
- Screenshots of the owner's songs (dev-songs, corpus) are not committed: their video frames are copyrighted material (docs/legal/third-party.md §Music and media rule).

## Host run (selection screen with preview video)

- RC-SIM `usn-rcsim run --lc LC-0` (run `rcsim-20261211T034832Z-2424759`, profile `rc-sim/0.2-uncalibrated`, `valid: true`, no violations, host non-scope 0.3 %, 4 CPUs with ballast), commit 2911251 (debug build, FFmpeg/dav1d release-optimised), `--usn-audio=null`, `measure_preview_video.py --seconds 10` under `gamescope --backend headless` 1280x800 at 60 Hz on the iGPU, queued with `flock` on the host lock. Library in `USN_WORK_DIR/runs/8469-lib` (folders of symlinks, not in the repo): `dev-songs` classic, video-only (4), video-and-audio, audio-only (2), and 3 owner-corpus songs with AV1 video (1920x1080, 1920x1080, 1500x1080; first three AV1 hits of a corpus scan; not named).
- The probe stepped through 10 of the 11 rows (the second HE-AAC video-only song was not reached). Per row: focus, wait until the video has faded in (or the row settled without one), then 10 s of frame times; CPU and RSS of the Godot process from /proc over the same 10 s (includes the preview audio, the list and rendering).

| Row | Video | Decoded size | CPU % of one core | Frame time p50 / p95 / p99 / max ms | Decoded / dropped / shown frames | Seeks |
|---|---|---|---|---|---|---|
| corpus AV1 1 | AV1 1500x1080 | 750x540 | 33.3 | 17.8 / 20.2 / 22.4 / 29.7 | 268 / 1 / 263 | 1 |
| corpus AV1 2 | AV1 1920x1080 | 960x540 | 37.3 | 17.8 / 20.2 / 20.9 / 23.8 | 257 / 0 / 253 | 1 |
| corpus AV1 3 | AV1 1920x1080 | 960x540 | 37.6 | 17.8 / 20.3 / 20.9 / 29.8 | 268 / 1 / 263 | 1 |
| classic (`#VIDEO`) | H.264 360x360 | 360x360 | 18.1 | 17.8 / 20.2 / 20.9 / 22.6 | 267 / 0 / 263 | 1 |
| video-and-audio (video beside the FLAC, no `.txt`) | H.264 1280x720, 10 fps | 960x540 | 21.6 | 17.8 / 20.4 / 21.0 / 30.1 | 110 / 0 / 106 | 1 |
| video-only A (the MP4 is the song) | H.264 640x360 | 640x360 | 21.9 | 17.7 / 20.3 / 20.8 / 22.8 | 268 / 1 / 263 | 1 |
| video-only B | H.264 360x360 | 360x360 | 18.2 | 17.8 / 20.3 / 21.9 / 23.0 | 268 / 0 / 264 | 1 |
| video-only C (HE-AAC audio) | H.264 | – | 17.2 | 17.8 / 20.3 / 21.3 / 22.8 | – (the audio preview fails, #613; without its clock no video, the cover stays) | – |
| audio-only (2 rows) | none: blurred cover | – | 15.8, 17.3 | 17.8 / 20.4 / 21.0 / 29.8 | – | – |

- Video adds about 16–21 points of one core for 1080p AV1 and 1–6 points for small H.264 against the rows without video; frame times do not change with the video (60 fps throughout, the 17.8 ms median is the same on rows without video). At most 1 late frame per 10 s; one seek per video (to the preview start), none per frame. Open decoders: 1 while a video plays, 0 otherwise.
- Memory: process RSS 339 MiB at the first row, 417 MiB after ten rows (scope memory peak incl. gamescope 830 MB). A headless soak over the synthetic library (30 focus changes, 2.6 s each) levels off: rows without video settle at 285–288 MiB from the third round on, rows with video at 300–314 MiB; no growth beyond that.
- Not measured: frame times at a 1920x1080 window (under gamescope at the nested display size the main scene presented about once per second on this PC; the probe flags such runs invalid), NUC hardware, hardware decoding, load conditions other than LC-0 (VID-07).
- Screenshots of this run (owner songs) are delivered to the CEO outside the repository.
