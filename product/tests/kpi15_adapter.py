# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.flow adapter of the product (KPI-15, DR-IF10): maps the suite's requests to the product's
control interface on a real headless Godot run. Run by test_kpi15.py, or by hand with
`uv run --project tools python -m usn.flow --timeout 60 --impl "python product/tests/kpi15_adapter.py"`.

Every state answered comes from the product's state query, with one exception: the product plays
a solo song on one confirm, so it has no "selected" state of its own there. The suite's `select`
sends nothing to the product; "selected" is the adapter's note on the focused list row, and the
product's confirm is sent and verified with the suite's `start`. Mapping:

| usn.flow | product |
|---|---|
| inject_folder NAME | a generated song folder; the app starts, gets it as song folder and opens the list |
| navigate song / select | the list's focused song; "selected" = that row chosen, or the duet voice screen |
| start | `select` (confirm): a solo song of the list plays on one confirm |
| pause | `pause`, or `resume` while paused |
| navigate finish | wait for the song to end |
| navigate list / next | `abort` skips an open name entry or dismisses a message; `select` on the result's "back" |
| settings K V | `setting` K V; the settings-contract key `language` is the product's `locale` |
| screen "error" | the list showing why: refused song or load error |
| readiness | list readiness "ready", else the fault named by the product's reason id |

The microphone is the synthetic performance as a WAV; "unplugged_microphone" names a capture
device that does not exist. No corpus, media or real lyrics.
"""

import json
import sys
import tempfile
import time
from pathlib import Path

from usn import fixtures

from test_headless import MIC_SONG, send, start
from test_songlist import open_songs, wait_ready

UNPLUGGED = "usn-kpi15-unplugged-microphone"
WAIT_S = 30


def make_folder(root: Path, name: str) -> Path:
    """One song folder; returns the synthetic performance to use as the microphone."""
    fixtures.write_audio_set(root)
    song = root / "library" / "song"
    song.mkdir(parents=True)
    # without #BPM the classic parser rejects the song
    text = MIC_SONG.replace("#BPM:240\n", "") if name == "invalid_song" else MIC_SONG
    (song / "song.txt").write_text(text)
    if name != "missing_audio":
        (song / "sync-song.wav").write_bytes((root / "sync-song.wav").read_bytes())
    txt = root / "mic-song.txt"
    txt.write_text(MIC_SONG)
    model = fixtures.load_model(txt)
    return fixtures.write_synth(root, "mic", model, "perfect", None, timbre="pure", vibrato_cents=0.0)["wav"]


class Adapter:
    def __init__(self, root: Path):
        self.root = root
        self.p = None
        self.folder = None
        self.chosen = False

    def state(self):
        return send(self.p, cmd="state")["state"]

    def command(self, **cmd):
        reply = send(self.p, **cmd)
        if not reply["ok"]:
            raise ValueError(reply["error"])

    def wait(self, done):
        deadline = time.monotonic() + WAIT_S
        while not done(st := self.state()):
            if time.monotonic() > deadline:
                raise ValueError(f"timeout on screen {st['screen']}")
            time.sleep(0.05)
        return st

    @staticmethod
    def message(st):
        return st["screen"] == "songs" and bool(st["songs"]["refused"] or st["load_error"])

    def inject_folder(self, name):
        if name not in ("valid", "missing_audio", "invalid_song", "unplugged_microphone"):
            raise ValueError(f"unknown folder {name}")
        wav = make_folder(self.root, name)
        mic = f"device:{UNPLUGGED}" if name == "unplugged_microphone" else wav
        self.p, _ = start(self.root, f"--usn-mic={mic}")
        self.folder = name
        self.command(cmd="folder", path=str(self.root / "library"))
        open_songs(self.p)
        wait_ready(self.p)

    def screen(self, st):
        if self.message(st):
            return "error"
        if st["screen"] == "songs":
            return "selected" if self.chosen else "list"
        if st["screen"] == "voice":
            return "selected"
        if st["screen"] == "play":
            return {"PLAYING": "singing", "PAUSED": "paused"}.get(st["session"], "play")
        return st["screen"]

    def readiness(self, st):
        refused = st["songs"]["refused"]
        if refused:
            reason = refused["reason"]
            if reason == "LIB-AUDIO-MISSING":
                return "missing_audio"
            return "invalid_song" if reason.startswith("RC-") else reason
        if st["load_error"]:
            return "unplugged_microphone" if st["load_error"] == "mic-unavailable" else st["load_error"]
        verdict = (st["songs"]["readiness"] or {}).get("state")
        return "ready" if verdict == "classic-valid" else verdict

    def query(self):
        if self.p.poll() is not None:
            return {"screen": "exit"}
        st = self.state()
        return {
            "screen": self.screen(st),
            "library": self.folder if st["songs"]["status"] == "ready" else None,
            "readiness": self.readiness(st),
            "score": st["score"]["points"] if st["screen"] == "result" else None,
        }

    def focused(self):
        st = self.state()
        if st["screen"] != "songs" or st["songs"]["focus"] is None:
            raise ValueError(f"no focused song on screen {st['screen']}")

    def to_list(self):
        st = self.state()
        if st["screen"] == "result":
            if st["highscores"]["entry"]:
                self.command(cmd="abort")
            self.command(cmd="select")
        elif self.message(st):
            self.command(cmd="abort")
        else:
            raise ValueError(f"no way to the list from screen {st['screen']}")
        st = self.state()
        if st["screen"] != "songs":
            raise ValueError(f"left to screen {st['screen']}")

    def handle(self, req):
        op = req.get("op")
        if req.get("version") != "0":
            raise ValueError("unsupported version")
        if op == "inject_folder" and self.p is None:
            self.inject_folder(req.get("folder"))
        elif self.p is None:
            raise ValueError("no folder injected")
        elif op == "query":
            return self.query()
        elif op == "settings":
            key = str(req.get("key"))
            key = "locale" if key == "language" else key
            self.command(cmd="setting", key=key, value=str(req.get("value")))
        elif op == "navigate" and req.get("target") == "song":
            self.focused()
        elif op == "select":
            self.focused()
            self.chosen = True
        elif op == "start" and self.chosen:
            self.chosen = False
            reply = send(self.p, cmd="select")
            if reply.get("error") != "song-invalid":  # refused: the list shows the reason
                if not reply["ok"]:
                    raise ValueError(reply["error"])
                self.wait(lambda st: st["screen"] != "songs" or st["load_error"])
        elif op == "pause":
            self.command(cmd="resume" if self.state()["session"] == "PAUSED" else "pause")
        elif op == "abort":
            self.command(cmd="abort")
        elif op == "navigate" and req.get("target") == "finish":
            self.wait(lambda st: st["screen"] == "result")
        elif op == "navigate" and req.get("target") in ("list", "next"):
            self.to_list()
        elif op == "quit":
            self.command(cmd="quit")
            if self.p.wait(timeout=10) != 0:
                raise ValueError(f"exit code {self.p.returncode}")
        else:
            raise ValueError(f"unsupported command or invalid state: {op}")
        return None

    def close(self):
        if self.p and self.p.poll() is None:
            self.p.kill()
            self.p.wait()


def main():
    with tempfile.TemporaryDirectory(prefix="usn-kpi15-") as tmp:
        adapter = Adapter(Path(tmp))
        try:
            for line in sys.stdin:
                try:
                    state = adapter.handle(json.loads(line))
                    response = {"version": "0", "ok": True} | ({"state": state} if state else {})
                except (ValueError, KeyError, TypeError, AssertionError, OSError) as e:
                    response = {"version": "0", "ok": False, "error": str(e)}
                print(json.dumps(response), flush=True)
        finally:
            adapter.close()


if __name__ == "__main__":
    main()
