"""Summarize paired outcomes with bootstrap resampling by drawing."""

import csv
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np


def summarize(path):
    with path.open(encoding="utf8") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 992
    rng = np.random.default_rng(15)
    for mode in ("clean", "missing-any", "false", "nearby"):
        subset = [r for r in rows if r["mode"] == mode]
        groups = defaultdict(list)
        for r in subset:
            groups[r["source"], r["drawing"]].append(r)
        assert len(groups) == 32
        expected = {0} if mode == "clean" else set(range(42, 52))
        assert all(
            len(group) == len(expected) and {int(r["seed"]) for r in group} == expected
            for group in groups.values()
        )
        print(mode, len(subset), "cases")
        for key in (
            "e1_recovered",
            "plus_recovered",
            "e1_harm",
            "plus_harm",
            "budget_exhausted",
        ):
            print(key, sum(int(r[key]) for r in subset))
        for source in sorted({r["source"] for r in subset}):
            print(
                source,
                sum(int(r["plus_recovered"]) for r in subset if r["source"] == source),
            )
        if mode == "clean":
            continue
        values = np.array(
            [
                [
                    np.mean([int(r[k]) for r in group])
                    for k in ("e1_recovered", "plus_recovered")
                ]
                for group in groups.values()
            ]
        )
        samples = values[rng.integers(0, len(values), size=(10000, len(values)))].mean(
            axis=1
        )
        for name, series in (
            ("recovery", samples[:, 1]),
            ("paired gain", samples[:, 1] - samples[:, 0]),
        ):
            print(
                name,
                "95% interval",
                np.round(100 * np.percentile(series, [2.5, 97.5]), 2),
            )
        print(
            "mean F1",
            *[
                round(np.mean([float(r[key]) for r in subset]), 7)
                for key in ("e0_f1", "e1_f1", "plus_f1")
            ],
        )
        if mode == "missing-any":
            for kind in sorted({r["kind"] for r in subset}):
                cases = [r for r in subset if r["kind"] == kind]
                print(kind, sum(int(r["plus_recovered"]) for r in cases), len(cases))


if __name__ == "__main__":
    summarize(Path(sys.argv[1]))
