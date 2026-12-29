"""Report repeated validation probes with drawing-level bootstrap intervals."""

import csv
from pathlib import Path

import numpy as np


def read(file):
    with file.open(encoding="utf8") as stream:
        rows = list(csv.DictReader(stream))
    keys = {
        (r["source"], r["drawing"], r["condition"], r["task"], r["trial"]) for r in rows
    }
    if len(keys) != len(rows):
        raise ValueError("Duplicate validation trial")
    return rows


def summarize(folder):
    direct = read(folder / "verification.csv")
    bends = read(folder / "bends.csv")
    rng = np.random.default_rng(2027)
    drawings = sorted({(r["source"], r["drawing"]) for r in direct})
    if len(drawings) != 48 or len(direct) != 2880 or len(bends) != 1662:
        raise ValueError("Unexpected cohort size")
    indices = rng.integers(0, len(drawings), (10000, len(drawings)))
    for condition in ("clean", "gaussian", "speckle"):
        print(condition)
        for task in (
            "remove_false",
            "add_missing",
            "remove_true",
            "add_false",
            "intact",
            "interrupted",
        ):
            group = [
                r
                for r in direct + bends
                if r["condition"] == condition and r["task"] == task
            ]
            expected = 237 if task in ("intact", "interrupted") else 240
            if len(group) != expected:
                raise ValueError(task)
            print(task, sum(int(r["supported"]) for r in group), "/", len(group))
            if task == "remove_false":
                scores = np.array(
                    [
                        np.mean(
                            [
                                int(r["supported"])
                                for r in group
                                if (r["source"], r["drawing"]) == d
                            ]
                        )
                        for d in drawings
                    ]
                )
                print(
                    "95% interval (%)",
                    np.round(
                        np.percentile(scores[indices].mean(axis=1), [2.5, 97.5]) * 100,
                        2,
                    ),
                )
    print("alternate label approvals", sum(int(r["wrong_type"]) for r in direct))
    print(
        "dropout approvals",
        sum(int(r["supported"]) for r in bends if r["condition"] == "dropout"),
    )
    for count in range(2, 7):
        group = [
            r
            for r in bends
            if r["condition"] == "clean"
            and r["task"] == "intact"
            and int(r["bends"]) == count
        ]
        print(count, "bends", sum(int(r["supported"]) for r in group), "/", len(group))


if __name__ == "__main__":
    summarize(Path("results"))
