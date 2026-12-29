"""Drawing-level paired bootstrap, keeping all trials for each drawing together."""

import csv
from pathlib import Path

import numpy as np


def summary(path):
    with path.open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    keys = sorted({(r["source"], r["drawing"]) for r in rows})
    assert len(keys) == 48 and len(rows) == 1248
    rng = np.random.default_rng(1506)
    indices = rng.integers(0, len(keys), size=(10000, len(keys)))
    for mode in ("clean", "crossing", "aligned", "swap", "mixed4", "mixed8", "all"):
        subset = [
            r
            for r in rows
            if r["mode"] == mode or (mode == "all" and r["mode"] != "clean")
        ]
        print(mode, len(subset))
        for method, cap in (("plus", 8), ("multi", 8), ("extended", 24)):

            def counts(r, method=method):
                return [
                    int(r[method + "_" + k])
                    for k in ("restored", "removed", "harm", "exact", "calls")
                ] + [int(r["missing"]) + int(r["extra"])]

            assert all(0 <= counts(r)[4] <= cap for r in subset)
            values = np.array(
                [
                    np.sum(
                        [
                            counts(r)
                            for r in subset
                            if (r["source"], r["drawing"]) == key
                        ],
                        axis=0,
                    )
                    for key in keys
                ]
            )
            assert values.shape == (48, 6)
            print(method, values.sum(axis=0).tolist())
            if mode == "clean":
                continue
            rate = values[:, :2].sum(axis=1) / values[:, 5]
            if method == "plus":
                baseline = rate
            interval = np.percentile(rate[indices].mean(axis=1), [2.5, 97.5])
            gain = np.percentile((rate - baseline)[indices].mean(axis=1), [2.5, 97.5])
            print(
                "recovery %, interval, paired gain interval (pp)",
                np.round(100 * np.r_[rate.mean(), interval, gain], 2),
            )


if __name__ == "__main__":
    summary(Path("results/robustness.csv"))
