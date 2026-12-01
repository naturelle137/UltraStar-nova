# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Detected language as a separate library facet (KPI-05, ML-C8 tooling part).

Run ``python -m usn.langlib LIBRARY [--language VALUE]`` with USN_WORK_DIR set.
The JSON response contains records and matching paths; no lyrics are emitted.
``Library.rescan()`` refreshes the index and facet store, ``records`` maps paths
 to {header, detected, language, origin}, and ``filter`` accepts collect facets.
Prototype assumptions: only index-valid songs are filterable; paths are their IDs.
Known header aliases normalize as in langdetect, other headers remain verbatim;
unknown detection maps to the collect missing value (None). Note text is joined
within each line, lines and voices separated by spaces. The heuristic's limits
and potential misclassification apply. Facet state is separate under USN_WORK_DIR;
no song or index metadata is modified. Tooling only, no maturity or timing claim.
"""

import argparse
import hashlib
import json
from pathlib import Path

from usn import codec, collect, langdetect, libindex
from usn.paths import PathError, fail_json, resolve


class Library:
    def __init__(self, root):
        self.root = Path(root).resolve()
        key = hashlib.sha256(str(self.root).encode()).hexdigest()
        directory = resolve("USN_WORK_DIR") / "langlib" / key
        directory.mkdir(parents=True, exist_ok=True)
        self.store = collect.FakeStore(directory / "facets.json")
        self.records = {}

    def rescan(self, incremental=True):
        response = libindex.scan(self.root, incremental)
        if any(
            e["code"] in ("LIB-INDEX-WRITE-FAILED", "LIB-ROOT-MISSING") for e in response["errors"]
        ):
            return response
        songs, records = [], {}
        for path, entry in sorted(libindex._load(self.root)[0]["songs"].items()):
            if entry["verdict"] != "valid":
                continue
            folder = self.root / path
            name = min(p.name for p in folder.iterdir() if p.name.lower().endswith(".txt"))
            result = codec.parse((folder / name).read_bytes())
            if result.status == "fatal":
                continue
            model = result.model
            meta = model["metadata"]
            text = " ".join(
                "".join(n["text"] for n in line["notes"])
                for voice in model["voices"]
                for line in voice["lines"]
            )
            detected = langdetect.detect(text)["language"]
            header = meta["language"]
            selected = langdetect.detect(text, header)
            language = (
                selected["language"]
                if selected["source"] == "tag" or detected != "unknown"
                else None
            )
            origin = (
                "header"
                if selected["source"] == "tag"
                else ("detected" if language is not None else "none")
            )
            sid = libindex._nfc(path)
            records[sid] = {
                "header": header,
                "detected": detected,
                "language": language,
                "origin": origin,
            }
            songs.append({"id": sid, **meta, "language": language})
        self.store.rescan(songs)
        self.records = records
        return response

    def filter(self, **facets):
        return self.store.filter(**facets)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library", type=Path)
    parser.add_argument("--language")
    args = parser.parse_args(argv)
    try:
        lib = Library(args.library)
        result = lib.rescan()
        if result["errors"]:
            print(json.dumps({"ok": False, "errors": result["errors"]}))
            return 1
        matches = lib.filter(**({"language": args.language} if args.language is not None else {}))
        print(
            json.dumps({"ok": True, "records": lib.records, "matches": matches}, ensure_ascii=True)
        )
    except PathError as e:
        return fail_json(e)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
