# DS-REC-R replay v0

`schema-v0.json` specifies the manifest. Paths are relative to `USN_WORK_DIR`; truth must be a `usn-reftrack` result for the exact WAV and frozen parameter hash. The source-realism note must describe the limits of the recording without lyrics or song text. Only 48 kHz, 16-bit mono/stereo PCM is supported. `delay_ms` requests a stereo cross-channel delay check with `quantum` samples tolerance.

Generate and run the synthetic example on the host with PipeWire:

```sh
uv run --project tools python tests/conformance/replay/generate.py
uv run --project tools usn-audio replay --manifest tests/conformance/replay/example.json
```

The command prints the record path. The AT-02 source is `usn_at02_mic.monitor`; use `usn-audio at02 teardown` when finished. The record contains playback wall-clock timestamps, capture offset, and time ranges of quantum blocks whose captured waveform differs from the aligned WAV by RMS over 0.03. These ranges are signal discrepancies, not an exhaustive backend xrun counter; quiet gaps and small glitches can escape. A nonzero exit reports a failed delay or detected discrepancy. Audio and truth remain in `USN_WORK_DIR`.
