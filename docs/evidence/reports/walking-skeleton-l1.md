---
id: walking-skeleton-l1
evidence: ML-E1 scripted demo (dev-PC desktop run, headless null audio), ML-E2 first values, ML-E5 CI test
wp: WP-M1-57
traces: DR-N18, DR-INT03, DR-IF08 (product side), DR-TV04, ML-C1 L1, ML-C2 L1, ML-C3 L1, ML-C5 L1, ML-C21 L1, ML-C22 L1, GOV-V2
stack: Godot 4.7.2-stable + gdext 0.5.6 + Rust core (`product/core`)
host: RC-DEV (dev PC, host-run Godot, not RC-SIM, no display; null audio driver)
date: 2026-12-02
---

# Walking skeleton at L1: song -> sing -> score -> result

Inputs: DS-FIX only. The 5-note song `MIC_SONG` of `product/tests/test_headless.py`, generated click audio, DS-SYN WAVs from `usn.fixtures.write_synth` (pure timbre, no vibrato). No corpus, no lyrics, no real audio. No owner-song demo was run (optional deliverable).

## 1. ML-E1 scripted demo

```
uv run --project tools --locked python -I -m pytest product/tests/test_headless.py -p no:cacheprovider -s \
  -k "test_playable_loop_end_to_end_orders_perfect_detuned_silence or test_injected_syn_performance"
```
Per run (control interface, DR-IF10): headless start -> `select` (play) -> song loaded through the song model -> `--usn-mic=WAV` injects the DS-SYN performance as the microphone -> `start` -> the song ends -> screen `result` with the `naive-0` score in `state.score` -> `quit` (exit 0). The same test runs `perfect` twice and compares the score (deterministic). `test_result_screen_leads_back_to_the_menu` covers result -> menu.

## 2. ML-E2 first values (no threshold at L1)

| Quantity | Value | Source |
|---|---|---|
| score `perfect` | 9680 points (pitch 96 %, timing 100 %) | e2e test |
| score `detuned` (50 % of the notes 300 cent high) | 3872 points (pitch 38 %, timing 40 %) | e2e test |
| score `silence` | 0 points | e2e test |
| TL-K7 (display offset, sync song) | max abs 12.6 ms, jitter 5.4 ms, 10/10 matched | [wp-m1-54-playback.md](wp-m1-54-playback.md) §2 |
| TL-K4.S (replay run) | RPA 0.96, voicing recall 0.976, false alarm 0.05 | [wp-m1-56-live-pitch.md](wp-m1-56-live-pitch.md) §2 |

Score ordering perfect > detuned > silence holds. `perfect` is below 10000 because the YIN frame grid and the note edges cost frames (RPA 0.96).

## 3. ML-E5 CI link

`test_playable_loop_end_to_end_orders_perfect_detuned_silence` runs in the CI job `product` (`scripts/product-check.sh`), which `ci-ok` requires. Green on the PR head; the `main` run after merge is the ML-E5 link ([ci.yml](../../../.github/workflows/ci.yml)).

## 4. Credits proposed (GOV-V2; each against maturity-levels.md §5 L1)

| ID | L1 meaning | Evidence |
|---|---|---|
| ML-C1 | Classic song audio plays with lyrics/notes displayed in time | song plays from the audio clock with lyrics and note highway, TL-K7 first value: [wp-m1-54-playback.md](wp-m1-54-playback.md) |
| ML-C2 | Live pitch contour from microphone shown | capture, YIN frames, live pitch on the sing line; device run on the host PipeWire: [wp-m1-56-live-pitch.md](wp-m1-56-live-pitch.md) |
| ML-C3 (classic) | score computed for a recorded performance against classic song data | rules v0 reference with golden vectors: [scoring-rules-v0-kpi10.md](scoring-rules-v0-kpi10.md) (ML-D06 now holds: ML-C2 L1, ML-C5 L1); in the product the recorded DS-SYN performance is scored against the classic song (`naive-0`, §2) |
| ML-C5 | Parser reads classic .txt + audio; sample song plays | codec + song model in the product, DS-FIX fixtures play to the end: [wp-m1-54-playback.md](wp-m1-54-playback.md) |
| ML-C21 | Builds and runs on the Bazzite dev PC | `scripts/product-check.sh` builds and runs the product on the dev PC (Godot on the host, Rust in distrobox `usn-dev`); [wp-m1-52-integration.md](wp-m1-52-integration.md) |
| ML-C22 | String externalisation mechanism and locale switch shown | all UI text from `product/godot/i18n/{de,en}.po`, KPI-09 check in `test_catalogues_are_complete_and_scene_has_no_user_facing_literal` incl. the result screen; locale switch by `setting`/UI |

Not credited: ML-C4 L1:loop. The loop here starts from the fixed menu entry or `--usn-song`; choosing a song in the song list does not yet start it, so "select -> sing -> result" is not complete.

## 5. Limits

- RC-DEV, headless, null audio driver: no device latency, no display, no controller. The device path is evidenced only by the WP-M1-56 run.
- `naive-0` is a placeholder (TD-001): no latency calibration, no octave folding, no confidence gate; rules v0/v1 adoption is DR-N23 (M2). Its values are not KPI-10 or TL-K6 values.
- The sung input is synthetic; no human performance was scored.
