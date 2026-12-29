"""Summarize decisions separately for legitimate and harmful requests."""

import csv
import sys
from collections import Counter
from pathlib import Path


def summarize(path):
    with path.open(encoding="utf8") as stream:
        rows = list(csv.DictReader(stream))
    tasks = ("add_missing", "remove_false", "add_false", "remove_true")
    drawings = {(r["source"], r["drawing"]) for r in rows}
    expected = {
        (s, d, task, str(i)) for s, d in drawings for task in tasks for i in range(5)
    }
    observed = {(r["source"], r["drawing"], r["task"], r["trial"]) for r in rows}
    if len(drawings) != 48 or len(rows) != len(expected) or observed != expected:
        raise ValueError("Incomplete or duplicated probe set")
    for task in tasks:
        subset = [r for r in rows if r["task"] == task]
        print(
            task,
            len(subset),
            "supported",
            sum(int(r["supported"]) for r in subset),
            "alternate supported",
            sum(int(r["other_label_supported"]) for r in subset),
        )
        print(Counter(r["reason"] for r in subset))
        if task == "add_missing":
            print(Counter((r["label"], r["pattern"]) for r in subset))
    print("quality", Counter(r["quality"] for r in rows))


if __name__ == "__main__":
    summarize(Path(sys.argv[1]))
