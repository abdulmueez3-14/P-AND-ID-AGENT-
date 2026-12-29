"""Validate pairing and report Phase 4.5 totals and paired uncertainty."""

from pathlib import Path

import numpy as np

from summary35 import read, total


def groups(root):
    old = [
        dict(r, parent=r["source"] + "/" + r["drawing"], condition="original")
        for r in read(Path("results/rag.csv"))
        if r["policy"] == "E4" and r["cap"] == "12"
    ]
    parents = sorted(r["parent"] for r in old)
    assert len(set(parents)) == len(parents) == 32
    rows = old.copy()
    for policy in ("E4", "FocusVisual", "FocusGraph", "MedianGraph"):
        rows.extend(read(root / (policy + ".csv")))
    assert len(rows) == 416
    result = {}
    for cond in ("original", "hard"):
        for policy in ("E4", "FocusVisual", "FocusGraph", "MedianGraph"):
            for mode in ("mixed4", "clean"):
                if mode == "clean" and (
                    policy == "FocusVisual" or (policy == "E4" and cond == "original")
                ):
                    continue
                data = sorted(
                    [
                        r
                        for r in rows
                        if (r["condition"], r["policy"], r["mode"])
                        == (cond, policy, mode)
                    ],
                    key=lambda r: r["parent"],
                )
                assert [r["parent"] for r in data] == parents and all(
                    int(r["calls"]) <= 12 for r in data
                )
                result[cond, policy, mode] = data
    return parents, result


def report(root=Path("results/phase45")):
    parents, data = groups(root)
    negatives = read(root / "negative45.csv")
    assert len(negatives) == 64
    for condition in ("original", "hard"):
        subset = [r for r in negatives if r["condition"] == condition]
        assert sorted(r["parent"] for r in subset) == parents
        print(
            condition,
            {
                k: total(subset, k)
                for k in (
                    "absent_pairs",
                    "uncertain",
                    "median_candidates",
                    "median_approved",
                )
            },
        )
    for k, rows in data.items():
        print(
            *k,
            {
                field: total(rows, field)
                for field in [
                    "restored",
                    "removed",
                    "exact",
                    "harm",
                    "calls",
                    "pairs",
                    "searches",
                ]
            },
            sum(int(r.get("screened", 0)) for r in rows),
        )
    idx = np.random.default_rng(4501).integers(0, 32, (10000, 32))
    for cond in ("original", "hard"):
        rates = {
            policy: np.array([int(r["restored"]) for r in data[cond, policy, "mixed4"]])
            / 2
            for policy in ("E4", "FocusVisual", "FocusGraph", "MedianGraph")
        }
        for method, base in (
            ("FocusGraph", "FocusVisual"),
            ("MedianGraph", "E4"),
            ("MedianGraph", "FocusGraph"),
        ):
            d = 100 * (rates[method] - rates[base])
            print(
                cond,
                base,
                method,
                "missing gain pp",
                d.mean(),
                np.percentile(d[idx].mean(axis=1), [2.5, 97.5]),
            )
    symbols = read(root / "symbols45.csv")
    assert len(symbols) == 768
    prior = {
        (r["parent"], r["trial"]): r
        for r in read(Path("results/symbols.csv"))
        if r["condition"] == "clean"
    }
    for r in symbols:
        baseline = prior[r["parent"], r["trial"]]
        assert r["truth"] == baseline["class"]
        if r["condition"] == "clean":
            for arm in ("E4", "E5"):
                assert r[arm + "_first"] == baseline[arm + "_prediction"]
                assert r[arm + "_top5"] == baseline[arm + "_top5"]
    for cond in ("clean", "hard"):
        rows = [r for r in symbols if r["condition"] == cond]
        assert {(r["parent"], int(r["trial"])) for r in rows} == {
            (p, i) for p in parents for i in range(12)
        }
        for arm in ("E4", "E5", "Shape", "Context"):
            print(
                cond,
                arm,
                sum(r[arm + "_first"] == r["truth"] for r in rows),
                total(rows, arm + "_top5"),
            )


if __name__ == "__main__":
    report()
