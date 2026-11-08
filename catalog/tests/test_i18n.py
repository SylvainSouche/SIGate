"""Checks applied to model-written translations before they are kept."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import i18n  # noqa: E402

SRC = {
    "id": "x",
    "title": "Pente",
    "abstract": "Pente en degrés, résolution 5 m, Alpes.",
    "keywords": "pente",
    "group": "",
    "service": "",
}


def rec(**over):
    base = {
        lang: {"title": "t", "description": "Slope in degrees, 5 m resolution."}
        for lang in i18n.LANGS
    }
    base["id"] = "x"
    base.update(over)
    return base


def test_a_faithful_record_is_accepted():
    assert i18n.check(rec(), SRC) == []


def test_a_number_that_is_not_in_the_source_is_rejected():
    bad = rec(en={"title": "t", "description": "Slope in degrees, 10 m resolution."})
    assert any("number 10" in p for p in i18n.check(bad, SRC))


def test_a_missing_language_or_a_long_description_is_rejected():
    missing = rec()
    del missing["it"]
    assert any("it: missing" in p for p in i18n.check(missing, SRC))
    long = rec(fr={"title": "t", "description": " ".join(["mot"] * 60)})
    assert any("over" in p for p in i18n.check(long, SRC))


def test_descriptions_must_be_given_in_all_languages_or_none():
    mixed = rec(de={"title": "t", "description": ""})
    assert any("some languages only" in p for p in i18n.check(mixed, SRC))


def test_texts_that_differ_only_in_markup_share_a_hash():
    assert i18n.sha("a", i18n.clean("<b>x</b>  y"), "") == i18n.sha("a", "x y", "")
