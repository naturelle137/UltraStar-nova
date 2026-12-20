# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""The game starts the worker without `fork` (#749), so it cannot prepare the new process before
`exec`: the worker does that itself, as the first thing it runs."""

import ctypes
import os
import signal
import sys

ENV = "USN_PARENT_PID"
PR_SET_PDEATHSIG = 1


def tie_to_parent() -> None:
    """Started by the game: lowest CPU priority, and killed when the game ends. Without `ENV` (run
    by hand) nothing happens."""
    parent = os.environ.pop(ENV, None)
    if parent is None or not sys.platform.startswith("linux"):
        return
    os.setpriority(os.PRIO_PROCESS, 0, 19)
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(PR_SET_PDEATHSIG, signal.SIGKILL, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "prctl(PR_SET_PDEATHSIG)")
    # the game ended before the line above: no signal comes any more
    if os.getppid() != int(parent) and not _alive(int(parent)):
        os._exit(1)


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True
