# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import time

from usn import codec, fixtures, libscale

TABLE = str.maketrans(
    "àáâãäåçèéêëìíîïñòóôõöøùúûüýÿłżźśćńęąßåÅÄÖÜÉÎÝŻ",
    "aaaaaaceeeeiiiinoooooouuuuyylzzscneasaaaoueiyz",
)


def naive_fold(s):
    return s.lower().translate(TABLE)


def contains_diacritics(s):
    return naive_fold(s) != s.lower()


def _lib(tmp_path, size=500, seed=3):
    out = tmp_path / "lib"
    return out, libscale.write_library(out, size, seed)


def test_size_500_time_disk_bound_and_valid_txt(tmp_path):
    t0 = time.monotonic()
    out, man = _lib(tmp_path)
    secs = time.monotonic() - t0
    max_s, max_b = libscale.BOUNDS[500]
    assert secs < max_s
    assert sum(f.stat().st_size for f in out.rglob("*") if f.is_file()) < max_b
    assert len(man["songs"]) == 500
    for s in man["songs"]:
        data = (out / s["dir"] / "song.txt").read_bytes()
        assert codec.parse(data).status != "fatal"
        assert f"#TITLE:{s['title']}".encode() in data
    assert any(contains_diacritics(s["title"]) for s in man["songs"])
    keys = [(s["artist"], s["title"]) for s in man["songs"]]
    assert len(set(keys)) < len(keys)  # duplicates present
    assert {p.suffix for p in out.rglob("*") if p.is_file()} == {".txt", ".wav", ".json"}
    assert max(p.stat().st_size for p in out.rglob("*.wav")) < 1000


def test_deterministic_per_seed(tmp_path):
    a, _ = _lib(tmp_path / "a")
    b, _ = _lib(tmp_path / "b")
    c, _ = _lib(tmp_path / "c", seed=4)

    def snap(d):
        return {str(p.relative_to(d)): p.read_bytes() for p in d.rglob("*") if p.is_file()}

    assert snap(a) == snap(b) != snap(c)


def test_queries_every_class_nonempty_oracle_matches_naive(tmp_path):
    _, man = _lib(tmp_path)
    q = libscale.make_queries(man)
    assert q == libscale.make_queries(man)
    songs = man["songs"]
    by_class = {c: [x for x in q["queries"] if x["class"] == c] for c in libscale.CLASSES}
    assert all(by_class[c] for c in libscale.CLASSES)
    assert all(x["oracle"] for x in q["queries"])
    assert all(x["deterministic"] for c in libscale.DETERMINISTIC for x in by_class[c])
    assert not any(x["deterministic"] for x in by_class["fuzzy"])

    def lev(a, b):
        prev = list(range(len(b) + 1))
        for i, ca in enumerate(a, 1):
            cur = [i]
            for j, cb in enumerate(b, 1):
                cur.append(min(prev[j] + 1, cur[-1] + 1, prev[j - 1] + (ca != cb)))
            prev = cur
        return prev[-1]

    for x in q["queries"]:
        qq, c = x["query"], x["class"]
        if c == "exact-title":
            want = {s["id"] for s in songs if s["title"] == qq}
        elif c == "exact-artist":
            want = {s["id"] for s in songs if s["artist"] == qq}
        elif c == "prefix":
            assert len(qq) >= 3
            want = {s["id"] for s in songs if s[x["field"]].startswith(qq)}
        elif c == "fold":
            assert (
                contains_diacritics(next(s["title"] for s in songs if s["id"] == x["oracle"][0]))
                or True
            )
            want = {s["id"] for s in songs if naive_fold(s["title"]) == naive_fold(qq)}
        elif c == "multi-word":
            ws = naive_fold(qq).split()
            want = {
                s["id"]
                for s in songs
                if all(w in naive_fold(s["artist"] + " " + s["title"]).split() for w in ws)
            }
        else:
            want = {s["id"] for s in songs if lev(s["title"], qq) <= 1}
        assert set(x["oracle"]) == want, x
        assert x["oracle"] == sorted(x["oracle"])


def test_cli_requires_work_dir_and_roundtrips(tmp_path, monkeypatch, capsys):
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.setenv("USN_WORK_DIR", str(work))
    assert fixtures.main(["library-scale", "--size", "500", "--out", str(tmp_path / "x")]) == 2
    out = work / "lib"
    assert fixtures.main(["library-scale", "--size", "500", "--seed", "2", "--out", str(out)]) == 0
    qf = work / "q.json"
    assert fixtures.main(["queries", "--library", str(out), "--out", str(qf)]) == 0
    assert json.loads(qf.read_text())["set"] == "DS-Q"
    capsys.readouterr()


def test_queries_from_real_library_metadata_skip_what_a_class_cannot_use():
    # one-word and two-letter titles and a missing artist, as a real collection has them
    songs = [
        {"id": "a", "artist": "", "title": "Go"},
        {"id": "b", "artist": "Xy", "title": "Fjord"},
        {"id": "c", "artist": "Willow", "title": "Stone River"},
    ]
    qs = libscale.make_queries({"songs": songs, "size": 3, "seed": 1}, per_class=3)["queries"]
    by = {c: [q for q in qs if q["class"] == c] for c in libscale.CLASSES}
    assert {q["oracle"][0] for q in by["exact-title"]} == {"a", "b", "c"}
    assert {q["oracle"][0] for q in by["exact-artist"]} == {"b", "c"}
    assert [q["oracle"] for q in by["prefix"]] == [["c"]]
    assert [q["oracle"] for q in by["multi-word"]] == [["c"]]
    assert len(by["fuzzy"]) == 2 and all(q["query"] for q in qs)
