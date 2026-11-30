# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Fail-fast data-directory resolution (ADR-0021): only USN_* variables, no defaults."""

import json
import os
import sys
from pathlib import Path

VARS = ("USN_CORPUS_DIR", "USN_WORK_DIR", "USN_MODEL_DIR")
REPO_ROOT = Path(__file__).resolve().parents[3]


class PathError(Exception):
    """Unset, relative or forbidden data path."""

    def __init__(self, var: str, reason: str):
        super().__init__(f"{var}: {reason}")
        self.var = var
        self.reason = reason


def _forbidden(p: Path) -> str | None:
    if p.is_relative_to(REPO_ROOT):
        return "inside the repository"
    if ".hq-worktrees" in p.parts:
        return "inside an HQ worktree"
    return None


def resolve(var: str, env: dict[str, str] | None = None) -> Path:
    """Return the resolved absolute path of data variable `var` or raise PathError."""
    if var not in VARS:
        raise PathError(var, "unknown data variable")
    raw = (os.environ if env is None else env).get(var, "")
    if not raw.strip():
        raise PathError(var, "unset or empty; see .env.example")
    p = Path(raw).expanduser()
    if not p.is_absolute():
        raise PathError(var, "must be an absolute path")
    p = p.resolve()
    if (why := _forbidden(p)) is not None:
        raise PathError(var, why)
    return p


def fail_json(err: PathError) -> int:
    print(json.dumps({"ok": False, "var": err.var, "error": err.reason}))
    return 2


def main() -> int:
    """usn-paths [VAR...]: print resolved paths as one-line JSON; non-zero on error."""
    names = sys.argv[1:] or list(VARS)
    try:
        out = {n: str(resolve(n)) for n in names}
    except PathError as e:
        return fail_json(e)
    print(json.dumps({"ok": True, **out}))
    return 0
