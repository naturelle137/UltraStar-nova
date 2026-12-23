# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Genre coverage of the owner library (#861): own `#GENRE`, derived from the artist, derived with
the online lookup (MusicBrainz through `usn_prep.genre`). Host only, never part of check.sh.

  ultrastar-nova-data/with-corpus uv run --project product/prep --locked python -I \
      product/tests/measure_genre.py [--no-online] TEST_BINARY

Prints aggregate numbers only (counts and percentages, never a song or artist name). The artists
that still lack a genre and the online answers live under $USN_WORK_DIR (genre-open.json,
genre-online.json), never in the repo. The online step asks one artist per 1.1 s.
"""

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from usn_prep import genre

REPO = Path(__file__).resolve().parents[2]


def coverage(binary: str, answers: str) -> str:
    env = {**os.environ, "USN_GENRE_ONLINE": answers}
    run = subprocess.run([binary, "--ignored", "--nocapture"], capture_output=True, text=True, env=env)
    if run.returncode:
        sys.exit(run.stdout + run.stderr)
    return "\n".join(
        line for line in run.stdout.splitlines() if line.split(" ")[0] in {"songs", "own", "with", "artists", "online"}
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-online", action="store_true")
    ap.add_argument("--resume", action="store_true", help="keep the online answers on file, ask only the rest")
    ap.add_argument("binary", help="test binary of `cargo test -p usn-library --test genre_corpus --no-run`; "
                    "built outside the corpus sandbox, which cannot start the build container")
    a = ap.parse_args()
    work = Path(os.environ["USN_WORK_DIR"])
    online = work / "genre-online.json"
    kept = json.loads(online.read_text()) if online.exists() and a.resume else {}
    print("== library only\n" + coverage(a.binary, "none.json"))
    if a.no_online:
        return 0
    artists = json.loads((work / "genre-open.json").read_text())
    answers, unreachable = dict(kept), 0
    outcomes: dict[str, int] = {}
    sys.stdout.reconfigure(line_buffering=True)
    for name in artists:
        if name in kept:
            continue
        for attempt in range(4):
            got = genre.lookup(name)
            if got["stamp"].get("fallback") != "unreachable":
                break
            time.sleep(4)
        else:
            unreachable += 1
        key = got["stamp"].get("fallback", "found")
        outcomes[key] = outcomes.get(key, 0) + 1
        if got["genres"]:
            answers[name] = "|".join(got["genres"])
            online.write_text(json.dumps(answers))  # kept at once: the host throttles, runs get cut
        time.sleep(1.1)
    online.write_text(json.dumps(answers))
    print(f"== online lookup\nartists asked {len(artists) - len(kept)}, answered with a genre {len(answers)}, unreachable {unreachable}; outcomes {outcomes}")
    print(coverage(a.binary, online.name))
    return 0


if __name__ == "__main__":
    sys.exit(main())
