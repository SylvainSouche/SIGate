#!/usr/bin/env python3
"""
i18n.py - prepare, import and check the five-language layer descriptions.

The catalog keeps the layer text in the publisher's language. For the future
embeddings database every layer with enough text gets a title and a short
description in English, French, German, Spanish and Italian. The translating
is done by a model that is NOT run from this script: `export` writes batch
documents (Markdown) that any model can be given, `import` reads what the
model wrote back and keeps only what passes the checks.

    python3 catalog/i18n.py export --out DIR --batch 40 [--limit 200] [--seed 1]
    python3 catalog/i18n.py import DIR
    python3 catalog/i18n.py stats

Results go to catalog/i18n.sqlite, keyed by the hash of the source text, so
layers that share a text (very common across services) are translated once.

# @impl 0f87-6aef-3dc1-de08
"""

import argparse
import hashlib
import json
import random
import re
import sqlite3
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CATALOG = HERE / "sigate_catalog.sqlite"
I18N = HERE / "i18n.sqlite"

LANGS = ("en", "fr", "de", "es", "it")
MIN_TEXT = 80  # characters of title + abstract + keywords together
MAX_WORDS = 40  # a description is one sentence

# Language(s) the publisher writes in, a hint for the translator only.
SOURCE_LANG = {
    "France": "French",
    "Switzerland": "French, German or Italian",
    "Italy": "Italian (South Tyrol: German)",
    "Spain": "Spanish (Catalan, Basque or Galician possible)",
    "Austria": "German",
    "Germany": "German",
    "Norway": "Norwegian",
    "Iceland": "Icelandic",
    "Hungary": "Hungarian",
    "Slovakia": "Slovak",
    "Czechia": "Czech",
    "Poland": "Polish",
    "Greece": "Greek",
    "Bulgaria": "Bulgarian",
    "Slovenia": "Slovenian",
    "Netherlands": "Dutch",
    "Ecuador": "Spanish",
    "Argentina": "Spanish",
    "Peru": "Spanish",
    "Chile": "Spanish",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS source_text (
  hash TEXT PRIMARY KEY, title TEXT, abstract TEXT, keywords TEXT);
CREATE TABLE IF NOT EXISTS translation (
  hash TEXT, lang TEXT, title TEXT, description TEXT,
  method TEXT, model TEXT, imported TEXT,
  PRIMARY KEY (hash, lang));
"""

INSTRUCTIONS = """\
# Layer descriptions in five languages - batch {n}

You receive {count} geospatial map layers. For each one, write its title and a
short description in English (en), French (fr), German (de), Spanish (es) and
Italian (it).

## Output

Write the file `{out_name}`: **one JSON object per line, nothing else** (no
Markdown, no comments, no code fence). One line per layer, same `id` as below:

    {{"id": "...", "en": {{"title": "...", "description": "..."}}, "fr": {{...}}, "de": {{...}}, "es": {{...}}, "it": {{...}}}}

## Rules

1. **Restate only what the source says.** The description says what the layer
   shows, and, when the source states them, the area, the period, the scale or
   resolution and the producer. Do not add facts, numbers, dates, places or
   uses that are not in the source. No marketing language.
2. A description is **one sentence of at most {max_words} words**.
3. Use the standard technical vocabulary of geographic information (INSPIRE
   and ISO 19115 usage), the same term for the same concept in every layer.
   Examples: slope = pente = Hangneigung = pendiente = pendenza;
   cadastral parcel = parcelle cadastrale = Flurstück = parcela catastral =
   particella catastale; land cover = occupation du sol = Bodenbedeckung =
   cobertura del suelo = copertura del suolo; orthophoto = orthophotographie =
   Orthofoto = ortofotografía = ortofoto.
4. Keep proper names (places, institutions, product names), codes and
   acronyms (e.g. BD TOPO, DTM, GERK, CLC) as they are; add a translation
   only when the language has an established one.
5. The title is the translated layer title; if the source title is only a
   code or technical identifier, keep it unchanged and put the meaning in the
   description.
6. If the source does not say enough to write a description, give
   `"description": ""` for all five languages. Never guess.
7. Context lines (service, group) are only there to help you understand the
   layer; do not translate them.

## Layers
"""


def sha(title, abstract, keywords):
    key = "\x1f".join((title or "", abstract or "", keywords or ""))
    return hashlib.sha1(key.encode("utf8")).hexdigest()[:16]


def clean(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = re.sub(r"https?://\S+", "[link]", text)  # addresses are not translated
    return re.sub(r"\s+", " ", text).strip()


def open_i18n():
    con = sqlite3.connect(I18N)
    con.executescript(SCHEMA)
    return con


def candidates():
    """Distinct source texts with enough content: hash -> record."""
    con = sqlite3.connect(CATALOG)
    out = {}
    for country, svc, path, title, abstract, keywords in con.execute(
        "select country, service_title, path, title, abstract, keywords from layer_doc"
    ):
        title, abstract, keywords = clean(title), clean(abstract), clean(keywords)
        if len(title + abstract + keywords) < MIN_TEXT:
            continue
        h = sha(title, abstract, keywords)
        if h not in out:
            out[h] = {
                "id": h,
                "country": country,
                "service": clean(svc),
                "group": clean(path),
                "title": title,
                "abstract": abstract[:1500],
                "keywords": keywords[:400],
            }
    return out


def cmd_export(args):
    todo = candidates()
    done = {r[0] for r in open_i18n().execute("select distinct hash from translation")}
    todo = [v for k, v in sorted(todo.items()) if k not in done]
    rng = random.Random(args.seed)
    rng.shuffle(todo)
    if args.limit:
        todo = todo[: args.limit]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for i in range(0, len(todo), args.batch):
        chunk = todo[i : i + args.batch]
        n = i // args.batch + 1
        out_name = f"batch_{n:04d}.out.jsonl"
        lines = [
            INSTRUCTIONS.format(
                n=n, count=len(chunk), out_name=out_name, max_words=MAX_WORDS
            )
        ]
        for rec in chunk:
            lines.append(f"### id: {rec['id']}")
            lines.append(
                f"- publisher language: {SOURCE_LANG.get(rec['country'], 'unknown')}"
            )
            if rec["service"]:
                lines.append(f"- service: {rec['service']}")
            if rec["group"]:
                lines.append(f"- group: {rec['group']}")
            lines.append(f"- title: {rec['title']}")
            if rec["abstract"]:
                lines.append(f"- abstract: {rec['abstract']}")
            if rec["keywords"]:
                lines.append(f"- keywords: {rec['keywords']}")
            lines.append("")
        (out / f"batch_{n:04d}.in.md").write_text("\n".join(lines), encoding="utf8")
    sources = {r["id"]: r for r in candidates().values()}
    (out / "sources.json").write_text(
        json.dumps({r["id"]: r for r in todo}, ensure_ascii=False), encoding="utf8"
    )
    print(
        f"{len(todo)} texts to translate in {-(-len(todo) // args.batch)} batches -> {out}"
    )
    print(
        f"({len(sources)} distinct texts with enough content in all, {len(done)} done)"
    )


_BETWEEN_DIGITS = re.compile(r"(?<=\d)[.,\u00a0\u202f' /-](?=\d)")
_DIGITS = re.compile(r"\d+")


def number_forms(text):
    """Digit strings of a text in two readings: with the separators between
    digits removed (1:50,000 = 1:50.000 = 150000... a scale or a date written
    in another language) and split on every separator (28.12.2015 = 28/12/2015)."""
    joined = set(_DIGITS.findall(_BETWEEN_DIGITS.sub("", text)))
    split = set(_DIGITS.findall(text))
    return joined, split


def check(rec, src):
    """Return a list of problems with one translated record (empty = accepted)."""
    problems = []
    src_text = " ".join(
        (src["title"], src["abstract"], src["keywords"], src["group"], src["service"])
    )
    src_joined, src_split = number_forms(src_text)
    for lang in LANGS:
        part = rec.get(lang)
        if not isinstance(part, dict):
            problems.append(f"{lang}: missing")
            continue
        title = clean(part.get("title"))
        desc = clean(part.get("description"))
        if not title:
            problems.append(f"{lang}: empty title")
        if len(desc.split()) > MAX_WORDS:
            problems.append(f"{lang}: description over {MAX_WORDS} words")
        out_joined, out_split = number_forms(title + " " + desc)
        for number in sorted(out_joined):
            if number in src_joined:
                continue
            # a number written in pieces (a date) is fine if every piece is in the source
            if number in src_split:
                continue
            problems.append(f"{lang}: number {number} not in the source")
        if re.search(r"https?://|@", desc):
            problems.append(f"{lang}: link or address in description")
    empties = {not clean((rec.get(l) or {}).get("description")) for l in LANGS}
    if len(empties) > 1:
        problems.append("description given in some languages only")
    return problems


def cmd_import(args):
    folder = Path(args.dir)
    sources = json.loads((folder / "sources.json").read_text(encoding="utf8"))
    con = open_i18n()
    ok = bad = 0
    rejected = []
    for path in sorted(folder.glob("*.out.jsonl")):
        for ln, line in enumerate(path.read_text(encoding="utf8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                bad += 1
                rejected.append(f"{path.name}:{ln}: not JSON")
                continue
            src = sources.get(rec.get("id"))
            if src is None:
                bad += 1
                rejected.append(f"{path.name}:{ln}: unknown id {rec.get('id')}")
                continue
            problems = check(rec, src)
            if problems:
                bad += 1
                rejected.append(
                    f"{path.name}:{ln}: {rec['id']}: " + "; ".join(problems[:3])
                )
                continue
            con.execute(
                "INSERT OR REPLACE INTO source_text VALUES (?,?,?,?)",
                (src["id"], src["title"], src["abstract"], src["keywords"]),
            )
            for lang in LANGS:
                con.execute(
                    "INSERT OR REPLACE INTO translation VALUES (?,?,?,?,?,?,?)",
                    (
                        src["id"],
                        lang,
                        clean(rec[lang]["title"]),
                        clean(rec[lang]["description"]),
                        "machine",
                        args.model,
                        time.strftime("%Y-%m-%d"),
                    ),
                )
            ok += 1
    con.commit()
    print(f"imported {ok} records, rejected {bad}")
    for r in rejected[:30]:
        print("  rejected", r)


def cmd_stats(_):
    con = open_i18n()
    n = con.execute("select count(distinct hash) from translation").fetchone()[0]
    total = len(candidates())
    print(f"{n} of {total} texts translated")
    for model, k in con.execute(
        "select model, count(distinct hash) from translation group by 1"
    ):
        print(f"  {model}: {k}")
    empty = con.execute(
        "select count(distinct hash) from translation where lang='en' and description=''"
    ).fetchone()[0]
    print(f"  without a description (source too thin): {empty}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export")
    e.add_argument("--out", required=True)
    e.add_argument("--batch", type=int, default=40)
    e.add_argument("--limit", type=int, default=0)
    e.add_argument("--seed", type=int, default=1)
    i = sub.add_parser("import")
    i.add_argument("dir")
    i.add_argument("--model", default="unspecified")
    sub.add_parser("stats")
    args = ap.parse_args()
    {"export": cmd_export, "import": cmd_import, "stats": cmd_stats}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
