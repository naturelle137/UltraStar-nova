# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Collections conformance adapter of the product (ML-C8, DR-M23): maps the CLI contract of
`tests/conformance/collections` (stdin `{"ops": [...]}`, stdout `{"results": [...]}`) to the control
interface of a real headless product. Run by test_collections.py, or by hand with
`uv run --project tools python -m usn.collconf run --impl "python product/tests/collconf_adapter.py"`.

The suite's songs are real song folders: `rescan {songs}` writes one folder per song id into the
song folder (and removes the folders of songs no longer listed), then the product scans it as the
player's rescan does; the library entry key is the folder name. `reopen` ends the product and
starts a new one on the same configuration directory. Aliases are the adapter's. Mapping:

| collconf op | product command |
|---|---|
| rescan | folders on disk, then `rescan` and the wait for the scan |
| create / rename / delete / add / remove / remove_at / reorder / members / lists | `list-*`, `lists` |
| filter / group | `catalogue-filter`, `catalogue-group` |
| reopen | `quit`, then a new process |

A product error `no-such-list` is the suite's `NO_SUCH_LIST` (upper case, `-` as `_`). No corpus,
media or real lyrics: the folders hold generated text and a 20 ms silent stub.
"""

import json
import shutil
import sys
import tempfile
import time
import wave
from pathlib import Path

from test_headless import MIC_SONG, send, start
from test_songlist import open_songs

WAIT_S = 60


def txt_of(song: dict) -> str:
    """Song text with the suite's fields as header tags; an absent or null field has no tag."""
    head = {"TITLE": song.get("title") or "t", "ARTIST": song.get("artist"), "GENRE": song.get("genre"),
            "LANGUAGE": song.get("language"), "YEAR": song.get("year")}
    body = MIC_SONG.split("#AUDIO:", 1)[1]
    lines = [f"#{k}:{v}" for k, v in head.items() if v is not None]
    return "\n".join(["#VERSION:1.0.0", *lines]) + "\n#AUDIO:" + body


def write_song(root: Path, song: dict) -> None:
    sid = song["id"]
    if not isinstance(sid, str) or not sid or "/" in sid or sid.startswith("."):
        raise ValueError(f"song id {sid!r} is not a folder name")
    folder = root / sid
    folder.mkdir(exist_ok=True)
    (folder / "song.txt").write_text(txt_of(song).replace("sync-song.wav", "song.wav"), encoding="utf-8")
    with wave.open(str(folder / "song.wav"), "wb") as w:  # 20 ms silence stub, not real audio
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(b"\x00\x00" * 160)


class Adapter:
    def __init__(self, work: Path):
        self.work = work
        self.songs = work / "songs"
        self.songs.mkdir()
        self.alias: dict[str, str] = {}
        self.p = None
        self.open_product()

    def open_product(self) -> None:
        self.p, _ = start(self.work)
        self.command(cmd="folder", path=str(self.songs))
        open_songs(self.p)
        self.wait_scan()

    def close_product(self) -> None:
        self.command(cmd="quit")
        self.p.wait(timeout=20)

    def command(self, **cmd) -> dict:
        return send(self.p, **cmd)

    def wait_scan(self) -> None:
        deadline = time.monotonic() + WAIT_S
        while (s := self.command(cmd="state")["state"]["songs"])["status"] in ("scanning", "idle") or s["rescanning"]:
            if time.monotonic() > deadline:
                raise TimeoutError("the scan did not finish")
            time.sleep(0.02)

    def rescan(self, songs: list) -> None:
        listed = {s["id"] for s in songs}
        for d in self.songs.iterdir():
            if d.name not in listed:
                shutil.rmtree(d)
        for s in songs:
            write_song(self.songs, s)
        assert self.command(cmd="rescan")["ok"]
        self.wait_scan()

    def reply(self, r: dict):
        if not r["ok"]:
            return {"error": r["error"].upper().replace("-", "_")}
        return {"ok": r.get("result")}

    def run(self, op: dict):
        name = op["op"]
        if name == "reopen":
            self.close_product()
            self.open_product()
            return {"ok": None}
        if name == "rescan":
            self.rescan(op.get("songs") or [])
            return {"ok": None}
        args = {k: v for k, v in op.items() if k not in ("op", "as")}
        if "list" in args:
            args["list"] = self.alias.get(args["list"])  # unbound: no id, the product says no-such-list
        cmd = {"create": "list-create", "rename": "list-rename", "delete": "list-delete", "add": "list-add",
               "remove": "list-remove", "remove_at": "list-remove-at", "reorder": "list-reorder",
               "members": "list-members", "lists": "lists", "filter": "catalogue-filter",
               "group": "catalogue-group"}[name]
        r = self.command(cmd=cmd, **{k: v for k, v in args.items() if v is not None or k == "pos"})
        if name == "create" and r["ok"]:
            self.alias[op["as"]] = r["result"]["id"]
            return {"ok": None}
        if name == "lists" and r["ok"]:
            return {"ok": [{k: row[k] for k in ("name", "kind", "count")} for row in r["result"]]}
        return self.reply(r)


def main() -> int:
    ops = json.loads(sys.stdin.read())["ops"]
    with tempfile.TemporaryDirectory(prefix="usn-collconf-") as d:
        a = Adapter(Path(d))
        try:
            results = [a.run(op) for op in ops]
        finally:
            if a.p.poll() is None:
                a.close_product()
    print(json.dumps({"results": results}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
