# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-IF04 preparation stage prototype; run ``python -m usn.stages`` for a self-check.

Prototype assumptions: artefacts are named bytes held in memory; confidence is a list
of segment objects; stages supply measured resource profiles and stamps. Parameters are
JSON values; seed and upstream content identities are included in the parameter hash.
Caps are passed to stages, which are responsible for enforcing them. Cache entries are
atomic, checksummed files under USN_WORK_DIR; they are not a readiness verdict. Resource
profiles may vary across executions and are excluded from the determinism comparison.
"""

import base64
import hashlib
import json
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from threading import Event
from typing import Protocol

from usn.paths import resolve

VERSION = "usn.stages/0-prototype"


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _hash(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


class Cancelled(Exception):
    """A stage was cancelled before publication."""


class CancelToken:
    def __init__(self):
        self._event = Event()

    def cancel(self):
        self._event.set()

    def check(self):
        if self._event.is_set():
            raise Cancelled()


@dataclass(frozen=True)
class Inputs:
    audio: Path
    upstream: dict[str, "Result"]
    params: dict
    seed: int
    caps: dict
    cancel: CancelToken


@dataclass
class Result:
    artefacts: dict[str, bytes]
    confidence: list[dict]
    resource_profile: dict
    stamp: dict
    cache_key: str = field(default="", compare=False)


class Stage(Protocol):
    id: str
    version: str

    def run(self, inputs: Inputs) -> Result: ...


def _validate(result: Result, stage: Stage, params_hash: str):
    for name in ("artefacts", "confidence", "resource_profile", "stamp"):
        if getattr(result, name, None) is None:
            raise ValueError(f"missing {name}")
    if (
        not isinstance(result.artefacts, dict)
        or not result.artefacts
        or not all(
            isinstance(k, str) and k and isinstance(v, bytes) for k, v in result.artefacts.items()
        )
    ):
        raise ValueError("invalid artefacts")
    if not isinstance(result.confidence, list) or not result.confidence:
        raise ValueError("missing confidence")
    for segment in result.confidence:
        if not isinstance(segment, dict) or not {"start", "end", "confidence"} <= segment.keys():
            raise ValueError("invalid confidence")
        start, end, confidence = (segment[k] for k in ("start", "end", "confidence"))
        if not all(
            isinstance(x, (int, float))
            and not isinstance(x, bool)
            and float("-inf") < x < float("inf")
            for x in (start, end, confidence)
        ) or not (0 <= start < end and 0 <= confidence <= 1):
            raise ValueError("invalid confidence")
    profile = result.resource_profile
    if (
        not isinstance(profile, dict)
        or not {"peak_rss", "cpu_time", "wall_time", "rtf"} <= profile.keys()
    ):
        raise ValueError("missing resource_profile")
    if not all(
        isinstance(profile[k], (int, float))
        and not isinstance(profile[k], bool)
        and 0 <= profile[k] < float("inf")
        for k in ("peak_rss", "cpu_time", "wall_time", "rtf")
    ):
        raise ValueError("invalid resource_profile")
    stamp = result.stamp
    if not isinstance(stamp, dict) or not all(
        stamp.get(k) for k in ("stage_id", "method", "model_version", "params_hash")
    ):
        raise ValueError("missing stamp")
    if stamp["stage_id"] != stage.id or stamp["params_hash"] != params_hash:
        raise ValueError("invalid stamp")
    _json([result.confidence, profile, stamp])


def parameters_hash(inputs: Inputs) -> str:
    return _hash(
        _json(
            {
                "params": inputs.params,
                "seed": inputs.seed,
                "upstream": {
                    k: {
                        "key": v.cache_key,
                        "artefacts": {n: _hash(b) for n, b in sorted(v.artefacts.items())},
                    }
                    for k, v in sorted(inputs.upstream.items())
                },
            }
        )
    )


def _encode(result: Result) -> dict:
    return {
        "artefacts": {k: base64.b64encode(v).decode() for k, v in result.artefacts.items()},
        "confidence": result.confidence,
        "resource_profile": result.resource_profile,
        "stamp": result.stamp,
    }


def _decode(data: dict) -> Result:
    return Result(
        {k: base64.b64decode(v, validate=True) for k, v in data["artefacts"].items()},
        data["confidence"],
        data["resource_profile"],
        data["stamp"],
    )


def run(stage: Stage, inputs: Inputs) -> Result:
    """Run or load a validated stage result; publish only after successful completion."""
    inputs.cancel.check()
    params_hash = parameters_hash(inputs)
    key = _hash(_json([_hash(inputs.audio.read_bytes()), stage.id, stage.version, params_hash]))
    cache = resolve("USN_WORK_DIR") / "stage-cache"
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / (key + ".json")
    try:
        envelope = json.loads(path.read_bytes())
        if envelope["key"] != key or envelope["checksum"] != _hash(_json(envelope["result"])):
            raise ValueError("cache checksum")
        result = _decode(envelope["result"])
        _validate(result, stage, params_hash)
        inputs.cancel.check()
        result.cache_key = key
        return result
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    result = stage.run(inputs)
    inputs.cancel.check()
    _validate(result, stage, params_hash)
    data = _encode(result)
    payload = _json({"key": key, "checksum": _hash(_json(data)), "result": data})
    name = None
    try:
        with tempfile.NamedTemporaryFile(dir=cache, prefix=".stage-", delete=False) as f:
            name = f.name
            f.write(payload)
        inputs.cancel.check()
        os.replace(name, path)
    finally:
        if name and os.path.exists(name):
            os.unlink(name)
    result.cache_key = key
    return result


def check_contract(stage: Stage, inputs: Inputs):
    """Execute twice without cache and check required outputs and deterministic bytes."""
    results = []
    for _ in range(2):
        inputs.cancel.check()
        result = stage.run(inputs)
        inputs.cancel.check()
        _validate(result, stage, parameters_hash(inputs))
        results.append(result.artefacts)
    if results[0] != results[1]:
        raise ValueError("nondeterministic artefacts")


class FakeStage:
    id = "fake"
    version = VERSION

    def run(self, inputs: Inputs) -> Result:
        inputs.cancel.check()
        content = _json(
            {"audio": _hash(inputs.audio.read_bytes()), "params": parameters_hash(inputs)}
        )
        return Result(
            {"output": content},
            [{"start": 0, "end": 1, "confidence": 1}],
            {"peak_rss": 0, "cpu_time": 0, "wall_time": 0, "rtf": 0},
            {
                "stage_id": self.id,
                "method": "fake",
                "model_version": self.version,
                "params_hash": parameters_hash(inputs),
            },
        )


def main():
    work = resolve("USN_WORK_DIR")
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as directory:
        audio = Path(directory) / "input"
        audio.write_bytes(b"synthetic audio")
        check_contract(FakeStage(), Inputs(audio, {}, {}, 0, {}, CancelToken()))
    print("DR-IF04 fake stage contract: ok")


if __name__ == "__main__":
    main()
