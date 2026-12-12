#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Bundle the song preparation worker beside the game (ADR-0032, ADR-0027 (a), WP-M2-38): a
# standalone CPython 3.13, the locked environment of prep/uv.lock without dev tools, generated
# notices/SBOM, and the launcher `usn-prep` that finds all of it relative to itself. Needs uv at
# build time only. No model weights (ADR-0033). Fails when a bundled package is not on the
# AGPL-3.0-compatible list (scripts/agpl-compatible-licences.txt).
# Usage: product/bundle-prep.sh DEST_DIR      (writes DEST_DIR/usn-prep and DEST_DIR/usn-prep-env/)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
dest=${1:?usage: bundle-prep.sh DEST_DIR}
command -v uv >/dev/null 2>&1 || { echo "bundle-prep.sh: uv not found (build time only)" >&2; exit 1; }
mkdir -p "$dest"
dest=$(cd "$dest" && pwd)
work=$(mktemp -d "$dest/.bundle.XXXXXX")
trap 'rm -rf "$work"' EXIT
env_dir=$work/usn-prep-env
mkdir -p "$env_dir"
# Godot must not scan the environment (thousands of foreign files; its import crashed on them, #546).
: >"$env_dir/.gdignore"
# Standalone CPython (python-build-standalone, managed by uv): copied, so the bundle holds no link into uv.
py=$(uv python find --managed-python 3.13 2>/dev/null) || {
  uv python install --managed-python 3.13 >&2
  py=$(uv python find --managed-python 3.13)
}
cp -a "$(dirname "$(dirname "$(readlink -f "$py")")")" "$env_dir/python"
rm -f "$env_dir"/python/lib/python3.*/EXTERNALLY-MANAGED
bpy=$env_dir/python/bin/python3
# The locked packages; the two own packages come as wheels (a non-editable install: the song model
# schema is package data of usn, and nothing points back into the checkout).
uv export --project "$here/prep" --locked --no-dev --no-editable --no-hashes --quiet -o "$work/req.txt"
grep -vxE '\.|\.\./\.\./tools' "$work/req.txt" >"$work/req-locked.txt"
uv build --wheel --quiet "$here/../tools" -o "$work/wheels"
uv build --wheel --quiet "$here/prep" -o "$work/wheels"
uv pip install --quiet --python "$bpy" --break-system-packages --no-deps --compile-bytecode \
  -r "$work/req-locked.txt" "$work"/wheels/*.whl
# Prune what the worker never runs (TL-K8): the standard library's tests and GUI, the headers, and the
# test suites inside the packages.
find "$env_dir"/python/lib/python3.* -maxdepth 1 \( -name test -o -name idlelib -o -name tkinter -o -name turtledemo -o -name ensurepip \) -exec rm -rf {} +
rm -rf "$env_dir"/python/include "$env_dir"/python/share
find "$env_dir"/python/lib/python3.*/site-packages -type d -name tests -prune -exec rm -rf {} +
# direct_url.json of the two wheels names the build directory: no path of the build host in the bundle.
find "$env_dir"/python/lib/python3.*/site-packages -path '*.dist-info/direct_url.json' -delete
find "$env_dir"/python/lib/python3.*/site-packages -path '*.dist-info/RECORD' -exec sed -i '/\.dist-info\/direct_url\.json,/d' {} +
# The Silero VAD weights inside the faster-whisper wheel are not used (usn_prep.asr): not shipped.
rm -rf "$env_dir"/python/lib/python3.*/site-packages/faster_whisper/assets
# Console scripts carry the build path in their shebang and are not used (the launcher runs -m).
find "$env_dir/python/bin" \( -type f -o -type l \) ! -name 'python*' -delete
"$bpy" -I -m usn.bundle_notices --site "$("$bpy" -I -c 'import site; print(site.getsitepackages()[0])')" \
  --python-dir "$env_dir/python" --licences "$here/../scripts/agpl-compatible-licences.txt" \
  --out "$env_dir/notices" >/dev/null || { echo "bundle-prep.sh: licence check of the bundled packages failed" >&2; exit 1; }
cat >"$work/usn-prep" <<'L'
#!/bin/sh
here=$(cd "$(dirname "$0")" && pwd -P)
exec "$here/usn-prep-env/python/bin/python3" -I -m usn_prep "$@"
L
chmod +x "$work/usn-prep"
rm -rf "$dest/usn-prep-env"
mv "$env_dir" "$dest/usn-prep-env"
mv -f "$work/usn-prep" "$dest/usn-prep"
echo "bundle-prep.sh: OK ($dest/usn-prep)"
