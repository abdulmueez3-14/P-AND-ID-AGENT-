"""Exploratory detector-only candidate control, separate from fixed protocol."""

import json
from pathlib import Path

from bench512 import OUT, record
from geometry512 import refine, trace
from phase511 import TEST, enhance, evaluate_windows, graph, sheet
from references512 import ALL, DEV


def conservative(im, hits):
    # Keep only original detector centers with stronger confidence and support on both axes.
    keep = []
    for h in refine(im, hits):
        score, kind, *_, arms = h
        if kind != "crossing" or (
            score >= 0.60 and min(max(arms[:2]), max(arms[2:4])) > 0.90
        ):
            keep.append(h)
    return trace(im, keep)


def main():
    table = OUT / "ablation.csv"
    table.unlink(missing_ok=True)
    for parent in [*DEV, *sorted(TEST)]:
        im = enhance(sheet(parent))
        path = (
            Path("runs/phase511") / parent / "tuned/hits.json"
            if parent in TEST
            else OUT / parent / "hits.json"
        )
        hits = json.loads(path.read_text())
        refs = ALL[parent] if parent in TEST else DEV[parent]
        for name, g in [
            ("previous", graph(im, hits, 0.5, 0.25, 0.1)),
            ("geometry", trace(im, refine(im, hits))),
            ("conservative", conservative(im, hits)),
        ]:
            record(table, {"parent": parent, "arm": name, **evaluate_windows(g, refs)})


if __name__ == "__main__":
    main()
