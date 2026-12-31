"""Recompute scores from saved graphs, bootstrap paired drawing-level F1."""

import csv
from pathlib import Path

import numpy as np


def f1(r, node):
    good, actual, proposed = (
        ("found", "points", "proposed") if node else ("linked", "links", "wires")
    )
    return 2 * int(r[good]) / (int(r[actual]) + int(r[proposed]))


def main():
    with Path("results/phase511/scores.csv").open() as file:
        rows = list(csv.DictReader(file))
    test = [r for r in rows if r["parent"].startswith("RuttanVerified/")]
    assert len(rows) == 20 and len(test) == 8
    paired = {}
    for arm in ("baseline", "preprocess", "tuned_raw", "tuned"):
        part = sorted((r for r in test if r["arm"] == arm), key=lambda r: r["parent"])
        assert len({r["parent"] for r in part}) == len(part) == 2
        paired[arm] = np.array([[f1(r, True), f1(r, False)] for r in part])
        print(
            arm,
            {
                k: sum(int(r[k]) for r in part)
                for k in ("points", "found", "proposed", "links", "linked", "wires")
            },
            "mean %",
            np.round(paired[arm].mean(axis=0) * 100, 2),
        )
    diff = 100 * (paired["tuned"] - paired["baseline"])
    print(
        "paired pp",
        diff.mean(axis=0),
        "exact resampling range",
        diff.min(axis=0),
        diff.max(axis=0),
    )


if __name__ == "__main__":
    main()
