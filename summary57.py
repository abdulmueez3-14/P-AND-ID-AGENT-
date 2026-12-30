"""Paired drawing bootstrap on public scores alone."""

import csv
from pathlib import Path

import numpy as np


def read(path):
    with path.open(encoding="utf8") as stream:
        return list(csv.DictReader(stream))


def summarize(
    root=Path("results/phase57"), seed=5701, prior=("phase5", "phase55", "phase56")
):
    screen = read(root / "screen.csv")
    parents = [r["parent"] for r in screen if r["eligible"] == "1"]
    assert len({r["parent"] for r in screen}) == len(screen) == 16
    for phase in prior:
        assert not {r["parent"] for r in read(root.parent / phase / "screen.csv")} & {
            r["parent"] for r in screen
        }
    rows = read(root / "results.csv")
    data = {(r["parent"], r["arm"]): r for r in rows}
    assert len(data) == len(rows) == 3 * len(parents)
    arms = ["previous", "fixed", "agent"]
    for p in parents:
        for k in ("initial", "missing", "extra"):
            assert len({data[p, a][k] for a in arms}) == 1

    def col(a, k):
        return np.array([float(data[p, a][k]) for p in parents])

    missing, extra = (col("agent", k) for k in ("missing", "extra"))
    total = missing + extra
    print(
        len(parents),
        "eligible",
        int(missing.sum()),
        "missing",
        int(extra.sum()),
        "extra on",
        np.count_nonzero(total),
        "parents",
        "initial F1",
        col("agent", "initial").mean(),
    )
    draws = np.random.default_rng(seed).integers(
        len(parents), size=(10000, len(parents))
    )
    denom = total[draws].sum(axis=1)
    keep = denom > 0

    def interval(x):
        return np.round(
            np.percentile(100 * x[draws].sum(axis=1)[keep] / denom[keep], [2.5, 97.5]),
            2,
        )

    fixes = {}
    for a in arms:
        fixes[a] = col(a, "restored") + col(a, "removed")
        counts = {
            k: int(col(a, k).sum())
            for k in [
                "restored",
                "removed",
                "harm",
                "node_gain",
                "node_harm",
                "review",
                "calls",
                "tokens",
                "errors",
            ]
        }
        print(
            a,
            counts,
            "mean F1 edge/node",
            round(col(a, "final").mean(), 6),
            round(col(a, "node").mean(), 6),
            "mean seconds",
            round(col(a, "seconds").mean(), 2),
            "drawings repaired",
            np.count_nonzero(fixes[a]),
            "recovery %",
            round(100 * fixes[a].sum() / total.sum(), 2),
            interval(fixes[a]),
        )
    for a in arms[:2]:
        diff = fixes["agent"] - fixes[a]
        print(
            "agent minus",
            a,
            "pp",
            round(100 * diff.sum() / total.sum(), 2),
            interval(diff),
        )


if __name__ == "__main__":
    summarize()
