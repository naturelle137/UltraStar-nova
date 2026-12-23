# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Online genre lookup of the helper process (issue #861, PFS-53): MusicBrainz artist tags.

The game process stays network-free; the library asks this helper (`usn-prep genre-lookup`) for the
genre of an artist none of whose songs carries a `#GENRE`. Only runs after the player said yes to
the online question. The only request is a GET to `musicbrainz.org` (open API, no account) with the
artist name; nothing else leaves the machine.

- G-1 The artist search returns candidates with a score and tags; the first candidate whose
  name equals the asked name (folded) and whose score is at least MIN_SCORE is the artist.
- G-2 Of its tags only music genres count (the rest are places, voices, decades): a tag that is a
  known genre, else one whose last word names one ("alternative rock" -> Rock); the most voted come
  first, at most MAX_GENRES, in the usual spelling. Tags nobody voted for count only when nothing
  else is left.
- G-3 A collaboration ("A feat. B", "A & B", "A vs. B") that MusicBrainz does not list as such is
  asked again under the lead name.
"""

import json
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

API = "https://musicbrainz.org/ws/2/artist/"
USER_AGENT = "UltraStar-nova genre lookup (https://github.com/naturelle137/UltraStar-nova)"
TIMEOUT_S = 8
MIN_SCORE = 90
MAX_GENRES = 1

# Usual spelling of the genres a song list is filtered by; tags outside this set are ignored.
GENRES = {
    g.lower(): g
    for g in (
        "Pop", "Rock", "Hard Rock", "Punk", "Metal", "Heavy Metal", "Alternative", "Indie", "Folk",
        "Country", "Blues", "Jazz", "Soul", "Funk", "R&B", "Hip Hop", "Rap", "Reggae", "Ska",
        "Disco", "Electronic", "Dance", "House", "Techno", "Trance", "Classical", "Opera",
        "Soundtrack", "Latin", "World", "Schlager", "Gospel", "New Wave", "Synthpop", "Grunge",
        "Progressive Rock", "Pop Rock", "Singer-Songwriter", "Easy Listening", "Children's",
        "Musical", "Chanson", "Volksmusik", "Neue Deutsche Welle", "Eurodance", "Ballad",
    )
} | {"hip-hop": "Hip Hop", "rhythm and blues": "R&B", "rnb": "R&B", "r&b/soul": "R&B",
     "electronica": "Electronic", "dance-pop": "Pop", "synth-pop": "Synthpop",
     "alternative rock": "Alternative", "indie rock": "Indie", "punk rock": "Punk",
     "soundtrack/score": "Soundtrack", "singer/songwriter": "Singer-Songwriter",
     "ndw": "Neue Deutsche Welle", "deutsche schlager": "Schlager"}  # fmt: skip


# Last word of a tag -> genre, for sub-genres ("punk rock", "german schlager").
STEMS = {
    "rock": "Rock", "pop": "Pop", "metal": "Metal", "punk": "Punk", "jazz": "Jazz",
    "soul": "Soul", "funk": "Funk", "country": "Country", "folk": "Folk", "blues": "Blues",
    "reggae": "Reggae", "disco": "Disco", "house": "House", "techno": "Techno",
    "trance": "Trance", "rap": "Hip Hop", "hop": "Hip Hop", "schlager": "Schlager",
    "electronic": "Electronic", "electro": "Electronic", "dance": "Dance",
    "classical": "Classical", "gospel": "Gospel", "latin": "Latin", "wave": "New Wave",
    "r&b": "R&B", "ska": "Ska", "grunge": "Grunge",
}  # fmt: skip
_COLLAB = re.compile(r"\s+(?:feat\.?|ft\.?|featuring|vs\.?|&|and|und|with|x|/)\s+|\s*[,;]\s*", re.I)


def _fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.casefold())
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).split())


def fetch(artist: str, opener=urllib.request.urlopen, timeout: float = TIMEOUT_S) -> list[dict]:
    """G-1: MusicBrainz artist records {name, score, tags}; raises OSError/ValueError."""
    q = urllib.parse.urlencode({"query": f'artist:"{artist}"', "fmt": "json", "limit": 5})
    req = urllib.request.Request(f"{API}?{q}", headers={"User-Agent": USER_AGENT})
    with opener(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    found = data.get("artists") if isinstance(data, dict) else None
    return [a for a in found or [] if isinstance(a, dict)]


def pick(artist: str, records: list[dict]) -> list[str]:
    """G-1 + G-2: the genres of the record that is this artist, most voted first."""
    for rec in records:
        if rec.get("score", 0) < MIN_SCORE or _fold(str(rec.get("name", ""))) != _fold(artist):
            continue
        tags = [
            t for t in (rec.get("genres") or []) + (rec.get("tags") or []) if isinstance(t, dict)
        ]
        tags.sort(key=lambda t: -int(t.get("count") or 0))
        voted = [t for t in tags if int(t.get("count") or 0) > 0] or tags
        out: list[str] = []
        for t in voted:
            g = _genre_of(str(t.get("name", "")))
            if g and g not in out:
                out.append(g)
        return out[:MAX_GENRES]
    return []


def _genre_of(tag: str) -> str | None:
    tag = _fold(tag)
    return GENRES.get(tag) or STEMS.get(re.split(r"[\s/-]+", tag)[-1])


def lookup(artist: str, timeout: float = TIMEOUT_S, fetcher=None, pause: float = 1.1) -> dict:
    """Genres of `artist` -> {"genres": [...], "stamp": {...}}; genres empty when nothing fits.

    `stamp.fallback` is `unreachable` when the host did not answer: the caller asks again later,
    unlike `not_found`, which is an answer. A second request (G-3) waits `pause` seconds: the host
    allows one request per second."""
    if not artist.strip():
        return {"genres": [], "stamp": {"fallback": "no_artist"}}
    get = fetcher or (lambda a: fetch(a, timeout=timeout))
    names = [artist.strip()]
    if (lead := _COLLAB.split(artist.strip(), maxsplit=1)[0].strip()) and lead != names[0]:
        names.append(lead)
    for i, name in enumerate(names):
        if i:
            time.sleep(pause)
        try:
            genres = pick(name, get(name))
        except (OSError, ValueError) as e:  # URLError, timeout, HTTP error, bad JSON
            return {"genres": [], "stamp": {"fallback": "unreachable", "detail": type(e).__name__}}
        if genres:
            return {"genres": genres, "stamp": {"source": "online:musicbrainz"}}
    return {"genres": [], "stamp": {"fallback": "not_found"}}
