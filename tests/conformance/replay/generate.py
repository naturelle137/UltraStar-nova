# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Generate the example's synthetic WAV and reference truth in USN_WORK_DIR."""

import hashlib
import json

from usn import audio, codec, fixtures, reftrack
from usn.paths import resolve

work = resolve("USN_WORK_DIR")
work.mkdir(parents=True, exist_ok=True)
model = codec.parse(fixtures.txt_fixtures()["version-modern"][0]).model
notes = model["voices"][0]["lines"][0]["notes"][:2]
model["voices"][0]["lines"] = [{"notes": notes}]
for i, note in enumerate(notes):
    note.update(start_s=0.5 + i, duration_s=0.6, pitch=69 + i * 3)
result = fixtures.write_synth(
    work, "replay-example", model, "perfect", None, timbre="pure", vibrato_cents=0
)
wav = work / "replay-example.perfect.wav"
mono, rate = audio.read_wav(wav)
audio.write_wav(wav, [mono[0], audio.delayed(mono[0], 0.1, rate)], rate)
truth = reftrack.track(wav)
(work / "replay-example.ref.json").write_text(json.dumps(truth) + "\n")
print(hashlib.sha256(wav.read_bytes()).hexdigest())
