# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Controller-only flow prototype; run `python -m usn.padsuite`.

Prototype assumptions: the flow.py fixtures are external setup; logical buttons
are down, up, confirm, pause, abort and finish. Finish simulates elapsed play,
not a navigation API. Disconnect/reconnect are external device events. Query
exposes screen, focus and connection; other replies never supply state. The
catalogue models only the current fake, not future product UI flows or a real
controller mapping. Each case gets a fresh JSON-lines subprocess, as in flow.py.
No Gamescope session ran: this is not KPI-08 evidence.
"""

import argparse
import json
import shlex
import subprocess
import sys
import time

from usn import flow

# Each step is a logical input and the observable screen/focus afterwards.
SELECT = [("confirm", "selected", "start")]
START = [("confirm", "singing", "pause")]
SCRIPTS = {
    "list-select-sing-result-next": (
        "valid",
        SELECT + START + [("finish", "result", "next"), ("confirm", "list", "song")],
    ),
    "pause-resume-abort": (
        "valid",
        SELECT
        + START
        + [("pause", "paused", "resume"), ("pause", "singing", "pause"), ("abort", "list", "song")],
    ),
    "collections-create-add-show-delete": (
        "valid",
        [
            ("collections", "collections", "new"),
            ("confirm", "collection", "add"),
            ("confirm", "collection", "show"),
            ("confirm", "list", "song"),
            ("collections", "collections", "new"),
            ("up", "collections", "open"),
            ("confirm", "collection", "add"),
            ("down", "collection", "delete"),
            ("confirm", "confirm", "keep"),
            ("up", "confirm", "delete"),
            ("confirm", "list", "song"),
        ],
    ),
    **{
        name: (name, SELECT + [("confirm", "error", "back"), ("confirm", "list", "song")])
        for name in ("missing_audio", "invalid_song", "unplugged_microphone")
    },
    "focus-navigation": ("valid", [("down", "list", "settings"), ("up", "list", "song")] + SELECT),
    "disconnect-reconnect": (
        "valid",
        SELECT
        + START
        + [
            ("disconnect", "singing", "pause"),
            ("reconnect", "singing", "pause"),
            ("pause", "paused", "resume"),
            ("abort", "list", "song"),
        ],
    ),
}
CATALOGUE = frozenset(
    {
        "list-select-sing-result-next",
        "pause-resume-abort",
        "missing_audio",
        "invalid_song",
        "unplugged_microphone",
        "focus-navigation",
        "disconnect-reconnect",
        "collections-create-add-show-delete",
    }
)
# Collections of the song list (WP-M5-02) as logical buttons:
# (screen, focus, button) -> (screen, focus).
# `collections` is the right trigger; create, add the focused song, show it, then open it again and
# delete it (the cursor starts on "keep it"). Product: product/tests/kpi08.py `flow_collections`.
COLLECTIONS = {
    ("list", "song", "collections"): ("collections", "new"),
    ("collections", "new", "confirm"): ("collection", "add"),
    ("collection", "add", "confirm"): ("collection", "show"),
    ("collection", "show", "confirm"): ("list", "song"),
    ("collections", "new", "up"): ("collections", "open"),
    ("collections", "open", "confirm"): ("collection", "add"),
    ("collection", "add", "down"): ("collection", "delete"),
    ("collection", "delete", "confirm"): ("confirm", "keep"),
    ("confirm", "keep", "up"): ("confirm", "delete"),
    ("confirm", "delete", "confirm"): ("list", "song"),
}


def validate(index, responses, requests):
    response = responses[index]
    if (
        not isinstance(response, dict)
        or response.get("version") != flow.VERSION
        or response.get("ok") is not True
    ):
        raise ValueError(f"{requests[index]['op']}: rejected or invalid response")


def run(impl, scripts=None, timeout=5):
    scripts = SCRIPTS if scripts is None else scripts
    failures = {
        name: "missing script"
        for name in CATALOGUE
        if not scripts.get(name) or not scripts[name][1]
    }
    for name, (folder, steps) in scripts.items():
        requests = [flow.request("inject_folder", folder=folder), flow.request("query")]
        for button, _, _ in steps:
            op = button if button in ("disconnect", "reconnect") else "button"
            requests.extend(
                [
                    flow.request(op, **({"button": button} if op == "button" else {})),
                    flow.request("query"),
                ]
            )
        try:
            proc = subprocess.run(
                impl,
                input="".join(json.dumps(r) + "\n" for r in requests),
                capture_output=True,
                text=True,
                timeout=timeout,
                check=True,
            )
            responses = [json.loads(line) for line in proc.stdout.splitlines()]
            if len(responses) != len(requests):
                raise ValueError("response count mismatch")

            validate(0, responses, requests)
            validate(1, responses, requests)
            initial = responses[1].get("state")
            if (
                not isinstance(initial, dict)
                or initial.get("screen") != "list"
                or initial.get("focus") != "song"
                or initial.get("connected") is not True
            ):
                raise ValueError("invalid initial state")
            for index, (button, screen, focus) in enumerate(steps):
                validate(2 + index * 2, responses, requests)
                validate(3 + index * 2, responses, requests)
                state = responses[3 + index * 2].get("state")
                connected = button != "disconnect"
                if not isinstance(state, dict) or state.get("connected") is not connected:
                    raise ValueError("disconnect/reconnect failure")
                if state.get("screen") != screen:
                    raise ValueError("dead button or wrong screen")
                if state.get("focus") != focus:
                    raise ValueError("focus trap or unreachable element")
        except subprocess.TimeoutExpired:
            failures[name] = "endless loop or timeout"
        except (OSError, subprocess.CalledProcessError, ValueError, UnicodeError) as exc:
            failures[name] = str(exc)
    return {
        "ok": not failures,
        "failures": failures,
        "evidence": "No Gamescope session ran; this is not KPI-08 evidence.",
    }


class Fake(flow.Fake):
    def __init__(self, fault):
        super().__init__(fault)
        self.focus = "song"
        self.connected = True

    def handle(self, req):
        op = req.get("op")
        if req.get("version") != flow.VERSION:
            raise ValueError("unsupported version")
        if op == "query":
            return {
                "version": flow.VERSION,
                "ok": True,
                "state": {"screen": self.screen, "focus": self.focus, "connected": self.connected},
            }
        if op == "inject_folder":
            return super().handle(req)
        if op in ("disconnect", "reconnect"):
            if self.fault != "reconnect" or op != "reconnect":
                self.connected = op == "reconnect"
            return {"version": flow.VERSION, "ok": True}
        if op != "button" or not self.connected:
            raise ValueError("unsupported operation or disconnected controller")
        button = req.get("button")
        if self.fault == "loop":
            time.sleep(60)
        if (self.screen, self.focus, button) in COLLECTIONS:
            if self.fault == "dead_button" and button == "confirm":
                pass
            else:
                self.screen, self.focus = COLLECTIONS[(self.screen, self.focus, button)]
        elif button in ("up", "down") and self.screen == "list":
            if not (self.fault == "focus_trap" and button == "up") and not (
                self.fault == "unreachable" and button == "down"
            ):
                self.focus = "settings" if button == "down" else "song"
        elif self.fault == "dead_button" and button == "confirm":
            pass
        else:
            actions = {
                ("list", "song", "confirm"): ("select", {}),
                ("selected", "start", "confirm"): ("start", {}),
                ("singing", "pause", "pause"): ("pause", {}),
                ("paused", "resume", "pause"): ("pause", {}),
                ("singing", "pause", "abort"): ("abort", {}),
                ("paused", "resume", "abort"): ("abort", {}),
                ("singing", "pause", "finish"): ("navigate", {"target": "finish"}),
                ("result", "next", "confirm"): ("navigate", {"target": "next"}),
                ("error", "back", "confirm"): ("navigate", {"target": "list"}),
            }
            action = actions.get((self.screen, self.focus, button))
            if action is None:
                raise ValueError("invalid button")
            super().handle(flow.request(action[0], **action[1]))
            self.focus = {
                "list": "song",
                "selected": "start",
                "singing": "pause",
                "paused": "resume",
                "result": "next",
                "error": "back",
            }[self.screen]
        return {"version": flow.VERSION, "ok": True}


def fake(fault):
    product = Fake(fault)
    for line in sys.stdin:
        try:
            req = json.loads(line)
            if not isinstance(req, dict):
                raise ValueError("request must be an object")
            response = product.handle(req)
        except (ValueError, TypeError) as exc:
            response = {"version": flow.VERSION, "ok": False, "error": str(exc)}
        print(json.dumps(response), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--impl")
    parser.add_argument("--timeout", type=float, default=5)
    parser.add_argument("--fake", action="store_true")
    parser.add_argument(
        "--fault", choices=["focus_trap", "unreachable", "dead_button", "reconnect", "loop"]
    )
    args = parser.parse_args()
    if args.fake:
        fake(args.fault)
        return 0
    impl = shlex.split(args.impl) if args.impl else [sys.executable, "-m", "usn.padsuite", "--fake"]
    if not impl or args.timeout <= 0:
        parser.error("empty command or invalid timeout")
    report = run(impl, timeout=args.timeout)
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
