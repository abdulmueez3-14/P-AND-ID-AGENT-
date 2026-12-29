"""Recompute the Phase 5.5 paired comparison from compact, public measurements."""

from pathlib import Path

import numpy as np

from summary5 import means
from summary35 import read, total


def report(root=Path("results/phase55")):
    parents = sorted(
        r["parent"] for r in read(root / "screen.csv") if r["eligible"] == "1"
    )
    rows = read(root / "results.csv")
    assert len(rows) == 7 * len(parents)
    print(
        "Runs",
        len(rows),
        "tool errors",
        total(rows, "errors"),
        "failures",
        sum("failure" in r["stop"] for r in rows),
    )
    idx = np.random.default_rng(5502).integers(0, len(parents), (10000, len(parents)))
    for mode in ("lines", "junctions", "mixed4"):
        parts = {}
        for arm in ("legacy", "gate", "revised") if mode != "mixed4" else ("revised",):
            part = sorted(
                (r for r in rows if (r["mode"], r["policy"]) == (mode, arm)),
                key=lambda r: r["parent"],
            )
            assert [r["parent"] for r in part] == parents
            parts[arm] = part
            print(
                mode,
                arm,
                "node, initial, final F1",
                *[
                    round(means(part, k).mean(), 5)
                    for k in ("node_f1", "initial_f1", "edge_f1")
                ],
            )
            print(
                {
                    k: total(part, k)
                    for k in (
                        "missing",
                        "extra",
                        "restored",
                        "removed",
                        "harm",
                        "veto",
                        "exact_graph",
                        "edits",
                        "calls",
                        "tokens",
                    )
                },
                "edited graphs",
                sum(int(r["edits"]) > 0 for r in part),
            )
            print(
                "non-solid targets, predictions, TP before & after",
                *[
                    total(part, k)
                    for k in (
                        "dash_true",
                        "dash_initial",
                        "dash_initial_tp",
                        "dash_final",
                        "dash_final_tp",
                    )
                ],
            )
        if "legacy" in parts:
            for key in ("initial_f1", "edge_f1"):
                delta = 100 * (
                    means(parts["revised"], key) - means(parts["legacy"], key)
                )
                print(
                    "gain",
                    key,
                    np.round(
                        np.r_[
                            delta.mean(),
                            np.percentile(delta[idx].mean(axis=1), [2.5, 97.5]),
                        ],
                        3,
                    ),
                )
    objects = read(root / "objects.csv")
    for label in sorted({r["class"] for r in objects}) + ["symbols"]:
        part = [
            r
            for r in objects
            if (r["class"] != "crossing" if label == "symbols" else r["class"] == label)
        ]
        target, n, tp = [total(part, k) for k in ("targets", "predicted", "matched")]
        print(
            label,
            target,
            n,
            tp,
            "P/R/F1",
            *[
                round(a / b, 4) if b else None
                for a, b in ((tp, n), (tp, target), (2 * tp, n + target))
            ],
        )
    print(
        "Mean detector seconds",
        means(read(root / "runtime.csv"), "detector_seconds").mean(),
    )


if __name__ == "__main__":
    report()
