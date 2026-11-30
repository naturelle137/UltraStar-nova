# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""KPI-09 i18n completeness check on product-neutral JSON (DR-IF15 tooling part).

Run ``python -m usn.i18ncheck input.json [--scope de,en]``. Exit 0 = no findings,
1 = findings (JSON report on stdout), 2 = unreadable or malformed input.

Input: ``{"catalogues": {locale: [entry, ...]}, "strings": [record, ...]}``.
An entry is ``{"id", "text"}`` or ``{"id", "plural": {category: text}}``. A record is
``{"kind", "id" | "literal", "where"}`` with kind ``user-facing``, ``log`` or
``song-content``; ``where`` is an optional free-text location.

Findings (``code``, ``locale``, ``id``, ``where``): ``missing`` (ID expected in a scope
locale but absent), ``unused`` (catalogue ID referenced by no record), ``duplicate``
(ID defined twice in one catalogue), ``empty`` (blank text or plural form),
``placeholder-mismatch`` (placeholder set differs from the reference locale),
``missing-plural-form`` (required category absent or plural/plain shape differs from
the reference), ``user-facing-literal`` (user-facing record holds a literal),
``lyrics-in-catalogue`` (song-content record routed through a catalogue ID).

Scope: only the scope's locales are judged (default ``de``). Locale ``de`` is the
reference and fallback: it supplies the expected ID set (with IDs used by records)
and must exist in the catalogues, even if out of scope. A scope locale without a
catalogue (``en`` today) is reported as ``missing`` for every expected ID.

Prototype assumptions (specs leave open): placeholders are ``{name}``; a message's
placeholder set is the union over its plural forms; required plural categories are
``one`` and ``other`` for ``de``/``en`` and ``other`` for any other locale; a
catalogue ID counts as used when any record of any kind references it; duplicates
mean a repeated ID, not equal texts under different IDs; ``log`` literals and
``song-content`` literals are allowed.
"""

import argparse
import json
import re
import sys
from pathlib import Path

REFERENCE = "de"
KINDS = {"user-facing", "log", "song-content"}
PLACEHOLDER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")


def _categories(locale):
    return {"one", "other"} if locale in {"de", "en"} else {"other"}


def _forms(entry):
    return entry["plural"] if "plural" in entry else {None: entry["text"]}


def _placeholders(entry):
    return {p for text in _forms(entry).values() for p in PLACEHOLDER.findall(text)}


def _validate(data):
    cats, strings = data.get("catalogues"), data.get("strings")
    if not isinstance(cats, dict) or not isinstance(strings, list) or REFERENCE not in cats:
        raise ValueError(f"need catalogues (incl. {REFERENCE}) and strings")
    for locale, entries in cats.items():
        if not isinstance(entries, list):
            raise ValueError(f"catalogue {locale} must be a list")
        for entry in entries:
            ok = isinstance(entry, dict) and isinstance(entry.get("id"), str) and entry["id"]
            text, plural = entry.get("text"), entry.get("plural")
            ok = ok and (isinstance(text, str)) != (isinstance(plural, dict))
            if ok and plural is not None:
                ok = all(isinstance(v, str) for v in plural.values())
            if not ok:
                raise ValueError(f"malformed entry in {locale}: {entry!r}")
    for rec in strings:
        has_id, has_lit = isinstance(rec.get("id"), str), isinstance(rec.get("literal"), str)
        if rec.get("kind") not in KINDS or has_id == has_lit:
            raise ValueError(f"malformed record: {rec!r}")


def check(data, scope=(REFERENCE,)):
    """Return the list of findings for the scope's locales."""
    _validate(data)
    cats, strings = data["catalogues"], data["strings"]
    findings = []

    def add(code, locale, ident, where=""):
        findings.append({"code": code, "locale": locale, "id": ident, "where": where})

    for rec in strings:
        where = rec.get("where", "")
        if rec["kind"] == "user-facing" and "literal" in rec:
            add("user-facing-literal", None, rec["literal"], where)
        if rec["kind"] == "song-content" and "id" in rec:
            add("lyrics-in-catalogue", None, rec["id"], where)
    used = {r["id"] for r in strings if "id" in r}
    ref = {e["id"]: e for e in cats[REFERENCE]}
    expected = set(ref) | {r["id"] for r in strings if "id" in r and r["kind"] != "song-content"}
    for locale in scope:
        seen = {}
        for entry in cats.get(locale, []):
            if entry["id"] in seen:
                add("duplicate", locale, entry["id"])
            seen.setdefault(entry["id"], entry)
            if any(not text.strip() for text in _forms(entry).values()):
                add("empty", locale, entry["id"])
            if entry["id"] not in used:
                add("unused", locale, entry["id"])
        for ident in sorted(expected):
            entry, base = seen.get(ident), ref.get(ident)
            if entry is None:
                add("missing", locale, ident)
                continue
            if base is None or locale == REFERENCE:
                continue
            if _placeholders(entry) != _placeholders(base):
                add("placeholder-mismatch", locale, ident)
            if "plural" in base and (
                "plural" not in entry or not _categories(locale) <= set(entry["plural"])
            ):
                add("missing-plural-form", locale, ident)
        for entry in seen.values():
            if "plural" in entry and not _categories(locale) <= set(entry["plural"]):
                add("missing-plural-form", locale, entry["id"])
    return list({json.dumps(f, sort_keys=True): f for f in findings}.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--scope", default=REFERENCE, help="comma-separated locales, e.g. de,en")
    args = parser.parse_args()
    scope = [s for s in args.scope.split(",") if s]
    try:
        if not scope:
            raise ValueError("empty scope")
        findings = check(json.loads(args.path.read_text(encoding="utf-8")), scope)
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        print(f"i18ncheck: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"scope": scope, "findings": findings}, indent=2, ensure_ascii=False))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
