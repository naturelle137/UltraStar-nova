# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Readiness and scanner messages (ML-C22, DR-IF15, RDY-13; tooling only).

Run ``python -m usn.reasontext CODE [--locale en] [--count N]``. The JSON
catalogue is a conformance fixture, not a product-stack choice. Unknown codes
produce a generic message and a warning; missing translations fall back to de.
Prototype assumptions: IDs are the source codes without namespaces; de/en use
singular only for count 1; counts are non-negative integers; an unsupported
locale falls back to de. The caller supplies only safe numeric counts, never
paths, diagnostics or song content. No maturity credit is claimed.
"""

import argparse
import json
import logging
from pathlib import Path

CATALOGUE = Path(__file__).resolve().parents[3] / "tests/conformance/i18n/catalogue.json"


class _Keep(dict):
    def __missing__(self, key):
        return "{" + key + "}"


def lookup(code, locale="de", count=None, *, catalogue=None):
    """Return a player-facing message, logging unknown codes without displaying them."""
    data = catalogue if catalogue is not None else json.loads(CATALOGUE.read_text(encoding="utf-8"))
    cats = data["catalogues"]
    reference = {entry["id"]: entry for entry in cats["de"]}
    translated = {entry["id"]: entry for entry in cats.get(locale, [])}
    if code not in reference:
        logging.getLogger(__name__).warning("Unknown message code: %s", code)
        code = "unknown"
    entry = translated.get(code, reference[code])
    if "plural" in entry:
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ValueError("plural messages require a non-negative integer count")
        template = entry["plural"]["one" if count == 1 else "other"]
        # Other named placeholders stay for the caller to fill.
        return template.format_map(_Keep(count=count))
    return entry["text"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("code")
    parser.add_argument("--locale", default="de")
    parser.add_argument("--count", type=int)
    args = parser.parse_args()
    print(lookup(args.code, args.locale, args.count))


if __name__ == "__main__":
    main()
