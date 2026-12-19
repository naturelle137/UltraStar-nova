# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import time

import pytest

from usn import graphtrace

# The shape `pw-profiler -J` writes: an array, one object per line, `info` before each cycle.
RAW = """[{ "type": "info", "count": 1, "cpu_load0": 0.1 },
{ "type": "clock", "id": 56, "nsec": 1000000000, "duration": 256, "xrun": 0 },
{ "type": "driver", "id": 56, "name": "mic", "signal": 1000010000, "awake": 1000012000, "finish": 1000013000 },
{ "type": "follower", "id": 9, "name": "game", "signal": 1000013000, "awake": 1005013000, "finish": 1005020000, "status": "finished", "xrun_count": 2 },
{ "type": "info", "count": 2, "cpu_load0": 0.1 },
{ "type": "clock", "id": 55, "nsec": 1001000000, "duration": 512, "xrun": 0 },
{ "type": "driver", "id": 55, "name": "idle-sink", "signal": 1001010000, "awake": 1001012000, "finish": 1001013000 },
{ "type": "info", "count": 3, "cpu_load0": 0.1 },
{ "type": "clock", "id": 56, "nsec": 1005333000, "duration": 256, "xrun": 256 },
{ "type": "driver", "id": 56, "name": "mic", "signal": 1005343000, "awake": 1005345000, "finish": 1005346000 },
{ "type": "follower", "id": 9, "name": "game", "signal": 1005346000, "awake": 1005350000, "finish": 1005351000, "status": "finished", "xrun_count": 2 },
{ "type": "info", "count": 4, "cpu_load0": 0.1 },
{ "type": "clock", "id": 56, "nsec": 1010666000, "duration": 2
"""  # noqa: E501


def test_cycles_keep_the_nodes_wake_times_and_skip_idle_drivers_and_a_cut_line():
    got = list(graphtrace.cycles(RAW.splitlines()))
    assert [(c["d"], c["q"], c["x"]) for c in got] == [("mic", 256, 0), ("mic", 256, 256)]
    assert (got[0]["s"], got[0]["a"], got[0]["f"]) == (10, 12, 13)
    # signalled 13 us into the cycle, awake 5 ms later: the client, not the server, was late
    assert got[0]["n"] == [["game", 13, 5013, 5020, "finished", 2]]


def test_around_takes_the_cycles_before_an_event():
    graph = [{"t": t * 1_000_000} for t in (0, 50, 80, 100, 105, 120)]
    got = graphtrace.around(graph, [100_000_000])
    assert [[c["t"] // 1_000_000 for c in cs] for cs in got] == [[80, 100, 105]]


def test_events_of_the_audio_trace_are_printed_with_their_cycles(tmp_path, capsys):
    rows = [
        {"kind": "open", "t_ns": 500_000_000, "input": False},
        {"kind": "callback", "t_ns": 900_000_000, "input": False},
        {"kind": "gap", "t_ns": 1_006_000_000, "input": True},
    ]
    (tmp_path / graphtrace.AUDIO_NAME).write_text("".join(json.dumps(r) + "\n" for r in rows))
    (tmp_path / "raw").write_text(RAW)
    assert graphtrace.reduce(tmp_path / "raw", tmp_path / graphtrace.NAME) == 2
    assert graphtrace.main([str(tmp_path)]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0] == "## gap capture at 0.506 s"
    assert [json.loads(x)["dt_us"] for x in out[1:]] == [-6000, -667]


@pytest.mark.parametrize("cycles", [0, 2])
def test_record_runs_the_profiler_and_fails_without_a_cycle(tmp_path, monkeypatch, cycles):
    # a stand-in on PATH: writes the recording when it is interrupted, as pw-profiler does
    (tmp_path / "data").write_text(RAW if cycles else "[\n")
    stub = tmp_path / "bin" / "pw-profiler"
    stub.parent.mkdir()
    stub.write_text(
        f"#!/bin/sh\ntrap 'cat {tmp_path}/data; exit 0' INT\ntouch {tmp_path}/up\n"
        "while :; do sleep 0.05; done\n"
    )
    stub.chmod(0o755)
    monkeypatch.setenv("PATH", f"{stub.parent}:/usr/bin:/bin")
    assert graphtrace.available()

    def run():
        with graphtrace.record(tmp_path):
            deadline = time.monotonic() + 30
            while not (tmp_path / "up").exists() and time.monotonic() < deadline:
                time.sleep(0.01)

    if cycles:
        run()
        assert len((tmp_path / graphtrace.NAME).read_text().splitlines()) == cycles
    else:
        with pytest.raises(RuntimeError, match="no graph cycle"):
            run()
    assert not (tmp_path / graphtrace.RAW_NAME).exists()
