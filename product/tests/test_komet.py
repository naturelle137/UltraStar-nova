# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Komet theme and neon focus list (ADR-0029, UID-L1..L3, UID-F2; ML-C22).

Headless Godot probe (tests/komet_probe.gd) plus source checks. Needs the same Godot binary and
built extension as test_headless.py. Run: uv run --project tools --locked python -I -m pytest product/tests
"""

import json
import re
import subprocess

from test_headless import PROJECT, built, godot, start, send  # noqa: F401  (built = fixture)

import pytest

UI = PROJECT / "ui"
PROBE = PROJECT.parent / "tests" / "komet_probe.gd"


@pytest.fixture(scope="module")
def probe():
    r = subprocess.run(
        [godot(), "--headless", "--path", str(PROJECT), "--script", str(PROBE)],
        capture_output=True, text=True, timeout=120,
    )
    line = next((x for x in r.stdout.splitlines() if x.startswith("PROBE ")), None)
    assert line, r.stdout + r.stderr
    return json.loads(line[6:])


def test_colours_equal_uid_l1(probe):
    assert probe["colors"] == {"bg": "070f14", "accent": "27e0da"}


def test_glow_levels_selectable_and_full_by_default(probe):
    assert probe["glow"] == {"full": 0, "reduced": 1, "default": 0}


def test_labels_fit_both_resolutions_and_locales(probe):
    assert {(f["locale"], f["res"]) for f in probe["fit"]} == {
        (l, r) for l in ("de", "en") for r in ("1280x800", "1920x1080")
    }
    assert all(f["ok"] for f in probe["fit"]), probe["fit"]


def test_focused_entry_has_outline_glow_and_spark():
    src = (UI / "focus_list.gd").read_text(encoding="utf-8")
    komet = (UI / "komet.gd").read_text(encoding="utf-8")
    # the focused entry is a neon box with outer glow; others and the reduced level keep outline and fill
    assert "Komet.box(" in src and "glow if w > 0.5 else Komet.Glow.REDUCED" in src
    assert "1.5 + 2.0 * w" in src  # thicker outline stroke on focus
    assert "Komet.spark(" in src
    assert "k % 2" in komet  # four-point spark: 8 vertices alternating radii
    # only the glow is gated by the level: the outline and fill of the box are always drawn
    gated = komet.split("static func box(")[1].split("on.draw_style_box")[0]
    assert "if glow == Glow.FULL" in gated and "b.shadow_size" in gated.split("if glow == Glow.FULL")[1]
    assert "b.border_color = color" in gated and "b.bg_color = fill" in gated


def test_menu_and_settings_use_focus_list_without_literals():
    main = (PROJECT / "main.gd").read_text(encoding="utf-8")
    assert "FocusList.new()" in main and "Komet.build_theme()" in main
    assert not re.search(r"\bColor\(", main)  # colours come from Komet


def test_app_runs_with_komet_in_both_glow_levels(tmp_path):
    for glow in ("full", "reduced"):
        p, _ = start(tmp_path, f"--usn-glow={glow}")
        assert send(p, cmd="navigate", dir="down")["ok"]
        assert send(p, cmd="select")["ok"]
        assert send(p, cmd="state")["state"]["screen"] == "settings"
        assert send(p, cmd="quit")["ok"]
        assert p.wait(timeout=10) == 0
        assert "ERROR" not in p.stderr.read() and "SCRIPT ERROR" not in p.stderr.read()


def test_play_screen_frame_layout_and_glow():
    script = PROJECT.parent / "tests" / "playscreen_probe.gd"
    r = subprocess.run([godot(), "--headless", "--path", str(PROJECT), "--script", str(script)],
                       capture_output=True, text=True, timeout=120)
    line = next((x for x in r.stdout.splitlines() if x.startswith("PLAY_PROBE ")), None)
    assert r.returncode == 0 and line, r.stdout + r.stderr
    results = json.loads(line[len("PLAY_PROBE "):])
    assert len(results) == 8
    assert all(x["fits"] and x["pitch"] and 0 < x["fill"] < x["resolution"] for x in results)
    assert 'Color("#9DFFF9")' in (UI / "komet.gd").read_text()
    # #587: a pitch equal to the target note, in any octave, is drawn on that note's row
    line = next((x for x in r.stdout.splitlines() if x.startswith("OCTAVE_PROBE ")), None)
    assert line, r.stdout + r.stderr
    octave = json.loads(line[len("OCTAVE_PROBE "):])
    assert len(octave["hits"]) == 20
    assert all(abs(row - shown) < 0.01 for row, shown in octave["hits"]), octave["hits"]
    # near the +-6 boundary the octave is held, further off it changes
    assert [round(x, 1) for x in octave["held"]] == [5.8, 6.3, 5.8, 6.3, -4.5], octave["held"]
def test_song_rows_fit_and_show_translated_reason(probe):
    assert {(f["locale"], f["res"]) for f in probe["songs"]} == {
        (loc, res) for loc in ("de", "en") for res in ("1280x800", "1920x1080")
    }
    assert all(f["ok"] and "LIB-AUDIO-MISSING" not in f["reason"] for f in probe["songs"]), probe["songs"]
    assert all(0 < f["width"] <= f["view"] for f in probe["songs"]), probe["songs"]
    # audio-only row: the file path and a translated "not prepared" reason, no catalogue id
    assert all(".flac" in f["audio_only"] and "SONG_NOT_PREPARED" not in f["audio_only"] for f in probe["songs"]), probe["songs"]


def test_fallback_separation_is_named_and_fits_the_real_row(probe):
    for row in probe["songs"]:
        assert row["fallback_fits"] and row["fallback_font"] >= 20, row
        assert ("einfache" if row["locale"] == "de" else "simple") in row["fallback"].lower(), row


def test_screens_draw_only_through_komet():
    # Guard against a pre-Komet screen coming back through a merge or an old branch (ADR-0029):
    # every screen gets fonts and boxes from ui/komet.gd, never the engine fallback font.
    offenders = [
        str(p.relative_to(PROJECT)) for p in sorted(PROJECT.rglob("*.gd"))
        if p.name != "komet.gd" and re.search(r"ThemeDB\.fallback_font|get_theme_default_font\(", p.read_text(encoding="utf-8"))
    ]
    assert offenders == [], f"use Komet.text_font/title_font (ui/komet.gd) in {offenders}"


def test_filter_choice_and_line_fit_the_real_containers_at_both_resolutions_and_locales(probe):
    assert {(f["locale"], f["res"]) for f in probe["filter"]} == {
        (loc, res) for loc in ("de", "en") for res in ("1280x800", "1920x1080")}
    for f in probe["filter"]:
        assert f["panel_ok"] and f["in_view"] and f["line_visible"] and f["group_ok"], f
        assert f["panel_font"] >= 20 and f["line_font"] >= 18 and f["line_fits"], f
        assert f["width"] >= 1000, f  # laid out at the design width, no size override
    assert not any(f["narrow_fits"] for f in probe["filter"]), "the fit check must fail at a broken width"


def test_fsr_shaders_read_texture_only_where_the_engine_provides_it():
    # TEXTURE exists in fragment() (and macros expanded there), not in a function: such a shader
    # does not compile and the render scale falls back to a plain upscale. Headless runs compile no
    # shader, so the source is checked (usn.framecost fails a rendered run on any engine error).
    for shader in re.findall(r'"""(.*?)"""', (UI / "fsr1.gd").read_text(encoding="utf-8"), re.S):
        code = [x.split("//")[0] for x in shader.split("void fragment()")[0].splitlines() if not x.startswith("#define")]
        assert not any("TEXTURE" in x for x in code), "TEXTURE used outside fragment()"
