#!/usr/bin/env python3
"""
translate.py - translate a text file with a model served by Ollama, on this
machine or on another one. Standard library only.

    translate.py [-local | -host HOST] -list
    translate.py [-local | -host HOST] -lang french|german|italian|spanish|OTHER
                 -from FILE_IN -to FILE_OUT -model ID [options]

    -local            Ollama on this machine (the default)
    -host HOST        Ollama on another machine: a name or an address, with an
                      optional port (pampam, 192.168.1.10, pampam:11434)
    -list             list the models: id and name
    -lang LANGUAGE    the target language: french, german, italian, spanish, or
                      any other language name or code ("portuguese", "pt")
    -from FILE        the text to translate (plain text or Markdown)
    -to FILE          where the translation is written
    -model ID         a model id (as shown by -list), its name, or a part of it

    -source LANGUAGE  the language of the file (default: english)
    -kind auto|mt|llm how to prompt: mt for a translation model (Hy-MT2),
                      llm for an instruction model; auto decides from the name
    -domain TEXT      the field the text belongs to; it is given to the model as
                      background, because technical words depend on it
                      (default: geographic information systems and cartography)
    -glossary FILE    a tab-separated glossary (columns named by language code,
                      en fr de es it ...); entries found in a paragraph are
                      given to the model as terms to use

Paragraphs are separated by blank lines. Code blocks, blank lines and lines
without letters are copied unchanged; a Markdown heading marker, list marker or
quote marker stays where it is. Warnings go to the error output: text in a
foreign script, numbers that differ from the original.

The tool does not need the rest of SIGate; it can be copied alone.
"""

import argparse
import csv
import json
import re
import sys
import time
import urllib.error
import urllib.request

LANGUAGE_NAMES = {
    "fr": "French",
    "french": "French",
    "de": "German",
    "german": "German",
    "it": "Italian",
    "italian": "Italian",
    "es": "Spanish",
    "spanish": "Spanish",
    "en": "English",
    "english": "English",
}
LANGUAGE_CODES = {
    "French": "fr",
    "German": "de",
    "Italian": "it",
    "Spanish": "es",
    "English": "en",
}
DEFAULT_DOMAIN = "geographic information systems and cartography"
# Settings the Hy-MT2 model card recommends
MT_OPTIONS = {"temperature": 0.7, "top_p": 0.6, "top_k": 20, "repeat_penalty": 1.05}
LLM_OPTIONS = {"temperature": 0}
_MARKER = re.compile(r"^\s*(#{1,6}\s|[-*+]\s|\d+[.)]\s|>)")
_PREFIX = re.compile(r"^(\s*(?:#{1,6}\s+|[-*+]\s+|\d+[.)]\s+|>\s*)*)(.*)$", re.S)
_FOREIGN_SCRIPT = re.compile(r"[぀-ヿ㐀-鿿가-힯Ѐ-ӿ؀-ۿ]")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


# --------------------------------------------------------------- connection


def base_url(host):
    if not host:
        return "http://localhost:11434"
    if "://" in host:
        return host.rstrip("/")
    return f"http://{host if ':' in host else host + ':11434'}"


def call(url, path, body=None, timeout=600):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        url + path,
        data=data,
        headers={"Content-Type": "application/json"} if data else {},
    )
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.load(response)


def list_models(url):
    """[(id, name, size in bytes)], sorted by name."""
    models = call(url, "/api/tags", timeout=20)["models"]
    return sorted(
        ((m["digest"][:12], m["name"], m.get("size", 0)) for m in models),
        key=lambda m: m[1],
    )


def resolve_model(models, wanted):
    """The model whose id, name, or part of the name matches `wanted`."""
    by_id = [m for m in models if m[0].startswith(wanted)]
    exact = [m for m in models if m[1] == wanted or m[1].split(":")[0] == wanted]
    partial = [m for m in models if wanted.lower() in m[1].lower()]
    for found in (exact, by_id, partial):
        if len(found) == 1:
            return found[0]
        if len(found) > 1:
            raise SystemExit(
                f"'{wanted}' matches several models: " + ", ".join(m[1] for m in found)
            )
    raise SystemExit(f"no model matches '{wanted}'; try -list")


# ------------------------------------------------------------------ text


def split_blocks(text):
    """(block, translatable) pairs that rebuild the text when joined: blank
    lines, code blocks and lines without letters are kept as they are."""
    blocks, current, in_code = [], [], False

    def flush():
        if current:
            blocks.append(("\n".join(current), True))
            current.clear()

    for line in text.split("\n"):
        if line.strip().startswith("```"):
            flush()
            in_code = not in_code
            blocks.append((line, False))
        elif in_code:
            blocks.append((line, False))
        elif not line.strip():
            flush()
            blocks.append((line, False))
        elif _MARKER.match(line):
            flush()  # a heading, list item or quote line is its own paragraph
            current.append(line)
        else:
            current.append(line)
    flush()
    return [(b, t and bool(re.search(r"[^\W\d_]", b))) for b, t in blocks]


def split_prefix(block):
    """Keeps a heading, list or quote marker out of the translated text."""
    match = _PREFIX.match(block)
    return match.group(1), match.group(2)


def load_glossary(path):
    """{language code: {english term lower: term}} from a tab-separated file."""
    glossary = {}
    with open(path, encoding="utf8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            source = (row.get("en") or "").strip()
            if not source:
                continue
            for code, value in row.items():
                if code and len(code) <= 3 and code != "en" and (value or "").strip():
                    glossary.setdefault(code, {}).setdefault(
                        source.lower(), (source, value.strip())
                    )
    return glossary


def _decap(word):
    """Lower-case the first letter of a plain word; leave acronyms and mixed
    case (DEM, GeoTIFF) alone."""
    if word[:1].isupper() and not any(c.isupper() for c in word[1:]):
        return word[0].lower() + word[1:]
    return word


def glossary_hits(block, entries, limit=12, lower_first=True):
    """Entries whose English term appears in the block, longest first. The
    pairs are given to the model in a neutral form (first letter lower case),
    so that a capital in the glossary, where it started a heading, does not
    leak into a sentence. German nouns keep their capital (lower_first=False)."""
    found = []
    for key, (term, value) in sorted(entries.items(), key=lambda kv: -len(kv[0])):
        if len(key) < 3 or value.lower() == term.lower():
            continue
        if re.search(r"(?<!\w)" + re.escape(key) + r"s?(?!\w)", block, re.I):
            found.append((_decap(term), _decap(value) if lower_first else value))
        if len(found) >= limit:
            break
    return found


# ---------------------------------------------------------------- prompts


def guess_kind(name):
    low = name.lower()
    return (
        "mt"
        if any(k in low for k in ("mt2", "hy-mt", "translate", "opus-mt", "madlad"))
        else "llm"
    )


def build_prompt(text, source, target, kind, domain, hits):
    background = f"Domain: {domain}."
    if kind == "mt":
        lines = []
        if hits:
            lines.append("Reference the following translations:")
            lines += [f"{a} translates to {b}" for a, b in hits]
            lines.append("")
        lines.append(f"[Background Information]\n{background}\n")
        lines.append(
            f"Please translate the following text into {target}, taking the provided "
            "background information into consideration. Only output the translated result, "
            "without any additional explanation.\n"
        )
        lines.append(f"[Source Text]\n{text}")
        return "\n".join(lines)
    lines = [
        f"Translate the text below from {source} into {target}.",
        f"It belongs to the field of {domain}. Use the standard technical terminology of "
        "that field in the target language, choosing the sense that fits it. Keep proper "
        "names, codes, numbers, URLs and Markdown formatting unchanged. Output only the "
        "translation.",
    ]
    if hits:
        lines += ["", "Use these term translations:"] + [
            f"- {a} = {b}" for a, b in hits
        ]
    lines += ["", "Text:", text]
    return "\n".join(lines)


def ask(url, model, prompt, kind, raw_chatml):
    options = dict(MT_OPTIONS if kind == "mt" else LLM_OPTIONS, num_ctx=4096)
    if raw_chatml:
        # Qwen3: start the answer after an empty reasoning block
        body = {
            "model": model,
            "stream": False,
            "raw": True,
            "options": dict(options, stop=["<|im_end|>"]),
            "prompt": f"<|im_start|>user\n{prompt}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n",
        }
        answer = call(url, "/api/generate", body)["response"]
    else:
        body = {
            "model": model,
            "stream": False,
            "options": options,
            "messages": [{"role": "user", "content": prompt}],
        }
        answer = call(url, "/api/chat", body)["message"]["content"]
    answer = re.sub(r"<think>.*?</think>", "", answer or "", flags=re.S)
    return answer.rsplit("</think>", 1)[-1].strip()


def check(original, translated, target):
    """Warnings about a translation, as a list of strings."""
    warnings = []
    if target not in (
        "Japanese",
        "Chinese",
        "Korean",
        "Russian",
        "Arabic",
    ) and _FOREIGN_SCRIPT.search(translated):
        warnings.append("characters of a foreign script")
    if sorted(_NUMBER.findall(original)) != sorted(_NUMBER.findall(translated)):
        # a number may be written differently (1,000 / 1.000); flag only a changed count
        if len(_NUMBER.findall(original)) != len(_NUMBER.findall(translated)):
            warnings.append("the numbers differ")
    if not translated.strip():
        warnings.append("empty answer")
    return warnings


# ------------------------------------------------------------------ main


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="translate.py",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    where = ap.add_mutually_exclusive_group()
    where.add_argument("-local", "--local", action="store_true")
    where.add_argument("-host", "--host")
    ap.add_argument("-list", "--list", action="store_true")
    ap.add_argument("-lang", "--lang")
    ap.add_argument("-from", "--from", dest="source_file")
    ap.add_argument("-to", "--to", dest="target_file")
    ap.add_argument("-model", "--model")
    ap.add_argument("-source", "--source", default="english")
    ap.add_argument("-kind", "--kind", choices=("auto", "mt", "llm"), default="auto")
    ap.add_argument("-domain", "--domain", default=DEFAULT_DOMAIN)
    ap.add_argument("-glossary", "--glossary")
    args = ap.parse_args(argv)

    url = base_url(None if args.local else args.host)
    try:
        models = list_models(url)
    except (urllib.error.URLError, OSError) as e:
        raise SystemExit(f"cannot reach Ollama at {url}: {e}")

    if args.list:
        print(f"{'id':<14}{'name':<52}size")
        for model_id, name, size in models:
            print(f"{model_id:<14}{name:<52}{size / 1e9:.1f} GB")
        return 0

    missing = [
        o
        for o, v in (
            ("-lang", args.lang),
            ("-from", args.source_file),
            ("-to", args.target_file),
            ("-model", args.model),
        )
        if not v
    ]
    if missing:
        ap.error("missing: " + ", ".join(missing))
    target = LANGUAGE_NAMES.get(args.lang.lower(), args.lang)
    source = LANGUAGE_NAMES.get(args.source.lower(), args.source)
    _model_id, model, _size = resolve_model(models, args.model)
    kind = guess_kind(model) if args.kind == "auto" else args.kind
    raw_chatml = kind == "llm" and "qwen3" in model.lower()

    glossary = {}
    if args.glossary:
        if source != "English":
            print(
                "note: the glossary is keyed by English terms; ignored for another source language",
                file=sys.stderr,
            )
        else:
            glossary = load_glossary(args.glossary).get(
                LANGUAGE_CODES.get(target, args.lang.lower()), {}
            )

    with open(args.source_file, encoding="utf8") as f:
        blocks = split_blocks(f.read())
    todo = sum(1 for _b, t in blocks if t)
    print(
        f"{model} on {url}: {todo} paragraph(s) to translate into {target} ({kind})",
        file=sys.stderr,
    )

    out, done, started = [], 0, time.time()
    try:
        for block, translatable in blocks:
            if not translatable:
                out.append(block)
                continue
            prefix, text = split_prefix(block)
            hits = (
                glossary_hits(text, glossary, lower_first=target != "German")
                if glossary
                else []
            )
            translated = ""
            for attempt in range(3):
                try:
                    translated = ask(
                        url,
                        model,
                        build_prompt(text, source, target, kind, args.domain, hits),
                        kind,
                        raw_chatml,
                    )
                    break
                except (urllib.error.URLError, OSError, ValueError) as e:
                    print(f"  retry {attempt + 1}: {e}", file=sys.stderr)
                    time.sleep(3)
            done += 1
            for warning in check(text, translated, target):
                print(f"  warning, paragraph {done}: {warning}", file=sys.stderr)
            out.append(prefix + (translated or text))
            eta = (time.time() - started) / done * (todo - done)
            print(
                f"  {done}/{todo}  about {eta / 60:.1f} min left",
                file=sys.stderr,
                flush=True,
            )
    finally:
        # what is done is kept, even if the run is interrupted
        with open(args.target_file, "w", encoding="utf8") as f:
            f.write(
                "\n".join(out) + ("\n" if out and not out[-1].endswith("\n") else "")
            )
    print(f"wrote {args.target_file}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
