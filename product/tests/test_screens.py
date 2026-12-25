# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Every screen fits and reads in both languages (WP-M5-05, KPI-09, ML-C22, DR-IF15).

The real main scene runs in German and in English at 1280x800 and 1920x1080 (real containers, no
size override) and `screens_probe.gd` walks every screen a script can reach: start, menu, settings
topics with folder choice, USDB account and calibration, who sings, the song list in every row state
with the filter, play, pause, result (alone and as a duet) and highscores with the name entry. At each stop it reports
whether every drawn text and every label fits (not cut off by its width or height, inside the
window) and the smallest font size; the minimum is the one of the Settings probe (22 px). A fit
check is shown to fail at a broken window size. The key picker and the sing choice are
also opened over a searched, grouped and filtered list: nothing above the list may lie under them.
The numbers the screens show equal the i18n-format
reference (`usn.i18nconf`) in both languages. Synthetic songs, no corpus.

`USN_SCREENS_TABLE=PATH` writes the table of screens x languages x sizes as Markdown.
"""

import concurrent.futures
import json
import os
import re
import subprocess
from pathlib import Path

import pytest
from usn import i18nconf

from test_gameflow import make_library
from test_headless import PROJECT, built, godot  # noqa: F401  (built = fixture)

PROBE = PROJECT.parent / "tests" / "screens_probe.gd"
LOCALES = ("de", "en")
SIZES = ("1280x800", "1920x1080")
BROKEN = "640x400"
MIN_FONT = 22  # px, the minimum of the Settings probe (test_settings.py)

# The stops of the walk through the screens, in order; the Markdown table of the report lists them.
STOPS = [
    "start", "menu", "settings", "settings-general", "settings-songs", "folder-picker", "usdb-account", "storage-free-space", "settings-audio", "calibration",
    "calibration-running", "calibration-proposed", "calibration-failed-too_few", "calibration-failed-ambiguous_period",
    "calibration-failed-clock_jump", "calibration-failed-too_scattered", "calibration-failed-no-microphone", "calibration-failed-no-audio",
    "calibration-failed-out-of-range", "settings-playback", "settings-display", "players", "songs", "row-preparing", "row-queued", "row-invalid",
    "row-invalid-long", "row-auto", "row-auto-reduced", "row-auto-wordless", "sweep-row-reasons", "sweep-notices", "sweep-list-states",
    "filter-facets", "filter-values", "filter-value-on", "songs-filtered", "songs-no-match-filter", "songs-no-match-search", "play",
    "play-duet", "pause", "result", "result-duet", "players-open-mic", "result-name-entry", "result-name-typed", "party-setup", "party-next", "party-setup-resume",
    "party-standings", "party-podium",
]
# Screens no script reaches: the owner check OA-11 looks at them (docs/evidence/reports/kpi-09-en.md).


def library(root):
    """Four synthetic songs, one with a very long title and artist, all with the perfect performance as microphone."""
    base, wav = make_library(root)
    for letter in "ABC":
        song = base / letter / "song.txt"
        song.write_text(song.read_text().replace("#ARTIST:USN", "#ARTIST:USN\n#GENRE:Pop\n#YEAR:1985\n#LANGUAGE:English\n#EDITION:Synthetic Hits"))
    long = base / "Z"
    long.mkdir()
    text = (base / "A" / "song.txt").read_text()
    text = text.replace("#TITLE:Mic Song A", "#TITLE:Ambitious Synthetic Title That Keeps Going On And On Until It Cannot Fit Any Screen Width Anymore")
    text = text.replace("#ARTIST:USN", "#ARTIST:The Extraordinarily Long Named Synthetic Ensemble Of Fixture Musicians")
    (long / "song.txt").write_text(text)
    (long / "sync-song.wav").write_bytes((base / "A" / "sync-song.wav").read_bytes())
    return base, wav


def run_probe(tmp_path, lib, wav, locale, res, *extra, mic=True):
    cfg = tmp_path / f"cfg-{locale}-{res}-{'-'.join(extra) or 'walk'}"
    cmd = [godot(), "--headless", "--path", str(PROJECT), "--script", str(PROBE), "--", "--usn-audio=null", f"--usn-config-dir={cfg}",
           f"--usn-event-log={cfg}.events.jsonl", f"--usn-lib={lib}", f"--usn-locale={locale}", f"--usn-res={res}", *extra]
    if mic:
        cmd.append(f"--usn-mic={wav}")
    # Godot rotates user:// logs at startup. Parallel probes must not share that directory.
    data = cfg.with_suffix(".data")
    data.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "XDG_DATA_HOME": str(data)}
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert not re.search(r"(?m)^(?:SCRIPT )?ERROR:", r.stdout + "\n" + r.stderr), r.stdout + r.stderr
    line = next((x for x in r.stdout.splitlines() if x.startswith("SCREENS ")), None)
    assert line, r.stdout[-2000:] + r.stderr[-2000:]
    return json.loads(line[len("SCREENS "):])


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    """(locale, res) -> probe output of the walk plus the start screen, for the real sizes and the broken one."""
    tmp = tmp_path_factory.mktemp("screens")
    lib, wav = library(tmp)
    cells = [(loc, res) for loc in LOCALES for res in SIZES]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        walks = {c: pool.submit(run_probe, tmp, lib, wav, *c) for c in cells}
        starts = {c: pool.submit(run_probe, tmp, lib, wav, *c, "--usn-flow=start", mic=False) for c in cells}
        broken = pool.submit(run_probe, tmp, lib, wav, "en", BROKEN, "--usn-flow=unscaled")
        out = {}
        for c in cells:
            walk, start = walks[c].result(), starts[c].result()
            walk["stops"] = start["stops"] + walk["stops"]
            out[c] = walk
        out[("en", BROKEN)] = broken.result()
    return out


def table(runs):
    lines = ["| Screen | " + " | ".join(f"{loc} {res}" for loc in LOCALES for res in SIZES) + " |", "|---|" + "---|" * 4]
    for stop in STOPS:
        cells = []
        for loc in LOCALES:
            for res in SIZES:
                s = next(x for x in runs[(loc, res)]["stops"] if x["id"] == stop)
                cells.append(f"{'fits' if s['fits'] else 'CUT'} {s['min_font']} px")
        lines.append(f"| {stop} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def test_every_screen_fits_in_both_languages_at_both_window_sizes(runs):
    if os.environ.get("USN_SCREENS_TABLE"):
        open(os.environ["USN_SCREENS_TABLE"], "w").write(table(runs))
        json.dump({f"{k[0]} {k[1]}": v for k, v in runs.items()}, open(os.environ["USN_SCREENS_TABLE"] + ".json", "w"))
    for loc in LOCALES:
        for res in SIZES:
            stops = runs[(loc, res)]["stops"]
            assert [s["id"] for s in stops] == STOPS, (loc, res, [s["id"] for s in stops])
            for s in stops:
                assert s["locale"] == loc and s["res"] == res and s["texts"] > 0, s
                assert s["fits"], (s["id"], loc, res, s["bad"])
                assert s["min_font"] >= MIN_FONT, (s["id"], loc, res, s["min_font"])


def test_the_party_setup_with_eight_rows_keeps_the_microphone_notice_clear_of_rows_and_hint(runs):
    for loc in LOCALES:
        for res in SIZES:
            stop = next(s for s in runs[(loc, res)]["stops"] if s["id"] == "party-setup-resume")
            assert stop["notice_clear"] is True, (loc, res)


def dialog_library(root):
    """One classic and one plain song the search finds; the language filter keeps only the classic one."""
    base = root / "dialogs"
    classic = base / "Fixture Band - Aurora Tune"
    classic.mkdir(parents=True)
    (classic / "song.txt").write_text(
        "#VERSION:1.0.0\n#TITLE:Aurora Tune\n#ARTIST:Fixture Band\n#LANGUAGE:English\n#AUDIO:a.wav\n#BPM:240\n#GAP:0\n: 0 8 0 la\nE\n"
    )
    wav = make_library(root / "tone")[1]
    (classic / "a.wav").write_bytes(Path(wav).read_bytes())
    (base / "Fixture Band - Aurora Plain.wav").write_bytes(Path(wav).read_bytes())
    return base, wav


@pytest.mark.parametrize("locale", LOCALES)
@pytest.mark.parametrize("res", SIZES)
def test_the_key_picker_and_the_sing_choice_cover_nothing_of_a_searched_list(tmp_path, monkeypatch, locale, res):
    monkeypatch.setenv("USN_PREP_CMD", "false")  # a worker makes the plain file offer the choice; it never runs
    lib, wav = dialog_library(tmp_path)
    out = run_probe(tmp_path, lib, wav, locale, res, "--usn-flow=dialogs")
    stops = {s["id"]: s for s in out["stops"]}
    assert "search_box" in out["above"]["list"] and "group_label" in out["above"]["list"], out["above"]
    for stop in ("key-picker-search", "sing-choice-search"):
        s = stops[stop]
        assert s["open"] and s["fits"] and s["min_font"] >= MIN_FONT, s
        assert s["covered"] == [] and s["above"] == [], s
    assert out["above"]["closed"] == ["search_box", "group_label"], out["above"]  # the filter was lifted for the plain file


def test_the_fit_check_fails_at_a_broken_window_size(runs):
    broken = runs[("en", BROKEN)]["stops"]
    assert any(not s["fits"] for s in broken), "the 1920 px layout in 640x400 real pixels must cut something off"
    assert any(s["bad"] and all(b["text"] for b in s["bad"]) for s in broken)


def test_a_screen_is_not_the_same_in_both_languages(runs):
    for res in SIZES:
        de, en = runs[("de", res)]["stops"], runs[("en", res)]["stops"]
        same = [a["id"] for a, b in zip(de, en) if a["id"] not in ("start", "play") and a["strings"] == b["strings"]]
        assert same == [], same


def whole(loc, n):
    """The reference output of a whole number: the decimal rule without its two fraction digits."""
    value = i18nconf.reference({"op": "decimal", "locale": loc, "value": str(n)})["value"]
    return value[:-3]


def percent(loc, n):
    value = i18nconf.reference({"op": "percent", "locale": loc, "value": f"{n / 100:.2f}"})["value"]
    return value.replace(",00", "").replace(".00", "")


def test_the_formatter_of_the_screens_equals_the_i18n_format_reference(runs):
    for loc in LOCALES:
        fmt = runs[(loc, SIZES[0])]["fmt"]
        assert fmt["integer"] and fmt["percent"]
        for n, shown in fmt["integer"].items():
            assert shown == whole(loc, int(n)), (loc, n, shown)
        for n, shown in fmt["percent"].items():
            assert shown == percent(loc, int(n)), (loc, n, shown)
    assert runs[("de", SIZES[0])]["fmt"]["integer"]["1234567"] == "1.234.567"
    assert runs[("en", SIZES[0])]["fmt"]["percent"]["85"] == "85%" and runs[("de", SIZES[0])]["fmt"]["percent"]["85"] == "85 %"


def strings(run, stop):
    return next(s for s in run["stops"] if s["id"] == stop)["strings"]


def test_scores_and_percentages_on_the_screens_equal_the_reference_in_both_languages(runs):
    for loc in LOCALES:
        for res in SIZES:
            run = runs[(loc, res)]
            score = run["score"]
            shown = strings(run, "result")
            for key in ("points", "note_points", "line_bonus"):
                assert whole(loc, int(score[key])) in shown, (loc, key, shown)
            assert percent(loc, int(score["pitch_percent"])) in shown, (loc, shown)
            assert whole(loc, 10000) in shown  # grouped: the perfect performance
            live = next(x for x in strings(run, "play") if re.fullmatch(r"[^:]+: [\d.,]+", x))
            number = int(re.sub(r"\D", "", live.split(": ")[1]))
            assert live.split(": ")[1] == whole(loc, number), (loc, live)
            audio = strings(run, "settings-playback")
            assert percent(loc, 100) in audio and percent(loc, 30) in audio, (loc, audio)  # song vocals, preview volume
            native = [x for x in strings(run, "settings-display") if "(nativ" in x or "(native" in x]
            assert native and native[0].startswith(percent(loc, 100)), (loc, native)


def test_the_second_singer_s_points_are_grouped_like_the_first_one_s(runs):
    for loc in LOCALES:
        for res in SIZES:
            run = runs[(loc, res)]
            label = "Punkte: " if loc == "de" else "Score: "
            assert label + whole(loc, 2034) in strings(run, "play-duet"), (loc, strings(run, "play-duet"))
            for points in (2034, int(run["score"]["points"])):  # both lines of the duet's result card
                line = label + whole(loc, points) + " · "
                assert any(x.startswith(line) for x in strings(run, "result-duet")), (loc, line, strings(run, "result-duet"))


def test_the_screens_show_no_date_and_no_duration():
    """Dates and durations are not shown anywhere; a screen that starts to show one needs the reference formatter and a case here."""
    for path in (PROJECT).rglob("*.gd"):
        text = path.read_text(encoding="utf-8")
        if path.name == "song_facts.gd":
            continue  # the "last sung" line counts calendar days of the local clock and shows words, never a date (test_song_facts.py)
        assert not re.search(r"get_datetime|get_date_string|get_time_string|strftime|Time\.get_(unix|date|time)", text), path
