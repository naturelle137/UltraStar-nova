---
id: wp-m2-11-devices
evidence: host smoke of the device list and choice (VM-01, no credit, no threshold); real PipeWire on the dev PC (RC-DEV), virtual devices
wp: WP-M2-11
traces: DR-N22, DR-N19, DR-SUB01, DR-SUB09, DR-IF06, DR-IF10, ML-C2, ML-C18
stack: Godot 4.7.2-stable + gdext + Rust core (`product/core`), cpal 0.18.2 PipeWire backend
date: 2026-12-04
---

# WP-M2-11: microphone and output choice, host smoke

Headless product run on the host (`--usn-audio=auto --usn-control`, temporary config directory). Devices: a null sink `usn_smoke_out` and a remapped monitor source `usn_smoke_mic`, both created for the run and removed afterwards. The host had no physical microphone or speaker connected; one further null sink of another process was listed and is omitted below.

## 1. Observed

| Step | Result |
|---|---|
| Enumeration | system list: the virtual microphone as only input; sinks as outputs; no sink monitors, no streams of other programs, no PipeWire default stand-ins |
| Choose, quit, restart | both choices restored |
| Sing the fixture tone | backend `cpal`, capture from the chosen microphone, 99 frames after 2 s, 0 clock xruns |
| Remove the chosen microphone during the song | capture error from PipeWire -> one replacement attempt; no other source exists -> notice state `fallback` and `unavailable`, the song continues |

Not covered on the host: a physical USB microphone, a fallback that finds another microphone and unplugging the output (all three covered headless with injected lists, `product/tests/test_devices.py`; unplugging the output on this host would have moved the tone onto another process's sink).

## 2. Log

```text
source system
input {'id': 'pipewire:usn_smoke_mic', 'name': 'USN-Smoke-Mic'}
output {'id': 'pipewire:usn_smoke_out', 'name': 'USN-Smoke-Output'}
{'ok': True}
{'ok': True}
restart {"backend": null, "mic": null, "clock_ms": 0, "xruns": 0, "input": {"active": "pipewire:usn_smoke_mic", "chosen": "pipewire:usn_smoke_mic", "chosen_name": "USN-Smoke-Mic", "fallback": false, "fixed": false, "unavailable": false}, "output": {"active": "pipewire:usn_smoke_out", "chosen": "pipewire:usn_smoke_out", "chosen_name": "USN-Smoke-Output", "fallback": false, "fixed": false, "unavailable": false}}
singing {"backend": "cpal", "mic": {"device": "pipewire:usn_smoke_mic", "frames": 99, "source": "device"}, "clock_ms": 2021, "xruns": 0, "input": {"active": "pipewire:usn_smoke_mic", "chosen": "pipewire:usn_smoke_mic", "chosen_name": "USN-Smoke-Mic", "fallback": false, "fixed": false, "unavailable": false}, "output": {"active": "pipewire:usn_smoke_out", "chosen": "pipewire:usn_smoke_out", "chosen_name": "USN-Smoke-Output", "fallback": false, "fixed": false, "unavailable": false}}
mic_unplugged {"backend": "cpal", "mic": null, "clock_ms": 4035, "xruns": 0, "input": {"active": null, "chosen": "pipewire:usn_smoke_mic", "chosen_name": "USN-Smoke-Mic", "fallback": true, "fixed": false, "unavailable": true}, "output": {"active": "pipewire:usn_smoke_out", "chosen": "pipewire:usn_smoke_out", "chosen_name": "USN-Smoke-Output", "fallback": false, "fixed": false, "unavailable": false}}
events: ['screen.menu', 'screen.menu', 'screen.play', 'audio.input-replaced', 'screen.menu']
```
