<!-- SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors -->
<!-- SPDX-License-Identifier: EUPL-1.2 -->
# Song-model conformance cases

Each case contains a synthetic model, expected overall validity and invariant IDs, and a target. Expected results follow schema-v0 and its invariant descriptions, not reference output. `all` denotes a model accepting every invariant and required field. Required-field targets are paths with array index 0. Messages and invariant order are ignored.

Run `python -m usn.modelconf run --impl "python -m usn.modelconf reference"` in the tools environment. An implementation receives one model as JSON on stdin and returns `{"valid": true, "invariants": []}` on stdout. Invariants are evaluated independently when possible even on schema-invalid models; unavailable checks are omitted. This protocol is a prototype assumption, not a product requirement.

An out-of-order pair necessarily also overlaps; the order case therefore expects both IDs. A zero duration violates both the schema and INV-DURATION. These are unavoidable overlaps in the written rules. The suite does not use real titles, lyrics, audio or corpus content.
