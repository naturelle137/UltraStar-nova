# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""The device callback threads run with realtime scheduling, so background load does not slip
buffers (#510). Needs the host's PipeWire and rtkit; skipped without them (CI)."""

import os
import shutil
import signal
import subprocess
import time
from pathlib import Path

import pytest

from usn import fixtures, productrun

RTKIT = ["busctl", "--system", "get-property", "org.freedesktop.RealtimeKit1"]
RTKIT += ["/org/freedesktop/RealtimeKit1", "org.freedesktop.RealtimeKit1", "MaxRealtimePriority"]
AUDIO_THREADS = {"pw_out", "pw_in"}  # names cpal gives its PipeWire callback threads


def host_has(cmd: list[str]) -> bool:
    return shutil.which(cmd[0]) is not None and not subprocess.run(cmd, capture_output=True).returncode


pytestmark = pytest.mark.skipif(
    not (host_has(["pactl", "info"]) and host_has(RTKIT)), reason="needs PipeWire and rtkit"
)


def realtime(pid: int) -> dict[str, bool]:
    got = {}
    for task in Path(f"/proc/{pid}/task").iterdir():
        name = (task / "comm").read_text().strip()
        if name in AUDIO_THREADS:
            policy = os.sched_getscheduler(int(task.name)) & ~os.SCHED_RESET_ON_FORK
            got[name] = policy in (os.SCHED_RR, os.SCHED_FIFO)
    return got


def test_output_and_capture_callbacks_are_realtime(tmp_path):
    fixtures.write_audio_set(tmp_path / "sync")
    txt = tmp_path / "sync" / "sync-song.txt"
    shutil.copy(productrun.SYNC_TXT, txt)
    want = dict.fromkeys(AUDIO_THREADS, True)
    with productrun.NullSink("rt") as sink:
        flags = [f"--usn-song={txt}", f"--usn-song-audio={txt.with_suffix('.wav')}"]
        flags += [f"--usn-mic=device:{sink.name}"]
        with productrun.Product(tmp_path / "run", "headless", sink.name, flags) as p:
            p.do(cmd="select")
            p.do(cmd="start")
            assert p.state()["audio_backend"] == "cpal"
            deadline = time.monotonic() + 5  # promotion follows the first callback
            while (got := realtime(p.proc.pid)) != want and time.monotonic() < deadline:
                time.sleep(0.1)
            assert got == want
            status = Path(f"/proc/{p.proc.pid}/status").read_text()
            ignored = int(status.split("SigIgn:")[1].split()[0], 16)
            assert ignored >> (signal.SIGXCPU - 1) & 1, "an RT budget overrun would end the game"
    assert '"xrun"' not in p.log.read_text(encoding="utf-8")
