#!/usr/bin/env python3
"""
i18n_ollama.py - run the five-language batches of i18n.py on a LOCAL model
served by Ollama (http://localhost:11434), one layer text per request.

    ollama pull hf.co/mradermacher/EuroLLM-9B-Instruct-2512-GGUF:Q4_K_M
    python3 catalog/i18n.py export --out /tmp/i18n --batch 30 --limit 30
    python3 catalog/i18n_ollama.py /tmp/i18n --model hf.co/mradermacher/EuroLLM-9B-Instruct-2512-GGUF:Q4_K_M
    python3 catalog/i18n.py import /tmp/i18n --model EuroLLM-9B-Instruct-2512-Q4_K_M

Prints, per request and in total, the tokens Ollama counted and the time, so
the cost of a full run can be extrapolated. Safe to stop and restart: texts
already written to the batch's .out.jsonl are skipped.

# @impl 0f87-6aef-3dc1-de08
"""

import argparse
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import i18n  # noqa: E402

_PART = {
    "type": "object",
    "properties": {"title": {"type": "string"}, "description": {"type": "string"}},
    "required": ["title", "description"],
}
SCHEMA = {
    "type": "object",
    "properties": {lang: _PART for lang in i18n.LANGS},
    "required": list(i18n.LANGS),
}


def system_prompt():
    text = i18n.INSTRUCTIONS.format(n=0, count=1, out_name="", max_words=i18n.MAX_WORDS)
    rules = text[text.index("## Rules") : text.index("## Layers")]
    return (
        "You write the title and a short description of one geospatial map layer "
        "in English (en), French (fr), German (de), Spanish (es) and Italian (it). "
        "Answer with one JSON object with the keys en, fr, de, es, it, each holding "
        '"title" and "description".\n\n' + rules
    )


def user_prompt(rec):
    lines = [f"publisher language: {i18n.SOURCE_LANG.get(rec['country'], 'unknown')}"]
    for key in ("service", "group", "title", "abstract", "keywords"):
        if rec.get(key):
            lines.append(
                f"{'context ' + key if key in ('service', 'group') else key}: {rec[key]}"
            )
    return "\n".join(lines)


LANG_NAME = {
    "en": "English",
    "fr": "French",
    "de": "German",
    "es": "Spanish",
    "it": "Italian",
}
SENTENCE_END = re.compile(r"(?<=[.!?;])\s+")
SOURCE_WORDS = 30  # a translated description must stay under i18n.MAX_WORDS


def short_source(abstract, title):
    """The part of the abstract to translate as the description: its first
    sentence, cut at a comma when longer than SOURCE_WORDS words. Empty when
    the abstract only repeats the title."""
    abstract = (abstract or "").strip()
    if not abstract or abstract.lower() == (title or "").strip().lower():
        return ""
    sentence = SENTENCE_END.split(abstract)[0]
    words = sentence.split()
    if len(words) > SOURCE_WORDS:
        head = " ".join(words[:SOURCE_WORDS])
        cut = max(head.rfind(", "), head.rfind(" ("), head.rfind(" - "))
        sentence = head[:cut] if cut > len(head) // 2 else head
    return sentence.strip(" ,;")


def background_of(rec):
    """What the model must know to pick the right sense of a technical word."""
    lines = [
        "Domain: geographic information. The text describes a map layer of an online map or data service."
    ]
    for label, key in (
        ("Service", "service"),
        ("Group of layers", "group"),
        ("Layer title", "title"),
        ("Keywords", "keywords"),
    ):
        if rec.get(key):
            lines.append(f"{label}: {rec[key]}")
    return "\n".join(lines)


def translate_prompt(text, lang, background=""):
    """Hy-MT2's own prompt: with background information when there is some."""
    if background:
        return (
            f"[Background Information]\n{background}\n\n"
            f"Please translate the following text into {LANG_NAME[lang]}, taking the "
            "provided background information into consideration. Only output the "
            f"translated result, without any additional explanation.\n\n[Source Text]\n{text}"
        )
    return (
        f"Translate the following text into {LANG_NAME[lang]}. Note that you should "
        f"only output the translated result, without additional explanation:\n\n{text}"
    )


def chat(host, model, messages, options, fmt=None, no_think=False):
    body = {"model": model, "stream": False, "options": options, "messages": messages}
    if fmt:
        body["format"] = fmt
    if no_think:
        body["think"] = False
    req = urllib.request.Request(
        host.rstrip("/") + "/api/chat",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=600) as resp:
        return json.load(resp)


def generate_raw(host, model, prompt, options):
    """The /api/generate endpoint in raw mode: the prompt is sent exactly as
    given, with no chat template applied. Used to start a Qwen3 answer after
    an empty reasoning block, the one way that always switches thinking off."""
    body = {
        "model": model,
        "stream": False,
        "raw": True,
        "prompt": prompt,
        "options": options,
    }
    req = urllib.request.Request(
        host.rstrip("/") + "/api/generate",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=600) as resp:
        data = json.load(resp)
    # same shape as chat(), so callers read one format
    return {
        "message": {"content": data.get("response", "")},
        "eval_count": data.get("eval_count", 0),
        "prompt_eval_count": data.get("prompt_eval_count", 0),
        "eval_duration": data.get("eval_duration", 0),
    }


def chatml_no_think(user_text):
    """A Qwen3 (ChatML) prompt whose answer starts after an empty think block."""
    return (
        f"<|im_start|>user\n{user_text}<|im_end|>\n"
        "<|im_start|>assistant\n<think>\n\n</think>\n\n"
    )


# Settings the Hy-MT2 model card recommends for its 1.8B and 7B models.
MT_OPTIONS = {"temperature": 0.7, "top_p": 0.6, "top_k": 20, "repeat_penalty": 1.05}


def translate_record(host, model, rec, num_ctx):
    """Translation-model mode: title and first sentence of the abstract, each
    translated into the five languages by a model that only translates."""
    out, pin, pout = {}, 0, 0
    description = short_source(rec.get("abstract"), rec.get("title"))
    options = dict(MT_OPTIONS, num_ctx=num_ctx)
    background = background_of(rec)
    for lang in i18n.LANGS:
        part = {}
        for key, text in (
            ("title", rec.get("title", "")),
            ("description", description),
        ):
            if not text:
                part[key] = ""
                continue
            data = chat(
                host,
                model,
                [{"role": "user", "content": translate_prompt(text, lang, background)}],
                options,
            )
            part[key] = (data["message"]["content"] or "").strip()
            pin += data.get("prompt_eval_count", 0)
            pout += data.get("eval_count", 0)
        out[lang] = part
    return out, pin, pout


def ask(host, model, rec, num_ctx, no_think=False):
    body = {
        "model": model,
        "stream": False,
        "format": SCHEMA,
        "options": {"temperature": 0, "num_ctx": num_ctx},
        "messages": [
            {"role": "system", "content": system_prompt()},
            {"role": "user", "content": user_prompt(rec)},
        ],
    }
    if no_think:
        body["think"] = False  # reasoning models (Qwen3, ...) answer directly
    req = urllib.request.Request(
        host.rstrip("/") + "/api/chat",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=600) as resp:
        data = json.load(resp)
    out = json.loads(data["message"]["content"])
    return out, data.get("prompt_eval_count", 0), data.get("eval_count", 0)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("dir", help="folder written by i18n.py export")
    ap.add_argument("--model", required=True)
    ap.add_argument("--host", default="http://localhost:11434")
    ap.add_argument("--limit", type=int, default=0, help="stop after N texts")
    ap.add_argument("--num-ctx", type=int, default=4096)
    ap.add_argument(
        "--mode",
        choices=("describe", "translate"),
        default="describe",
        help="describe: an instruction model writes the descriptions; "
        "translate: a translation model (Hy-MT2, ...) translates the title and the first sentence",
    )
    ap.add_argument(
        "--no-think",
        action="store_true",
        help="switch off reasoning (Qwen3 and similar)",
    )
    args = ap.parse_args()

    folder = Path(args.dir)
    sources = json.loads((folder / "sources.json").read_text(encoding="utf8"))
    out_path = folder / "local.out.jsonl"
    done = set()
    if out_path.exists():
        for line in out_path.read_text(encoding="utf8").splitlines():
            if line.strip():
                done.add(json.loads(line)["id"])
    todo = [r for k, r in sources.items() if k not in done]
    if args.limit:
        todo = todo[: args.limit]
    tin = tout = 0
    t0 = time.time()
    with out_path.open("a", encoding="utf8") as f:
        for n, rec in enumerate(todo, 1):
            t = time.time()
            try:
                if args.mode == "translate":
                    result, pin, pout = translate_record(
                        args.host, args.model, rec, args.num_ctx
                    )
                else:
                    result, pin, pout = ask(
                        args.host, args.model, rec, args.num_ctx, args.no_think
                    )
            except (OSError, ValueError, KeyError) as e:
                print(f"{n}/{len(todo)} {rec['id']}: failed ({e})")
                continue
            result["id"] = rec["id"]
            f.write(json.dumps(result, ensure_ascii=False) + "\n")
            f.flush()
            tin += pin
            tout += pout
            print(
                f"{n}/{len(todo)} {rec['id']}  in {pin} out {pout} tokens, {time.time() - t:.1f}s"
            )
    n = max(len(todo), 1)
    print(
        f"\n{len(todo)} texts in {time.time() - t0:.0f}s: {tin} tokens in, {tout} out "
        f"(per text: {tin // n} in, {tout // n} out, {(time.time() - t0) / n:.1f}s)"
    )


if __name__ == "__main__":
    sys.exit(main())
