#!/usr/bin/env python3
"""
i18n_opencode.py - run the batches of i18n.py through the `opencode` CLI,
on whichever of its models you name (the free ones included).

    python3 catalog/i18n.py export --out /tmp/i18n --batch 20 --limit 40
    python3 catalog/i18n_opencode.py /tmp/i18n --model opencode/deepseek-v4.1-flash-free
    python3 catalog/i18n.py import /tmp/i18n --model deepseek-v4.1-flash-free

`opencode models` lists the names. The batch text (public layer metadata,
no personal data) is sent to that model's provider. The tokens the CLI reports
are summed per batch and in total. Safe to restart: batches that already have
an .out.jsonl are skipped.

# @impl 0f87-6aef-3dc1-de08
"""

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

DEFAULT_CLI = str(Path.home() / ".opencode" / "bin" / "opencode")
TAIL = (
    "\n\nAnswer now with the JSON lines only: one object per layer, in the order "
    "above, no Markdown, no code fence, no comments, and do not use any tool."
)


def run_batch(cli, model, text):
    """Return (reply text, tokens dict) for one batch."""
    proc = subprocess.run(
        [cli, "run", "-m", model, "--format", "json", text + TAIL],
        capture_output=True,
        text=True,
        cwd="/tmp",  # nothing of the project is in reach of the agent
        timeout=1800,
    )
    reply, tokens = [], {"input": 0, "output": 0, "reasoning": 0}
    for line in proc.stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        part = event.get("part", {})
        if event.get("type") == "text":
            reply.append(part.get("text", ""))
        elif event.get("type") == "step_finish":
            for k in tokens:
                tokens[k] += (part.get("tokens") or {}).get(k, 0) or 0
    return "".join(reply), tokens


def json_lines(reply):
    """The objects found in a reply, tolerating fences and stray prose."""
    reply = re.sub(r"```[a-z]*", "", reply)
    out = []
    for line in reply.splitlines():
        line = line.strip().rstrip(",")
        if line.startswith("{") and line.endswith("}"):
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("dir", help="folder written by i18n.py export")
    ap.add_argument(
        "--model", required=True, help="e.g. opencode/deepseek-v4.1-flash-free"
    )
    ap.add_argument("--cli", default=DEFAULT_CLI)
    ap.add_argument("--limit", type=int, default=0, help="stop after N batches")
    args = ap.parse_args()

    folder = Path(args.dir)
    batches = sorted(folder.glob("batch_*.in.md"))
    total = {"input": 0, "output": 0, "reasoning": 0}
    done = 0
    t0 = time.time()
    for path in batches:
        out_path = path.with_name(path.name.replace(".in.md", ".out.jsonl"))
        if out_path.exists():
            continue
        if args.limit and done >= args.limit:
            break
        t = time.time()
        try:
            reply, tokens = run_batch(
                args.cli, args.model, path.read_text(encoding="utf8")
            )
        except (OSError, subprocess.TimeoutExpired) as e:
            print(f"{path.name}: failed ({e})")
            continue
        records = json_lines(reply)
        out_path.write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records),
            encoding="utf8",
        )
        for k in total:
            total[k] += tokens[k]
        done += 1
        print(
            f"{path.name}: {len(records)} records, tokens in {tokens['input']} "
            f"out {tokens['output']} reasoning {tokens['reasoning']}, {time.time() - t:.0f}s"
        )
    print(f"\n{done} batches in {time.time() - t0:.0f}s, tokens {total}")


if __name__ == "__main__":
    sys.exit(main())
