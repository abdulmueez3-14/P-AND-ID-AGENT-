"""Attribute whole-device samples to timed windows without imputing short trials."""

import csv
import itertools
from pathlib import Path

from protocol5 import ARMS
from summary5 import means
from summary35 import read


def profile(root=Path("results/phase5")):
    rows = read(root / "results.csv")
    gpu = read(root / "gpu.csv")
    resident = read(root / "resident.csv")
    epochs = means(gpu, "epoch")
    assert all(
        float(old["start"]) + float(old["seconds"]) <= float(new["start"])
        for old, new in itertools.pairwise(rows)
    )
    assert {r["parent"] for r in resident} == {r["parent"] for r in rows}
    print(
        "resident bytes, GPU bytes, context",
        sorted({(r["bytes"], r["vram"], r["context"]) for r in resident}),
    )
    by_parent = []
    for parent in sorted({r["parent"] for r in rows}):
        subset = [r for r in rows if r["parent"] == parent]
        start = float(subset[0]["start"])
        end = float(subset[-1]["start"]) + float(subset[-1]["seconds"])
        mask = (epochs >= start) & (epochs <= end)
        assert mask.any()
        item = {"parent": parent, "samples": int(mask.sum())}
        for key in ("busy", "MiB", "watts", "celsius"):
            v = means(gpu, key)[mask]
            item["mean_" + key] = round(v.mean(), 3)
            item["peak_" + key] = v.max()
        by_parent.append(item)
    for arm in ARMS:
        timed = [r for r in rows if r["arm"] == arm]
        samples = []
        for r in timed:
            t = float(r["start"])
            samples.extend(
                means(gpu, "busy")[(epochs >= t) & (epochs < t + float(r["seconds"]))]
            )
        print(
            arm,
            len(samples),
            "samples",
            round(sum(samples) / len(samples), 2) if samples else None,
            "mean busy %",
        )
    with (root / "per_drawing.csv").open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(by_parent[0]))
        w.writeheader()
        w.writerows(by_parent)


if __name__ == "__main__":
    profile()
