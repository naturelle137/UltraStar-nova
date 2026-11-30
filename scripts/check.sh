#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Local quality gate; CI runs the same script.
set -euo pipefail
cd "$(dirname "$0")/.."

fail=0

echo "== (a) REUSE licence lint"
if command -v reuse >/dev/null 2>&1; then
  reuse lint || fail=1
elif command -v uvx >/dev/null 2>&1; then
  uvx reuse lint || fail=1
else
  echo "ERROR: neither 'reuse' nor 'uvx' found. Install uv (https://docs.astral.sh/uv/) or reuse." >&2
  exit 1
fi

echo "== (b) Markdown link check"
python3 -I scripts/check_links.py || fail=1

echo "== (c) Guard: no media / model weights"
# Keep in sync with the protective block in .gitignore.
# Images (jpg/jpeg/webp) are allowed only under assets/brand/.
bad=$( { git ls-files; git diff --cached --name-only --diff-filter=ACMR; } | sort -u \
  | grep -Ei '\.(mp3|flac|wav|ogg|opus|m4a|aac|mp4|mkv|webm|avi|mov|onnx|pt|pth|safetensors|ckpt|gguf|h5|tflite|npz|jpg|jpeg|webp)$|^(corpus|data|runs)/' \
  | grep -v '^assets/brand/' || true)
if [ -n "$bad" ]; then
  echo "ERROR: forbidden media/weights/corpus files tracked or staged:" >&2
  echo "$bad" >&2
  echo "See docs/legal/third-party.md for the exception procedure." >&2
  fail=1
fi

echo "== (d) Guard: no UltraStar song files"
# A line starting with '#BPM:' is the UltraStar song header (song files carry lyrics/notes; never commit them).
# Searches the index (tracked + staged content); generated fixtures under tests/fixtures/ are allowed.
songs=$(git grep --cached -I -l -i -E '^#BPM:' -- . ':(exclude)tests/fixtures/' || true)
if [ -n "$songs" ]; then
  echo "ERROR: UltraStar song header (#BPM:) found in tracked/staged files outside tests/fixtures/:" >&2
  echo "$songs" >&2
  echo "Song .txt files stay outside the repo (USN_CORPUS_DIR/USN_WORK_DIR); generated fixtures go to tests/fixtures/. See docs/legal/third-party.md." >&2
  fail=1
fi

if [ "$fail" -ne 0 ]; then
  echo "check.sh: FAILED" >&2
  exit 1
fi
echo "check.sh: OK"
