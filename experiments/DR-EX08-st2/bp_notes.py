# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX08 diagnostic: Basic Pitch note events, made monophonic (disposable, ADR-0022).

Runs in the environment of requirements-basicpitch.txt. stdin: JSON [[audio, out.json], ...].
Library defaults (onset 0.5, frame 0.3, minimum note 127.7 ms) with the frequency range of
usn.contour. The model is polyphonic: where notes overlap, the one with the higher amplitude keeps
the time and the weaker one is trimmed to its longest free remainder (>= 80 ms, else dropped).
"""

import contextlib
import hashlib
import json
import sys
from pathlib import Path

from basic_pitch import FilenameSuffix, build_icassp_2022_model_path
from basic_pitch.inference import Model, predict

HERE = Path(__file__).resolve().parent
MIN_NOTE_S = 0.08
FMIN, FMAX = 65.0, 1047.0


def monophonic(events: list[tuple[float, float, int, float]]) -> list[dict]:
    taken: list[tuple[float, float, int]] = []
    for start, end, pitch, _amp in sorted(events, key=lambda e: (-e[3], e[0], e[2])):
        free = [(start, end)]
        for a, b, _ in taken:
            free = [
                p for lo, hi in free for p in ((lo, min(hi, a)), (max(lo, b), hi)) if p[1] > p[0]
            ]
        if free:
            lo, hi = max(free, key=lambda p: p[1] - p[0])
            if hi - lo >= MIN_NOTE_S:
                taken.append((lo, hi, pitch))
    return [{"onset_s": round(a, 6), "offset_s": round(b, 6), "pitch": p}
            for a, b, p in sorted(taken)]  # fmt: skip


def main() -> None:
    path = build_icassp_2022_model_path(FilenameSuffix.onnx)
    want = (HERE / "models.sha256").read_text().split()[0]
    if hashlib.sha256(Path(path).read_bytes()).hexdigest() != want:
        raise SystemExit("model hash mismatch")
    model = Model(path)
    for audio, out in json.load(sys.stdin):
        with contextlib.redirect_stdout(sys.stderr):  # the library prints the input path
            _, _, events = predict(audio, model, minimum_frequency=FMIN, maximum_frequency=FMAX)
        notes = monophonic([(float(e[0]), float(e[1]), int(e[2]), float(e[3])) for e in events])
        tmp = Path(out + ".tmp")
        tmp.write_text(json.dumps({"events": len(events), "notes": notes}))
        tmp.rename(out)


if __name__ == "__main__":
    main()
