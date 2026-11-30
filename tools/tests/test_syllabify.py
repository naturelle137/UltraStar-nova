# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import random

import pytest

from usn import syllabify as sy


# Self-written word lists (no song lyrics); "-" marks the expected syllable borders.
def _words(text):
    return text.split()


DE = _words(
    "Haus Baum Mut-ter Va-ter Ap-fel Zu-cker Fens-ter Schu-le Kat-ze Gar-ten Bla-sen "
    "Ho-se Spie-gel Ta-fel Zei-tung Ge-burts-tag Klei-der-schrank Mär-chen Fa-mi-lie "
    "The-a-ter A-po-the-ke Ti-ger Fei-er Kü-che Brü-cke Bäu-me Eu-le Tür Win-ter Som-mer "
    "Ka-nin-chen Re-gen-bo-gen Ba-na-ne Son-ne Fisch Frei-heit Nacht Mor-gen Schmet-ter-ling"
)
EN = _words(
    "love be-gin ta-ble make mak-ing jumped wait-ed tim-ber but-ter hap-py rain-bow "
    "pic-ture na-tion mu-sic mon-key flow-er beau-ti-ful fam-i-ly run-ning ba-by mo-ment "
    "sim-ple let-ter dog sun-shine to-ge-ther ba-na-na win-ter pock-et ra-di-o ap-ple "
    "hel-lo strength wa-ter sing-er cho-co-late"
)
WORDS = {"de": DE, "en": EN}
SAMPLE = {
    "de": "Schöne Grüße aus dem Garten, ja!",
    "en": "Don't stop believing, my friend's well-known.",
}


def accuracy(lang):
    errs = []
    for entry in WORDS[lang]:
        want = entry.split("-")
        got = sy.syllabify_word("".join(want), lang)
        if got != want:
            errs.append((entry, "-".join(got)))
    return len(WORDS[lang]) - len(errs), len(WORDS[lang]), errs


@pytest.mark.parametrize("lang", ["de", "en"])
def test_accuracy_report(lang, capsys):
    ok, n, errs = accuracy(lang)
    with capsys.disabled():
        print(f"\nsyllabify accuracy {lang}: {ok}/{n} words ({100 * ok / n:.0f} %), no threshold")
        for want, got in errs:
            print(f"  error: expected {want} got {got}")
    assert n > 30 and ok > 0


def test_token_format_and_examples():
    r = sy.syllabify_text("Apfel Haus\n\nmaking table", "en").lines
    assert r == ["Ap- fel Haus", "", "ma- king ta- ble"]
    assert sy.syllabify_text("Mutter", "de").lines == ["Mut- ter"]
    assert sy.syllabify_text("table", "en").lines == ["ta- ble"]


def test_one_syllable_and_silent_e():
    for w in ("Haus", "Fisch", "Nacht", "Tür"):
        assert sy.syllabify_word(w, "de") == [w]
    for w in ("make", "love", "jumped", "dog", "the"):
        assert sy.syllabify_word(w, "en") == [w]


def test_punctuation_apostrophe_umlaut_digit_hyphen():
    assert sy.syllabify_word("Schöne,", "de") == ["Schö", "ne,"]
    assert sy.syllabify_word("(Mütter!)", "de") == ["(Müt", "ter!)"]
    assert sy.syllabify_word("don't", "en") == ["don't"]
    assert sy.syllabify_word("friend's", "en") == ["friend's"]
    assert sy.syllabify_word("4711", "de") == ["4711"]
    assert sy.syllabify_word("2nd", "en") == ["2nd"]
    assert sy.syllabify_word("---", "en") == ["---"]
    assert sy.syllabify_word("well-known", "en") == ["well-", "known"]
    assert sy.syllabify_text("well-known", "en").lines == ["well-- known"]
    assert sy.syllabify_word("Käse", "de") == ["Kä", "se"]


def test_unsupported_language_unsplit_and_flagged():
    r = sy.syllabify_text("Mutter table\nzwei", "fr")
    assert (
        r.lines == ["Mutter table", "zwei"] and not r.split and r.flags == ["unsupported_language"]
    )
    assert sy.syllabify_word("Mutter", "xx") == ["Mutter"]
    ok = sy.syllabify_text("Mutter", "de")
    assert ok.split and ok.flags == []


def test_pipeline_token_parse_roundtrip():
    # the pipeline rule: token ending in "-" (len > 1) joins the next syllable, others end a word
    for lang, text in SAMPLE.items():
        toks = sy.syllabify_text(text, lang).lines[0].split()
        out = [t[:-1] if t.endswith("-") and len(t) > 1 else t + " " for t in toks]
        assert "".join(out).split() == text.split()


@pytest.mark.parametrize("lang", ["de", "en", "fr"])
def test_lossless_property(lang):
    rng = random.Random(7)
    alphabet = list("abcdeghiklmnoprstuwyzäöüßéAEIOUSTQqY") + list("'’-.,!?0123456789()\"")
    for _ in range(3000):
        w = "".join(rng.choice(alphabet) for _ in range(rng.randrange(1, 14)))
        syls = sy.syllabify_word(w, lang)
        assert "".join(syls) == w and all(syls)


def test_lossless_on_word_lists():
    for lang, words in WORDS.items():
        for e in words:
            w = e.replace("-", "")
            assert "".join(sy.syllabify_word(w, lang)) == w


def test_cli(tmp_path, capsys):
    f = tmp_path / "l.txt"
    f.write_text("Mutter\nHaus\n", encoding="utf-8")
    sy.main(["--lang", "de", str(f)])
    assert capsys.readouterr().out == "Mut- ter\nHaus\n"
    sy.main(["--lang", "fr", str(f)])
    cap = capsys.readouterr()
    assert cap.out == "Mutter\nHaus\n" and "unsupported_language" in cap.err
