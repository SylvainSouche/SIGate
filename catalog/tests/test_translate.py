"""Tests for catalog/translate.py - the pure parts (no Ollama needed)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import translate as t  # noqa: E402

MODELS = [
    ("33a3a4ab0f4e", "hf.co/tencent/Hy-MT2-1.8B-GGUF:Q4_K_M", 1),
    ("3c4f22130d40", "hf.co/Qwen/Qwen3-4B-GGUF:Q4_K_M", 2),
    ("78dd51f81845", "hy-mt2-1.8b:latest", 1),
]


def test_host_becomes_a_url():
    assert t.base_url(None) == "http://localhost:11434"
    assert t.base_url("pampam") == "http://pampam:11434"
    assert t.base_url("192.168.1.10:8080") == "http://192.168.1.10:8080"
    assert t.base_url("https://h.test/") == "https://h.test"


def test_a_model_is_found_by_id_name_or_part_of_the_name():
    assert t.resolve_model(MODELS, "3c4f2213")[1].endswith("Qwen3-4B-GGUF:Q4_K_M")
    assert t.resolve_model(MODELS, "hy-mt2-1.8b")[0] == "78dd51f81845"
    assert t.resolve_model(MODELS, "qwen")[0] == "3c4f22130d40"
    with pytest.raises(SystemExit):
        t.resolve_model(MODELS, "mt2")  # two models match
    with pytest.raises(SystemExit):
        t.resolve_model(MODELS, "nothing")


def test_blocks_rebuild_the_text_and_keep_code_and_blank_lines():
    text = "# Title\n\nFirst line\nsecond line\n\n```\ncode here\n```\n\n42\n"
    blocks = t.split_blocks(text)
    assert "\n".join(b for b, _t in blocks) == text
    translatable = [b for b, tr in blocks if tr]
    assert translatable == [
        "# Title",
        "First line\nsecond line",
    ]  # code and "42" are not


def test_each_list_item_is_its_own_paragraph():
    blocks = [
        b
        for b, tr in t.split_blocks("- one item\n- two items\n  continued\nplain\n")
        if tr
    ]
    assert blocks == ["- one item", "- two items\n  continued\nplain"]


def test_markers_stay_out_of_the_translated_text():
    assert t.split_prefix("## Heading text") == ("## ", "Heading text")
    assert t.split_prefix("- an item") == ("- ", "an item")
    assert t.split_prefix("1. step") == ("1. ", "step")
    assert t.split_prefix("plain") == ("", "plain")


def test_glossary_hits_use_the_whole_word_and_longest_first(tmp_path):
    f = tmp_path / "g.tsv"
    f.write_text(
        "en\tfr\nAspect\tOrientation\nSlope\tPente\nHillshade\tOmbrage\nMask\tmask\n",
        encoding="utf8",
    )
    entries = t.load_glossary(f)["fr"]
    hits = t.glossary_hits(
        "Slope and aspect are computed; the hillshades differ.", entries
    )
    # neutral form: first letter in lower case, wherever the word stood in the text
    assert ("aspect", "orientation") in hits and ("slope", "pente") in hits
    assert ("hillshade", "ombrage") in hits  # a plural 's' is allowed
    german = t.glossary_hits(
        "The slope", {"slope": ("Slope", "Neigung")}, lower_first=False
    )
    assert german == [("slope", "Neigung")]  # German nouns keep their capital
    assert (
        t.glossary_hits("A masked area", entries) == []
    )  # "mask" kept as is, and not a whole word


def test_prompts_carry_domain_and_terms():
    mt = t.build_prompt(
        "Slope.", "English", "French", "mt", "GIS", [("Slope", "Pente")]
    )
    assert (
        "Slope translates to Pente" in mt
        and "Domain: GIS." in mt
        and "[Source Text]\nSlope." in mt
    )
    llm = t.build_prompt(
        "Slope.", "English", "French", "llm", "GIS", [("Slope", "Pente")]
    )
    assert "Slope = Pente" in llm and "field of GIS" in llm


def test_kind_is_guessed_from_the_name():
    assert t.guess_kind("hy-mt2-1.8b:latest") == "mt"
    assert t.guess_kind("hf.co/Qwen/Qwen3-4B-GGUF:Q4_K_M") == "llm"


def test_checks_flag_a_foreign_script_and_changed_numbers():
    assert t.check("Use 5 m", "Utilisez 5 m", "French") == []
    assert "characters of a foreign script" in t.check("a", "neu采样", "German")
    assert "the numbers differ" in t.check("1 and 2", "1", "French")
    assert "empty answer" in t.check("a", " ", "French")
