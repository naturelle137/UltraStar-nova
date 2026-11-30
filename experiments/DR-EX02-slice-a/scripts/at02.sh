#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# AT-02 (metrics.md): a PipeWire null sink; its monitor is the microphone, `pw-play --target usn_at02 WAV` feeds it.
# usage: at02.sh load|unload  ; node name: usn_at02 ; the app's `pw-play --target usn_at02 WAV` feeds it.
set -euo pipefail
case "${1:-}" in
  load) pactl load-module module-null-sink sink_name=usn_at02 \
          channel_map=mono rate=48000 sink_properties=device.description=usn_at02_mic ;;
  unload) pactl unload-module "${2:?module id}" ;;
  *) echo "usage: $0 load|unload [id]" >&2; exit 2 ;;
esac
