"""Paired drawing-level results from the public Phase 5.6 tables."""

from pathlib import Path

import numpy as np

from summary5 import means
from summary35 import read, total


def report(root=Path("results/phase56")):
    rows = read(root / "results.csv")
    roster = read(root / "screen.csv")
    parents = sorted(r["parent"] for r in roster if r["eligible"] == "1")
    assert len(set(parents)) == len(parents) and len(rows) == len(parents) * 4
    print(
        len(parents),
        "drawings",
        len(rows),
        "runs",
        total(rows, "errors"),
        "tool errors",
        sum("failure" in r["stop"] for r in rows),
        "failures",
    )
    arms = {}
    for x in ("55", "56"):
        for a in ("55", "56"):
            part = sorted(
                (r for r in rows if (r["extractor"], r["agent"]) == (x, a)),
                key=lambda r: r["parent"],
            )
            assert [r["parent"] for r in part] == parents
            arms[x, a] = part
            for r, base in zip(part, arms[x, "55"], strict=True):
                assert all(
                    r[k] == base[k]
                    for k in ("initial_f1", "node_f1", "missing", "extra")
                )
                assert int(r["edits"]) == sum(
                    int(r[k]) for k in ("restored", "removed", "harm")
                )
            print(
                x,
                a,
                "node/start/final",
                *[
                    round(means(part, k).mean(), 5)
                    for k in ("node_f1", "initial_f1", "edge_f1")
                ],
                "graphs edited",
                sum(int(r["edits"]) > 0 for r in part),
            )
            print(
                {
                    k: total(part, k)
                    for k in (
                        "missing",
                        "extra",
                        "restored",
                        "removed",
                        "grid",
                        "harm",
                        "exact_graph",
                        "dash_true",
                        "dash_final",
                        "dash_final_tp",
                        "calls",
                        "tokens",
                        "reviews",
                    )
                }
            )
    idx = np.random.default_rng(5602).integers(0, len(parents), (10000, len(parents)))
    for left, right in [
        (("56", "56"), None),
        (("56", "56"), ("55", "55")),
        (("55", "56"), ("55", "55")),
        (("56", "56"), ("56", "55")),
    ]:
        v = 100 * means(arms[left], "edge_f1")
        if right:
            v -= 100 * means(arms[right], "edge_f1")
        print(
            left,
            right,
            np.round(
                np.r_[v.mean(), np.percentile(v[idx].mean(axis=1), [2.5, 97.5])], 3
            ),
        )
    objects = read(root / "objects.csv")
    for v in ("55", "56"):
        for label in ("crossing", "symbols", "tank"):
            part = [
                r
                for r in objects
                if r["version"] == v
                and (
                    r["class"] != "crossing"
                    if label == "symbols"
                    else r["class"] == label
                )
            ]
            target, n, tp = [
                total(part, k) for k in ("targets", "predicted", "matched")
            ]
            print(
                v,
                label,
                target,
                n,
                tp,
                "F1",
                round(2 * tp / (n + target), 4) if n + target else None,
            )


if __name__ == "__main__":
    report()
