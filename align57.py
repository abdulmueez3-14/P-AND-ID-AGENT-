"""Exploratory validation only. Snap candidate coordinates to nearby graph axes."""

import json
from pathlib import Path

from PIL import Image

from cohort import cohort
from dev57 import assess
from experiment import load
from graph56 import graph
from prepare import ROOT, split
from repair import center
from repair57 import apply, propose, verify


def aligned(g, im, hits, scores):
    proposals = list(propose(g, hits, scores))
    for i, elbow in proposals[:2]:
        patch = verify(im, g, hits, i, elbow)
        if not patch:
            moved = list(hits)
            h = moved[i] = list(hits[i])
            for axis in (0, 1):
                x = h[axis + 2]
                near = {
                    center(d)[axis]
                    for d in g.nodes.values()
                    if abs(center(d)[axis] - x) <= 4
                }
                if len(near) == 1:
                    h[axis + 2] = near.pop()
            patch = verify(im, g, moved, i, elbow)
        if patch:
            g = apply(g, patch)
    return g


if __name__ == "__main__":
    for name in cohort(26):
        path = ROOT / name
        parent = path.parent.name + "/" + path.stem
        assert split(parent) == "validation"
        hits, raw, checks = json.loads(
            (Path("runs/dev57") / parent / "scan.json").read_text()
        )
        if not checks:
            continue
        im = Image.open(path).convert("L")
        g = graph(im, hits, 0.5, 0.25, 0.1)
        result = aligned(g, im, hits, {int(k): v for k, v in raw.items()})
        stats = assess(load(path.with_suffix(".graphml"), im.size), g, result)
        print(
            parent,
            stats["restored"],
            stats["node_gain"],
            stats["harm"],
            stats["node_harm"],
        )
