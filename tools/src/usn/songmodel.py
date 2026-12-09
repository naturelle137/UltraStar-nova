# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Song model v0 (DR-IF01): schema validation and invariant checks, standard library only.

The schema is plain JSON Schema (tests/conformance/song-model/schema-v0.json) so any validator
can use it; `validate_schema` implements the keyword subset the schema uses. Invariants the
schema cannot express are `INVARIANTS` (ids mirrored in the schema's x-usn-invariants).
"""

import json
import unicodedata
from collections.abc import Iterator
from pathlib import Path

from usn.paths import REPO_ROOT

SCHEMA_PATH = REPO_ROOT / "tests" / "conformance" / "song-model" / "schema-v0.json"
if not SCHEMA_PATH.is_file():  # installed without a checkout: the wheel carries a copy
    SCHEMA_PATH = Path(__file__).parent / "data" / "song-model-schema-v0.json"
TOLERANCE_S = 1e-6
# the codec rounds start, duration and next start to 1 us each: up to 1.5 us apparent overlap
OVERLAP_TOLERANCE_S = 2e-6

_TYPES = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "null": lambda v: v is None,
    "boolean": lambda v: isinstance(v, bool),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, int | float) and not isinstance(v, bool),
}


def load_schema(path: Path = SCHEMA_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _errors(v, s: dict, root: dict, where: str) -> Iterator[str]:
    if "$ref" in s:
        node = root
        for part in s["$ref"].removeprefix("#/").split("/"):
            node = node[part]
        yield from _errors(v, node, root, where)
        return
    if "oneOf" in s:
        hits = sum(1 for sub in s["oneOf"] if not list(_errors(v, sub, root, where)))
        if hits != 1:
            yield f"{where}: matches {hits} of oneOf (need exactly 1)"
    if "const" in s and v != s["const"]:
        yield f"{where}: must equal {s['const']!r}"
    if "enum" in s and v not in s["enum"]:
        yield f"{where}: {v!r} not in {s['enum']}"
    if "type" in s:
        types = s["type"] if isinstance(s["type"], list) else [s["type"]]
        if not any(_TYPES[t](v) for t in types):
            yield f"{where}: expected {'|'.join(types)}, got {type(v).__name__}"
            return
    if _TYPES["number"](v):
        if "minimum" in s and v < s["minimum"]:
            yield f"{where}: {v} < minimum {s['minimum']}"
        if "maximum" in s and v > s["maximum"]:
            yield f"{where}: {v} > maximum {s['maximum']}"
        if "exclusiveMinimum" in s and v <= s["exclusiveMinimum"]:
            yield f"{where}: {v} <= exclusiveMinimum {s['exclusiveMinimum']}"
    if isinstance(v, str) and len(v) < s.get("minLength", 0):
        yield f"{where}: shorter than minLength {s['minLength']}"
    if isinstance(v, dict):
        for key in s.get("required", []):
            if key not in v:
                yield f"{where}: missing required {key!r}"
        props = s.get("properties", {})
        for key, val in v.items():
            if key in props:
                yield from _errors(val, props[key], root, f"{where}.{key}")
            elif s.get("additionalProperties") is False:
                yield f"{where}: unexpected property {key!r}"
    if isinstance(v, list):
        if len(v) < s.get("minItems", 0):
            yield f"{where}: fewer than minItems {s['minItems']}"
        if "items" in s:
            for i, item in enumerate(v):
                yield from _errors(item, s["items"], root, f"{where}[{i}]")


def validate_schema(model, schema: dict | None = None) -> list[str]:
    """Schema violations (empty list = valid)."""
    schema = schema or load_schema()
    return list(_errors(model, schema, schema, "$"))


def _notes(model: dict) -> Iterator[tuple[int, dict]]:
    for vi, voice in enumerate(model["voices"]):
        for line in voice["lines"]:
            for note in line["notes"]:
                yield vi, note


def _strings(model: dict) -> Iterator[str]:
    meta, media = model["metadata"], model["media"]
    for v in (*meta.values(), *media.values()):
        if isinstance(v, str):
            yield v
    for voice in model["voices"]:
        yield voice["id"]
    for _, note in _notes(model):
        yield note["text"]


def _inv_order(model: dict) -> bool:
    last: dict[int, float] = {}
    for vi, n in _notes(model):
        if n["start_s"] < last.get(vi, float("-inf")) - TOLERANCE_S:
            return False
        last[vi] = n["start_s"]
    return True


def _inv_no_overlap(model: dict) -> bool:
    end: dict[int, float] = {}
    for vi, n in _notes(model):
        if n["start_s"] < end.get(vi, float("-inf")) - OVERLAP_TOLERANCE_S:
            return False
        end[vi] = n["start_s"] + n["duration_s"]
    return True


def _inv_classic_grid(model: dict) -> bool:
    if model["provenance"]["origin"] != "classic":
        return True
    t = model["timing"]
    for _, n in _notes(model):
        if n["start_beat"] is None or n["duration_beat"] is None or n["confidence"] is not None:
            return False
        if t["beat_s"] is None:
            return False
        if abs(t["gap_s"] + n["start_beat"] * t["beat_s"] - n["start_s"]) > TOLERANCE_S:
            return False
    return True


INVARIANTS = {
    "INV-ORDER": _inv_order,
    "INV-NO-OVERLAP": _inv_no_overlap,
    "INV-DURATION": lambda m: all(n["duration_s"] > 0 for _, n in _notes(m)),
    "INV-NFC": lambda m: all(unicodedata.is_normalized("NFC", s) for s in _strings(m)),
    "INV-CLASSIC-GRID": _inv_classic_grid,
    "INV-VOICE-IDS": lambda m: len({v["id"] for v in m["voices"]}) == len(m["voices"]),
}


def check_invariants(model: dict) -> list[str]:
    """Ids of violated invariants. Requires a schema-valid model."""
    return [name for name, check in INVARIANTS.items() if not check(model)]


def verify_model(model) -> list[str]:
    """Schema errors, else violated invariant ids (empty = conformant)."""
    return validate_schema(model) or check_invariants(model)
