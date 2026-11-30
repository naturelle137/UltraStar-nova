# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import pytest

from usn import collect as co
from usn import libscale


@pytest.fixture(autouse=True)
def work(tmp_path, monkeypatch):
    monkeypatch.setenv("USN_WORK_DIR", str(tmp_path))


def fake(p, hook=None):
    return co.FakeStore(p, hook)


def test_fake_store_conforms():
    assert co.conformance(fake) == []


def test_every_reason_has_a_scenario_and_a_mutant_is_caught():
    for code in co.REASONS:

        class Mutant(co.FakeStore):
            def _need(self, c, ok, code=code):
                if c != code:
                    super()._need(c, ok)

        failed = co.conformance(lambda p, hook=None: Mutant(p, hook))
        assert f"reason:{code}" in failed, code


def _mutant(**patch):
    return type("Mutant", (co.FakeStore,), patch)


def test_behaviour_mutants_are_caught():
    def evening_dedups(self, cid, song_id, pos=None):
        if song_id in self.state["lists"][cid]["items"]:
            return
        co.FakeStore.add(self, cid, song_id, pos)

    def no_persist(self, state):
        pass

    def rescan_drops_members(self, songs):
        co.FakeStore.rescan(self, songs)
        for lst in self.state["lists"].values():
            lst["items"] = [i for i in lst["items"] if not self.state["songs"][i]["missing"]]

    def torn_write(self, state):
        self.path.write_text('{"songs": {')  # partial file, no temp+replace

    def no_rollback(self, fn):
        result = fn(self.state)
        self._commit(self.state)
        return result

    def sorted_evening(self, cid):
        return sorted(co.FakeStore.members(self, cid), key=lambda m: m["id"])

    def fold_free_filter(self, **facets):
        return [i for i in co.FakeStore.filter(self, **facets) if facets.get("artist") is None]

    for name, patch, expect in (
        ("dedup", {"add": evening_dedups}, "crud"),
        ("no-persist", {"_commit": no_persist}, "persist"),
        ("drop-members", {"rescan": rescan_drops_members}, "missing"),
        ("torn", {"_commit": torn_write}, "atomic"),
        ("no-rollback", {"_apply": no_rollback}, "atomic"),
        ("sorted-evening", {"members": sorted_evening}, "crud"),
        ("filter", {"filter": fold_free_filter}, "facets"),
    ):
        m = _mutant(**patch)
        failed = co.conformance(lambda p, hook=None, m=m: m(p, hook))
        assert expect in failed, name


def test_oracle_handles_missing_and_diacritics():
    songs = [
        {"id": "a", "artist": "Café", "genre": "Pop", "language": "French", "year": 1994},
        {"id": "b", "artist": "cafe ", "genre": "", "language": None, "year": "1999"},
        {"id": "c", "artist": "Øl", "genre": "Pop", "language": "x", "year": "n/a"},
    ]
    assert co.oracle_filter(songs, artist="CAFÉ") == ["a", "b"]
    assert co.oracle_filter(songs, genre=None) == ["b"]
    assert co.oracle_filter(songs, decade=None) == ["c"]
    assert co.oracle_filter(songs, artist="ol") == ["c"]
    assert co.oracle_group(songs, "decade") == {1990: ["a", "b"], None: ["c"]}
    with pytest.raises(co.CollectError):
        co.oracle_filter(songs, mood="x")


@pytest.mark.parametrize("seed", range(8))
def test_seeded_sequence_matches_model(tmp_path, seed):
    seen = co.run_sequence(lambda: co.FakeStore(tmp_path / "s.json"), seed)
    assert set(seen) <= set(co.REASONS)
    assert co.run_sequence(lambda: co.FakeStore(tmp_path / "t.json"), seed) == seen


def test_sequence_detects_a_diverging_store(tmp_path):
    class Bad(co.FakeStore):
        def remove(self, cid, song_id):
            if self.state["lists"].get(cid, {}).get("kind") == "evening":
                self.state["lists"][cid]["items"] = [
                    i for i in self.state["lists"][cid]["items"] if i != song_id
                ]
                return
            return super().remove(cid, song_id)

    with pytest.raises(AssertionError):
        for seed in range(8):
            co.run_sequence(lambda seed=seed: Bad(tmp_path / f"b{seed}.json"), seed, 400)


@pytest.mark.parametrize("size", co.SIZES)
def test_generated_sizes(tmp_path, size):
    co.check_size(lambda: co.FakeStore(tmp_path / "s.json"), size)
    assert len(libscale.make_library(size, 1)) == size


def test_restart_keeps_state_and_ignores_stale_temp(tmp_path):
    p = tmp_path / "s.json"
    s = co.FakeStore(p)
    s.rescan(co._songs())
    c = s.create("evening", "E")
    s.add(c, "S1")
    (tmp_path / "s.json.tmp").write_text("garbage")
    assert co.FakeStore(p).members(c) == [{"id": "S1", "missing": False}]


def test_main(capsys):
    co.main()
    assert "self-check: ok" in capsys.readouterr().out
