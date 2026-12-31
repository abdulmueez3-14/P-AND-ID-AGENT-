"""Descriptive counts and paired differences on provisional positives only."""

import csv
from pathlib import Path

import numpy as np


def report(root=Path("results/phase510")):
    def rows(name):
        with (root / (name + ".csv")).open(encoding="utf8") as stream:
            return list(csv.DictReader(stream))

    results = rows("results")
    marks = rows("landmarks")
    assert len(results) == sum(int(r["eligible"]) for r in rows("screen"))
    for site in sorted({r["parent"].split("/")[0] for r in results} | {""}):
        selected = [r for r in results if r["parent"].startswith(site)]
        print(
            site or "all",
            len(selected),
            {k: sum(int(r[k]) for r in selected) for k in ["nodes", "edges", "same"]},
            "no wires",
            sum(int(r["edges"]) == 0 for r in selected),
            "seconds",
            round(sum(float(r["extract_s"]) for r in selected), 2),
        )
    for arm in ("fixed", "agent"):
        print(
            arm,
            {
                key: round(sum(float(r[arm + "_" + key]) for r in results), 2)
                for key in ("edits", "errors", "calls", "tokens", "review", "seconds")
            },
        )
    for arm in ("initial", "fixed", "agent"):
        print(
            arm,
            {
                k: sum(int(r[k]) for r in marks if r["arm"] == arm)
                for k in ("points", "found", "links", "linked")
            },
        )
    ids = sorted({r["parent"] for r in marks})
    data = {(r["parent"], r["arm"]): r for r in marks}
    draws = np.random.default_rng(5101).integers(len(ids), size=(10000, len(ids)))
    for k, total in (("found", "points"), ("linked", "links")):
        diff = np.array(
            [int(data[p, "agent"][k]) - int(data[p, "fixed"][k]) for p in ids]
        )
        denom = np.array([int(data[p, "fixed"][total]) for p in ids])[draws].sum(axis=1)
        keep = denom > 0
        print(
            k,
            "paired difference pp",
            np.percentile(
                100 * diff[draws].sum(axis=1)[keep] / denom[keep], [2.5, 97.5]
            ),
        )


if __name__ == "__main__":
    report()
