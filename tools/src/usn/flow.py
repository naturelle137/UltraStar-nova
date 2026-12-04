# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-IF10 control and state-query prototype v0; KPI-15 fake-product suite.

Run `python -m usn.flow` for the fake, or `python -m usn.flow --impl 'command ...'`
for a product adapter. A fresh process is started per case. The adapter reads one JSON
object per line on stdin and emits one JSON object per line on stdout, in order, until
EOF. Every request has `version: "0"` and `op`; every response has `version: "0"`,
`ok` (boolean), and either `state` or `error`. Unsupported operations must return an
error. No listener is used; the adapter must be enabled only in test/dev builds or by
an explicit flag and route controls through the normal user flow.

Prototype assumptions: `inject_folder` accepts fixture names `valid`, `missing_audio`,
`invalid_song`, or `unplugged_microphone`, representing external test setup, not song
parameters. `navigate` takes `target` (song, finish, next, or list), `settings` takes `key` and
`value` (a key and value of the settings contract, usn.settings); other controls are select,
start, pause, abort, and quit. `query` returns screen, library, readiness and score together;
each is observable without mutation. The fake uses screens list, selected, singing, paused,
result, error and exit; error readiness identifies the fault, and a completed performance has a
numeric score. These encodings and fixture identities are provisional, not a product-stack
decision.
"""

import argparse
import json
import shlex
import subprocess
import sys
import time

VERSION = "0"


def request(op, **kwargs):
    return {"version": VERSION, "op": op, **kwargs}


def case(folder, steps):
    return [(request("inject_folder", folder=folder), None), *steps]


def control(op, **kwargs):
    return (request(op, **kwargs), None)


def check(**state):
    return (request("query"), state)


def cases():
    select = [control("navigate", target="song"), control("select"), check(screen="selected")]
    start = [control("start"), check(screen="singing")]
    finish = [control("navigate", target="finish"), check(screen="result", score=(int, float))]
    back = [control("navigate", target="list"), check(screen="list")]
    return {
        "select-sing-result-next": case(
            "valid",
            [
                check(screen="list", library="valid", readiness="ready", score=None),
                control("settings", key="language", value="en"),
                *select,
                *start,
                *finish,
                control("navigate", target="next"),
                check(screen="list"),
                control("quit"),
                check(screen="exit"),
            ],
        ),
        "pause-abort": case(
            "valid",
            [
                *select,
                *start,
                control("pause"),
                check(screen="paused"),
                control("pause"),
                check(screen="singing"),
                control("abort"),
                check(screen="list"),
            ],
        ),
        **{
            name: case(
                name, [*select, control("start"), check(screen="error", readiness=name), *back]
            )
            for name in ("missing_audio", "invalid_song", "unplugged_microphone")
        },
    }


def run(impl, timeout=5):
    failures = {}
    for name, steps in cases().items():
        try:
            proc = subprocess.run(
                impl,
                input="".join(json.dumps(r) + "\n" for r, _ in steps),
                text=True,
                capture_output=True,
                timeout=timeout,
                check=True,
            )
            responses = [json.loads(line) for line in proc.stdout.splitlines()]
            if len(responses) != len(steps):
                raise ValueError("response count mismatch")
            for (req, expected), response in zip(steps, responses, strict=True):
                if not isinstance(response, dict) or response.get("version") != VERSION:
                    raise ValueError(f"{req['op']}: invalid response")
                if response.get("ok") is not True:
                    raise ValueError(f"{req['op']}: {response.get('error', 'failed')}")
                if expected is not None:
                    state = response.get("state")
                    if not isinstance(state, dict) or any(
                        key not in state
                        or (
                            not isinstance(state[key], value)
                            if isinstance(value, tuple)
                            else state[key] != value
                        )
                        for key, value in expected.items()
                    ):
                        raise ValueError(f"query: expected {expected}, got {state}")
        except subprocess.TimeoutExpired:
            failures[name] = "timeout"
        except (OSError, subprocess.CalledProcessError, ValueError, UnicodeError) as exc:
            failures[name] = str(exc)
    return {"ok": not failures, "failures": failures}


class Fake:
    def __init__(self, fault):
        self.fault = fault
        self.screen = "list"
        self.folder = None
        self.score = None

    def handle(self, req):
        op = req.get("op")
        if req.get("version") != VERSION:
            raise ValueError("unsupported version")
        if self.fault == "crash":
            raise SystemExit(1)
        if self.fault == "hang":
            time.sleep(60)
        if op == "query":
            state = {
                "screen": self.screen,
                "library": self.folder,
                "readiness": self.folder if self.folder != "valid" else "ready",
                "score": self.score,
            }
            if self.fault == "wrong_state":
                state["readiness"] = "wrong"
            return {"version": VERSION, "ok": True, "state": state}
        if self.fault == "lost_input" and op == "select":
            return {"version": VERSION, "ok": True}
        old = self.screen
        if (
            op == "inject_folder"
            and req.get("folder")
            in ("valid", "missing_audio", "invalid_song", "unplugged_microphone")
            and self.screen == "list"
        ):
            self.folder = req["folder"]
        elif (
            op == "settings"
            and self.screen == "list"
            and req.get("key") == "language"
            and req.get("value") in ("de", "en")
        ) or (
            op == "navigate"
            and req.get("target") == "song"
            and self.screen == "list"
            and self.folder
        ):
            pass
        elif op == "select" and self.screen == "list" and self.folder:
            self.screen = "selected"
        elif op == "start" and self.screen == "selected":
            self.screen = "singing" if self.folder == "valid" else "error"
        elif op == "pause" and self.screen in ("singing", "paused"):
            self.screen = "paused" if self.screen == "singing" else "singing"
        elif op == "navigate" and req.get("target") == "finish" and self.screen == "singing":
            self.screen, self.score = "result", 100
        elif (
            (
                op == "navigate"
                and req.get("target") in ("list", "next")
                and self.screen in ("result", "error")
            )
            or op == "abort"
            and self.screen in ("singing", "paused")
        ):
            self.screen = "list"
        elif op == "quit":
            self.screen = "exit"
        else:
            raise ValueError(f"unsupported command or invalid state: {op}")
        if self.fault == "stuck_screen":
            self.screen = old
        return {"version": VERSION, "ok": True}


def fake(fault):
    product = Fake(fault)
    for line in sys.stdin:
        try:
            req = json.loads(line)
            if not isinstance(req, dict):
                raise ValueError("request must be an object")
            response = product.handle(req)
        except (ValueError, TypeError) as exc:
            response = {"version": VERSION, "ok": False, "error": str(exc)}
        print(json.dumps(response), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--impl", help="product command; defaults to the fake")
    parser.add_argument("--timeout", type=float, default=5)
    parser.add_argument("--fake", action="store_true")
    parser.add_argument(
        "--fault", choices=["stuck_screen", "lost_input", "crash", "wrong_state", "hang"]
    )
    args = parser.parse_args()
    if args.fake:
        fake(args.fault)
        return 0
    if args.timeout <= 0:
        parser.error("timeout must be positive")
    impl = shlex.split(args.impl) if args.impl else [sys.executable, "-m", "usn.flow", "--fake"]
    if not impl:
        parser.error("empty implementation command")
    report = run(impl, args.timeout)
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
