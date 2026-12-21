# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Stage `assemble`: sung lines -> song model v0 -> classic .txt (KPI-16 re-import checked).

The sung notes go through `usn.assemble` (one syllable per note, so its pairing is 1:1); its
gap-based lines (A-2) are then replaced by the lines of `pair` and the model is verified again
before the reference writer (`usn.codec.write`) and the KPI-16 re-import (`usn.pipeline.reimport`).
"""

import copy

from usn import assemble, codec, pipeline, songmodel

from usn_prep.pair import BEAT_S

# the song languages recognition chooses from (usn_prep.asr)
LANGUAGE = {
    "de": "German", "en": "English", "es": "Spanish", "fr": "French", "it": "Italian",
    "nl": "Dutch", "pt": "Portuguese", "pl": "Polish", "sv": "Swedish", "da": "Danish",
    "no": "Norwegian", "fi": "Finnish", "ru": "Russian", "tr": "Turkish", "ja": "Japanese",
    "ko": "Korean", "zh": "Chinese",
}  # fmt: skip


class SongError(Exception):
    def __init__(self, reason: str, detail: str = ""):
        super().__init__(f"{reason}: {detail}")
        self.reason, self.detail = reason, detail


# Video containers the product decodes (`usn_library::is_video`).
VIDEO_SUFFIXES = (".mp4", ".m4v", ".mov")


def split_name(stem: str) -> tuple[str | None, str]:
    """`Artist - Title` -> (artist, title); otherwise (None, stem)."""
    if " - " in stem:
        artist, title = stem.split(" - ", 1)
        if artist.strip() and title.strip():
            return artist.strip(), title.strip()
    return None, stem.strip() or "Untitled"


def build(
    lines: list[list[dict]],
    audio_name: str,
    title: str,
    artist: str | None,
    language: str | None,
    stems: dict[str, str] | None = None,
) -> tuple[dict, bytes]:
    flat = [n for line in lines for n in line]
    if not flat:
        raise SongError("NO_NOTES", "no sung note")
    strands = {
        "schema": assemble.SCHEMA,
        "metadata": {"title": title, "artist": artist, "language": LANGUAGE.get(language or "")},
        "audio": audio_name,
        "beat_grid": {"bpm": round(15.0 / BEAT_S, 6), "gap_s": 0.0},
        "notes": [{"start_s": n["beat"] * BEAT_S, "duration_s": n["len"] * BEAT_S,
                   "pitch": n["pitch"]} for n in flat],
        "syllables": [{"start_s": n["beat"] * BEAT_S, "end_s": (n["beat"] + n["len"]) * BEAT_S,
                       "text": n["text"]} for n in flat],
    }  # fmt: skip
    res = assemble.assemble(strands)
    if res.model is None:
        raise SongError("ASSEMBLY_FAILED", res.reasons[0].code)
    model = copy.deepcopy(res.model)
    if audio_name.lower().endswith(VIDEO_SUFFIXES):
        # a video container is its own picture: #VIDEO names it, #VIDEOGAP 0 (PFS-30)
        model["media"]["video"] = audio_name
        model["timing"]["video_gap_s"] = 0
    if stems:
        model["media"]["accompaniment"] = stems["instrumental"]
        model["media"]["vocals"] = stems["vocals"]
    notes = [n for line in model["voices"][0]["lines"] for n in line["notes"]]
    if len(notes) != len(flat):
        raise SongError("ASSEMBLY_FAILED", "note count changed")
    it = iter(notes)
    model["voices"][0]["lines"] = [{"notes": [next(it) for _ in line]} for line in lines]
    if errs := songmodel.verify_model(model):
        raise SongError("MODEL_INVALID", "; ".join(errs[:3]))
    txt = codec.write(model)
    check = pipeline.reimport(model, txt)
    if not check["ok"]:
        raise SongError("REIMPORT_FAILED", str(check))
    return model, txt
