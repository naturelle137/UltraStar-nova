# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import json
import subprocess
import sys

import pytest

from usn.langdetect import detect


@pytest.mark.parametrize(
    ("text", "language"),
    [
        ("Ich sehe den Himmel und meine kleine Katze schläft", "de"),
        ("I see the clouds and my little cat sleeps", "en"),
        ("Nous regardons les nuages dans le ciel bleu", "unknown"),
        ("Nosotros miramos las nubes sobre el cielo azul", "unknown"),
        ("Ich sehe die Wolken and you see the sky", "unknown"),
        ("", "unknown"),
        ("Himmel", "unknown"),
        ("ich und", "unknown"),
    ],
)
def test_detection(text, language):
    result = detect(text)
    assert result["language"] == language
    assert result["source"] == "derived"
    assert text not in json.dumps(result) if text else True


@pytest.mark.parametrize("header", ["Deutsch", "German", "de", " DE "])
def test_header_normalization_and_precedence(header):
    result = detect("I see the clouds and my little cat", header)
    assert result["language"] == "de"
    assert result["source"] == "tag"
    assert result["evidence"]["en"] >= 2


def test_other_headers_and_counts():
    assert detect("", "English")["language"] == "en"
    assert detect("", " Klingon ")["language"] == " Klingon "
    assert detect("ich und du", " ") == {
        "language": "unknown",
        "source": "derived",
        "evidence": {"words": 3, "de": 3, "en": 0},
    }


def test_cli_stdin():
    proc = subprocess.run(
        [sys.executable, "-m", "usn.langdetect"],
        input="I see the clouds and my little cat sleeps",
        text=True,
        capture_output=True,
        check=True,
    )
    assert json.loads(proc.stdout)["language"] == "en"
    assert "clouds" not in proc.stdout
