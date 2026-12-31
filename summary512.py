import csv
from pathlib import Path

import numpy as np

from summary511 import f1


def main():
    with Path("results/phase512/scores.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    for subset in ["prior", "new", "combined"]:
        pairs = {}
        for arm in ("previous", "geometry", "fixed", "agent"):
            group = sorted(
                [r for r in rows if r["arm"] == arm and r["subset"] == subset],
                key=lambda r: r["parent"],
            )
            assert len(group) == 2 and group[0]["parent"] != group[1]["parent"]
            pairs[arm] = np.array([[f1(r, True), f1(r, False)] for r in group]) * 100
            if subset == "combined" or arm in ("previous", "agent"):
                print(
                    subset,
                    arm,
                    *(
                        sum(int(r[k]) for r in group)
                        for k in (
                            "found",
                            "proposed",
                            "points",
                            "linked",
                            "wires",
                            "links",
                        )
                    ),
                    pairs[arm].mean(axis=0).round(2),
                )
        if subset == "combined":
            for control in ["previous", "fixed"]:
                diff = pairs["agent"] - pairs[control]
                print(
                    "agent minus",
                    control,
                    "pp mean and paired two-sheet bootstrap interval",
                    diff.mean(axis=0).round(2),
                    diff.min(axis=0).round(2),
                    diff.max(axis=0).round(2),
                )


if __name__ == "__main__":
    main()
