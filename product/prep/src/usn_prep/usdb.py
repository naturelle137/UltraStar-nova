# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""USDB (usdb.animux.de) as the last online lyrics source (issue #612, PFS-53, PFS-51).

Runs only with `--online-lyrics` and an account of the user (`usn_prep.secrets`). Downloaded
charts are fitted first; their text is the last online lyrics source if no chart fits. The site
offers text files only, no audio. Terms (OQ-31): registration
accepts that data is stored and checked; no rate limit or robots.txt is published. We stay
polite: HTTPS, own User-Agent, one request per REQUEST_GAP_S, at most 2 + MAX_TEXTS requests
per song, nothing sent but the account (login), artist and title (search) and a song id.

- U-1 Login (cookie session), search by artist and title, the first MAX_TEXTS hits, their text.
- U-2 A hit is a UltraStar text file; its text lines and line starts (#GAP, #BPM, beats) are
  turned into a record that `usn_prep.online.align` checks like any external text (O-2..O-4):
  the words must agree with our vocal stem, line starts come from our audio. Without
  recognised words nothing can be verified (no duration), so nothing is taken.
- U-3 Pages are parsed defensively: a login or page layout we do not know is a `fallback`
  (`bad_credentials`, `unexpected_page`), never an error of the song.
The page markers are those of the public site; this job had no account to check them live.
"""

import html
import http.cookiejar
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from usn_prep import online

BASE = "https://usdb.animux.de/index.php"
USER_AGENT = "UltraStar-nova lyrics lookup (https://github.com/naturelle137/UltraStar-nova)"
TIMEOUT_S = 10
REQUEST_GAP_S = 1.5
MAX_TEXTS = 3


class Fallback(Exception):  # noqa: N818 (flow control, not an error)
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class Client:
    """One cookie session; `opener` and `sleep` are replaced in tests."""

    def __init__(self, opener=None, sleep=time.sleep):
        self._sleep, self._last = sleep, None
        self._opener = (
            opener
            or urllib.request.build_opener(
                urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
            ).open
        )

    def post(self, link: str, data: dict[str, str], **query: str) -> str:
        if self._last is not None:
            self._sleep(REQUEST_GAP_S)
        self._last = True
        body = urllib.parse.urlencode(data).encode()
        req = urllib.request.Request(
            f"{BASE}?{urllib.parse.urlencode({'link': link, **query})}", data=body,
            headers={"User-Agent": USER_AGENT})  # fmt: skip
        with self._opener(req, timeout=TIMEOUT_S) as r:
            return r.read().decode("utf-8", errors="replace")


def login(c: Client, user: str, password: str) -> None:
    page = c.post("home", {"user": user, "pass": password, "login": "Login"}).lower()
    if "link=logout" in page or "logout" in page:
        return
    raise Fallback("bad_credentials" if "invalid" in page or "login" in page else "unexpected_page")


def search(c: Client, artist: str, title: str) -> list[int]:
    page = c.post("list", {"interpret": artist, "title": title, "order": "id", "ud": "desc",
                           "limit": str(MAX_TEXTS * 4)})  # fmt: skip
    ids: list[int] = []
    for m in re.finditer(r"show_detail\((\d+)\)", page):
        if int(m.group(1)) not in ids:
            ids.append(int(m.group(1)))
    return ids[:MAX_TEXTS]


def fetch_text(c: Client, song_id: int) -> str:
    page = c.post("gettxt", {"wd": "1"}, id=str(song_id))
    m = re.search(r"<textarea[^>]*>(.*?)</textarea>", page, re.S | re.I)
    if not m:
        raise Fallback("unexpected_page")
    return html.unescape(m.group(1)).replace("\r\n", "\n")


def to_record(txt: str) -> dict | None:
    """U-2: UltraStar text file -> LRCLIB-shaped record (text lines with line starts)."""
    gap, bpm, relative = 0.0, 0.0, False
    lines: list[list] = []  # [text, first beat]
    cur: list | None = None
    for raw in txt.split("\n"):
        raw = raw.rstrip("\r")
        if raw.startswith("#"):
            k, _, v = raw[1:].partition(":")
            try:
                if k.upper() == "GAP":
                    gap = float(v.strip().replace(",", ".")) / 1000
                elif k.upper() == "BPM":
                    bpm = float(v.strip().replace(",", "."))
                elif k.upper() == "RELATIVE":
                    relative = v.strip().upper() == "YES"
            except ValueError:
                return None
        elif raw[:1] in (":", "*", "F", "R", "G") and raw[1:2] == " ":
            parts = raw[2:].split(" ", 3)
            if len(parts) < 4 or not parts[0].lstrip("-").isdigit():
                continue
            if cur is None:
                cur = [parts[3], int(parts[0])]
                lines.append(cur)
            else:
                cur[0] += parts[3]
        elif raw.startswith("-"):
            cur = None
        elif raw.startswith("E"):
            break
    lines = [ln for ln in lines if ln[0].strip()]
    if not lines or bpm <= 0:
        return None

    def stamp(b: int) -> str:
        t = max(0.0, gap + b * 15 / bpm)
        return f"[{int(t // 60):02d}:{t % 60:05.2f}]"

    synced = None if relative else "\n".join(stamp(b) + t.strip() for t, b in lines)
    return {"plainLyrics": "\n".join(t.strip() for t, _ in lines), "syncedLyrics": synced}


def charts(artist, title, creds, client=None):
    """Fetch bounded candidates once; callers reuse these for chart and lyrics checks."""
    if not artist:
        return [], {"fallback": "no_artist"}
    if not creds:
        return [], {"fallback": "no_credentials"}
    try:
        c = client or Client()
        login(c, *creds)
        ids = search(c, artist, title)
        if not ids:
            return [], {"fallback": "not_found"}
        return [(i, fetch_text(c, i)) for i in ids], {}
    except Fallback as e:
        return [], {"fallback": e.reason}
    except (OSError, ValueError) as e:
        return [], {"fallback": "unreachable", "detail": type(e).__name__}


def cached_charts(cache, artist, title, creds):
    """Use charts kept in the source-keyed game store before opening a session."""
    if creds and cache:
        try:
            rows = json.loads(cache.read_text(encoding="utf-8"))
            if (
                isinstance(rows, list)
                and 0 < len(rows) <= MAX_TEXTS
                and all(
                    isinstance(row, list)
                    and len(row) == 2
                    and type(row[0]) is int
                    and row[0] > 0
                    and isinstance(row[1], str)
                    for row in rows
                )
            ):
                return rows, {}
        except (OSError, ValueError):
            pass
    return charts(artist, title, creds)


def from_charts(charts, duration, asr, stamp):
    """Apply the existing lyrics check to the already fetched charts."""
    if not asr:
        return None, stamp or {"fallback": "needs_recognised_words"}
    if stamp:
        return None, stamp
    rejected = []
    for i, txt in charts:
        rec = to_record(txt)
        if not rec:
            rejected.append("unreadable")
            continue
        match, facts = online.align(rec, duration, asr, "usdb")
        if match:
            return match, {**match.stamp, "id": i}
        rejected.append(facts.get("rejected"))
    return None, {"fallback": "rejected", "reasons": rejected}


def find(artist, title, duration, asr, creds, client=None):
    """The first text of USDB that fits our audio -> (Match | None, stamp for prep.json)."""
    if not artist:
        return None, {"fallback": "no_artist"}
    if not creds:
        return None, {"fallback": "no_credentials"}
    if not asr:  # nothing to check a text of unknown length against
        return None, {"fallback": "needs_recognised_words"}
    try:
        c = client or Client()
        login(c, *creds)
        ids = search(c, artist, title)
        if not ids:
            return None, {"fallback": "not_found"}
        rejected = []
        for i in ids:
            rec = to_record(fetch_text(c, i))
            if not rec:
                rejected.append("unreadable")
                continue
            match, facts = online.align(rec, duration, asr, "usdb")
            if match:
                return match, {**match.stamp, "id": i}
            rejected.append(facts.get("rejected"))
        return None, {"fallback": "rejected", "reasons": rejected}
    except Fallback as e:
        return None, {"fallback": e.reason}
    except (OSError, ValueError) as e:  # URLError, HTTP error, timeout
        return None, {"fallback": "unreachable", "detail": type(e).__name__}
