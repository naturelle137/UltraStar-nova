# tools/ — UltraStar nova Python tooling

One uv project (DR-DX03, ADR-0020). CPython 3.13 pinned in `.python-version`: newest series with wheels for the indicative F3 candidates (TCN-05..10, to be re-verified by their WPs); bump with `uv lock` in the same PR. Host uv only, no system packages (ADR-0021). Commands: non-interactive, exit code + one-line JSON on stdout (DR-DX08).

| Command | Purpose |
|---|---|
| `uv sync --project tools` | create env from `uv.lock` |
| `uv run --project tools usn-version` | one-line JSON tool/Python version |
| `uv run --project tools usn-licence-check` | fail on NC/ND/unknown/proprietary licence in `uv.lock`; exceptions in `licence-allowlist.toml` (reason required, ADR-0027 (b)) |
| `uv run --project tools ruff check tools` / `ruff format --check tools` | lint / format |
| `uv run --project tools pytest` | tests (no network) |
| `scripts/check.sh` | full gate incl. step (f) tools |

`licence-fixtures/` holds a negative test lockfile (fake NC package), not a dependency.

| Command | Purpose |
|---|---|
| `usn-paths [VAR...]` | resolve `USN_CORPUS_DIR`/`USN_WORK_DIR`/`USN_MODEL_DIR`; unset, relative, in-repo or HQ-worktree path → exit 2 + JSON error (ADR-0021) |
| `usn-work headroom --need GB [--reserve GB]` | exit 1 unless need + reserve (default 20 GB) is free in `USN_WORK_DIR` (R-24) |
| `usn-work gc --dry-run\|--apply [--max-age-days N]` | delete runs older than N days (default 30) unless their id appears under `docs/evidence/` |
| `usn-work new-run ID [CMD...]` | create `runs/ID/manifest.json` (run id, command, UTC stamp, git commit) |
| `scripts/dev/setup-distrobox.sh [--dry-run]` | idempotent create/update of distrobox `usn-dev` (ADR-0021) |

| Command | Purpose |
|---|---|
| `usn-audio gen clicks\|tone OUT.wav [--seconds S] [--freq HZ]` | synthetic mono stimulus WAV (16-bit, 48 kHz) |
| `usn-audio latency REF.wav CAPTURE.wav` | delay of capture vs reference from paired click onsets (JSON, ms) |
| `usn-audio discontinuity CAPTURE.wav [--freq HZ]` | flag gaps/phase jumps in a captured steady tone (JSON events; exit 1 if any) |
| `usn-audio at02 setup\|teardown` | idempotent PipeWire null sink `usn_at02_mic` (unmuted); product mic = `usn_at02_mic.monitor` (AT-02, metrics.md) |
| `usn-audio at02 inject WAV` | play a WAV into the virtual mic |
| `usn-audio at02 selftest [--delay-ms D] [--quantum N]` | inject stereo clicks (R delayed by D), record the monitor, fail if recovered delay is off by more than one quantum (default 1024 samples); needs host PipeWire + `USN_WORK_DIR`, not usn-dev |
| `usn-fixtures generate --set ds-fix-txt [--seed S] [--out DIR]` | seeded DS-FIX classic `.txt` (every DR-IF02 variant class + defect cases, each with `oracle.json`); default out `tests/fixtures/txt/` (committed, synthetic text only); same seed → byte-identical |
| `usn-fixtures generate --set ds-fix-audio [--seed S]` | harmonic-tone WAVs (48 kHz mono) + sync song (click markers + `sync-song.markers.json`) into `$USN_WORK_DIR/fixtures`; never committed. pytest fixture `ds_fix_audio` generates them into tmp on demand |

| Command | Purpose |
|---|---|
| `usn-codec parse FILE.txt` | reference classic-codec verdict as JSON (`status`, `reasons[]`, song model v0 or null); exit 0 ok/warning, 1 fatal, 2 I/O error. CLI contract: `tests/conformance/codec/README.md` |
| `usn-conformance codec --impl "CMD"` | run all `tests/conformance/codec/cases` against any command implementing that contract; exit 1 on any failure |
| `usn-conformance seed [--seed S]` | rewrite the codec cases from the DS-FIX generator (a test fails on drift) |
