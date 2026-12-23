# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""USDB as the last online lyrics source and the secret store of its account (#612, PFS-51).

No network: the site is a stand-in page server; `secret-tool` is a fake program on PATH.
"""

import io
import json
import stat
import urllib.parse

import pytest

from test_online import WORDS, no_network, run
from usn_prep import online, secrets, usdb

TXT = (
    "#TITLE:Test Tune\n#ARTIST:Nobody\n#BPM:120\n#GAP:500\n"
    ": 0 4 0 one\n: 4 4 0  two\n: 8 4 0  three\n- 14\n"
    ": 28 4 0 four\n: 32 4 0  five\n: 36 4 0  six\nE\n"
)


class Site:
    """Stand-in for usdb.animux.de: records every request, answers like the public pages."""

    def __init__(self, good=True, text=TXT, hits=(7,)):
        self.requests, self.good, self.text, self.hits = [], good, text, hits

    def __call__(self, req, timeout=None):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(req.full_url).query)
        data = {k: v[0] for k, v in urllib.parse.parse_qs((req.data or b"").decode()).items()}
        assert req.full_url.startswith("https://usdb.animux.de/")
        self.requests.append((q["link"][0], data))
        link = q["link"][0]
        if link == "home":
            body = "<a href=?link=logout>Logout</a>" if self.good else "Login or Password invalid"
        elif link == "list":
            body = "".join(f'<tr onclick="show_detail({i})">' for i in self.hits)
        else:
            body = f"<textarea name=txt>{self.text}</textarea>"
        return io.BytesIO(body.encode())


REAL_CLIENT = usdb.Client


def client(site):
    return REAL_CLIENT(opener=lambda r, timeout=None: site(r, timeout), sleep=lambda _s: None)


def test_text_file_becomes_lines_with_starts():
    rec = usdb.to_record(TXT)
    assert rec["plainLyrics"] == "one two three\nfour five six"
    assert rec["syncedLyrics"].splitlines()[0] == "[00:00.50]one two three"
    assert rec["syncedLyrics"].splitlines()[1] == "[00:04.00]four five six"
    assert usdb.to_record("#TITLE:x\n") is None


def test_text_that_agrees_with_our_audio_is_taken_and_timed_by_it():
    site = Site()
    match, stamp = usdb.find("Nobody", "Test Tune", 10.0, WORDS, ("me", "pw"), client(site))
    assert match and match.lines == ["one two three", "four five six"]
    assert abs(match.starts[0] - 0.5) < 0.6 and abs(match.starts[1] - 3.4) < 0.6
    assert stamp["source"] == "usdb" and stamp["verified"] and stamp["id"] == 7
    assert [r[0] for r in site.requests] == ["home", "list", "gettxt"]
    assert site.requests[0][1]["user"] == "me"


def test_text_of_another_song_is_rejected():
    site = Site(
        text=TXT.replace("one", "alpha")
        .replace("two", "beta")
        .replace("three", "gamma")
        .replace("four", "delta")
        .replace("five", "eps")
        .replace("six", "zeta")
    )
    match, stamp = usdb.find("Nobody", "Test Tune", 10.0, WORDS, ("me", "pw"), client(site))
    assert match is None and stamp["fallback"] == "rejected"


@pytest.mark.parametrize("good,hits,reason", [(False, (7,), "bad_credentials"),
                                              (True, (), "not_found")])  # fmt: skip
def test_login_and_search_failures_are_visible_fallbacks(good, hits, reason):
    site = Site(good=good, hits=hits)
    _m, stamp = usdb.find("Nobody", "Test Tune", 10.0, WORDS, ("me", "pw"), client(site))
    assert stamp == {"fallback": reason}


def test_no_account_no_words_no_artist_make_no_request():
    def boom(*_a, **_k):
        raise AssertionError("no request")

    c = usdb.Client(opener=boom)
    assert usdb.find("Nobody", "T", 10.0, WORDS, None, c)[1] == {"fallback": "no_credentials"}
    assert usdb.find("Nobody", "T", 10.0, [], ("a", "b"), c)[1] == {
        "fallback": "needs_recognised_words"
    }
    assert usdb.find(None, "T", 10.0, WORDS, ("a", "b"), c)[1] == {"fallback": "no_artist"}


def test_unreachable_site_and_unknown_page_fall_through():
    def down(*_a, **_k):
        raise OSError("down")

    assert (
        usdb.find(
            "N", "T", 10.0, WORDS, ("a", "b"), usdb.Client(opener=down, sleep=lambda _s: None)
        )[1]["fallback"]
        == "unreachable"
    )
    # a page without the text box
    body_site = Site()
    orig = body_site.__call__

    def no_box(req, timeout=None):
        r = orig(req, timeout)
        return io.BytesIO(b"<html>maintenance</html>") if "gettxt" in req.full_url else r

    c = usdb.Client(opener=no_box, sleep=lambda _s: None)
    assert usdb.find("N", "T", 10.0, WORDS, ("a", "b"), c)[1] == {"fallback": "unexpected_page"}


def test_requests_are_spaced_and_bounded():
    waits = []
    site = Site(hits=(1, 2, 3, 4, 5, 6))
    c = usdb.Client(opener=lambda r, timeout=None: site(r, timeout), sleep=waits.append)
    usdb.find("Nobody", "Test Tune", 10.0, WORDS, ("a", "b"), c)
    assert len(site.requests) <= 2 + usdb.MAX_TEXTS
    assert waits and set(waits) == {usdb.REQUEST_GAP_S}


# --- the worker: order of sources and what is recorded ---


def test_worker_takes_usdb_after_lrclib_found_nothing_and_never_records_the_password(
    tmp_path, monkeypatch
):
    site = Site()
    monkeypatch.setenv(secrets.ENV_USER, "me")
    monkeypatch.setenv(secrets.ENV_PASSWORD, "s3cret-pw")
    monkeypatch.setattr(usdb, "Client", lambda: client(site))
    rec, sung = run(tmp_path, monkeypatch, lambda *_a: [])
    assert rec["stages"]["lyrics"]["source"] == "online:usdb"
    assert rec["stages"]["lyrics"]["online"] == {"fallback": "not_found"}
    assert sung == ["one", "two", "three", "four", "five", "six"]
    out = tmp_path / "out"
    assert all(
        "s3cret-pw" not in p.read_text(errors="ignore")
        for p in out.iterdir()
        if p.suffix in (".txt", ".json")
    )


def test_lrclib_wins_over_usdb(tmp_path, monkeypatch):
    monkeypatch.setenv(secrets.ENV_USER, "me")
    monkeypatch.setenv(secrets.ENV_PASSWORD, "pw")
    site = Site()
    monkeypatch.setattr(usdb, "Client", lambda: client(site))
    ok = {"duration": 10, "plainLyrics": "one two three\nfour five six", "syncedLyrics": None}
    rec, _ = run(tmp_path, monkeypatch, lambda *_a: [ok])
    assert rec["stages"]["lyrics"]["source"] == "online:lrclib"
    assert "usdb" not in rec["stages"]["lyrics"]
    assert len(site.requests) == 3


def test_without_account_the_fallback_is_recorded(tmp_path, monkeypatch):
    monkeypatch.delenv(secrets.ENV_USER, raising=False)
    monkeypatch.setattr(secrets, "available", lambda: False)
    monkeypatch.setattr(usdb, "Client", lambda: no_network())
    rec, _ = run(tmp_path, monkeypatch, lambda *_a: [])
    assert rec["stages"]["lyrics"]["source"] == "asr"
    assert rec["stages"]["lyrics"]["usdb"] == {"fallback": "no_credentials"}


def test_offline_switch_keeps_usdb_closed(tmp_path, monkeypatch):
    monkeypatch.setenv(secrets.ENV_USER, "me")
    monkeypatch.setenv(secrets.ENV_PASSWORD, "pw")
    monkeypatch.setattr(usdb, "Client", lambda: no_network())
    rec, _ = run(tmp_path, monkeypatch, no_network, online_lyrics=False)
    assert "usdb" not in rec["stages"]["lyrics"]


# --- the secret store ---

FAKE = """#!/bin/sh
# fake secret-tool: keeps the secret in $FAKE_STORE, records the command line in $FAKE_ARGV
echo "$@" >> "$FAKE_ARGV"
case "$1" in
  store) cat > "$FAKE_STORE";;
  lookup) [ -f "$FAKE_STORE" ] && cat "$FAKE_STORE" || exit 1;;
  clear) rm -f "$FAKE_STORE";;
esac
"""


@pytest.fixture
def fake_tool(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    tool = bin_dir / "secret-tool"
    tool.write_text(FAKE)
    tool.chmod(tool.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", f"{bin_dir}:/usr/bin:/bin")
    monkeypatch.setenv("FAKE_STORE", str(tmp_path / "store"))
    monkeypatch.setenv("FAKE_ARGV", str(tmp_path / "argv"))
    monkeypatch.delenv(secrets.ENV_USER, raising=False)
    monkeypatch.delenv(secrets.ENV_PASSWORD, raising=False)
    monkeypatch.setattr("sys.platform", "linux")
    return tmp_path


def test_account_goes_through_stdin_to_the_secret_store_and_back(fake_tool, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("hunter2\n"))
    assert secrets.main(["set", "me"]) == 0
    assert "hunter2" not in (fake_tool / "argv").read_text()  # never on a command line
    assert json.loads((fake_tool / "store").read_text()) == {"user": "me", "password": "hunter2"}
    assert secrets.load() == (("me", "hunter2"), "store")
    capsys.readouterr()
    assert secrets.main(["status"]) == 0
    out = capsys.readouterr().out
    assert out == "store: me\n" and "hunter2" not in out
    assert secrets.main(["forget"]) == 0
    capsys.readouterr()
    assert secrets.main(["status"]) == 0
    assert capsys.readouterr().out == "no account\n"
    assert secrets.load() == (None, "none")


def test_session_account_wins_and_nothing_is_stored(fake_tool):
    env = {secrets.ENV_USER: "sess", secrets.ENV_PASSWORD: "pw"}
    assert secrets.load(env) == (("sess", "pw"), "session")
    assert not (fake_tool / "store").exists() and not (fake_tool / "argv").exists()


def test_no_secret_store_means_no_account_and_set_fails_loudly(monkeypatch, capsys):
    monkeypatch.setenv("PATH", "/nonexistent")
    monkeypatch.delenv(secrets.ENV_USER, raising=False)
    monkeypatch.setattr("sys.stdin", io.StringIO("pw\n"))
    assert secrets.load() == (None, "none")
    assert secrets.main(["set", "me"]) == 1
    assert "per session" in capsys.readouterr().err
    assert secrets.main(["status"]) == 0
    assert capsys.readouterr().out == "no secret service\n"


def test_forget_reports_secret_store_failure(fake_tool, monkeypatch, capsys):
    tool = fake_tool / "bin" / "secret-tool"
    tool.write_text("#!/bin/sh\nexit 1\n")
    assert secrets.main(["forget"]) == 1
    assert "not removed" in capsys.readouterr().err


def test_usdb_text_check_uses_the_same_rules_as_lrclib():
    assert (
        online.align({"plainLyrics": "one two", "syncedLyrics": None}, 10.0, [], "usdb")[1][
            "rejected"
        ]
        == "duration"
    )


def test_worker_downloads_fits_and_reuses_chart(tmp_path, monkeypatch):
    import argparse

    from test_chartfit import long_melody, parse, small_chart
    from test_prep import write_wav
    from usn_prep import worker

    chart = small_chart()
    model = parse(chart)
    wav = tmp_path / "in.wav"
    write_wav(wav, long_melody(model, 2.0))
    source = tmp_path / "Nobody - Tune.mp3"
    source.write_bytes(b"audio identity")
    site = Site(text=chart.decode())
    monkeypatch.setenv(secrets.ENV_USER, "me")
    monkeypatch.setenv(secrets.ENV_PASSWORD, "pw")
    monkeypatch.setenv("USN_LOOKUP_ARTIST", "Clean Artist")
    monkeypatch.setenv("USN_LOOKUP_TITLE", "Clean Title")
    monkeypatch.setattr(usdb, "Client", lambda: client(site))

    def prepare(out, cache=None):
        return worker.run(
            argparse.Namespace(
                wav=wav,
                source=source,
                out=out,
                source_rate=None,
                model_dir=tmp_path / "models",
                threads=1,
                online_lyrics=True,
                usdb_cache=cache,
            )
        )

    first = tmp_path / "first"
    rec = prepare(first)
    assert rec["chart"]["id"] == 7 and rec["chart"]["source"] == "usdb"
    assert rec["stages"]["lyrics"]["source"] == "chart"
    text = (first / "song.txt").read_text()
    assert "#PROVIDEDBY:https://usdb.animux.de/index.php?link=detail&id=7" in text
    assert text.count("#PROVIDEDBY:") == 1
    assert [r[0] for r in site.requests] == ["home", "list", "gettxt"]
    assert site.requests[1][1]["interpret"] == "Clean Artist"
    assert site.requests[1][1]["title"] == "Clean Title"
    second = tmp_path / "second"
    again = prepare(second, first / "usdb-cache.json")
    assert again["chart"]["id"] == 7
    assert len(site.requests) == 3


def test_chart_lookup_is_bounded_and_reuses_stored_responses(tmp_path):
    site = Site(hits=(1, 2, 3, 4))
    waits = []
    c = usdb.Client(opener=site, sleep=waits.append)
    rows, stamp = usdb.charts("Artist", "Title", ("me", "pw"), c)
    assert not stamp and [row[0] for row in rows] == [1, 2, 3]
    assert len(site.requests) == 5 and waits == [1.5] * 4
    path = tmp_path / "cache.json"
    path.write_text(json.dumps(rows))
    assert usdb.cached_charts(path, "Artist", "Title", ("me", "pw"))[0] == [list(x) for x in rows]
