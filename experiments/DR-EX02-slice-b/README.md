<!--
SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
SPDX-License-Identifier: CC-BY-SA-4.0
-->
# DR-EX02 slice B: Godot 4 (WP-M1-35)

Disposable spike (ADR-0022): not imported by product or tools; results in [docs/evidence/reports/dr-ex02-slice-b.md](../../docs/evidence/reports/dr-ex02-slice-b.md).

| Field | Content |
|---|---|
| served capability | TL-P1/TL-P5 + BZ-14, BZ-17 |
| hypothesis | DR-EX02 / DR-EX03: bundle B (Godot 4.7.2, GDScript, built-in audio and translations) renders a note highway and live pitch at 1080p60 in nested Gamescope on the iGPU, with controller input, duplex audio, a de/en screen and observable xruns; its dev build runs on the host |
| metric | TL-K5 (indicative), KPI-01.FB, KPI-08 subset, peak RSS (diagnostic); frametime distribution (diagnostic only, ANA-56) |
| decision rule | bundle stays in the race iff TC01, TC09 and host-runnability pass and xruns are observable |
| timebox | 1 implement job (size S); at most one extension by the cto (DR §5) |
| stop | TC01/TC09 fail, not host-runnable, or xruns not observable → drop bundle |
| fallback | reserve bundle (RP-02); ML-A9 desktop path |

## Contents

| Path | Purpose |
|---|---|
| `godot/` | Godot project: `main.gd` (menu with controller focus navigation and de/en switch via `.po` catalogues, note highway `_draw`, song playback, microphone capture on a muted bus, NSDF pitch detector on a worker thread, JSON result), `i18n/{en,de}.po` |
| `slice_b.py` | harness (stdlib + `usn.audio`/`usn.rcsim`): `host-check`, `run --mode ui\|play\|probe`, `sweep`; virtual Xbox-360-class gamepad through `/dev/uinput`; analysis of pitch agreement |

## Reproduce (host, not usn-dev; ADR-0021)

```
export USN_WORK_DIR=...                      # outside the repo
# Godot 4.7.2-stable official Linux x86_64 binary, no install: unzip into ~/.local/share/usn-godot/
# (sha512 from the release SHA512-SUMS.txt); override with USN_GODOT=/path/to/binary
uv run --project tools usn-fixtures generate --set ds-fix-audio
S="uv run --project tools python experiments/DR-EX02-slice-b/slice_b.py"
$S host-check
$S run --mode ui    --igpu --duration 8           # controller: Down, A (de), A (en), Up, A (play)
$S run --mode play  --igpu --duration 20          # highway + live pitch via AT-02 loopback
$S run --mode probe --igpu --duration 15 [--induce-xrun]   # steady tone, capture-discontinuity method
$S sweep --igpu --duration 12                     # DR-EX03 quantum sweep (clock.force-quantum, restored after)
uv run --project tools usn-rcsim run --lc LC-1 -- uv run --project tools python experiments/DR-EX02-slice-b/slice_b.py run --mode play --igpu --duration 20
```

Wiring: the harness runs `gamescope --backend headless --prefer-vk-device VENDOR:DEVICE -W 1920 -H 1080 -r 60 -- godot --display-driver x11 --audio-driver PulseAudio`, with `PULSE_SINK=usn_at02_mic` (song output into the virtual mic) and `PULSE_SOURCE=usn_at02_mic.monitor` (the engine's microphone), so the song is the microphone signal. Screenshots and run records stay under `$USN_WORK_DIR/runs/ID/` (never committed).
