#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
# Run a command with its own TMPDIR on disk (#802): one gate run needs up to about 3 GB, and /tmp is RAM.
# The directory is removed after a passing run and kept after a failed one, until the next run
# from the same checkout. TMPDIR is used as the parent if it is on disk under HOME; only HOME is
# sure to be the same directory inside the usn-dev toolbox.
# Usage: with-disk-tmp.sh COMMAND [ARG...]
set -euo pipefail

base="$HOME/.cache/usn-check"
# compared as resolved paths: HOME may be a symlink (/home -> /var/home)
if [ -n "${TMPDIR:-}" ] && [[ "$(realpath -m "$TMPDIR")" == "$(realpath -m "$HOME")"/* ]]; then
  case "$(stat -f -c %T "$TMPDIR")" in
    tmpfs | ramfs) ;;
    *) base=$TMPDIR ;;
  esac
fi
mkdir -p "$base"

remove() {
  # tests leave read-only directories behind
  chmod -R u+rwX "$1" 2>/dev/null || true
  rm -rf -- "$1"
}

# one name per checkout and process: what an earlier, finished run of this checkout kept goes now
key="usn-check-$(pwd -P | cksum | cut -d' ' -f1)"
for old in "$base/$key"-*; do
  if [ -d "$old" ] && ! kill -0 "${old##*-}" 2>/dev/null; then
    remove "$old"
  fi
done

dir="$base/$key-$$"
mkdir "$dir"
status=0
TMPDIR="$dir" USN_CHECK_TMP="$dir" "$@" || status=$?
if [ "$status" -eq 0 ]; then
  remove "$dir"
else
  echo "Temporary files of the failed run are kept in $dir" >&2
fi
exit "$status"
