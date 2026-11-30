# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import os
from dataclasses import replace

import pytest

from usn.stages import Cancelled, CancelToken, FakeStage, Inputs, check_contract, run


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path / "work"))
    audio = tmp_path / "audio"
    audio.write_bytes(b"audio")
    return Inputs(audio, {}, {}, 1, {"threads": 2, "ram": 100}, CancelToken())


class Counting(FakeStage):
    def __init__(self):
        self.calls = 0

    def run(self, inputs):
        self.calls += 1
        assert inputs.caps == {"threads": 2, "ram": 100}
        return super().run(inputs)


def test_cache_invalidation_and_corruption(setup, tmp_path):
    stage = Counting()
    first = run(stage, setup)
    assert run(stage, setup) == first
    assert stage.calls == 1
    for changed in (
        replace(setup, params={"x": 1}),
        replace(setup, seed=2),
        replace(setup, upstream={"in": first}),
    ):
        run(stage, changed)
    stage.version = "other"
    run(stage, setup)
    setup.audio.write_bytes(b"other audio")
    run(stage, setup)
    assert stage.calls == 6
    for path in (tmp_path / "work" / "stage-cache").iterdir():
        path.write_bytes(b"broken")
    run(stage, setup)
    assert stage.calls == 7


def test_dependants_only(setup):
    a, b, unrelated = Counting(), Counting(), Counting()
    b.id, unrelated.id = "b", "unrelated"
    out = run(a, setup)
    run(b, replace(setup, upstream={"a": out}))
    run(unrelated, setup)
    a.version = "new"
    # A changed upstream identity invalidates its dependant even when bytes happen to match.
    out = run(a, setup)
    run(b, replace(setup, upstream={"a": out}))
    run(unrelated, setup)
    assert (a.calls, b.calls, unrelated.calls) == (2, 2, 1)


def test_contract_and_missing_parts(setup):
    check_contract(FakeStage(), setup)

    class Broken(FakeStage):
        missing = "stamp"

        def run(self, inputs):
            result = super().run(inputs)
            setattr(result, self.missing, None)
            return result

    for part in ("stamp", "confidence", "resource_profile"):
        stage = Broken()
        stage.missing = part
        with pytest.raises(ValueError, match=part):
            check_contract(stage, setup)

    class Random(FakeStage):
        def run(self, inputs):
            result = super().run(inputs)
            result.artefacts["output"] = os.urandom(16)
            return result

    with pytest.raises(ValueError, match="nondeterministic"):
        check_contract(Random(), setup)


def test_cancel_and_crash_never_publish(setup, tmp_path):
    class Interrupted(FakeStage):
        def run(self, inputs):
            inputs.cancel.cancel()
            return super().run(inputs)

    with pytest.raises(Cancelled):
        run(Interrupted(), setup)

    class Crashed(FakeStage):
        def run(self, inputs):
            raise RuntimeError("crash")

    with pytest.raises(RuntimeError, match="crash"):
        run(Crashed(), replace(setup, cancel=CancelToken()))
    assert list((tmp_path / "work" / "stage-cache").iterdir()) == []
