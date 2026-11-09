#!/usr/bin/env python3
"""
i18n_testset.py - run the 15-sentence test set (i18n_testset.json) through a
local Ollama model and write a side-by-side Markdown file to judge by eye.

    python3 catalog/i18n_testset.py --model hf.co/tencent/Hy-MT2-1.8B-GGUF:Q4_K_M --kind mt
    python3 catalog/i18n_testset.py --model qwen3:8b --kind llm --no-think

--kind mt   a translation model (Hy-MT2): its own prompt with the background
            information (domain, service, group, keywords) before the text
--kind llm  an instruction model: a prompt that gives the same context and asks
            for the standard terminology of geographic information

Prints each translation as it arrives (seconds, tokens, tokens/s, time left)
and rewrites catalog/testset_results/<model>.md after every sentence, so a run
that is still going can be read. The file has, for each sentence: the context,
the senses to respect, then the fr / it / de / es translations.

--host http://pampam:11434 runs the test on another machine's Ollama.

# @impl 0f87-6aef-3dc1-de08
"""

import argparse
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import i18n_ollama as o  # noqa: E402

HERE = Path(__file__).resolve().parent


def llm_prompt(sentence, lang, ctx):
    lines = [
        f"Translate the sentence below from English into {o.LANG_NAME[lang]}.",
        "It comes from the description of a map layer in a geographic information "
        "service. Use the standard technical terminology of geographic information "
        "systems and cartography in the target language, choosing the sense that "
        "fits this domain. Output only the translation.",
        "",
        "Context:",
    ]
    for k, v in ctx.items():
        lines.append(f"- {k}: {v}")
    lines += ["", "Sentence:", sentence]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--model", required=True)
    ap.add_argument("--kind", choices=("mt", "llm"), required=True)
    ap.add_argument(
        "--host",
        default="http://localhost:11434",
        help="Ollama address, e.g. http://pampam:11434 for the Windows box",
    )
    ap.add_argument("--no-think", action="store_true")
    ap.add_argument(
        "--chatml-no-think",
        action="store_true",
        help="Qwen3: send the prompt raw, with an empty think block already filled in",
    )
    ap.add_argument("--num-ctx", type=int, default=4096)
    args = ap.parse_args()

    test = json.loads((HERE / "i18n_testset.json").read_text(encoding="utf8"))
    options = dict(
        o.MT_OPTIONS if args.kind == "mt" else {"temperature": 0}, num_ctx=args.num_ctx
    )
    folder = HERE / "testset_results"
    folder.mkdir(exist_ok=True)
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", args.model)
    target = folder / f"{name}.md"
    total = len(test["sentences"]) * len(test["targets"])
    out = [f"# Test set results: {args.model} ({args.kind})\n"]
    tin = tout = 0
    t0 = time.time()
    done = 0

    def save(final=""):
        # the file is rewritten after every sentence: a partial run can be read
        target.write_text(
            "\n".join(out + ([final] if final else [])) + "\n", encoding="utf8"
        )

    print(f"{args.model} ({args.kind}): {total} translations -> {target}", flush=True)
    for s in test["sentences"]:
        print(f"\n[{s['id']}] {s['text']}", flush=True)
        out.append(f"## {s['id']} (level {s['level']})\n")
        out.append(f"> {s['text']}\n")
        out.append(
            "Context: " + "; ".join(f"{k}: {v}" for k, v in s["context"].items()) + "\n"
        )
        if s["terms"]:
            out.append("Senses to respect:")
            out += [f"- **{t}**: {why}" for t, why in s["terms"].items()]
            out.append("")
        out.append("| | translation |\n|---|---|")
        for lang in test["targets"]:
            if args.kind == "mt":
                prompt = o.translate_prompt(
                    s["text"],
                    lang,
                    o.background_of(
                        {
                            "service": s["context"].get("service"),
                            "group": s["context"].get("group"),
                            "keywords": s["context"].get("keywords"),
                            "title": "",
                        }
                    ),
                )
            else:
                prompt = llm_prompt(s["text"], lang, s["context"])
                if args.no_think:
                    prompt += "\n\n/no_think"  # Qwen3's own switch, in the prompt
            t = time.time()
            try:
                if args.chatml_no_think:
                    data = o.generate_raw(
                        args.host,
                        args.model,
                        o.chatml_no_think(prompt.replace("\n\n/no_think", "")),
                        dict(options, stop=["<|im_end|>"]),
                    )
                else:
                    data = o.chat(
                        args.host,
                        args.model,
                        [{"role": "user", "content": prompt}],
                        options,
                        no_think=args.no_think,
                    )
            except OSError as e:
                out.append(f"| {lang} | FAILED: {e} |")
                print(f"  {lang}: FAILED ({e})", flush=True)
                continue
            text = re.sub(
                r"<think>.*?</think>", "", data["message"]["content"] or "", flags=re.S
            )
            text = " ".join(text.split()).replace("|", "/")
            pin, pout = data.get("prompt_eval_count", 0), data.get("eval_count", 0)
            tin += pin
            tout += pout
            done += 1
            speed = (
                pout / (data["eval_duration"] / 1e9) if data.get("eval_duration") else 0
            )
            elapsed = time.time() - t0
            eta = elapsed / done * (total - done)
            out.append(f"| {lang} | {text} |")
            print(
                f"  {lang}: {text}\n      ({time.time() - t:.1f}s, {pout} tokens, {speed:.0f} tok/s)"
                f"   [{done}/{total}, about {eta / 60:.0f} min left]",
                flush=True,
            )
        out.append("")
        save()
    final = f"Total: {time.time() - t0:.0f}s, {tin} tokens in, {tout} out."
    save(final)
    print(f"\n{final}\nwrote {target}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
