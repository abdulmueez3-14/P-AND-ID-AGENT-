"""Validate on development data before the fresh drawing evaluation."""

import json
from collections import Counter
from pathlib import Path

from PIL import Image

from benchmark5 import assess
from experiment import elements, load
from extract5 import detect, extract
from lines55 import infer, junctions, mask_symbols
from prepare import ROOT
from samples55 import development


def compare():
    metrics = Counter()
    for name in development():
        p = ROOT / name
        im = Image.open(p).convert("L")
        gold = load(p.with_suffix(".graphml"), im.size)
        hits = json.loads(
            (Path("runs/dev55") / p.parent.name / (p.stem + ".json")).read_text()
        )
        for mode in ("junctions", "lines"):
            for old in (True, False):
                nodes = (
                    dict(gold.nodes(data=True))
                    if mode == "lines"
                    else detect(im)
                    if old
                    else junctions(hits)
                )
                g = (extract if old else infer)(im, nodes)
                if not old and mode == "junctions":
                    g = mask_symbols(g, hits)
                r = assess(gold, g, g, mode)
                for k in ("missing", "extra", "edge_f1", "node_f1"):
                    metrics[mode, old, k] += r[k]
                if mode == "lines":
                    for key, diff in (
                        ("fn", elements(gold)[1] - elements(g)[1]),
                        ("fp", elements(g)[1] - elements(gold)[1]),
                    ):
                        for (_, _, label), v in diff.items():
                            metrics[mode, old, key, label] += v
    for k, v in sorted(metrics.items()):
        print(k, v / 16 if "f1" in k[-1] else v)


if __name__ == "__main__":
    compare()
