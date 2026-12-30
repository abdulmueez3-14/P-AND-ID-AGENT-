"""Summarize retrospective endpoint comparisons, never pooled with fresh scores."""

from pathlib import Path

import numpy as np

from summary57 import read


def report(path=Path("results/phase59/replay59.csv")):
    rows = read(path)
    assert len(rows) == 480
    print(
        "cohort, limit, arm, inspected, recovered, removed, junctions gained, harmful edits, unsafe prefixes"
    )
    for group, n in (("validation", 52), ("phase57", 14), ("phase58", 14)):
        for cap in ("1", "4"):
            subset = [r for r in rows if r["group"] == group and r["limit"] == cap]
            parents = sorted({r["parent"] for r in subset})
            assert len(parents) == n
            fixes = {}
            for arm in ("previous", "fixed", "agent"):
                index = {r["parent"]: r for r in subset if r["arm"] == arm}
                assert sorted(index) == parents
                values = np.array(
                    [
                        [
                            int(index[p][key])
                            for key in (
                                "checks",
                                "restored",
                                "removed",
                                "node_gain",
                                "harm",
                                "node_harm",
                                "unsafe_prefixes",
                                "missing",
                                "extra",
                            )
                        ]
                        for p in parents
                    ]
                )
                checks, restored, removed, gain, harm, node_harm, unsafe, *_ = (
                    values.sum(axis=0)
                )
                print(
                    group,
                    cap,
                    arm,
                    checks,
                    restored,
                    removed,
                    gain,
                    harm + node_harm,
                    unsafe,
                )
                fixes[arm] = values[:, 1] + values[:, 2]
            total = values[:, 7] + values[:, 8]
            draws = np.random.default_rng(5901).integers(n, size=(10000, n))
            denom = total[draws].sum(axis=1)
            ok = denom > 0
            diff = fixes["agent"] - fixes["fixed"]
            ci = np.percentile(
                100 * diff[draws].sum(axis=1)[ok] / denom[ok], [2.5, 97.5]
            )
            print(
                "Agent minus fixed, pp",
                round(100 * diff.sum() / total.sum(), 2),
                ci.round(2),
            )


if __name__ == "__main__":
    report()
