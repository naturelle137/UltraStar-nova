# Evidence #613 song preview

- `settings-{de,en}-{1280x800,1920x1080}.png`: `product/tests/settings_probe.gd --usn-shots` under `gamescope --backend headless`, synthetic device names and folder; focus on the new item "Song-Vorschau" / "Song preview" (default 30 %).
- Host run: RC-SIM `usn-rcsim run --lc LC-0 --run-id 8468-preview-1` (profile rc-sim/0.2-uncalibrated, `valid: true`, no violations, host non-scope 0 %), commit ada61f7, `--usn-audio=null`. Library in `USN_WORK_DIR/runs/8468-preview/lib` (not in the repo): the classic DS-DEV song of `dev-songs/classic` with its `.txt` and audio as FLAC (original), WAV, M4A (AAC-LC) and MP3 (both re-encoded with ffmpeg), two `.txt` variants with `#PREVIEWSTART:30.5` and `#MEDLEYSTARTBEAT:800`, and the plain files of `dev-songs/audio-only` and `dev-songs/video-only`. The driver steps through every row and waits until the preview is audible.
- Latency: from the start request (the end of the 150 ms rest) to the first sample handed to the output. A device output adds its buffer of 1024 frames (21 ms).

| Row | Format | Rule | Start ms | End ms | Latency ms |
|---|---|---|---|---|---|
| classic | FLAC | quarter (no run of > 3 repeated lines) | 97843 | 391372 | 15.8 |
| classic | WAV | quarter | 97843 | 391372 | 9.9 |
| classic | M4A | quarter | 97849 | 391396 | 17.0 |
| classic | MP3 | quarter | 97843 | 391372 | 19.9 |
| classic + `#PREVIEWSTART:30.5` | FLAC | previewstart | 30500 | 391372 | 10.1 |
| classic + `#MEDLEYSTARTBEAT:800` | FLAC | medley | 93984 | 391372 | 8.1 |
| audio-only A | FLAC, no `.txt` | quarter | 48791 | 195164 | 15.7 |
| audio-only B | MP3, no `.txt` | quarter | 45493 | 181973 | 9.3 |
| video-only A | MP4 (AAC-LC) | quarter | 70542 | 282169 | 6.9 |
| video-only B | MP4 (AAC-LC) | quarter | 43944 | 175775 | 19.8 |
| video-only C, D | MP4 (HE-AAC) | silent (`failed`), list stays usable | – | – | – |

- Maximum latency 19.9 ms (limit 500 ms). Fast scroll across four rows: one start (the last row). After leaving to the menu: `preview` is `null` (output closed after the fade-out).
- HE-AAC: Symphonia 0.6 does not decode it ("aac too complex"); the song loader of the game (`decode.rs`) uses the same decoder and has the same limit.
