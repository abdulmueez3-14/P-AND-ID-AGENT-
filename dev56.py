"""Tune using validation drawings only."""

import json
from collections import defaultdict
from pathlib import Path

from PIL import Image

from benchmark5 import assess
from experiment import load
from graph56 import graph
from prepare import ROOT, split
from samples55 import development


def inputs():
    for n in development():
        p = ROOT / n
        parent = p.parent.name + "/" + p.stem
        assert split(parent) == "validation"
        im = Image.open(p).convert("L")
        hits = json.loads((Path("runs/dev56") / (parent + ".json")).read_text())
        yield parent, im, load(p.with_suffix(".graphml"), im.size), hits


if __name__ == "__main__":
    results = defaultdict(list)
    for parent, im, gold, hits in inputs():
        for t, b, c in [(t, 0.2, 0.1) for t in (0.2, 0.3, 0.4, 0.5, 0.6, 0.7)] + [
            (0.4, b, c) for b in (0.14, 0.25, 0.4) for c in (0, 0.5)
        ]:
            g = graph(im, hits, t, b, c)
            r = assess(gold, g, g, "junctions")
            results[t, b, c].append(r)
    for cfg, rows in results.items():
        print(
            cfg,
            *(
                round(sum(r[k] for r in rows) / len(rows), 4)
                for k in ("node_f1", "edge_f1", "missing", "extra")
            ),
        )
