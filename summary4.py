"""Summarize paired outcomes using whole drawings as bootstrap units."""

from collections import Counter
from pathlib import Path

import numpy as np

from summary35 import fixed, key, read, total


def report(root=Path("results")):
    arms = ("fixed_contact", "adaptive", "E4", "E5")
    old = [r for r in read(Path("results/phase35.csv")) if r["policy"] in arms[:2]]
    rows = old + read(root / "rag.csv")
    keys = sorted({key(r) for r in old})
    expected = {
        (d, m, c, a)
        for d in keys
        for a in arms
        for m in ("clean", "aligned", "crossing", "mixed4")
        for c in ((8, 12) if m == "mixed4" else (8,))
    }
    if (
        len(rows) != 640
        or {(key(r), r["mode"], int(r["cap"]), r["policy"]) for r in rows} != expected
    ):
        raise ValueError("Unpaired or incomplete runs")
    rng = np.random.default_rng(4003)
    sample = rng.integers(0, len(keys), (10000, len(keys)))
    for cap in (8, 12):
        rates = {}
        print("budget", cap)
        for arm in arms:
            group = [r for r in rows if r["policy"] == arm and int(r["cap"]) == cap]
            assert all(int(r["calls"]) <= cap for r in group)
            rates[arm] = np.array(
                [fixed([r for r in group if key(r) == d]) for d in keys]
            ) / (6 if cap == 8 else 4)
            print(
                arm,
                "fixed",
                fixed(group),
                "exact",
                total(group, "exact"),
                "harm",
                total(group, "harm"),
                "calls",
                total(group, "calls"),
                "mean seconds",
                round(np.mean([float(r["seconds"]) for r in group]), 3),
                "tokens",
                total(group, "tokens"),
            )
            print(
                "by task",
                {
                    m: fixed([r for r in group if r["mode"] == m])
                    for m in ("crossing", "aligned", "mixed4")
                },
            )
            if arm in arms[2:]:
                print(
                    "search calls",
                    total(group, "searches"),
                    "pairs",
                    total(group, "pairs"),
                )
        for a, b in (("E4", "adaptive"), ("E5", "adaptive"), ("E5", "E4")):
            delta = rates[a] - rates[b]
            print(
                a,
                "minus",
                b,
                "pp, 95% interval",
                np.round(
                    100
                    * np.r_[
                        delta.mean(),
                        np.percentile(delta[sample].mean(axis=1), [2.5, 97.5]),
                    ],
                    2,
                ),
            )
    symbols = read(root / "symbols.csv")
    assert len(symbols) == 768
    for condition in ("clean", "gaussian"):
        subset = [r for r in symbols if r["condition"] == condition]
        print(condition, len(subset), Counter(r["class"] for r in subset))
        for arm in arms[2:]:
            print(
                arm,
                "top1",
                total(subset, arm + "_top1"),
                "top5",
                total(subset, arm + "_top5"),
            )


if __name__ == "__main__":
    report()
