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

## usn-rcsim (RC-SIM v0.1, WP-M1-23)

Runs a host command inside RC-SIM (metrics.md §2.2, ADR-0018) with a run record. Parameters live in `src/usn/rcsim-v0.1.toml` (mirror of §2.2; change both together). Needs host user systemd and `USN_WORK_DIR`; inside `usn-dev` it re-executes itself on the host via `distrobox-host-exec` (ADR-0021). Never start measured processes via `distrobox enter`.

| Command | Purpose |
|---|---|
| `usn-rcsim run --lc LC-x [--run-id ID] [--no-ballast] [--wait-lock SECONDS] -- CMD...` | harness (CPUs 6–9) → `systemd-run --user --scope` (CPUQuota 200 % / 10 ms, MemoryMax 12G, MemorySwapMax 0) → `taskset -c 2-5 CMD` with SCHED_IDLE ballast (one spin per CPU 2–5, dies with the product). One-line JSON record on stdout, also `$USN_WORK_DIR/runs/ID/rcsim.json`. Exit = command exit code if the run is valid, **3** if invalid, **4** if the host lock was not obtained within `--wait-lock` (default 3600 s; no run record). Measured runs (`run`, `check`, `bcal`) hold a host-wide `flock` (`$XDG_RUNTIME_DIR/usn-rcsim.lock`) from before the hygiene start sample until the scope has ended; a second run waits and prints one line to stderr. SIGTERM/SIGINT stop the scope and free the lock; nested calls do not deadlock |
| `usn-rcsim check --kpi11 a,d` | KPI-11 (a): PID-in-scope, CPU time vs quota, affinity, OOM kill (judged on kill, peak and scope membership; host hygiene is recorded, not required, as kernel reclaim outside the scope cannot be attributed); (d): single-thread kernel and 4-thread micro-benchmark, slowdown vs unscoped on CPUs 2–5 with/without ballast against 1/f_core. JSON with per-check `ok`; exit 1 unless all pass |

Record fields: `run_id, profile, lc, command, scope_unit, quota_percent, valid, exit_code, wall_s, scope_samples, violations[], hygiene{}, scope{}, scope_live{}`.
- `valid` = scope report present ∧ no violation ∧ hygiene ok ∧ ≥ 1 membership sample.
- `violations[]` `{pid, comm, cgroup, reason}`: `outside_scope` (descendant of the measured command, or process carrying the `USN_RCSIM_RUN=<run_id>` env marker, whose `/proc/<pid>/cgroup` is not the scope; marker read only for processes younger than the run) or `container_launcher` (distrobox/podman/flatpak/toolbox in the scope). Sampled every 0.1 s; a process that starts and exits between samples is not seen.
- `hygiene{}`: non-scope CPU use (`/proc/stat` minus the scope's `cpu.stat` and the harness) in % of all host CPUs and of CPUs 2–5 + 12–15; `ok` iff both ≤ 10 % (§2.2).
- `scope{}`: written by the inner wrapper at product exit: `exit_code, product_wall_s, cpu_usage_s, nr_throttled, oom_kill, memory_peak, affinity, ballast, drm[] (render nodes: vendor, device, PCI), gpu_env` (iGPU selection variables `DRI_PRIME`, `MESA_VK_DEVICE_SELECT`, exported to the product while `[gpu] apply_env`; `MESA_VK_DEVICE_SELECT` ends in `!`, so Vulkan enumerates only the iGPU. `check --kpi11 a` includes `dgpu_absent`: `vulkaninfo --summary` in scope lists only the iGPU vendor; the dGPU render node stays visible in `drm[]` (rootless), so "absent" is API-level). Empty if the whole scope was killed (OOM); `scope_live{}` holds the last cgroup readout of the harness.
- Check tolerances (`[fidelity]`): `[PROPOSAL]`; the F judgement of (d) belongs to WP-M1-25.

| Command | Purpose |
|---|---|
| `usn-audio gen clicks\|tone OUT.wav [--seconds S] [--freq HZ]` | synthetic mono stimulus WAV (16-bit, 48 kHz) |
| `usn-audio latency REF.wav CAPTURE.wav` | delay of capture vs reference from paired click onsets (JSON, ms) |
| `usn-audio discontinuity CAPTURE.wav [--freq HZ]` | flag gaps/phase jumps in a captured steady tone (JSON events; exit 1 if any) |
| `usn-audio at02 setup\|teardown` | idempotent PipeWire null sink `usn_at02_mic` (unmuted); product mic = `usn_at02_mic.monitor` (AT-02, metrics.md) |
| `usn-audio at02 inject WAV` | play a WAV into the virtual mic |
| `usn-audio at02 selftest [--delay-ms D] [--quantum N]` | load a private per-run sink `usn_at02_mic_<pid>_<id>` (never touches `usn_at02_mic`; unloads only its own module), inject stereo clicks (R delayed by D), record the monitor, fail if recovered delay is off by more than one quantum (default 1024 samples); needs host PipeWire + `USN_WORK_DIR`, not usn-dev |
| `usn-audio replay --manifest FILE [--out FILE]` | validate a replay manifest and its frozen reference truth, inject through AT-02, and save a lyric-free record under `USN_WORK_DIR`; see `tests/conformance/replay/README.md` |
| `usn-fixtures generate --set ds-fix-txt [--seed S] [--out DIR]` | seeded DS-FIX classic `.txt` (every DR-IF02 variant class + defect cases, each with `oracle.json`); default out `tests/fixtures/txt/` (committed, synthetic text only); same seed → byte-identical |
| `usn-fixtures generate --set ds-fix-audio [--seed S]` | harmonic-tone WAVs (48 kHz mono) + sync song (click markers + `sync-song.markers.json`) into `$USN_WORK_DIR/fixtures`; never committed. pytest fixture `ds_fix_audio` generates them into tmp on demand |
| `usn-fixtures library-fault --seed S --out DIR` | DS-LIB-FAULT fault-injection library (every catalogue item of metrics.md: missing audio/referenced files, extra files, duplicates, non-UTF-8, malformed headers/notes, unreadable files, symlink loops, non-ASCII/long paths, zero-length audio) + `mutations.json` (add/remove/modify/rename) + `oracle.json` (verdict + reason per entry, library state per step); DIR must be inside `$USN_WORK_DIR`; never committed; format: `tests/conformance/library/README.md`; same seed → identical output |
| `usn-fixtures synth --song TXT\|JSON --family perfect\|detune\|shift\|silence [--level L] [--seed S] [--transpose ST] [--timbre harmonic\|pure] [--vibrato-cents C]` | DS-SYN performance from the song model (WAV 48 kHz mono + `.truth.json` with exact onset/f0 per note, no lyrics) into `$USN_WORK_DIR/synth`; `detune` L = % of pitched notes sung +300 cents (seeded, nested sets, round half up); `shift` L = beats late; `perfect`/`silence` take no level; freestyle/rap notes are never sung; same seed → identical output |
| `usn-fixtures library-scale --size 500\|5000\|10000 --seed S --out DIR` | DS-LIB-SCALE: `DIR/library.json` (artist/title/genre/language/year incl. diacritics, ~3 % duplicates) plus per song `SNNNNN/song.txt` (synthetic, checked with the reference validator) and a 20 ms silent `song.wav` stub; `--size` is mandatory, 10000 only on explicit request; `DIR` must be under `$USN_WORK_DIR`; bounds on the dev PC: 500 < 30 s / 20 MB, 5000 < 60 s / 100 MB (measured 1.2 s, 40 MB) (`libscale.BOUNDS`); same seed → byte-identical |
| `usn-fixtures queries --library DIR --out FILE [--per-class N]` | DS-Q set (default 20 per class: exact-title, exact-artist, prefix ≥ 3 chars, fold = case/diacritics-insensitive, multi-word, fuzzy with `deterministic: false`) with a sorted non-empty oracle id list per query, computed by naive matchers on `library.json`; `FILE` under `$USN_WORK_DIR` |

| Command | Purpose |
|---|---|
| `usn-gt derive TXT [--name N]` | WP-M1-16 (SP-C2): ground-truth annotation `usn.ground-truth/0` (per note: voice, line, syllable, absolute onset/offset s, MIDI pitch, f0 Hz, kind, beat grid; 10 ms reference f0 track per voice, 0 = unvoiced, freestyle/rap unvoiced) written to `$USN_WORK_DIR/annotations/N.json` only (default N = sha256 of the .txt; unset work dir → exit 2). Pairs the declared audio next to the .txt; exit 1 with flags `RC-GT-AUDIO-MISSING`, `-DURATION-UNKNOWN` (non-WAV), `-DURATION-MISMATCH` (notes end > audio + 0.25 s `[PROPOSAL]`). Annotations carry lyrics: never commit |
| `usn-gt roundtrip TXT` | .txt → annotation → song model → .txt lossless check (JSON, exit 1 if not; `provenance.source` excluded as in KPI-16) |
| `usn-codec parse FILE.txt` | reference classic-codec verdict as JSON (`status`, `reasons[]`, song model v0 or null); exit 0 ok/warning, 1 fatal, 2 I/O error. CLI contract: `tests/conformance/codec/README.md` |
| `usn-conformance codec --impl "CMD"` | run all `tests/conformance/codec/cases` against any command implementing that contract; exit 1 on any failure |
| `usn-conformance seed [--seed S]` | rewrite the codec cases from the DS-FIX generator (a test fails on drift) |

| Command | Purpose |
|---|---|
| `usn-corpus manifest [--out FILE] [--commit-copy NAME]` | WP-M1-12: walk `USN_CORPUS_DIR` (read-only; unset → exit 2), parse every `.txt` with `usn-codec`, write JSON lines (header line + one record per song) to `$USN_WORK_DIR/manifests/corpus.jsonl`. Record: `id` (sha256 of `.txt` hash + audio hash; path-independent), relative `txt`/`audio`, hashes, `audio_duration_s` (WAV only), `notes_end_s`, `status`, `reasons[]` (`code, severity, line` only; codec messages can quote lyrics and are dropped), `bpm, language, year, genre, voices, encoding`. No title/artist/lyrics. Manifest reasons: `RC-MAN-TXT-UNREADABLE`, `-AUDIO-MISSING`, `-AUDIO-UNREADABLE`, `-AUDIO-OUTSIDE-CORPUS`, `-DURATION-UNKNOWN`, `-DUPLICATE-ID`. `--commit-copy NAME` also writes `docs/evidence/manifests/NAME.jsonl` (fails if it exists) |
| `usn-corpus gate-c --version vN --seed S [--manifest FILE]` | DS-GATE-C: 30 songs, proportional (largest remainder) over duration × decade × tempo cells; eligible = non-fatal `.txt` with audio, unique id. Writes `docs/evidence/splits/gate-c-vN.json` (ids, seed, procedure `gate-c/1`, manifest sha256, per-cell counts) |
| `usn-corpus split --version vN --seed S [--manifest FILE] [--ids FILE]` | DS-DEV/DS-HO: n_HO = min(max(100, round(0.3 n)), round(0.5 n)); stratified by language × decade × tempo × solo/duet; `--ids` restricts to the DS-CUR id list. Writes `docs/evidence/splits/split-vN.json` (`ho_ids`, `dev_ids`, procedure `split/1`) |
| `usn-corpus screen --version vN [--manifest FILE]` | WP-M1-21 DS-CUR structural screening (SP-C3, ADR-0012): re-parses each manifest `.txt` (hash must match the manifest) and excludes a song if any check fires: parse fatal, audio missing, codec warnings over the per-code limit, BPM/GAP implausible, too few notes, pitch range/span, last note vs WAV audio duration (too long / too short). Parameters are frozen in `tools/src/usn/screen-vN.toml` (a change is a new version file; the test pins the v1 sha256); no audio-based check in v1. Writes `docs/evidence/splits/cur-vN.json`: `ids` (DS-CUR, feeds `split --ids`), `excluded` (id → `RC-SCR-*` codes), the reason catalogue, counts, kept-set strata counts, config/manifest sha256 and a residual-bias note template for R-07. Exclusion codes: `RC-SCR-PARSE-FATAL`, `-AUDIO-MISSING`, `-PARSE-WARNING`, `-BPM-IMPLAUSIBLE`, `-GAP-IMPLAUSIBLE`, `-NOTES-FEW`, `-PITCH-RANGE`, `-DURATION-LONGER`, `-DURATION-SHORT` |

Selection is a pure function of (manifest, seed, procedure version); written versions are created exclusively, so a frozen version cannot be overwritten. Class edges (duration 150/240/330 s) are `[PROPOSAL]`; tempo classes follow KPI-G16.

## usn-eval / usn-report (WP-M1-15, VM-02, KPI-G40..G42)

| Command | Purpose |
|---|---|
| `usn-eval run --kpi ID --split dev\|ho --split-version vN --candidate MODULE [--form share\|mean\|median\|p90\|p95\|max\|count] [--seed S] [--rc RC-DEV\|RC-SIM] [--lc LC-x] [--ledger-entry HO-nnnn] [--run-id ID] [--manifest FILE]` | evaluate a candidate on the songs of frozen `docs/evidence/splits/split-vN.json` (needs a frozen `gate-c-vN`). Writes `$USN_WORK_DIR/runs/ID/results.jsonl` (rows `id, rep, value, strata`; no text) and `manifest.json` with all KPI-G42 stamps. `--split ho` exits 1 before any song is read unless `--ledger-entry` names an unused entry matching KPI, candidate `NAME@VERSION`, split and current metrics.md version; the use is appended to the ledger |
| `usn-eval ledger add --kpi ID --strand S --milestone M --method NAME@VER --purpose TEXT --split-version vN [--approval REF]` | append a held-out ledger entry; a 3rd entry per strand and milestone needs `--approval` (KPI-G41) |
| `usn-report build --id ID --run RUN... --residual-bias TEXT [--baseline KPI=RUN:MARGIN] [--out FILE]` | one run per KPI into `docs/evidence/reports/ID.json` (exclusive creation). Per KPI: `n`, `estimate`, 95 % CI, strata, residual-bias note, optional paired non-inferiority vs a baseline run; stamps per KPI-G42. Fails on any missing stamp, stale metrics.md/KPI block version, missing note |
| `usn-report check REPORT` | template validator: exit 1 with `RC-RPT-*` codes unless every KPI-G12/G42 element is present and no per-song id or free text is in the report |
| `usn-report recompute REPORT` | rebuild the report from its runs under `USN_WORK_DIR` and compare byte for byte; exit 1 and list differing paths otherwise (GOV-RV2 precondition) |

Candidate = importable module with `NAME`, `VERSION`, optional `MODELS` (`name@version` list) and `evaluate(song, ctx) -> float | list[float] | None` (`song` = lyric-free manifest record; list = repetitions; None = excluded, counted in `n_excluded`). CI methods (`usn.stats`, KPI-G06..G09): Wilson (shares; one-sided 95 % bound alongside), song-level percentile bootstrap (2000 resamples, run seed recorded), exact Poisson with rule of three at zero events, nearest-rank percentile with maximum below 20 samples, paired one-sided bootstrap bound (KPI-G07). Reports are canonical JSON without clock; the lyric-free guard refuses result rows with keys beyond `id, rep, value, strata`, non-plain stratum labels and any 64-hex string.

| Command | Purpose |
|---|---|
| `usn-score batch --song TXT\|JSON --perf PITCH.json [--voice ID]` | reference scoring, rules v0 (DR-IF08): one JSON score (total, note points, line bonus, per-line/per-note results, exclusions, rule version, params); exit 0 ok, 1 invalid song/voice/track, 2 I/O. Spec and CLI contract: `tests/conformance/scoring/SPEC.md` |
| `usn-conformance scoring --impl "CMD"` | run the scoring golden vectors against any `batch` implementation; exit 1 on any failure |
| `usn-conformance kpi10` | KPI-10 F check: strict monotonicity of detune and shift families on 10 DS-SYN songs, silence ≤ 1 %; JSON report with rule version |
| `usn-conformance seed-scoring` | rewrite the golden vectors (a test fails on drift) |

## usn.metrics (WP-M1-17)

Library, no CLI: `from usn import metrics`. Per KPI block in metrics.md §6.2 (versions stamped in every result, checked against metrics.md by a test): `sp_k2` (pitch match ±1 semitone octave-folded, exact and octave-error shares, transposition, share after best global offset), `sp_k3` (median |onset deviation|, GAP error, onset F at 50 ms, tempo ratio error, song shares ≤ 100/50 ms with Wilson CI), `sp_k4` (syllable ±0.3 s, line ±0.5 s, per language, `judged` only from 10 songs), `sp_k1_vli` / `sp_k1_vli_files` (SP-K1 (a) vocal leakage index in dB; analysis parameters `VLI_PARAMS` `[PROPOSAL]`). `tl_k4s` / `tl_k3s` (WP-M1-42; live-pitch frame streams `{t_s, f0_hz|None, confidence, onset}` of DR-IF07 vs truth JSON `{frames:[{t_s, f0_hz|None}], onsets_s}`: RPA at 50 cents, octave-folded RPA, octave-error, voicing recall/false-alarm per group; onset error e = detected − true (signed median, median/p95 |e|, recall/precision); `latency_s` shifts detected times; frame-match 25 ms and onset window 250 ms are `[PROPOSAL]` parameters stamped with results). `sp_k5` (WER/CER per language, normalisation per block, empty reference undefined), `sp_k6_s` (score-ratio median and 10th percentile), `sp_k6_r` (bias, SD, Spearman rho with average ranks, seeded bootstrap; F/Q judged only with `sigma_take`/`rho_take` given), `sp_k7` (verdict shares, FR, MR, B with Wilson bounds; F = upper FR bound < B). Undefined values (zero denominators) are `None`; SP-K5 and SP-K7 Q (TH-X) are never judged. Inputs are `usn.gt` annotation notes; aggregation is macro over songs with a seeded song-level bootstrap (KPI-G08); same inputs give identical output.

## usn-reftrack (WP-M2-03)

`usn-reftrack run --wav FILE --out "$USN_WORK_DIR/ref.json"` writes deterministic `usn.reftrack/1` JSON: WAV SHA-256, frozen parameter version and SHA-256, high-confidence pYIN frames (`t_s`, `f0_hz`, `confidence`) and spectral-flux `onsets_s`. Input is downmixed and resampled to 22050 Hz; output is confined to `USN_WORK_DIR`. The tracker imports no live-pitch tooling; a live candidate must also use a distinct method. Parameters in `src/usn/reftrack-v1.toml` are frozen by a hash test. `usn-reftrack spot-check --input "$USN_WORK_DIR/ref.json" --seed 1 --count 10` prints a reproducible sample of up to 10 frames and 10 onsets for manual listening/inspection. On DS-SYN pure tones the test requires pitch within 30 cents and onsets within 80 ms; these are fixture tolerances, not validated accuracy claims for singing. The probability cutoff is a heuristic, not a calibrated confidence guarantee; spot-check recordings.

## usn-fixtures fetch / usn-rcsim bcal (WP-M1-26, DR-DX06/DX07, KPI-11 (b))

| Command | Purpose |
|---|---|
| `usn-fixtures fetch --set free-songs [--id FSS-nn]...` | download the freely licensed songs of `tools/fixtures/free-songs.yaml` (URL, SHA-256, licence, attribution) into `$USN_WORK_DIR/cache/<sha256>/<file>`; a cached file is re-hashed; any hash mismatch or transport error deletes the file and exits 1 (fail closed, https only). One-line JSON |
| `usn-fixtures fetch --set bcal-v0-model\|bcal-v0` | Whisper base (CTranslate2) files of `tools/fixtures/bcal-v0-model.yaml` into `$USN_MODEL_DIR/<model>/<revision>/`; `bcal-v0` = model + the 3 songs of the workload |
| `usn-rcsim bcal --version v0 [--lc LC-0] [--run-id ID]` | B-CAL v0 inside RC-SIM on the host: re-verifies every input hash (no network in the scope), then CPU-only inference of the model on 3 songs (FSS-02, 04, 05), the single-thread reference kernel and the 4-thread micro-benchmark. Writes `$USN_WORK_DIR/runs/ID/bcal.json` (also on stdout); exit = workload exit code, 3 if the RC-SIM run is invalid, 1 on missing/mismatching input |

Run (host, ADR-0021; the pinned runtime is supplied per call, not part of `uv.lock`):
`uv run --project tools --with faster-whisper==1.2.1 --with av==16.1.0 usn-rcsim bcal --version v0`.

Definition `src/usn/bcal-v0.toml` is frozen (a change is a new `bcal-vN.toml`); each result records its sha256, the model revision and file hashes, song hashes, thread count and seed, per-song inference wall time, kernel times, and per song only the transcript sha256 and length (never text). Greedy decoding with fixed language: same inputs give the same transcript hashes; timings vary by host. RC-SIM-CAL reuse (metrics.md §2.3): run the same command on the NUC (outside the scope wrapper: `python -m usn.bcal _workload --version v0` prints the same JSON) and take c = t_NUC / t_SIM over `inference_wall_s` and the kernel times. Backend = module with `load(model_dir, threads, seed, decode, packages)` returning an object with `transcribe(path) -> str`; unit tests use a stub. Network tests skip with a `NOTICE: offline` reason when `upload.wikimedia.org` is unreachable.

## usn-rcsim-cal (RC-SIM-CAL, DR-M14, metrics.md §2.3, OA-19)

Owner calibration, optional. Same command on the NUC and in RC-SIM; `--out` must be a new file inside `$USN_WORK_DIR`.

1. Prepare inputs once: `usn-fixtures fetch --set bcal-v0` (see the B-CAL section above).
2. On the NUC (plain host shell): `uv run --project tools --with faster-whisper==1.2.1 --with av==16.1.0 usn-rcsim-cal record --out "$USN_WORK_DIR/cal-nuc.json"`. Records `lscpu`, `free -m` (run it idle in gaming mode), iGPU device ID, storage size/type, then B-CAL v0 (inference, 1- and 4-thread kernels). Unreadable facts are `unavailable`; no host name, user name or serial number is recorded.
3. In RC-SIM the agent runs the same command inside `usn-rcsim run --lc LC-0 -- ... usn-rcsim-cal record --out ...`, giving `cal-sim.json`.
4. `usn-rcsim-cal compare cal-nuc.json cal-sim.json`: c = t_NUC / t_SIM over `inference_wall_s`; if |c − 1| > 0.1 it proposes `f_core_new = f_core / c` and stamp `rc-sim/1.0-calibrated`, otherwise only the calibrated stamp. Differing B-CAL versions or definition hashes are an error. The profile is never edited; the CEO/agent applies the proposal per metrics.md §2.3. Comparing a file with itself gives c = 1 and is flagged `calibration_evidence: false`.

## usn-assemble (DR-M05 part, ML-C15 L1 prototype)

`usn-assemble STRANDS.json [--out FILE.txt]` (library: `usn.assemble.assemble` / `export`) assembles synthetic strand outputs into song model v0 (origin `auto`, stamp `usn.assemble/0-prototype`) and exports classic .txt through the reference writer (`usn.codec.write`). Input `usn.strands/0`: `audio`, `beat_grid {bpm, gap_s}`, `notes [{start_s, duration_s, pitch (MIDI), kind?, voice?, confidence?}]`, `syllables [{start_s, end_s, text, voice?, confidence?}]`, optional `metadata`; field details in the module docstring. Confidence (per note and syllable, combined = minimum) stays in the result and the model, never in the .txt. Malformed or inconsistent input (no syllables, empty beat grid, overlapping notes, syllable without note, ...) yields catalogued `RC-ASM-*` reasons (`assemble.REASONS`, all fatal) and no model; stdout is a JSON report without the model, exit 1. Prototype assumptions A-1..A-5 (OQ-14 and spec gaps: alignment by largest overlap, line break at a gap of ≥ 3 beats, ...) are listed in the module docstring; they are not decisions and earn no ML-C15 credit. Tests derive strand outputs from the seeded DS-FIX songs. `--out` belongs under `$USN_WORK_DIR` for anything with real lyrics.

## Library suite prototype (KPI-03 / KPI-06 inputs)

`usn-libsuite --impl 'COMMAND ...' --library SCALE_DIR --queries QUERIES.json [--seed 1] [--timeout 30]` runs a freshly generated DS-LIB-FAULT tree and the matching DS-Q set. Contract: `tests/conformance/library/README.md`. Exit 0 means both deterministic fixture suites pass; fuzzy failures are reported independently. No corpus or maturity credit is implied.

Prototype assumptions: one process per request with adapter-owned persistent index keyed by root; exact unordered reason-code lists and complete folder states are compared; any one oracle ID in the first ten passes a query; query class and oracle are withheld from the adapter. The supplied scale library and queries must correspond; use the 5,000-song fixture for the specified scale check.

## usn.syncdrop (TL-K5, TL-K7, VM-04)

Library, no CLI, no capture: `from usn import syncdrop`. Inputs are WAV sample lists (`usn.audio`), xrun counter timestamps and timestamp lists captured elsewhere; nothing is measured here and no maturity credit follows from it. TL-K5: `xrun_events` (source 1), `output_events(ref, cap, rate, lag_s)` (source 2: ≥ 1 ms digital silence where the reference is not silent, sample discontinuity; authored silence is no event), `capture_timestamp_events` (source 3), `merge` (100 ms), `tl_k5(sources, exposure_h, "F"|"Q")` (exact Poisson rate and CI from `usn.stats`, rule of three at zero events; exposure below 2 h (F) / 10 h (Q) gives `insufficient_exposure`, never `pass`). TL-K7: `marker_onsets`, `timeline(expected, audio_t, other_t)` (signed offsets in ms, + = audio ahead of picture; drift slope ms/min, accumulated drift, jitter, max |offset|; the one-frame presentation uncertainty `presentation_uncertainty_ms` and 1 ms resolution are in the output), `judge_display` (BT.1359 window) and `judge_scoring` (accumulated drift). A marker missing on either timeline is listed under `missing` and the verdict is `incomplete`.

Prototype assumptions (P-1..P-6, module docstring; not decisions, metrics.md unchanged): P-1 single-linkage 100 ms merge; P-2 source (2) assumes unity gain, a known constant lag, silence ≤ 1e-4, reference non-silent above 0.01, jump threshold 0.1 (a sub-millisecond gap still shows as a discontinuity); P-3 timestamp interval off the nominal period by more than half a period is an event; P-4 F verdict = point rate ≤ 1/h; P-5 markers matched one-to-one within ±0.4 s on each timeline (timelines already mapped to song time); P-6 accumulated drift = |slope| × matched span, jitter = SD of the detrended offsets.

## usn-eventlog (DR-IF10 (a), TL-K2)

`usn-eventlog validate LOG...` / `usn-eventlog tl-k2 LOG...` (library: `usn.eventlog`) read product event logs v0 (JSON Lines, monotonic ms clock; contract `tests/conformance/eventlog/`), reject a non-monotonic clock, unknown kind, missing or extra field, free text and truncated lines (exit 1), and compute TL-K2 and TL-K2.raw per `t_sel` session. `tl-k2` prints one JSON report with per-session values and median and p90 (`usn.stats.percentile`, KPI-G09: fewer than 20 sessions replace p90 by the maximum) over song × repetition, in seconds. Undefined sessions have no value and a reason (`RC-EL-NO-T-PLAY`, `RC-EL-NO-LINE1`) and are not aggregated. Tooling only: no maturity credit, no product-stack choice (DR-AD01).

Prototype assumptions (open points of the specs, not decisions): E-1 `d_intro` is carried by the `line_shown` event of line 1 (`first_note_ms`) and line 1 is the first singable line; E-2 the playback position reaches `d_intro` at `t_play + d_intro` (no mid-intro audio stall; xruns are logged separately); E-3 `t_line1 = max(t_play + d_intro, t_ms of line_shown line 1)`, `TL-K2 = t_line1 − t_sel − d_intro`, `TL-K2.raw = t_line1 − t_sel`; E-4 a session runs from one `t_sel` to the next, events before the first `t_sel` are ignored; E-5 `preview_ms` (reported time line 1 was visible before its first note) is `max(0, t_play + d_intro − t_ms)`; E-6 equal `t_ms` values on consecutive lines are monotonic; E-7 the event kinds beyond `t_sel`, `t_play`, `line_shown` are placeholders for DR-IF10 (a) with minimal fields; E-8 `log_start` and ids restricted to `^[A-Za-z0-9._-]{1,64}$` keep logs free of song text.

## usn.readiness (DR-EX13 stub step, VM-12, KPI-07, ML-F15)

`usn.readiness.Orchestrator` is a stub orchestrator for the draft `docs/development/research/readiness-semantics.md` (RDY-04..26): states, reason codes, offers, one guarded transition table (RDY-15..25; anything else raises `TransitionError`), persisted state (one JSON file, atomic replace) and fencing tickets `(generation, attempt)` that reject late completions after cancel, invalidation, restart or a newer attempt. `StubStages.inject(song, stage, reason, extras)` injects faults; stage faults and unexpected exceptions end in a defined state, reason and offers, never in the caller. `tools/tests/test_readiness.py` has one test per scenario RDY-27..39 plus fencing/guard tests: `uv run --project tools pytest tools/tests/test_readiness.py`. Paper-draft check only: no maturity credit, no real orchestrator (DR-EX13 part 2), no product-stack choice; OQ-12 and DR-AD09 stay open.

Prototype assumptions (not decisions): P-1 persisted `queued`/`preparing` restarts as a new attempt (history keeps `INTERRUPTED`); a successful restart ends `playable` without reason or offers (RDY-34 lists none for the end state). P-2 `resume=False` models a restart that cannot proceed: `failed(INTERRUPTED)` with `CLASSIC`, `RETRY`. P-3 `fallback-offered` iff the reason is `STAGE_CRASH`, `MISSING_LYRICS`, `LOW_CONFIDENCE` or `CACHE_CORRUPT` and a conditional offer applies; otherwise `failed` (RDY-29/30 carry `PRECOMPUTE` yet end `failed`; RDY-21's rule alone would give `fallback-offered`). P-4 the previous result is dropped when a new attempt starts (RDY-17 "retain if still valid" is not modelled). P-5 supplied inputs (`SUPPLY_*`, `REDUCED_MIX`) bypass the matching stub fault; `LYRICS_FREE`/`CONTOUR`/`PRECOMPUTE` have no stub effect. P-6 the only supported reduced flag is `lyrics-free`; an unsupported flag fails with `INCOMPLETE`. P-7 offers are fixed tuples (`CLASSIC`, `RETRY`, then conditional ones); ordering is open (RDY-41). P-8 an unknown store format is refused; unknown state strings in a view are non-playable. No retry limits.
