# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Screenshot tour of the product UI (UID-S1..S6): writes a small demo library of invented songs
(own titles, syllables and sine-tone audio, no corpus content), runs the real main scene in a
window through tour_probe.gd and saves one PNG per screen.

Usage: uv run --project tools python product/tests/tour.py OUTDIR [--res 1920x1080] [--render-scale 100]
       [--glow full|reduced] [--locale de|en]
Needs a display (on a headless host: xvfb-run -s "-screen 0 3840x2160x24" ...). Not part of check.sh.
"""

import argparse
import math
import struct
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent / "godot"
sys.path.insert(0, str(HERE))
from test_headless import godot  # noqa: E402

SONGS = [  # invented artist and title pairs
    ("Mira Falk", "Aus Licht"), ("Nordlicht Kollektiv", "Polarstern"), ("Jules Arden", "Glass Harbour"),
    ("Die Wellenreiter", "Sommer auf Zeit"), ("Kaya Sol", "Neon Rain"), ("Tom Brandt", "Kilometer Null"),
    ("Luna Vale", "Paper Comets"), ("Orbit 9", "Satellit"), ("Hanna Reh", "Wolkenweit"),
    ("The Quiet Static", "Afterglow"), ("Ben Okafor", "Golden Hour"), ("Sternstaub", "Bis zum Morgen"),
]
SYLLABLES = ["la", "lu", "na", "mi", "so", "ra", "ko", "ti", "pa", "nu"]
WORDS = ["Licht ", "und ", "die ", "Stadt ", "fliegt ", "an ", "uns ", "vor", "bei ", "Hal", "lo ", "Welt "]
BPM = 300.0  # classic beats: 60 / (4 * BPM) s each
GAP_MS = 2000
SECONDS = 48
RATE = 22050
MIC_LEAD = 6


def notes(index: int) -> list[tuple[int, int, int, str, bool]]:
    """(start beat, length, pitch, syllable, line break before) for one song."""
    out = []
    beat = 0
    pitch = 4 + index % 5
    k = 0
    while beat * 60 / (4 * BPM) < SECONDS - 6:
        for n in range(6):
            length = [3, 2, 4, 6, 2, 8][(n + k) % 6]
            pitch += [0, 2, -1, 3, -2, -3, 1][(n * 3 + k) % 7]
            pitch = max(-2, min(14, pitch))
            word = WORDS[(k * 6 + n) % len(WORDS)] if index == 0 else SYLLABLES[(n + k + index) % len(SYLLABLES)] + (" " if n % 2 else "")
            out.append((beat, length, pitch, word, n == 0 and k > 0))
            beat += length + 1
        beat += 6
        k += 1
    return out


def write_wav(path: Path, samples: list[float]) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, s)) * 32000)) for s in samples))


def write_song(root: Path, index: int) -> list[float]:
    artist, title = SONGS[index]
    d = root / f"{index:02d} {artist} - {title}"
    d.mkdir(parents=True)
    lines = [f"#TITLE:{title}", f"#ARTIST:{artist}", "#AUDIO:song.wav", f"#COVER:art{index}.png",
             f"#BPM:{BPM:g}", f"#GAP:{GAP_MS}"]
    tones = []
    for start, length, pitch, syl, brk in notes(index):
        if brk:
            lines.append(f"- {start - 3}")
        kind = "*" if (start // 7) % 9 == 4 else ":"
        lines.append(f"{kind} {start} {length} {pitch} {syl}")
        tones.append((GAP_MS / 1000 + start * 60 / (4 * BPM), length * 60 / (4 * BPM), pitch))
    lines.append("E")
    (d / "song.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    samples = [0.0] * (SECONDS * RATE)
    for t0, dur, pitch in tones:  # the sung melody one octave below the notes' C4 row
        f = 261.63 * 2 ** ((pitch - 12) / 12)
        a, b = int(t0 * RATE), min(len(samples), int((t0 + dur) * RATE))
        for i in range(a, b):
            env = min(1.0, (i - a) / 400, (b - i) / 400)
            samples[i] += 0.35 * env * math.sin(2 * math.pi * f * (i - a) / RATE)
    for i in range(len(samples)):  # a soft pad so the song is not silent between notes
        samples[i] += 0.04 * math.sin(2 * math.pi * 110 * i / RATE)
    write_wav(d / "song.wav", samples)
    return samples


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--render-scale", default="100")
    ap.add_argument("--glow", default="full")
    ap.add_argument("--locale", default="de")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    w, h = a.res.split("x")
    with tempfile.TemporaryDirectory(prefix="usn-tour-") as tmp:
        root = Path(tmp) / "songs"
        voice = [write_song(root, i) for i in range(len(SONGS))][0]
        # the microphone sings the first song, MIC_LEAD s late so the start screen stays silent;
        # the latency flag takes the lead back out of the pitch times
        mic = Path(tmp) / "mic.wav"
        write_wav(mic, [0.0] * (MIC_LEAD * RATE) + voice)
        cfg = Path(tmp) / "cfg"
        cfg.mkdir()
        args = [godot(), "--path", str(PROJECT), "--resolution", f"{w}x{h}", "--script", str(HERE / "tour_probe.gd"), "--",
                "--usn-audio=null", f"--usn-config-dir={cfg}", f"--usn-data-dir={Path(tmp) / 'data'}",
                f"--usn-mic={mic}", f"--usn-mic-latency-ms={MIC_LEAD * 1000}", f"--usn-glow={a.glow}", f"--usn-render-scale={a.render_scale}",
                f"--usn-tour-folder={root}", f"--usn-tour-out={a.out.resolve()}", f"--usn-tour-locale={a.locale}"]
        # a replayed microphone file is heard at once and leaves the start screen: shoot it without one
        start = [x for x in args if not x.startswith("--usn-mic")] + ["--usn-tour-only-start"]
        for run in (start, args):
            r = subprocess.run(run, capture_output=True, text=True, timeout=300)
            print(r.stdout[-4000:])
            if r.returncode != 0 or "SCRIPT ERROR" in r.stderr:
                print(r.stderr[-6000:], file=sys.stderr)
                return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
