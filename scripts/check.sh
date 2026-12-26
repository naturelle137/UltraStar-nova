#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Local quality gate; CI runs the same script.
set -euo pipefail
cd "$(dirname "$0")/.."

# All test files of the gate go to one directory on disk (#802).
if [ -z "${USN_CHECK_TMP:-}" ]; then
  exec scripts/dev/with-disk-tmp.sh scripts/check.sh "$@"
fi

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
# Searches the index (tracked + staged content); generated fixtures under tests/fixtures/ and conformance cases under tests/conformance/ are allowed.
songs=$(git grep --cached -I -l -i -E '^#BPM:' -- . ':(exclude)tests/fixtures/' ':(exclude)tests/conformance/' || true)
if [ -n "$songs" ]; then
  echo "ERROR: UltraStar song header (#BPM:) found in tracked/staged files outside tests/fixtures/ and tests/conformance/:" >&2
  echo "$songs" >&2
  echo "Song .txt files stay outside the repo (USN_CORPUS_DIR/USN_WORK_DIR); generated fixtures go to tests/fixtures/ or tests/conformance/. See docs/legal/third-party.md." >&2
  fail=1
fi

echo "== (e) Guard: only AGPL-3.0-compatible licences"
# REUSE lint (a) forces a LICENSES/ text for every licence used in the repo, so checking these names covers all files.
# The list is scripts/agpl-compatible-licences.txt (also read by usn-bundle-notices for the release bundle).
# Extend it only with AGPL-3.0-compatible licences (docs/legal/third-party.md checklist item 2).
for f in LICENSES/*; do
  id=$(basename "$f"); id=${id%.txt}
  if ! grep -qxF "$id" scripts/agpl-compatible-licences.txt; then
    echo "ERROR: licence '$id' is not on the AGPL-3.0-compatible list. See docs/legal/third-party.md." >&2
    fail=1
  fi
done

echo "== (f) Guard: shared lists merge without conflicts (conflict markers, changelog fragments, translation keys)"
python3 -I scripts/check_shared.py || fail=1

echo "== (g) Tools and product/prep: lint, tests, licence check"
if command -v uv >/dev/null 2>&1; then
  uv sync --project tools --locked || fail=1
  uv run --project tools --locked ruff check tools || fail=1
  uv run --project tools --locked ruff format --check tools || fail=1
  # Rust differential/conformance tests need cargo; without it they would skip (#439).
  scripts/dev/with-cargo.sh uv run --project tools --locked pytest tools/tests || fail=1
  uv run --project tools --locked usn-licence-check || fail=1
  # Song preparation worker (ADR-0032): own lock, same licence allowlist.
  uv sync --project product/prep --locked || fail=1
  uv run --project product/prep --locked ruff check product/prep || fail=1
  uv run --project product/prep --locked ruff format --check product/prep || fail=1
  uv run --project product/prep --locked pytest product/prep/tests || fail=1
  uv run --project product/prep --locked usn-licence-check --lock product/prep/uv.lock \
    --allowlist tools/licence-allowlist.toml || fail=1
else
  echo "ERROR: 'uv' not found (https://docs.astral.sh/uv/)." >&2
  fail=1
fi

echo "== (h) Product: build, Rust tests, headless tests"
if [ "${USN_SKIP_PRODUCT:-}" = "1" ]; then
  # Only the CI job "checks" sets this: the CI job "product" runs scripts/product-check.sh itself.
  echo "SKIPPED (USN_SKIP_PRODUCT=1): covered by the CI job 'product'"
else
  scripts/product-check.sh || fail=1
fi

if [ "$fail" -ne 0 ]; then
  echo "check.sh: FAILED" >&2
  exit 1
fi
echo "check.sh: OK"
