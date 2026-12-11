"""Sum token usage from Claude Code subagent transcripts.

Each transcript is a JSONL file; assistant messages carry a `usage` block.
A message can be written more than once (streaming), so messages are counted
once per message id.

Usage:  python -m pipeline.usage TRANSCRIPT.jsonl [TRANSCRIPT.jsonl ...]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

FIELDS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")


def transcript_usage(path: Path) -> dict:
    seen: dict[str, dict] = {}
    model = None
    for line in path.read_text().splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        msg = row.get("message") or {}
        usage = msg.get("usage")
        if row.get("type") != "assistant" or not usage:
            continue
        model = msg.get("model") or model
        seen[msg.get("id") or row.get("uuid")] = usage
    total = {f: sum(u.get(f) or 0 for u in seen.values()) for f in FIELDS}
    total["requests"] = len(seen)
    total["model"] = model
    return total


def main(argv: list[str]) -> None:
    grand = {f: 0 for f in FIELDS}
    for arg in argv:
        u = transcript_usage(Path(arg))
        for f in FIELDS:
            grand[f] += u[f]
        print(json.dumps({"file": Path(arg).name, **u}))
    print(json.dumps({"total": grand}))


if __name__ == "__main__":
    main(sys.argv[1:])
