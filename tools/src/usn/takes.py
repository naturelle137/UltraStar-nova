# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Validate DS-REC-I take manifests; tooling only, not a maturity or source verdict.

    python -m usn.takes MANIFEST.json

Manifest: {"takes": [{"song_id": "s1", "singer_id": "p1", "take": 1,
"quality": "normal", "path": "takes/1.wav", "sha256": "<64 hex>",
"consent": {"reference": "record-1", "scope": "local evaluation only"}}]}.
Instead of consent, supply "licence": "dataset licence reference". All paths are
relative to USN_WORK_DIR. Never include lyrics or personal names in the manifest.

Prototype assumptions: IDs and references are opaque, nonempty strings; quality is
normal or poor; take numbers are positive integers. Unknown fields are rejected to
avoid importing personal data or lyrics. Consent scope must be exactly as above;
references are recorded assertions, not proof of consent or licence admissibility.
WAV is uncompressed integer PCM (8, 16, 24 or 32 bit); a full-scale sample on
 either rail counts as clipping. Dryness, bleed, alignment, solo status, DS-HO
membership and actual identities/permissions cannot be verified here. Coverage
counts accepted entries only; duplicate identities reject every matching entry.
Exit 1 if entries are rejected, 2 for invalid input/environment; coverage targets
are informational and never determine the exit status. No audio is written.
"""

import argparse
import hashlib
import json
import re
import sys
import wave
from collections import Counter
from pathlib import Path

from usn.paths import PathError, _forbidden, resolve

FIELDS = {"song_id", "singer_id", "take", "quality", "path", "sha256", "consent", "licence"}
NAME_FIELDS = {"name", "first_name", "last_name", "full_name", "singer_name", "personal_name"}


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _wav(path, digest):
    try:
        h = hashlib.sha256()
        with path.open("rb") as f:
            for block in iter(lambda: f.read(1024 * 1024), b""):
                h.update(block)
            if h.hexdigest() != digest:
                return "hash_mismatch"
            f.seek(0)
            with wave.open(f, "rb") as w:
                width = w.getsampwidth()
                if w.getnchannels() != 1 or w.getframerate() != 48000 or width not in (1, 2, 3, 4):
                    return "wav_format"
                if not w.getnframes():
                    return "wav_empty"
                remaining = w.getnframes()
                while remaining:
                    count = min(remaining, 65536)
                    data = w.readframes(count)
                    if len(data) != count * width:
                        return "wav_invalid"
                    for i in range(0, len(data), width):
                        sample = int.from_bytes(data[i : i + width], "little", signed=width != 1)
                        if sample in (
                            (0, 255)
                            if width == 1
                            else (-(1 << (width * 8 - 1)), (1 << (width * 8 - 1)) - 1)
                        ):
                            return "wav_clipped"
                    remaining -= count
    except (OSError, EOFError, wave.Error, ValueError):
        return "wav_invalid"
    return None


def validate(manifest, work_dir):
    """Return entry rejection codes and informational DS-REC-I coverage."""
    if (
        not isinstance(manifest, dict)
        or set(manifest) != {"takes"}
        or not isinstance(manifest["takes"], list)
    ):
        raise ValueError("manifest must contain only a takes array")
    entries = manifest["takes"]
    identities = Counter(
        (e["song_id"], e["singer_id"], e["take"])
        for e in entries
        if isinstance(e, dict)
        and _text(e.get("song_id"))
        and _text(e.get("singer_id"))
        and type(e.get("take")) is int
        and e["take"] > 0
    )
    accepted, rejected = [], []
    for index, e in enumerate(entries):
        reasons = []
        if not isinstance(e, dict):
            rejected.append({"index": index, "reasons": ["entry_invalid"]})
            continue
        if any(k.lower() in NAME_FIELDS or "name" in k.lower() for k in e):
            reasons.append("personal_name_field")
        if set(e) - FIELDS:
            reasons.append("unknown_field")
        if not (
            _text(e.get("song_id"))
            and _text(e.get("singer_id"))
            and type(e.get("take")) is int
            and e["take"] > 0
            and e.get("quality") in ("normal", "poor")
        ):
            reasons.append("entry_invalid")
        else:
            if identities[(e["song_id"], e["singer_id"], e["take"])] > 1:
                reasons.append("duplicate_take")
        consent = e.get("consent")
        if isinstance(consent, dict) and set(consent) - {"reference", "scope"}:
            reasons.append("unknown_field")
            if any("name" in k.lower() for k in consent):
                reasons.append("personal_name_field")
        valid_consent = (
            isinstance(consent, dict)
            and set(consent) == {"reference", "scope"}
            and _text(consent["reference"])
            and consent["scope"] == "local evaluation only"
        )
        if not (valid_consent or _text(e.get("licence"))):
            reasons.append("permission_missing")
        path = e.get("path")
        if not _text(path) or Path(path).is_absolute():
            reasons.append("path_invalid")
        else:
            p = (work_dir / path).resolve()
            if not p.is_relative_to(work_dir) or _forbidden(p):
                reasons.append("path_forbidden")
            elif not isinstance(e.get("sha256"), str) or not re.fullmatch(
                r"[0-9a-f]{64}", e["sha256"]
            ):
                reasons.append("hash_invalid")
            elif reason := _wav(p, e["sha256"]):
                reasons.append(reason)
        if reasons:
            rejected.append({"index": index, "reasons": reasons})
        else:
            accepted.append(e)
    pairs = Counter((e["singer_id"], e["song_id"]) for e in accepted)
    return {
        "accepted": len(accepted),
        "rejected": rejected,
        "coverage": {
            "songs": {"count": len({e["song_id"] for e in accepted}), "target": 20},
            "singers": {
                "count": len({e["singer_id"] for e in accepted}),
                "target": 1,
                "preferred": 3,
            },
            "takes_per_singer_song": {
                "counts": [
                    {"singer_id": s, "song_id": song, "count": n}
                    for (s, song), n in sorted(pairs.items())
                ],
                "target": 2,
            },
            "poor_takes": {"count": sum(e["quality"] == "poor" for e in accepted), "target": 4},
        },
    }


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    try:
        work = resolve("USN_WORK_DIR")
        report = validate(json.loads(args.manifest.read_text(encoding="utf-8")), work)
    except (OSError, ValueError, PathError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return int(bool(report["rejected"]))


if __name__ == "__main__":
    sys.exit(main())
