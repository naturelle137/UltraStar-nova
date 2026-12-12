# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""The user's USDB account (PFS-51, PVR-56): never in plaintext on disk, in logs or settings.

Order of lookup (S-1..S-3):
- S-1 Per session: the environment of the worker (`USN_USDB_USER`, `USN_USDB_PASSWORD`) holds the
  account in memory only; the caller asked the user and persists nothing.
- S-2 OS secret store: Secret Service (libsecret `secret-tool`, Linux). The password goes to the
  tool on stdin, never on a command line. Entry: service `usn-usdb`; secret = JSON user + password.
- S-3 Neither: no account, the USDB step is skipped (`fallback: no_credentials`).
The game shows the state from `status` (Settings, songs).
Other platforms have no backend yet (OQ-31): per-session only, nothing is persisted.
"""

import json
import os
import shutil
import subprocess
import sys

SERVICE = "usn-usdb"
ENV_USER = "USN_USDB_USER"
ENV_PASSWORD = "USN_USDB_PASSWORD"  # noqa: S105 (a variable name)
_LABEL = "UltraStar nova: USDB account"


class SecretError(OSError):
    """The secret store is missing or refused."""


def _tool() -> str | None:
    return shutil.which("secret-tool") if sys.platform.startswith("linux") else None


def available() -> bool:
    return _tool() is not None


def _run(args: list[str], stdin: str | None = None) -> subprocess.CompletedProcess:
    tool = _tool()
    if not tool:
        raise SecretError("no secret store on this system")
    try:
        return subprocess.run(
            [tool, *args], input=stdin, capture_output=True, text=True, timeout=30, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        raise SecretError(type(e).__name__) from e


def save(user: str, password: str) -> None:
    r = _run(["store", f"--label={_LABEL}", "service", SERVICE], json.dumps(
        {"user": user, "password": password}))  # fmt: skip
    if r.returncode:
        raise SecretError("the secret store refused the entry")


def forget() -> None:
    if _run(["clear", "service", SERVICE]).returncode:
        raise SecretError("the secret store refused removal")


def load(environ=os.environ) -> tuple[tuple[str, str] | None, str]:
    """((user, password) | None, where) with where = "session" | "store" | "none"."""
    user, password = environ.get(ENV_USER), environ.get(ENV_PASSWORD)
    if user and password:
        return (user, password), "session"
    if available():
        try:
            r = _run(["lookup", "service", SERVICE])
            if r.returncode == 0 and r.stdout.strip():
                d = json.loads(r.stdout)
                if d.get("user") and d.get("password"):
                    return (d["user"], d["password"]), "store"
        except (SecretError, ValueError, AttributeError):
            pass
    return None, "none"


def main(argv: list[str]) -> int:
    """`usn-prep usdb-account set USER` (password on stdin) | `status` | `forget`."""
    cmd = argv[0] if argv else ""
    if cmd == "set" and len(argv) == 2:
        password = sys.stdin.readline().rstrip("\r\n")
        if not password:
            print("the password is read from standard input", file=sys.stderr)
            return 2
        try:
            save(argv[1], password)
        except SecretError as e:
            print(f"not stored ({e}); pass the account per session instead", file=sys.stderr)
            return 1
        print("stored in the OS secret store")
        return 0
    if cmd == "status" and len(argv) == 1:
        creds, where = load()
        # the line the game reads: "session: USER", "store: USER", "no account", "no secret service"
        none = "no account" if available() else "no secret service"
        print(f"{where}: {creds[0]}" if creds else none)
        return 0
    if cmd == "forget" and len(argv) == 1:
        try:
            forget()
        except SecretError as e:
            print(f"not removed ({e})", file=sys.stderr)
            return 1
        print("removed")
        return 0
    print("usage: usn-prep usdb-account set USER (password on stdin) | status | forget",
          file=sys.stderr)  # fmt: skip
    return 2
