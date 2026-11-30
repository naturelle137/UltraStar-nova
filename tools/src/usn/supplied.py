# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""usn.supplied: preparation fallbacks SP-F2 (user-supplied instrumental) and SP-F3 (original mix
at reduced level) as real new attempts (RDY-13, RDY-25, RDY-28, KPI-G20..G22 tooling part).

Run ``python -m usn.supplied`` for a self-check (needs USN_WORK_DIR; synthetic audio is generated
there). Tooling only: no maturity credit, no product-stack choice (DR-AD01), no corpus, no measured
run, no new dependency, no media in the repo; generated files only under USN_WORK_DIR.

Layering, existing modules reused unchanged: two alternative accompaniment stages on the
``usn.stages`` contract (cache, validation, stamps) take the slot and id ``vocalcut`` of the
separation stage, so the downstream stages of ``usn.pipeline`` run as usual; ``Prep`` extends
``usn.prepverdict.Prep`` (queue ``usn.prepqueue``, states and offers ``usn.readiness``, verdict
``usn.verdict``, record ``usn.autoplay``). Pipeline identity is not changed, so no stored result is
invalidated (RDY-23).

Stages: ``SuppliedInstrumental`` (origin ``supplied``) uses the user file as accompaniment after
``check_instrumental``; ``OriginalMix`` (origin ``original-mix``) uses the song mix at an explicit
gain, which has no default. Every stage stamp carries ``origin`` and a ``method`` that is never a
separation method, so a supplied or original-mix result is never reported as separated. The cache
key (``usn.stages.run``) covers the song content, the stage version (one per origin) and the
parameters: origin, SHA-256 of the supplied file and gain.

Reason codes (``SuppliedError.reason``): ``input_missing`` (offer needs an input that was not
supplied), ``unreadable`` (supplied file is not a non-empty 16-bit PCM WAV), ``song_unreadable``,
``rate_mismatch``, ``channel_mismatch``, ``duration_mismatch``, ``input_changed`` (file content
differs from what was supplied), ``gain_missing``, ``gain_invalid``. A rejected input starts no
attempt and changes no state. If a stage meets a reason at run time, the attempt ends failed
INCOMPLETE (RDY-36) and ``Runner.reasons[song]`` names the code. An offer that the state does not
carry raises ``usn.readiness.TransitionError`` (RDY-13, RDY-25).

Flow (RDY-25): ``Prep.supply_instrumental(song, path)`` only checks and remembers the file; it
changes no readiness state, attempt or offer. ``Prep.start(song, offer, gain=None)`` starts a new
on-demand attempt only for a song in fallback-offered whose offers contain the offer and whose
required input (supplied file for ``SUPPLY_INSTRUMENTAL``, valid ``gain`` for ``REDUCED_MIX``) is
present. ``Prep.drain()`` then runs it. ``Prep.record`` sets ``manual_intervention`` (KPI-G21,
ADR-0017) for a supplied instrumental and leaves it false for the reduced original mix.

Prototype assumptions (the specs leave these open; none is a decision, no ADR):
- S-1 Match tolerances: sample rate and channel count equal the song's; duration differs by at most
  one analysis hop (``usn.prepverdict.HOP_S``, as V-1 there). Only 16-bit PCM WAV is read.
- S-2 Gain is a finite number in (0, 1]; 1 is the unreduced mix. The accompaniment is the mix times
  the gain; contour input (``vocals.wav``) is the unreduced mix, nothing is separated.
- S-3 For a supplied instrumental, ``vocals.wav`` (contour input) is the mix minus the instrumental,
  clipped; valid only if the instrumental is the same mastering as the mix. The accompaniment is
  the supplied file bytes unchanged.
- S-4 The supplied file path is part of the stage parameters, hence of the cache key, next to its
  content hash. The remembered, not yet used input lives in memory only; a restart forgets it.
- S-5 The choice persists in the song's sidecar (``accompaniment``) so a restart repeats the same
  attempt and the record keeps the origin; ``Prep.submit`` of the song clears it. ``manual_
  intervention`` follows the sidecar, also if the supplied attempt later fails.
- S-6 Only fallback-offered offers a new attempt (as in ``usn.prepqueue`` retry); failed does not.
"""

import hashlib
import json
import resource
import sys
import tempfile
import time
import wave
from dataclasses import replace
from pathlib import Path

import numpy as np

from usn import audio, prepverdict, stages, vocalcut
from usn import readiness as rdy
from usn.paths import PathError, fail_json, resolve

VERSION = "usn.supplied/0-prototype"
SUPPLIED, ORIGINAL_MIX = "supplied", "original-mix"
OFFER_ORIGIN = {"SUPPLY_INSTRUMENTAL": SUPPLIED, "REDUCED_MIX": ORIGINAL_MIX}
REASONS = (
    "input_missing",
    "unreadable",
    "song_unreadable",
    "rate_mismatch",
    "channel_mismatch",
    "duration_mismatch",
    "input_changed",
    "gain_missing",
    "gain_invalid",
)


class SuppliedError(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read(path: Path, reason: str):
    """16-bit PCM WAV -> (channels x frames float64, rate); anything else raises ``reason``."""
    try:
        with wave.open(str(path), "rb") as w:
            nch, width, rate, n = (
                w.getnchannels(),
                w.getsampwidth(),
                w.getframerate(),
                w.getnframes(),
            )
            raw = w.readframes(n)
    except (wave.Error, EOFError, OSError) as e:
        raise SuppliedError(reason) from e
    if width != 2 or n == 0 or nch == 0 or len(raw) != n * nch * 2:
        raise SuppliedError(reason)
    return np.frombuffer(raw, dtype="<i2").reshape(n, nch).T.astype(np.float64) / 32768.0, rate


def _pair(song: Path, instrumental: Path):
    """Song and instrumental samples after the S-1 checks; raises ``SuppliedError``."""
    inst, irate = _read(instrumental, "unreadable")
    mix, rate = _read(song, "song_unreadable")
    if irate != rate:
        raise SuppliedError("rate_mismatch")
    if inst.shape[0] != mix.shape[0]:
        raise SuppliedError("channel_mismatch")
    if abs(inst.shape[1] - mix.shape[1]) / rate > prepverdict.HOP_S:
        raise SuppliedError("duration_mismatch")
    return mix, inst, rate


def check_instrumental(song: Path, instrumental: Path) -> None:
    """Raise ``SuppliedError`` with a reason code unless the file fits the song (S-1)."""
    _pair(song, instrumental)


def check_gain(gain) -> float:
    if gain is None:
        raise SuppliedError("gain_missing")
    ok = isinstance(gain, (int, float)) and not isinstance(gain, bool)
    if not ok or not 0 < gain <= 1:  # NaN fails the comparison too
        raise SuppliedError("gain_invalid")
    return float(gain)


class _Alt:
    """Accompaniment stage in the separation slot; subclasses return (accompaniment, vocals,
    rate, frames, stamp extras)."""

    id = "vocalcut"
    origin = ""

    @property
    def version(self):
        return f"{VERSION}/{self.origin}"

    def run(self, inputs: stages.Inputs) -> stages.Result:
        inputs.cancel.check()
        wall, cpu = time.perf_counter(), time.process_time()
        acc, vocals, rate, frames, extra = self._make(inputs)
        inputs.cancel.check()
        wall, cpu = time.perf_counter() - wall, time.process_time() - cpu
        seconds = frames / rate
        return stages.Result(
            {"accompaniment.wav": acc, "vocals.wav": vocals},
            [{"start": 0, "end": seconds, "confidence": 0}],
            {
                "peak_rss": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                "cpu_time": cpu,
                "wall_time": wall,
                "rtf": wall / seconds,
            },
            {
                "stage_id": self.id,
                "method": self.method,
                "model_version": self.version,
                "params_hash": stages.parameters_hash(inputs),
                "origin": self.origin,
                **extra,
            },
        )


class SuppliedInstrumental(_Alt):
    origin, method = SUPPLIED, "supplied_instrumental"

    def _make(self, inputs):
        path = Path(inputs.params["path"])
        try:
            data = path.read_bytes()
        except OSError as e:
            raise SuppliedError("unreadable") from e
        if _sha(data) != inputs.params["sha256"]:
            raise SuppliedError("input_changed")
        mix, inst, rate = _pair(inputs.audio, path)
        n = mix.shape[1]  # lengths differ by at most one hop (S-1)
        inst = np.pad(inst[:, :n], ((0, 0), (0, max(0, n - inst.shape[1]))))
        vocals = np.clip(mix - inst, -1.0, 1.0)  # S-3
        return data, vocalcut.wav_bytes(vocals, rate), rate, mix.shape[1], {"sha256": _sha(data)}


class OriginalMix(_Alt):
    origin, method = ORIGINAL_MIX, "original_mix_gain"

    def _make(self, inputs):
        gain = check_gain(inputs.params.get("gain"))
        mix, rate = _read(inputs.audio, "song_unreadable")
        acc = vocalcut.wav_bytes(mix * gain, rate)  # S-2
        return acc, vocalcut.wav_bytes(mix, rate), rate, mix.shape[1], {"gain": gain}


ALT = {SUPPLIED: SuppliedInstrumental, ORIGINAL_MIX: OriginalMix}


class Runner(prepverdict.Runner):
    """``prepverdict.Runner`` that swaps the separation stage when the sidecar names an origin."""

    reasons: dict = {}

    def run(self, song, progress):
        self._song = song
        return super().run(song, progress)

    def _stage(self, st, inputs):
        acc = self.sidecar(self._song).get("accompaniment")
        if st.id == "vocalcut" and acc:
            st, inputs = ALT[acc["origin"]](), replace(inputs, params=acc)
        try:
            return super()._stage(st, inputs)
        except SuppliedError as e:
            self.reasons = {**self.reasons, self._song: e.reason}
            raise rdy.StageFault("INCOMPLETE", ()) from e


class Prep(prepverdict.Prep):
    """Preparation queue with real stages plus the SP-F2/SP-F3 fallback attempts."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        old = self.runner
        self.runner = Runner(old.chain, old.inputs_dir, variant=old.variant, theta=old.theta)
        self.runner.queue, self.queue.orch.stages = self.queue, self.runner
        self.pending = {}  # song -> remembered supplied file (S-4)

    def _audio(self, song) -> Path:
        return Path(self.queue.orch.songs[song]["audio"])

    def supply_instrumental(self, song: str, path: Path) -> None:
        """Check and remember the file; no state, attempt or offer changes (RDY-25)."""
        path = Path(path).resolve()
        check_instrumental(self._audio(song), path)
        self.pending[song] = {
            "origin": SUPPLIED,
            "path": str(path),
            "sha256": _sha(path.read_bytes()),
        }

    def start(self, song: str, offer: str, *, gain=None):
        """New on-demand attempt for an offered fallback with its input present (RDY-25)."""
        view = self.queue.view(song)
        if view.state != rdy.FALLBACK or offer not in view.offers or offer not in OFFER_ORIGIN:
            raise rdy.TransitionError(f"offer {offer} not available in {view.state}")
        if offer == "REDUCED_MIX":
            choice = {"origin": ORIGINAL_MIX, "gain": check_gain(gain)}
        elif song in self.pending:
            choice = self.pending[song]
        else:
            raise SuppliedError("input_missing")
        side = self.inputs_dir / f"{song}.json"
        data = {**json.loads(side.read_text(encoding="utf-8")), "accompaniment": choice}
        tmp = side.with_name(side.name + ".tmp")
        tmp.write_text(json.dumps(data))
        tmp.replace(side)
        self.pending.pop(song, None)
        rec = self.queue.orch.songs[song]
        return self.queue.enqueue(song, rec["audio"], rec["duration_s"], on_demand=True)

    def submit(self, song, *args, **kwargs):
        self.pending.pop(song, None)
        return super().submit(song, *args, **kwargs)  # rewrites the sidecar: choice cleared (S-5)

    def record(self, song: str, *, tl_variant: str, stratum: str) -> dict:
        rec = super().record(song, tl_variant=tl_variant, stratum=stratum)
        acc = self.runner.sidecar(song).get("accompaniment")
        rec["manual_intervention"] = bool(acc and acc["origin"] == SUPPLIED)
        return rec


def main() -> int:
    try:
        work = resolve("USN_WORK_DIR")
        work.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=work) as directory:
            d = Path(directory)
            tone = [[0.1 * ((i // 20) % 2) for i in range(48000)]] * 2
            audio.write_wav(d / "song.wav", [tone[0], [-v for v in tone[1]]], 48000)
            variants = {
                "ok": ([tone[0], tone[0]], 48000),
                "rate_mismatch": ([tone[0], tone[0]], 44100),
                "channel_mismatch": ([tone[0]], 48000),
                "duration_mismatch": ([tone[0][:24000]] * 2, 48000),
            }
            seen = {}
            for name, (chans, rate) in variants.items():
                audio.write_wav(d / f"{name}.wav", chans, rate)
                try:
                    check_instrumental(d / "song.wav", d / f"{name}.wav")
                    seen[name] = "ok"
                except SuppliedError as e:
                    seen[name] = e.reason
            (d / "bad.wav").write_bytes(b"not a wav")
            try:
                check_instrumental(d / "song.wav", d / "bad.wav")
            except SuppliedError as e:
                seen["unreadable"] = e.reason
            expect = {k: k for k in seen} | {"ok": "ok"}
            assert seen == expect, seen
            for stage, params in (
                (
                    SuppliedInstrumental(),
                    {"path": str(d / "ok.wav"), "sha256": _sha((d / "ok.wav").read_bytes())},
                ),
                (OriginalMix(), {"gain": 0.5}),
            ):
                stages.check_contract(
                    stage, stages.Inputs(d / "song.wav", {}, params, 0, {}, stages.CancelToken())
                )
        print(f"usn.supplied self-check: ok ({', '.join(sorted(seen))})")
    except PathError as e:
        return fail_json(e)
    except (SuppliedError, OSError, AssertionError) as e:
        print(json.dumps({"ok": False, "error": repr(e)}))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
