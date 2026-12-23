# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Online genre lookup (#861): MusicBrainz fixture answers, no network."""

import io
import json
import urllib.error

from usn_prep import genre, worker

# trimmed shape of a MusicBrainz artist search answer (fmt=json)
ANSWER = {
    "artists": [
        {"name": "Other Band", "score": 100, "tags": [{"name": "rock", "count": 9}]},
        {
            "name": "The Band",
            "score": 100,
            "tags": [
                {"name": "british", "count": 12},
                {"name": "Alternative Rock", "count": 3},
                {"name": "pop", "count": 7},
                {"name": "male vocalists", "count": 5},
            ],
        },
    ]
}


def test_the_matching_artist_gives_its_most_voted_known_genre():
    assert genre.pick("the band", ANSWER["artists"]) == ["Pop"]


def test_a_near_hit_a_low_score_or_tags_without_genre_give_nothing():
    assert genre.pick("The Ban", ANSWER["artists"]) == []
    low = [{"name": "The Band", "score": 60, "tags": [{"name": "pop", "count": 1}]}]
    assert genre.pick("The Band", low) == []
    assert (
        genre.pick("X", [{"name": "X", "score": 100, "tags": [{"name": "british", "count": 3}]}])
        == []
    )
    assert genre.pick("X", [{"name": "X", "score": 100}]) == []


def test_accents_and_case_do_not_matter_for_the_name():
    rec = [{"name": "Beyoncé", "score": 100, "tags": [{"name": "r&b", "count": 2}]}]
    assert genre.pick("BEYONCE", rec) == ["R&B"]


def test_lookup_requests_only_the_artist_and_reports_an_unreachable_host_apart_from_no_answer():
    asked = []

    def opener(req, timeout):
        asked.append(req.full_url)
        return io.BytesIO(json.dumps(ANSWER).encode())

    out = genre.lookup("The Band", fetcher=lambda a: genre.fetch(a, opener=opener))
    assert out == {"genres": ["Pop"], "stamp": {"source": "online:musicbrainz"}}
    assert len(asked) == 1 and asked[0].startswith("https://musicbrainz.org/ws/2/artist/?")
    assert "The+Band" in asked[0] and "Pop" not in asked[0]

    def down(a):
        raise urllib.error.URLError("offline")

    out = genre.lookup("The Band", fetcher=down)
    assert out["genres"] == [] and out["stamp"]["fallback"] == "unreachable"
    assert genre.lookup("Nobody", fetcher=lambda a: [])["stamp"] == {"fallback": "not_found"}
    assert genre.lookup("  ")["stamp"] == {"fallback": "no_artist"}


def test_the_subcommand_prints_one_json_line(monkeypatch, capsys):
    monkeypatch.setattr(genre, "fetch", lambda a, timeout=8: ANSWER["artists"])
    assert worker.main(["genre-lookup", "--artist", "The Band"]) == 0
    assert json.loads(capsys.readouterr().out)["genres"] == ["Pop"]


def test_sub_genres_map_by_their_last_word_and_unvoted_tags_are_the_last_resort():
    rec = [
        {
            "name": "A",
            "score": 100,
            "tags": [{"name": "folk rock", "count": 5}, {"name": "german", "count": 9}],
        }
    ]
    assert genre.pick("A", rec) == ["Rock"]
    rec = [
        {
            "name": "A",
            "score": 100,
            "tags": [{"name": "rock", "count": 0}, {"name": "british", "count": 0}],
        }
    ]
    assert genre.pick("A", rec) == ["Rock"]


def test_a_collaboration_is_asked_again_under_the_lead_name_and_a_failure_there_is_no_answer():
    asked = []

    def fetcher(name):
        asked.append(name)
        return (
            [{"name": "Lead", "score": 100, "tags": [{"name": "soul", "count": 3}]}]
            if name == "Lead"
            else []
        )

    out = genre.lookup("Lead feat. Guest", fetcher=fetcher, pause=0)
    assert out["genres"] == ["Soul"] and asked == ["Lead feat. Guest", "Lead"]
    assert genre.lookup("Lead & Guest", fetcher=fetcher, pause=0)["genres"] == ["Soul"]

    def flaky(name):
        if name == "Lead":
            raise urllib.error.URLError("busy")
        return []

    assert (
        genre.lookup("Lead vs. Guest", fetcher=flaky, pause=0)["stamp"]["fallback"] == "unreachable"
    )
    assert genre.lookup("Plain", fetcher=lambda a: [], pause=0)["stamp"] == {
        "fallback": "not_found"
    }
