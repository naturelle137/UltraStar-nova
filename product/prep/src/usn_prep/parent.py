# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""The game starts the worker without `fork` (#749), so it cannot prepare the new process before
`exec`: the worker does that itself, as the first thing it runs.

It also switches transparent huge pages off for itself. Where the kernel compacts memory for a
huge page on demand (NumPy asks for them), the allocating thread moves pages of other processes,
the game's among them. The game's audio thread waits for such a page, and the worker, at nice 19
on one CPU, may be preempted while it holds it (TL-K5, #749)."""

import ctypes
import os
import signal
import sys

ENV = "USN_PARENT_PID"
PR_SET_PDEATHSIG = 1
PR_SET_THP_DISABLE = 41


def tie_to_parent() -> None:
    """Started by the game: lowest CPU priority, no transparent huge pages, and killed when the game
    ends. Without `ENV` (run by hand) nothing happens."""
    parent = os.environ.pop(ENV, None)
    if parent is None or not sys.platform.startswith("linux"):
        return
    os.setpriority(os.PRIO_PROCESS, 0, 19)
    libc = ctypes.CDLL(None, use_errno=True)
    # a kernel without transparent huge pages refuses, and then there is nothing to switch off
    libc.prctl(PR_SET_THP_DISABLE, 1, 0, 0, 0)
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
