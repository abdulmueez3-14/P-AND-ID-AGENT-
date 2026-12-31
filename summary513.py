"""Matched per-page regional metrics. No model or source files needed."""

import csv
from pathlib import Path

import numpy as np

from summary511 import f1

ROOT = Path("results/phase513")


def read(name):
    with (ROOT / name).open(encoding="utf8") as stream:
        return list(csv.DictReader(stream))


def main():
    rows = read("scores.csv")
    assert len(rows) == 12
    for group in ("previous", "additional", "combined"):
        results = []
        for arm in ("phase512", "phase513"):
            pair = sorted(
                [r for r in rows if r["arm"] == arm and r["group"] == group],
                key=lambda r: r["parent"],
            )
            assert [r["parent"] for r in pair] == [
                "RuttanVerified/50",
                "RuttanVerified/51",
            ]
            f = 100 * np.array([[f1(r, True), f1(r, False)] for r in pair])
            results.append(f)
            print(group, arm, "node and edge F1", f.mean(axis=0).round(2))
        diff = results[1] - results[0]
        print(
            "paired change and bootstrap interval",
            diff.mean(0).round(2),
            diff.min(0).round(2),
            diff.max(0).round(2),
        )
    rows = read("pixels.csv")
    tp, pred, pos = (
        sum(int(r[k]) for r in rows) for k in ("matched", "predicted", "positive")
    )
    print(
        "region pixel precision, recall, Dice",
        np.round(np.array([tp / pred, tp / pos, 2 * tp / (pos + pred)]) * 100, 2),
    )
    checks = read("check.csv")
    for node in (True, False):
        group = [r for r in checks if (r["kind"] == "point") == node]
        print(
            "points" if node else "links",
            sum(int(r["supported"]) for r in group),
            len(group),
        )


if __name__ == "__main__":
    main()
