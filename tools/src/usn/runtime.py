# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-IF05 inference runtime contract prototype v0 (DR-EX11 tooling part).

Run `python -m usn.runtime` to check the numpy fake runtime (contract check plus an
equivalence comparison of two fake instances); `--fault NAME` runs a mutated fake that must
fail with a named finding. Exit code 1 on any finding. No ML runtime is imported and no
runtime or model is chosen here (DR-AD01, DR-AD06).

Contract. An adapter has `load(model, sha256, device="cpu", threads=1, precision="fp32")`
returning a session. `model` is the artefact as bytes; `sha256` its expected hex digest; the
adapter must verify it and raise `HashMismatch`. A requested device that is not available
must raise `DeviceUnavailable`; it is never replaced silently (SYS-19) and CPU is the
default (SYS-20). The session reports the effective `device`, `threads`, `precision` and
`output_spec` ({name: (shape, dtype name)}); `session.run({name: ndarray})` returns a
`Result` with `outputs`, `latency_s`, `memory_bytes`, and the `threads` and `device` used.

`check_contract(adapter, model)` returns a list of findings (id, message); empty means
pass. Finding ids: wrong-hash-accepted, cpu-not-default, silent-device-fallback,
thread-cap-ignored, nondeterministic-output, output-shape-changed, output-dtype-changed,
result-metrics-invalid.

`compare(a, b, tolerances)` compares two output dicts (e.g. from two adapters or a
reference). Per output it reports `max_abs` and `max_rel` error; tolerances are
`{name: (abs_tol, rel_tol)}` given by the caller, an output passes when both maxima are
within tolerance. NaN or infinity, a shape mismatch, and a missing or extra output always
fail.

Prototype assumptions (provisional, not a product-stack decision): the probe inputs are
supplied by the caller (`PROBE`, for the fake); the unavailable-device probe uses the
device name `MISSING_DEVICE`; the thread probe uses a cap of 1; relative error is
|a-b| / max(|b|, 1e-12), b being the reference; determinism means bit-identical outputs
for the same session and input; `memory_bytes` is the adapter's own estimate, not a
measurement protocol (that stays with RC-SIM runs, SP-K9).
"""

import argparse
import hashlib
import json
import sys
import time
from dataclasses import dataclass

import numpy as np

MISSING_DEVICE = "accelerator-missing"
FAKE_MODEL = b"usn-fake-runtime-model-v0"
PROBE = {"x": np.arange(4, dtype=np.float32)}
FAULTS = (
    "wrong_hash",
    "silent_fallback",
    "ignored_threads",
    "nondeterministic",
    "shape",
    "dtype",
)


class HashMismatch(Exception):
    pass


class DeviceUnavailable(Exception):
    pass


@dataclass
class Result:
    outputs: dict
    latency_s: float
    memory_bytes: int
    threads: int
    device: str


def sha256(model):
    return hashlib.sha256(model).hexdigest()


class FakeSession:
    """numpy linear model: y = W x, W derived from the model hash."""

    def __init__(self, model, device, threads, precision, fault):
        seed = int.from_bytes(hashlib.sha256(model).digest()[:8], "big")
        self.w = np.random.default_rng(seed).standard_normal((3, 4)).astype(np.float32)
        self.device, self.threads, self.precision = device, threads, precision
        self.fault = fault
        self.output_spec = {"y": ((3,), "float32")}

    def run(self, inputs):
        start = time.perf_counter()
        y = self.w @ inputs["x"]
        if self.fault == "nondeterministic":
            y = y + np.float32(np.random.random() * 1e-3)
        if self.fault == "shape":
            y = y.reshape(1, 3)
        if self.fault == "dtype":
            y = y.astype(np.float64)
        threads = 8 if self.fault == "ignored_threads" else self.threads
        return Result(
            {"y": y}, time.perf_counter() - start, self.w.nbytes + y.nbytes, threads, self.device
        )


class FakeAdapter:
    def __init__(self, fault=None):
        self.fault = fault

    def load(self, model, sha256, device="cpu", threads=1, precision="fp32"):
        if self.fault != "wrong_hash" and globals()["sha256"](model) != sha256:
            raise HashMismatch(sha256)
        if device != "cpu" and self.fault != "silent_fallback":
            raise DeviceUnavailable(device)
        return FakeSession(model, "cpu", threads, precision, self.fault)


def finding(fid, message):
    return {"id": fid, "message": message}


def check_contract(adapter, model, probe=None):
    probe = PROBE if probe is None else probe
    digest = sha256(model)
    findings = []
    try:
        adapter.load(model, "0" * 64)
        findings.append(finding("wrong-hash-accepted", "model loaded with a wrong hash"))
    except HashMismatch:
        pass
    session = adapter.load(model, digest)
    if session.device != "cpu":
        findings.append(finding("cpu-not-default", f"default device is {session.device}"))
    try:
        fallback = adapter.load(model, digest, device=MISSING_DEVICE)
        findings.append(
            finding(
                "silent-device-fallback",
                f"missing device {MISSING_DEVICE} loaded on {fallback.device}",
            )
        )
    except DeviceUnavailable:
        pass
    capped = adapter.load(model, digest, threads=1)
    first = capped.run(probe)
    second = capped.run(probe)
    if capped.threads > 1 or first.threads > 1:
        findings.append(
            finding("thread-cap-ignored", f"cap 1, session {capped.threads}, run {first.threads}")
        )
    for name, (shape, dtype) in capped.output_spec.items():
        out = first.outputs.get(name)
        if out is None or tuple(out.shape) != tuple(shape):
            findings.append(finding("output-shape-changed", f"{name} differs from spec {shape}"))
        if out is None or out.dtype.name != dtype:
            findings.append(finding("output-dtype-changed", f"{name} differs from spec {dtype}"))
    if first.outputs.keys() != second.outputs.keys() or any(
        not np.array_equal(first.outputs[k], second.outputs[k]) for k in first.outputs
    ):
        findings.append(finding("nondeterministic-output", "repeated run differs"))
    if not (np.isfinite(first.latency_s) and first.latency_s >= 0 and first.memory_bytes > 0):
        findings.append(finding("result-metrics-invalid", "latency or memory not reported"))
    return findings


def compare(a, b, tolerances):
    """Compare output dicts a against reference b; tolerances {name: (abs_tol, rel_tol)}."""
    report = {}
    for name in sorted(set(a) | set(b)):
        if name not in a or name not in b:
            report[name] = {"ok": False, "reason": "missing output"}
            continue
        x, y = np.asarray(a[name]), np.asarray(b[name])
        if x.shape != y.shape:
            report[name] = {"ok": False, "reason": f"shape {x.shape} != {y.shape}"}
            continue
        x, y = x.astype(np.float64), y.astype(np.float64)
        if not (np.isfinite(x).all() and np.isfinite(y).all()):
            report[name] = {"ok": False, "reason": "non-finite value"}
            continue
        err = np.abs(x - y)
        max_abs = float(err.max(initial=0.0))
        max_rel = float((err / np.maximum(np.abs(y), 1e-12)).max(initial=0.0))
        if name not in tolerances:
            report[name] = {"ok": False, "reason": "no tolerance given"}
            continue
        abs_tol, rel_tol = tolerances[name]
        report[name] = {
            "ok": max_abs <= abs_tol and max_rel <= rel_tol,
            "max_abs": max_abs,
            "max_rel": max_rel,
            "reason": None,
        }
    return {"ok": all(v["ok"] for v in report.values()), "outputs": report}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fault", choices=FAULTS)
    args = parser.parse_args()
    adapter = FakeAdapter(args.fault)
    findings = check_contract(adapter, FAKE_MODEL)
    digest = sha256(FAKE_MODEL)
    outs = [FakeAdapter().load(FAKE_MODEL, digest).run(PROBE).outputs]
    outs.append(adapter.load(FAKE_MODEL, digest).run(PROBE).outputs)
    equivalence = compare(outs[1], outs[0], {"y": (1e-6, 1e-5)})
    report = {"ok": not findings and equivalence["ok"], "findings": findings}
    report["equivalence"] = equivalence
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
