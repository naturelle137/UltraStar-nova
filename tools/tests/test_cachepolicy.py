# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json

import pytest

from usn import cachepolicy as cp

CUR = "v2"


def E(key, size=10, use=1, ver=CUR, song="s", state="playable", pinned=False, path=None):
    return cp.Entry(key, size, use, ver, song, state, pinned, path)


def keys(r):
    return [x["key"] for x in r["evict"]]


def test_order_and_reasons():
    es = [
        E("lru-new", use=9),
        E("lru-old", use=2),
        E("failed", use=8, state="failed"),
        E("orphan", use=7, song=None, state=None),
        E("old", use=9, ver="v1"),
    ]
    r = cp.plan(es, 0, CUR)
    assert keys(r) == ["old", "orphan", "failed", "lru-old", "lru-new"]
    assert [x["reason"] for x in r["evict"]] == [
        "outdated-version",
        "unreferenced",
        "failed",
        "lru",
        "lru",
    ]
    assert r["attainable"] and r["after_bytes"] == 0


def test_stops_when_budget_met():
    r = cp.plan([E("a", use=1), E("b", use=2), E("c", use=3)], 20, CUR)
    assert keys(r) == ["a"] and r["after_bytes"] == 20


def test_protected_never_evicted_and_missing_bytes():
    es = [
        E("q", state="queued", ver="v1"),
        E("p", state="preparing"),
        E("pin", pinned=True, ver="v1"),
        E("classic", state="classic-valid"),
        E("x"),
    ]
    r = cp.plan(es, 0, CUR)
    assert keys(r) == ["x"]
    assert not r["attainable"] and r["missing_bytes"] == 40
    assert r["songs_needing_preparation"] == {"s": "not-prepared"}


def test_negative_budget_rejected():
    with pytest.raises(ValueError):
        cp.plan([], -1, CUR)


@pytest.fixture
def env(tmp_path, monkeypatch):
    work = tmp_path / "work"
    (work / "cache").mkdir(parents=True)
    monkeypatch.setenv("USN_WORK_DIR", str(work))
    return work


def manifest(tmp_path, entries):
    p = tmp_path / "m.json"
    p.write_text(
        json.dumps(
            {
                "current_stage_version": CUR,
                "entries": [
                    {
                        "key": e.key,
                        "size": e.size,
                        "last_use": e.last_use,
                        "stage_version": e.stage_version,
                        "song": e.song,
                        "song_state": e.song_state,
                        "pinned": e.pinned,
                        "path": e.path,
                    }
                    for e in entries
                ],
            }
        )
    )
    return str(p)


def run(capsys, m, *extra, budget="0"):
    rc = cp.main(["--cache", "cache", "--manifest", m, "--budget", budget, *extra])
    return rc, json.loads(capsys.readouterr().out)


def test_cli_dry_run_default_then_apply(env, tmp_path, capsys):
    for k in "ab":
        (env / "cache" / f"{k}.json").write_text("x" * 10)
    m = manifest(tmp_path, [E("a", use=1, song="s1"), E("b", use=2, song="s2", pinned=True)])
    rc, out = run(capsys, m)
    assert out["dry_run"] and keys(out) == ["a"] and rc == 1  # b pinned: budget unattainable
    assert (env / "cache" / "a.json").exists()
    rc, out = run(capsys, m, "--apply")
    assert out["applied"] == [{"key": "a", "status": "deleted"}]
    assert not (env / "cache" / "a.json").exists() and (env / "cache" / "b.json").exists()
    assert out["songs_needing_preparation"] == {"s1": "not-prepared"}


def test_symlink_escape_refused(env, tmp_path, capsys):
    secret = tmp_path / "source.wav"
    secret.write_text("audio")
    (env / "cache" / "link.json").symlink_to(secret)
    (env / "cache" / "dotdot.json").write_text("x")
    m = manifest(tmp_path, [E("link", use=1), E("up", use=2, path="../../source.wav")])
    rc, out = run(capsys, m, "--apply")
    assert [a["status"] for a in out["applied"]] == ["refused", "refused"]
    assert secret.read_text() == "audio" and (env / "cache" / "link.json").is_symlink()


def test_cache_dir_symlink_outside_work_rejected(env, tmp_path, capsys):
    outside = tmp_path / "outside"
    outside.mkdir()
    (env / "evil").symlink_to(outside)
    rc = cp.main(["--cache", "evil", "--manifest", manifest(tmp_path, []), "--budget", "0"])
    assert rc == 2 and "strictly below" in capsys.readouterr().out
    rc = cp.main(["--cache", ".", "--manifest", manifest(tmp_path, []), "--budget", "0"])
    assert rc == 2


def test_vanished_before_plan_and_during_apply(env, tmp_path, capsys):
    (env / "cache" / "b.json").write_text("x" * 10)
    m = manifest(tmp_path, [E("gone", use=1), E("b", use=2)])
    rc, out = run(capsys, m, "--apply")
    assert out["vanished"] == ["gone"] and out["applied"] == [{"key": "b", "status": "deleted"}]
    real = cp.safe_cache_dir(env / "cache", env)
    res = cp.plan([E("late")], 0, CUR)
    assert cp.apply(res, [E("late")], real) == [{"key": "late", "status": "vanished"}]


def test_interrupted_run_resumes(env, tmp_path, capsys):
    for k in "abc":
        (env / "cache" / f"{k}.json").write_text("x" * 10)
    es = [E("a", use=1), E("b", use=2), E("c", use=3)]
    real = cp.safe_cache_dir(env / "cache", env)

    def kill(key):
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        cp.apply(cp.plan(es, 0, CUR), es, real, hook=kill)
    assert not (env / "cache" / "a.json").exists()
    rc, out = run(capsys, manifest(tmp_path, es), "--apply")
    assert rc == 0 and out["vanished"] == ["a"]
    assert [a["status"] for a in out["applied"]] == ["deleted", "deleted"]
    assert list((env / "cache").iterdir()) == []


def test_unset_work_dir(monkeypatch, tmp_path, capsys):
    monkeypatch.delenv("USN_WORK_DIR", raising=False)
    assert cp.main(["--cache", "c", "--manifest", manifest(tmp_path, []), "--budget", "0"]) == 2


def test_budget_required(capsys):
    with pytest.raises(SystemExit):
        cp.main(["--cache", "c", "--manifest", "m"])


def test_product_parity_fixture_matches_the_reference_plan():
    """The product (usn-core evict.rs, WP-M5-06) checks the same file against its own plan."""
    from pathlib import Path

    path = Path(__file__).parents[2] / "tests/fixtures/cache-eviction/parity.json"
    cases = json.loads(path.read_text())["cases"]
    assert len(cases) >= 6
    for case in cases:
        entries = [cp.Entry(path=None, **e) for e in case["entries"]]
        r = cp.plan(entries, case["budget"], case["current_stage_version"])
        want = {
            k: r[k] for k in ("evict", "total_bytes", "after_bytes", "attainable", "missing_bytes")
        }
        assert case["expected"] == want, case["name"]
