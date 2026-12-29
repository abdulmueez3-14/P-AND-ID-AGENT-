"""Read frozen Phase 5 measurements. One statistical unit per parent per task."""

from pathlib import Path

import numpy as np

from protocol5 import ARMS, BUDGET, MODES
from summary35 import read, total


def paired(root):
    roster = read(root / "screen.csv")
    parents = sorted(r["parent"] for r in roster if int(r["eligible"]))
    assert len(roster) == len({r["parent"] for r in roster}) == 16
    rows = read(root / "results.csv")
    grouped = {}
    for mode in MODES:
        group = {}
        for arm in ARMS:
            part = sorted(
                (r for r in rows if r["mode"] == mode and r["arm"] == arm),
                key=lambda r: r["parent"],
            )
            ids = [r["parent"] for r in part]
            if mode == "mixed4" and arm == "E0":
                assert set(ids) <= set(parents) and len(ids) == len(set(ids))
                mixed = ids
            assert ids == (mixed if mode == "mixed4" else parents)
            group[arm] = part
            for r, base in zip(part, group["E0"], strict=True):
                assert 0 <= int(r["calls"]) <= BUDGET
                assert all(
                    r[k] == base[k]
                    for k in (
                        "missing",
                        "extra",
                        "nodes",
                        "pred_nodes",
                        "node_f1",
                        "edges",
                    )
                )
                assert int(r["harm"]) == int(r["added_wrong"]) + int(r["lost"])
                assert int(r["edits"]) == int(r["restored"]) + int(r["removed"]) + int(
                    r["harm"]
                )
                if mode == "mixed4":
                    assert int(r["missing"]) == int(r["extra"]) == 2
                if mode == "intact":
                    assert int(r["missing"]) == int(r["extra"]) == 0
        grouped[mode] = group
    assert len(rows) == sum(len(p) for g in grouped.values() for p in g.values())
    return grouped


def means(rows, key):
    return np.array([float(r[key]) for r in rows])


def summarize(root=Path("results/phase5")):
    groups = paired(root)
    for mode, g in groups.items():
        n = len(g["E0"])
        if not n:
            continue
        print(
            mode,
            n,
            "nodes F1",
            round(means(g["E0"], "node_f1").mean(), 5),
            "missing",
            total(g["E0"], "missing"),
            "extra",
            total(g["E0"], "extra"),
        )
        print(
            "arm edge_F1 restored removed harm exact calls reviews tokens seconds/run"
        )
        for arm, rows in g.items():
            print(
                arm,
                round(means(rows, "edge_f1").mean(), 6),
                *(
                    total(rows, k)
                    for k in (
                        "restored",
                        "removed",
                        "harm",
                        "exact_graph",
                        "calls",
                        "review",
                        "tokens",
                    )
                ),
                round(means(rows, "seconds").mean(), 3),
            )
        samples = np.random.default_rng(5001).integers(0, n, (10000, n))
        for a, b in (("E3", "E2"), ("E4", "E3"), ("E5", "E4"), ("M45", "E2")):
            changes = 100 * (means(g[a], "edge_f1") - means(g[b], "edge_f1"))
            print(
                a,
                "minus",
                b,
                "pp",
                np.round(
                    np.r_[
                        changes.mean(),
                        np.percentile(changes[samples].mean(axis=1), [2.5, 97.5]),
                    ],
                    5,
                ),
            )
    gpu = read(root / "gpu.csv")
    rows = read(root / "results.csv")
    print(
        "runs",
        len(rows),
        "tool errors",
        total(rows, "tool_errors"),
        "failures",
        sum("failure" in r["stop"] for r in rows),
    )
    t = means(gpu, "epoch")
    for name, idx in [
        ("before", t < means(rows, "start").min()),
        (
            "benchmark",
            (t >= means(rows, "start").min())
            & (t <= (means(rows, "start") + means(rows, "seconds")).max()),
        ),
    ]:
        print(
            name,
            idx.sum(),
            "mean / peak",
            [
                (k, round(means(gpu, k)[idx].mean(), 2), means(gpu, k)[idx].max())
                for k in ("MiB", "busy", "watts", "celsius")
            ],
        )
    for arm in ARMS:
        part = [r for r in rows if r["arm"] == arm]
        print(
            arm,
            "seconds",
            round(means(part, "seconds").mean(), 3),
            "calls",
            total(part, "calls"),
            "tokens",
            total(part, "tokens"),
        )


if __name__ == "__main__":
    summarize()
