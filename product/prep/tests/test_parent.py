# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="Linux only")

SRC = Path(__file__).parents[1] / "src"
ENV = os.environ | {"PYTHONPATH": str(SRC)}
WORKER = (
    "import os, sys, time\n"
    "from usn_prep.parent import tie_to_parent\n"
    "tie_to_parent()\n"
    "print(os.getpid(), os.getpriority(os.PRIO_PROCESS, 0), 'USN_PARENT_PID' in os.environ,"
    " flush=True)\n"
    "time.sleep(60)\n"
)
# stands for the game: starts the worker the way the product does, then waits
GAME = (
    "import os, subprocess, sys, time\n"
    f"p = subprocess.Popen([sys.executable, '-c', {WORKER!r}],"
    " env=os.environ | {'USN_PARENT_PID': str(os.getpid())})\n"
    "time.sleep(60)\n"
)


def state(pid: int) -> str:
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
    except OSError:
        return "gone"


def test_the_worker_runs_at_lowest_priority_and_dies_with_the_game():
    game = subprocess.Popen([sys.executable, "-c", GAME], env=ENV, stdout=subprocess.PIPE)
    pid = None
    try:
        first = game.stdout.readline().split()
        pid = int(first[0])
        assert first[1:] == [b"19", b"False"]
        game.send_signal(signal.SIGKILL)  # no chance to stop its worker
        game.wait()
        deadline = time.monotonic() + 30
        while state(pid) not in ("gone", "Z") and time.monotonic() < deadline:
            time.sleep(0.05)
        assert state(pid) in ("gone", "Z")
    finally:
        game.kill()
        game.wait()
        if pid and state(pid) not in ("gone", "Z"):
            os.kill(pid, signal.SIGKILL)


def test_a_worker_whose_game_is_already_gone_ends_at_once():
    ended = subprocess.Popen([sys.executable, "-c", ""])
    ended.wait()
    env = ENV | {"USN_PARENT_PID": str(ended.pid)}
    got = subprocess.run(
        [sys.executable, "-c", WORKER], env=env, capture_output=True, timeout=30, check=False
    )
    assert (got.returncode, got.stdout) == (1, b"")


def test_the_entry_point_ties_itself_before_it_loads_the_worker():
    env = ENV | {"USN_PARENT_PID": "999999999"}
    got = subprocess.run(
        [sys.executable, "-m", "usn_prep", "--help"],
        env=env,
        capture_output=True,
        timeout=30,
        check=False,
    )
    assert (got.returncode, got.stdout) == (1, b"")


def test_the_worker_and_what_it_starts_get_no_transparent_huge_pages():
    # a compaction for a huge page moves pages of the game while its audio thread needs them (#749)
    report = (
        "from pathlib import Path\n"
        "print(Path('/proc/self/status').read_text().split('THP_enabled:')[1].split()[0])\n"
    )
    code = (
        "import subprocess, sys\n"
        "from usn_prep.parent import tie_to_parent\n"
        f"{report}"
        "tie_to_parent()\n"
        f"{report}"
        "sys.stdout.flush()\n"
        f"subprocess.run([sys.executable, '-c', {report!r}], check=True)\n"
    )
    got = subprocess.run(
        [sys.executable, "-c", code],
        env=ENV | {"USN_PARENT_PID": str(os.getpid())},
        capture_output=True,
        timeout=30,
        check=True,
    )
    before, after, child = got.stdout.split()
    if before == b"0":
        pytest.skip("this kernel gives the test process no transparent huge pages")
    assert (after, child) == (b"0", b"0")
