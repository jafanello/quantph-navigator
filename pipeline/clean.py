"""Empty the working folder before a new daily run.

Removes only the folders and logs that the pipeline itself writes under WORK
(downloaded text, references, classifier output, listings, author blocks kept by
the affiliation backfill), so that a run never
mixes in files from an earlier day. Nothing outside WORK is touched.

Usage:  python -m pipeline.clean
"""

from __future__ import annotations

import shutil
from pathlib import Path

from .arxiv import WORK

FOLDERS = ("input", "refs", "model_out", "listing", "coverage", "records", "site_check", "authors")


def clean(work: Path) -> list[str]:
    removed = []
    for name in FOLDERS:
        if (work / name).is_dir():
            shutil.rmtree(work / name)
            removed.append(name)
    for log in list(work.glob("fetch_*.log")) + [work / "fetch_report.jsonl"]:
        if log.is_file():
            log.unlink()
            removed.append(log.name)
    return removed


if __name__ == "__main__":
    print("removed:", ", ".join(clean(WORK)) or "nothing")
