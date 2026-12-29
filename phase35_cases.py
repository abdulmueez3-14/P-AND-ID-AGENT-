"""Extend the original paired trial without changing Phase 3 decisions."""

import csv
from pathlib import Path

import compare
from cohort import cohort
from planner import LocalPlanner

ROOT = Path("runs/phase35")


def extra():
    prior = {name for name, _ in compare.selection()}
    for i, name in enumerate(cohort(26)):
        if i % 26 in (1, 3, 6, 9, 11, 14, 18, 22):
            assert name not in prior
            yield name, "extension"


def all_drawings():
    yield from compare.selection()
    yield from extra()


def baseline():
    compare.OUT = ROOT / "baseline"
    compare.OUT.mkdir(parents=True, exist_ok=True)
    planner = LocalPlanner()
    for cap in (8, 12):
        with (compare.OUT / f"extra{cap}.csv").open(
            "w", newline="", encoding="utf8"
        ) as f:
            writer = None
            for name, group in extra():
                for row in compare.evaluate(name, group, planner, cap):
                    if writer is None:
                        writer = csv.DictWriter(f, fieldnames=list(row))
                        writer.writeheader()
                    writer.writerow(row)
                    f.flush()
                    print(cap, name, row["mode"], flush=True)


if __name__ == "__main__":
    baseline()
